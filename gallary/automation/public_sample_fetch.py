"""Download explicitly released one-time video, verify bytes before channel upload."""
import hashlib,json,time
from pathlib import Path
from urllib.request import Request,build_opener
from urllib.error import HTTPError,URLError
from worker_image import NoRedirect
ROOT="https://gallary.roleplay-chat.com/api/public-sample/"
SLOT="2026-12-16-male"
def get(name,limit,slot=SLOT):
    with build_opener(NoRedirect()).open(Request(ROOT+slot+"/"+name,headers={"User-Agent":"Roleplay-Gallary-Worker/1"}),timeout=120) as r:
        data=r.read(limit+1)
    if len(data)>limit:raise RuntimeError("Transfer exceeds limit")
    return data
def acquire(out,slot=SLOT):
    import re
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-(male|female)",slot):raise ValueError("Invalid slot")
    out.mkdir(parents=True,exist_ok=True)
    for _ in range(120):
        try:
            ready=json.loads(get("ready",4096,slot));break
        except HTTPError as e:
            if e.code!=404:raise
        except (URLError,TimeoutError):pass
        time.sleep(15)
    else:raise RuntimeError("New public sample was not released")
    if ready.get("id")!=slot:raise RuntimeError("Unexpected sample")
    for name,limit in (("short.mp4",65*1048576),("thumbnail.jpg",2*1048576),("metadata.json",32768)):
        raw=get(name,limit,slot);expected=ready["assets"][name]
        if len(raw)!=expected["bytes"] or hashlib.sha256(raw).hexdigest()!=expected["sha256"]:raise RuntimeError("Transfer integrity failure")
        (out/name).write_bytes(raw)
    m=json.loads((out/"metadata.json").read_text())
    if m.get("id")!=ready["id"] or m.get("private_preview") or m.get("distribution_approved") is not True or m.get("publication_basis")!="owner_requested_public_fan_art_with_licensed_reference_not_subject_consent":raise RuntimeError("Public sample authorization missing")
    print("Verified public sample transfer:",m["title"])
if __name__=="__main__":
    import sys
    acquire(Path(sys.argv[1]),sys.argv[2] if len(sys.argv)>2 else SLOT)
