"""Use the already-authorized StatesWar Worker; never export its OpenAI API key."""
import json
import os
import re
import uuid
from episode_slots import SETTINGS,SLOT_ID
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError

BASE="https://stateswar.com/api/shorts/render/kpop/"
USER_AGENT="StatesWar-Shorts-GitHubActions/1"
class RetryableImageError(RuntimeError):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise RuntimeError("Unexpected bridge redirect")
OPENER=build_opener(NoRedirect())

def token():
    value=os.environ.get("SHORTS_RENDER_TOKEN","")
    if len(value)<32:raise RuntimeError("Existing render token is not configured in this runtime")
    return value

def health():
    req=Request(BASE+"health",headers={"Authorization":"Bearer "+token(),"User-Agent":USER_AGENT})
    with OPENER.open(req,timeout=25) as r:
        data=json.load(r)
    image_cfg=SETTINGS["image"]
    expected={"ok":True,"version":2,"model":image_cfg["model"],"quality":image_cfg["quality"],
              "maxSlotsPerDay":SETTINGS["dailyEpisodes"],"maxImagesPerSlot":image_cfg["count"],
              "maxAttemptsPerImage":image_cfg["maxAttemptsPerImage"],"maxAttemptsPerDay":image_cfg["maxAttemptsPerDay"]}
    if any(data.get(k)!=v for k,v in expected.items()):
        raise RuntimeError("Unexpected KPOP bridge model, quality or limits")
    return data

def image(m,position,reference,ext,*,cached_only=False):
    if not SLOT_ID.fullmatch(m["id"]) or position not in range(4):
        raise ValueError("Invalid bridge slot")
    boundary=uuid.uuid4().hex
    safe={k:m[k] for k in ("id","idol","group_name","gender","birth_date","concept","rights_reference","reference_approved","distribution_approved")}
    for k in ("private_preview","reference_review","source_credit","source_license","source_license_url","source_url","publication_basis"):
        if k in m:safe[k]=m[k]
    content_type={"jpg":"image/jpeg","png":"image/png","webp":"image/webp"}[ext]
    body=(f'--{boundary}\r\nContent-Disposition: form-data; name="metadata"\r\n\r\n'.encode()+json.dumps(safe).encode()+
        f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="reference"; filename="reference.{ext}"\r\nContent-Type: {content_type}\r\n\r\n'.encode()+reference+f"\r\n--{boundary}--\r\n".encode())
    req=Request(BASE+m["id"]+"/image-"+str(position),data=body,method="POST",headers={"Authorization":"Bearer "+token(),"User-Agent":USER_AGENT,"Content-Type":"multipart/form-data; boundary="+boundary,**({"X-Kpop-Cache-Only":"1"} if cached_only else {})})
    try:
        with OPENER.open(req,timeout=210) as r:
            if r.headers.get_content_type()!="image/webp":raise RuntimeError("Unexpected bridge media type")
            out=r.read(18_000_001)
    except HTTPError as e:
        try:detail=json.loads(e.read(4096))
        except (ValueError,OSError):detail={}
        if e.code==502 and detail.get("retryable") is True:
            raise RetryableImageError("Temporary image generation failure (attempt "+str(detail.get("attempt"))+")") from None
        raise RuntimeError("Image bridge HTTP "+str(e.code)+"; automatic retry unavailable") from None
    if len(out)>18_000_000 or len(out)<16 or out[:4]!=b"RIFF" or out[8:12]!=b"WEBP":raise RuntimeError("Invalid bridge image response")
    return out
