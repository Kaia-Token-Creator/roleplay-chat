"""Publish three reviewed concept assets to Gallary; no social publishing."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import urllib.request
import uuid
from gallery_auth import ingest_token

def main():
    p=argparse.ArgumentParser()
    p.add_argument("episode",type=Path)
    p.add_argument("--approved",action="store_true")
    a=p.parse_args()
    if not a.approved:
        p.error("Explicit quality and distribution approval required")
    meta=json.loads((a.episode/"metadata.json").read_text())
    if meta.get("distribution_approved") is not True:
        p.error("Distribution approval missing")
    boundary=uuid.uuid4().hex
    parts=[]
    def add(name,body,filename=None):
        head=f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"'
        if filename:
            head+=f'; filename="{filename}"\r\nContent-Type: image/webp'
        parts.extend((head.encode()+b"\r\n\r\n",body,b"\r\n"))
    add("metadata",json.dumps(meta).encode())
    for i in (1, 2, 3):
        for kind in ("image","thumb"):
            name=f"{kind}{i}"
            add(name,(a.episode/(name+".webp")).read_bytes(),name+".webp")
    parts.append(f"--{boundary}--\r\n".encode())
    req=urllib.request.Request("https://gallary.roleplay-chat.com/api/admin/publish",data=b"".join(parts),method="POST",headers={"Authorization":"Bearer "+ingest_token(),"User-Agent":"Roleplay-Gallary-Worker/1","Content-Type":"multipart/form-data; boundary="+boundary})
    with urllib.request.urlopen(req,timeout=120) as res:
        print(res.read().decode())
if __name__=="__main__":
    main()
