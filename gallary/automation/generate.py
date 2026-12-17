"""Generate four independent edits of a rights-cleared reference. No automatic publishing."""
import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import os
import re
import time
from pathlib import Path
from zoneinfo import ZoneInfo
from age_style import age_years,eligible_concepts

ROOT = Path(__file__).resolve().parent
SETTINGS = json.loads((ROOT / "settings.json").read_text())
SIZE = (1080, 1920)

def validate(m):
    for k in ("id", "idol", "group_name", "gender", "birth_date", "concept", "title", "reference", "rights_reference", "profile_source"):
        if not isinstance(m.get(k), str) or not m[k].strip():
            raise ValueError("Missing " + k)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,90}", m["id"]):
        raise ValueError("Invalid episode id")
    age_years(m)
    if m["gender"] not in ("male", "female") or m["concept"] not in eligible_concepts(m,SETTINGS["concepts"]):
        raise ValueError("Unsupported gender or concept")
    preview=m.get("private_preview") is True and m.get("distribution_approved") is False and m.get("reference_review")=="automatic_source_license_filter"
    if m.get("reference_approved") is not True or (m.get("distribution_approved") is not True and not preview):
        raise ValueError("Reference editing and commercial download rights must be documented for publication")
    if not isinstance(m.get("tags"), list) or len(m["tags"]) > 30 or any(not isinstance(t,str) or not t.strip() or len(t)>80 for t in m["tags"]):
        raise ValueError("Invalid tags")
    if not isinstance(m.get("features"), list) or not m["features"] or any(not isinstance(t,str) or not t.strip() for t in m["features"]):
        raise ValueError("Verified profile features are required")
    if not Path(m["reference"]).is_file():
        raise ValueError("Approved original reference file does not exist")
    return m

def prompts(m):
    youth=age_years(m)<18
    common = ("Make respectful, photorealistic fictional editorial fan art of the performer in the supplied original reference. "
              "Preserve actual age and age-appropriate appearance; never age up a young performer. "
              "Maintain recognizable likeness; use newly composed lighting, wardrobe, pose, and backdrop. "
              "Vertical 9:16 composition, subject centered with generous headroom and face visible, no text or logos. "
              "Fully clothed, nonsexual, no endorsement, no imitation of official documentary imagery. ")
    if youth:common+="Wholesome youth portrait, modest age-appropriate clothing, no adult styling, romantic themes, weapons or dangerous activity. "
    concept = m["concept"]
    if concept == "gender swap":
        concept = ("an imagined same-age girl" if m["gender"]=="male" else "an imagined same-age boy") if youth else ("an imagined adult feminine presentation" if m["gender"] == "male" else "an imagined adult masculine presentation")
    if concept == "student":
        concept = "a student of the same age in a school setting" if youth else "an adult university student"
    if concept == "royalty":
        concept = "a fictional king" if m["gender"] == "male" else "a fictional queen"
    if youth and m["concept"] in ("pirate","wizard","royalty","knight"):concept += " in a playful, age-appropriate fantasy costume without weapons"
    if concept.startswith("politician"):
        concept = "a fictional alternate-universe statesperson in a neutral studio, no party, symbols, campaign or real-world endorsement"
    return [common + "Neutral modern studio profile, original styling and composition."] + [
        common + "Imagine the performer as " + concept + ". " + style
        for style in ("Elegant waist-up cinematic editorial, face centered in upper third with generous headroom.", "Full-body fashion portrait with a different pose and appropriate setting.", "Expressive three-quarter portrait, distinct lighting and outfit details.")
    ]

def write_image(raw, full, thumb, *, position):
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(raw)) as im:
        if im.width * 16 != im.height * 9:
            raise ValueError("Image API did not return requested 9:16 aspect ratio")
        pic = ImageOps.exif_transpose(im).convert("RGB").resize(SIZE, Image.Resampling.LANCZOS)
        # Retain only the unbranded top edge for the opening frame, outside gallery assets.
        if position==1:
            strip=full.parent/".cover-top.png"
            tmp=strip.with_suffix(".tmp")
            pic.crop((0,0,SIZE[0],200)).save(tmp,"PNG")
            tmp.replace(strip)
        if position in SETTINGS["image"]["watermark"]["positions"]:
            from watermark import apply_watermark
            pic = apply_watermark(pic, SETTINGS["image"]["watermark"], ROOT)
        pic.save(full, "WEBP", quality=90)
        if position in SETTINGS["publish"]["galleryImagePositions"]:
            pic.thumbnail((270,480),Image.Resampling.LANCZOS)
            pic.save(thumb,"WEBP",quality=80)
        else:
            thumb.unlink(missing_ok=True)

def retry_worker_image(call,retryable_error,sleep=time.sleep):
    limit=SETTINGS["image"]["maxAttemptsPerImage"]
    for attempt in range(1,limit+1):
        try:return call()
        except retryable_error:
            if attempt==limit:raise
            print("Retrying failed image only:",attempt+1,"/",limit,flush=True)
            sleep(5*attempt)

def generate(m, out, execute):
    p = prompts(m)
    if not execute:
        print(json.dumps({"id": m["id"], "model": SETTINGS["image"]["model"], "quality":"medium", "requests":len(p),"max_attempts":len(p)*SETTINGS["image"]["maxAttemptsPerImage"], "api_size":"1152x2048", "output_size":SIZE}, indent=2))
        return
    backend=os.environ.get("KPOP_IMAGE_BACKEND","worker")
    if backend not in ("worker","direct"):raise ValueError("Unsupported image backend")
    if backend=="worker":
        from worker_image import health,image as worker_image,RetryableImageError
        h=health()
        allowed=(h.get("paidGenerationEnabled") or h.get("oneTimePublicSlot")==m["id"]) if not m.get("private_preview") else h.get("privatePreviewSlot")==m["id"]
        if not allowed or h.get("model")!=SETTINGS["image"]["model"]:
            raise RuntimeError("Worker generation not enabled or model mismatch; no paid request made")
    else:
        if m.get("private_preview"):raise RuntimeError("Private preview must use scoped Worker")
        from openai import OpenAI
    out.mkdir(parents=True,exist_ok=True)
    ref = Path(m["reference"]).read_bytes()
    from PIL import Image
    with Image.open(io.BytesIO(ref)) as img:
        if img.format not in ("JPEG","PNG","WEBP"):
            raise ValueError("Unsupported reference format")
        ext = {"JPEG":"jpg","PNG":"png","WEBP":"webp"}[img.format]
    statefile = out / "generation.json"
    identity = hashlib.sha256(ref + json.dumps(m,sort_keys=True).encode() + json.dumps(p).encode()).hexdigest()
    state = json.loads(statefile.read_text()) if statefile.exists() else {"identity":identity,"usage":{}}
    if state["identity"] != identity:
        raise ValueError("Episode already has different source or prompts")
    def save():
        tmp=statefile.with_suffix(".tmp")
        tmp.write_text(json.dumps(state,indent=2))
        tmp.replace(statefile)
    client = OpenAI(max_retries=0) if backend=="direct" else None
    for i,prompt in enumerate(p):
        full,thumb=out/f"image{i}.webp",out/f"thumb{i}.webp"
        prev=state["usage"].get(str(i))
        if prev:
            if prev.get("status")=="done" and full.is_file() and (i == 0 or thumb.is_file()):
                if i == 0 and prev.get("watermarked") is not False:
                    raise RuntimeError("Legacy profile may contain a watermark; replace with a clean video-only profile before continuing")
                continue
            if backend!="worker":raise RuntimeError("Previous direct image request is incomplete; inspect billing and output before manually resetting it")
            # Worker decides whether a pending request is cached, retryable, or ambiguous.
        state["usage"][str(i)]={"status":"requested"}
        save()
        if backend=="worker":
            raw=retry_worker_image(lambda:worker_image(m,i,ref,ext),RetryableImageError)
            usage=None # Worker stores API usage in its private R2 object metadata.
        else:
            result=client.images.edit(model=SETTINGS["image"]["model"],image=("original."+ext,ref,"image/"+("jpeg" if ext=="jpg" else ext)),prompt=prompt,quality="medium",size="1152x2048",n=1,output_format="webp")
            raw=base64.b64decode(result.data[0].b64_json,validate=True)
            usage=getattr(result,"usage",None)
        write_image(raw,full,thumb,position=i)
        state["usage"][str(i)]={"status":"done","watermarked":i in SETTINGS["image"]["watermark"]["positions"],"tokens":usage.model_dump() if usage is not None else None}
        save()
    metadata={k:m[k] for k in ("id","idol","group_name","gender","birth_date","features","profile_source","concept","title","tags","rights_reference","distribution_approved")}
    metadata["korean_name"]=m.get("korean_name","")
    for k in ("private_preview","source_credit","source_license","source_license_url","source_url","feature_sources","publication_basis","member_id"):
        if k in m:metadata[k]=m[k]
    (out/"metadata.json").write_text(json.dumps(metadata,indent=2))
    print("Four generated images ready for quality and rights review; no upload performed.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--execute",action="store_true",help="Explicitly allow four final images; Worker permits up to twelve attempts per slot")
    a=parser.parse_args()
    m=validate(json.loads(a.manifest.read_text()))
    generate(m,a.output/m["id"],a.execute)

if __name__=="__main__":
    main()
