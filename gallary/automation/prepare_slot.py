"""Prepare an approved roster slot; explicit separate publishing only after review."""
import argparse
import fcntl
import json
import subprocess
import sys
from pathlib import Path
from select_idol import plan,now_date
from generate import generate,validate
from render import render

ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--roster",type=Path,required=True)
    p.add_argument("--state",type=Path,required=True,help="Persistent private directory on existing runner")
    p.add_argument("--gender",choices=("male","female"),required=True)
    p.add_argument("--execute",action="store_true",help="Explicitly authorize up to four paid image calls for this slot")
    p.add_argument("--publish-gallery",action="store_true")
    p.add_argument("--youtube-private",action="store_true")
    p.add_argument("--instagram",action="store_true")
    p.add_argument("--approved",action="store_true",help="Confirm reviewed images/video and distribution permission")
    a=p.parse_args()
    if (a.publish_gallery or a.youtube_private or a.instagram) and not a.approved:
        p.error("Publishing requires explicit review approval")
    if a.execute and (a.publish_gallery or a.youtube_private or a.instagram):
        p.error("Separate generation from reviewed publication")
    a.state.mkdir(parents=True,exist_ok=True)
    with (a.state/"run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        m=plan(a.roster.resolve(),a.state/"slots.sqlite3",a.gender)
        episode=a.state/"episodes"/m["id"]
        if a.publish_gallery or a.youtube_private or a.instagram:
            if not (episode/"metadata.json").is_file() or not (episode/"short.mp4").is_file():
                raise SystemExit("Prepare and review episode first")
            if a.publish_gallery:subprocess.run([sys.executable,str(ROOT/"publish.py"),str(episode),"--approved"],check=True)
            if a.youtube_private:subprocess.run([sys.executable,str(ROOT/"youtube.py"),"--episode",str(episode),"--approved"],check=True)
            if a.instagram:
                from instagram import publish
                publish(episode,m)
        else:
            generate(validate(m),episode,a.execute)
            if a.execute:render(episode)
        print("Slot",m["id"],m["title"])
if __name__=="__main__":main()
