"""One-time non-public render using an automatically sourced licensed reference.
Does not publish to any social platform or the public gallery."""
import argparse
import datetime as dt
import fcntl
import json
import os
import random
from pathlib import Path
from zoneinfo import ZoneInfo
from generate import generate,validate
from select_idol import selection_weight
from render import render,concept_phrase
from gallery_report import send
from refresh_trends import atomic
from profile_facts import research

SLOT="2026-12-16-female"

def main():
    p=argparse.ArgumentParser();p.add_argument("--state",type=Path,required=True);p.add_argument("--artifact",type=Path,required=True);p.add_argument("--execute",action="store_true")
    a=p.parse_args();os.umask(0o077)
    day=dt.datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    if day+"-female"!=SLOT:raise SystemExit("One-time preview expired")
    state=a.state.resolve();episode=state/"private-previews"/SLOT;episode.mkdir(parents=True,exist_ok=True)
    with (episode/"run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mf=episode/"manifest.json"
        if mf.exists():m=json.loads(mf.read_text())
        else:
            data=json.loads((state/"auto-reference-roster.json").read_text())
            choices=[c for c in data if c["gender"]=="female" and c["reference_approved"] is True and c["distribution_approved"] is False and c["discovered_date"]==day and Path(c["reference"]).is_file()]
            if not choices:raise SystemExit("No current female source candidate")
            row=random.SystemRandom().choices(choices,weights=[selection_weight(c) for c in choices],k=1)[0]
            m={**row,"id":SLOT,"private_preview":True,"concept":"gender swap","title":row["group_name"]+" "+row["idol"]+": What if "+row["idol"]+" were "+concept_phrase({**row,"concept":"gender swap"})+"? + Idol Profile",
                "tags":[row["idol"],row["group_name"],"KPOP","AI fan art","gender swap"]}
            m=research(m)
            validate(m);atomic(mf,m)
        print("Selected private preview:",m["idol"],m["group_name"],m["concept"],flush=True)
        if not a.execute:return
        def report(stage):
            try:
                st=json.loads((episode/"generation.json").read_text()) if (episode/"generation.json").exists() else {"usage":{}}
                send({"date":day,"kind":"female","stage":stage,"idol":m["idol"],"group_name":m["group_name"],"concept":m["concept"],"successful_images":sum(v.get("status")=="done" for v in st["usage"].values())})
            except Exception as e:print("Dashboard report unavailable:",type(e).__name__)
        report("generating")
        try:
            generate(validate(m),episode,True)
            render(episode)
            report("rendered")
        except Exception:
            report("failed");raise
        a.artifact.mkdir(parents=True,exist_ok=True)
        import shutil
        for name in ("short.mp4","thumbnail.jpg"):
            shutil.copyfile(episode/name,a.artifact/name)
        atomic(a.artifact/"credits.json",{k:m[k] for k in ("idol","group_name","source_credit","source_license","source_license_url","source_url")})
        print("Private sample rendered; no public publication or original image included.")
if __name__=="__main__":main()
