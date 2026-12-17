"""Report only bounded operational fields to the gallery; no credentials or raw source paths."""
import argparse
import json
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
from gallery_auth import ingest_token
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise RuntimeError("Unexpected gallery redirect")
def send(data):
    body=json.dumps(data).encode()
    req=Request("https://gallary.roleplay-chat.com/api/admin/report",data=body,method="POST",headers={"Authorization":"Bearer "+ingest_token(),"Content-Type":"application/json","User-Agent":"Roleplay-Gallary-Worker/1"})
    with build_opener(NoRedirect()).open(req,timeout=25) as r:
        if not json.load(r).get("ok"):raise RuntimeError("Gallery rejected report")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("summary",type=Path);a=p.parse_args()
    send({**json.loads(a.summary.read_text()),"kind":"discovery"})
    print("Gallery discovery status reported.")
