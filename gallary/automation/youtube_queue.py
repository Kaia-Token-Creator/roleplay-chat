"""Pick a released KST episode for YouTube. Never generate or publish here."""
import datetime as dt
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener

import public_sample_fetch
import youtube
from worker_image import NoRedirect

KST = dt.timezone(dt.timedelta(hours=9))
FIRST = dt.datetime(2026, 12, 17, 21, tzinfo=KST)  # Earlier episodes already handled.
WINDOW = dt.timedelta(hours=24)
SLOTS = ((21, "female"), (9, "male"))  # Legacy storage keys only.


def due(now, manual="", date=""):
    if manual and manual not in ("male", "female"):
        raise ValueError("Invalid slot")
    for offset in (0, 1):
        day = now.date() - dt.timedelta(days=offset)
        for hour, key in SLOTS:
            target = dt.datetime.combine(day, dt.time(hour), KST)
            if target < FIRST or not dt.timedelta() <= now-target < WINDOW:
                continue
            if manual and (key != manual or str(day) != (date or str(now.date()))):
                continue
            yield f"{day}-{key}", now-target


def wait_before_slot(now):
    for hour, _ in SLOTS:
        seconds = (now.replace(hour=hour,minute=0,second=0,microsecond=0)-now).total_seconds()
        if 0 < seconds <= 8*60:
            return seconds
    return 0


def attempted(slot):
    # An immutable pre-insert receipt survives runner loss and playlist indexing lag.
    url = ("https://api.github.com/repos/Kaia-Token-Creator/roleplay-chat/"
           "actions/artifacts?name=kpop-youtube-attempt-" + slot)
    req = Request(url, headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],
                                "Accept":"application/vnd.github+json",
                                "User-Agent":"KPOP-YouTube-Queue"})
    with build_opener(NoRedirect()).open(req,timeout=30) as response:
        result = json.load(response)
    return result["total_count"] != 0


def released(slot):
    try:
        data = json.loads(public_sample_fetch.get("ready",4096,slot))
    except HTTPError as exc:
        if exc.code == 404:
            return False
        raise
    if data.get("id") != slot:
        raise RuntimeError("Wrong release ID")
    return True


def choose(slots, videos):
    blocked = []
    for slot, age in slots:
        marker = "KPOP episode: " + slot
        matches = [v for v in videos if marker in v["snippet"].get("description","").splitlines()]
        if matches:
            if len(matches) != 1 or matches[0]["status"].get("privacyStatus") != "public":
                blocked.append(slot)
            else:
                print("Already public:",slot)
            continue
        if attempted(slot):
            blocked.append(slot)
            continue
        # A fresh release gets the existing bounded wait in public_sample_fetch.
        if age < dt.timedelta(minutes=15) or released(slot):
            return slot
        print("Awaiting gallery release:",slot)
    if blocked:
        raise RuntimeError("Review prior upload before retry: "+", ".join(blocked))
    return None


def main():
    event = os.environ["GITHUB_EVENT_NAME"]
    if event == "schedule":
        time.sleep(wait_before_slot(dt.datetime.now(KST)))
    api, _ = youtube.service()
    youtube.verify_channel(api)
    if event == "push" or os.environ.get("PROBE") == "true":
        youtube.inspect_latest(api)
        # Exercise the read permission on deployment without starting an upload.
        attempted("2026-12-17-male")
        print("Attempt history accessible. Read-only preflight complete.")
        return
    if event not in ("schedule", "workflow_dispatch"):
        raise RuntimeError("Unexpected trigger")
    manual = ""
    if event == "workflow_dispatch":
        manual = os.environ["MANUAL_GENDER"]
        if not manual:
            raise ValueError("Manual slot required")
    slots = list(due(dt.datetime.now(KST),manual,os.environ.get("SLOT_DATE","")))
    if manual and not slots:
        raise RuntimeError("Manual slot outside the current release window")
    slot = choose(slots,youtube.recent_videos(api))
    if slot:
        print("Selected YouTube slot:",slot)
        Path(os.environ["RUNNER_TEMP"],"kpop-attempt.txt").write_text(slot)
        with open(os.environ["GITHUB_OUTPUT"],"a") as f:
            print("id="+slot,file=f)
            print("ready=true",file=f)


if __name__ == "__main__":
    main()
