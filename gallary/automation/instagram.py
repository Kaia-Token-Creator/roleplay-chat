"""Publish approved KPOP episode to the existing Roleplay Instagram through private Worker."""
import argparse
import json
import time
from pathlib import Path
from urllib.request import Request,build_opener
from urllib.error import HTTPError
from worker_image import token,NoRedirect,USER_AGENT
from episode_seo import description

BASE="https://stateswar.com/api/shorts/render/kpop-instagram/"
OPENER=build_opener(NoRedirect())

def request(path,method="GET",data=None,content_type=None):
    headers={"Authorization":"Bearer "+token(),"User-Agent":USER_AGENT}
    if content_type:headers["Content-Type"]=content_type
    if method in ("POST","PUT") and data is None:data=b""
    req=Request(BASE+path,method=method,data=data,headers=headers)
    try:
        with OPENER.open(req,timeout=180) as r:result=json.load(r)
    except HTTPError as e:raise RuntimeError("Instagram bridge HTTP "+str(e.code)+"; check saved stage before retry") from None
    if not result.get("ok"):raise RuntimeError("Instagram bridge rejected request")
    return result

def health():
    h=request("health")
    if h.get("version")!=1 or h.get("instagram",{}).get("id")!="17841429525551278":raise RuntimeError("Unexpected Instagram account")
    return h

def publish(episode,manifest):
    h=health()
    if h.get("publishingEnabled") is not True and h.get("oneTimePublicSlot")!=manifest["id"]:raise RuntimeError("Instagram publishing not enabled")
    if manifest.get("distribution_approved") is not True or manifest.get("reference_approved") is not True:raise RuntimeError("Missing rights approval")
    meta=json.loads((episode/"metadata.json").read_text())
    if any(meta.get(k)!=manifest.get(k) for k in ("id","idol","group_name","concept","title")):raise RuntimeError("Episode differs from approved manifest")
    i=manifest["id"];prefix=i+"/"
    safe={k:manifest[k] for k in ("id","gender","birth_date","concept","rights_reference","reference_approved","distribution_approved","title")}
    safe["quality_approved"]=True
    safe["caption"]=description(meta,instagram=True)
    for k in ("source_credit","source_license","source_license_url","source_url","publication_basis"):
        if k in manifest:safe[k]=manifest[k]
    request(prefix+"manifest","PUT",json.dumps(safe).encode(),"application/json")
    for kind,file,ctype in (("video","short.mp4","video/mp4"),("cover","thumbnail.jpg","image/jpeg")):
        request(prefix+kind,"PUT",(episode/file).read_bytes(),ctype)
    for kind in ("reel","story"):
        request(prefix+kind+"-create","POST")
        for _ in range(30):
            r=request(prefix+kind+"-status","POST")
            if r.get("state")=="published":break
            if r.get("state")=="FINISHED":
                r=request(prefix+kind+"-publish","POST")
                if r.get("state")=="published":break
            if r.get("state") in ("ERROR","EXPIRED"):raise RuntimeError("Meta processing "+r["state"])
            time.sleep(15)
        else:raise RuntimeError("Meta still processing; inspect existing container before retry")
        print("Instagram "+kind+":",r["id"])
        dest=episode/("instagram-"+kind+".json")
        dest.write_text(json.dumps({"id":r["id"],"state":"published"}))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");p.add_argument("--episode",type=Path);p.add_argument("--manifest",type=Path);p.add_argument("--approved",action="store_true")
    a=p.parse_args()
    if a.check:print(json.dumps(health()))
    elif a.approved and a.episode and a.manifest:publish(a.episode,json.loads(a.manifest.read_text()))
    else:p.error("Use --check or provide a reviewed episode, approved manifest and --approved")
