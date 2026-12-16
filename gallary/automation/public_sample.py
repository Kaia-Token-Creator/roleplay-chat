"""One user-authorized public episode. No recurring publication; persistent slot and idempotent writes."""
import argparse,datetime as dt,fcntl,json,os,random,sys,hashlib
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image,ImageDraw
from generate import generate,validate
from age_style import eligible_concepts
from select_idol import selection_weight
from profile_facts import research
from render import render,concept_phrase,font
from refresh_trends import atomic
from gallery_report import send
from gallery_auth import ingest_token
from auto_reference import source_terms
from worker_image import NoRedirect
from urllib.request import Request,build_opener
from instagram import publish as instagram_publish
from subprocess import run
SLOT="2026-12-16-male"
ROOT=Path(__file__).resolve().parent
BASE="https://gallary.roleplay-chat.com"
def request(path,data,content_type):
    req=Request(BASE+path,data=data,method="PUT",headers={"Authorization":"Bearer "+ingest_token(),"Content-Type":content_type,"User-Agent":"Roleplay-Gallary-Worker/1"})
    with build_opener(NoRedirect()).open(req,timeout=180) as r:
        result=json.load(r)
        if not result.get("ok"):raise RuntimeError("Gallery transfer rejected")
def stage_youtube(episode,m):
    # Only the final public metadata is transferred; no original photo, local paths or private research excerpts.
    meta=json.loads((episode/"metadata.json").read_text())
    meta={k:v for k,v in meta.items() if k!="feature_sources"}
    public_meta=json.dumps(meta,ensure_ascii=False).encode()
    assets={}
    for name,ctype in (("short.mp4","video/mp4"),("thumbnail.jpg","image/jpeg"),("metadata.json","application/json")):
        raw=public_meta if name=="metadata.json" else (episode/name).read_bytes()
        request("/api/admin/public-sample/"+SLOT+"/"+name,raw,ctype)
        assets[name]={"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
    request("/api/admin/public-sample/"+SLOT+"/ready",json.dumps({"id":SLOT,"assets":assets}).encode(),"application/json")
def main():
    p=argparse.ArgumentParser();p.add_argument("--state",type=Path,required=True);a=p.parse_args()
    os.umask(0o077)
    day=dt.datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    if day+"-male"!=SLOT:raise SystemExit("One-time authorization expired")
    state=a.state.resolve();episode=state/"public-samples"/SLOT;episode.mkdir(parents=True,exist_ok=True)
    with (episode/"run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mf=episode/"manifest.json"
        if mf.exists():m=json.loads(mf.read_text())
        else:
            data=json.loads((state/"auto-reference-roster.json").read_text())
            choices=[c for c in data if c["gender"]=="male" and c.get("discovered_date")==day and c.get("reference_approved") is True and Path(c["reference"]).is_file() and source_terms(c)]
            # shortlist retains source metadata in the original row when present; re-fetch if absent.
            if not choices:
                from collect_candidates import license_info
                for c in data:
                    if c["gender"]!="male" or c.get("discovered_date")!=day or not Path(c["reference"]).is_file():continue
                    try:
                        if source_terms(license_info(c["commons_filename"])):choices.append(c)
                    except (OSError,ValueError,KeyError):continue
            choices.sort(key=selection_weight,reverse=True)
            m=None
            for row in choices:
                try:r=research(row)
                except (OSError,ValueError,KeyError,RuntimeError):continue
                concept="gender swap"
                m={**r,"id":SLOT,"concept":concept,"private_preview":False,"distribution_approved":True,
                   "publication_basis":"owner_requested_public_fan_art_with_licensed_reference_not_subject_consent",
                   "tags":[r["idol"],r["group_name"],"KPOP","AI fan art",concept]}
                m["title"]=r["group_name"]+" "+r["idol"]+": What if "+r["idol"]+" were "+concept_phrase(m)+"? + Idol Profile"
                validate(m);break
            if m is None:raise RuntimeError("No current licensed candidate with enough fan facts")
            atomic(mf,m)
        print("Selected public sample:",m["idol"],m["group_name"],m["concept"],flush=True)
        def report(stage):
            try:
                st=json.loads((episode/"generation.json").read_text()) if (episode/"generation.json").exists() else {"usage":{}}
                send({"date":day,"kind":"male","stage":stage,"idol":m["idol"],"group_name":m["group_name"],"concept":m["concept"],"successful_images":sum(v.get("status")=="done" for v in st["usage"].values())})
            except Exception as e:print("Dashboard report unavailable:",type(e).__name__)
        try:
            report("generating");generate(validate(m),episode,True);render(episode)
            # Include attribution in the published images/video thumbnail, as well as descriptions.
            report("rendered")
            run([sys.executable,str(ROOT/"publish.py"),str(episode),"--approved"],check=True)
            stage_youtube(episode,m)
            print("YouTube transfer ready",flush=True)
            instagram_publish(episode,m)
            print("Gallery, Reel and Story published; YouTube handled by channel-owned workflow",flush=True)
        except Exception:
            report("failed");raise
if __name__=="__main__":main()
