"""Weekly read-only candidate discovery with atomic snapshots and approved roster trend overlay."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo
from collect_candidates import collect
from auto_reference import shortlist
SETTINGS=json.loads(Path(__file__).with_name("settings.json").read_text())

def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    tmp=path.with_suffix(".tmp")
    with tmp.open("w") as f:json.dump(data,f,ensure_ascii=False,indent=2)
    tmp.chmod(0o600)
    tmp.replace(path)

def key(row):return row.get("id"),row.get("group_id")

def overlay(approved,candidates,day):
    """Never transfer permission to a different source; no automatic active status changes."""
    trends={key(c):c for c in candidates}
    output=[]
    for row in approved:
        c=trends.get(key(row))
        if not c:continue
        if row.get("birth_date")!=c.get("birth_date") or row.get("gender")!=c.get("gender"):continue
        if row.get("active") is not True or row.get("reference_approved") is not True or row.get("distribution_approved") is not True:continue
        if not row.get("reference") or not row.get("rights_reference"):continue
        merged=dict(row)
        for field in ("idol","group_name","stage_name_source","group_rank","group_views_30d","group_views_7d","group_views_previous_7d","group_growth_7d","popularity_source","trend_date","group_start_year","overseas_chart_scores","overseas_chart_sources","chart_countries_checked","idol_growth_7d","idol_views_7d"):
            if field in c:merged[field]=c[field]
        output.append(merged)
    return output

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--state",type=Path,required=True)
    p.add_argument("--expand-current",action="store_true")
    a=p.parse_args();state=a.state.resolve()
    os.umask(0o077)
    day=dt.datetime.now(ZoneInfo("Asia/Seoul")).date()
    previous=state/"auto-reference-roster.json"
    if a.expand_current:
        data=json.loads((state/"candidates.json").read_text())
        day=dt.date.fromisoformat(data[0]["trend_date"])
        age=(dt.datetime.now(ZoneInfo("Asia/Seoul")).date()-day).days
        if not 0<=age<=SETTINGS["discovery"]["maxSnapshotAgeDays"]:
            raise RuntimeError("Expired snapshot; use weekly refresh")
    else:
        data=collect(day,40,0)
    references=shortlist(data,state)
    if not references:raise RuntimeError("No usable reference photos; keeping existing roster")
    if a.expand_current and previous.is_file():
        old=json.loads(previous.read_text())
        print("Previous roster",len(old),"snapshot",day,flush=True)
        if len({r["profile_source"] for r in references})<len({r["profile_source"] for r in old}):
            raise RuntimeError("Incomplete expansion; preserving existing roster")
    if not a.expand_current:
        atomic(state/"snapshots"/(day.isoformat()+".json"),data)
        atomic(state/"candidates.json",data)
    atomic(previous,references)
    print("Automatically sourced licensed reference photos:",len(references),flush=True)
    approved=state/"approved-roster.json"
    eligible=overlay(json.loads(approved.read_text()),data,day) if approved.exists() else []
    atomic(state/"current-roster.json",eligible)
    # Store candidate snapshots for 90 days; approved roster is never overwritten.
    for path in (state/"snapshots").glob("????-??-??.json"):
        try:expired=(day-dt.date.fromisoformat(path.stem)).days>90
        except ValueError:continue
        if expired:path.unlink()
    summary={"date":day.isoformat(),"candidate_count":len(data),"approved_matches":len(eligible),"auto_reference_count":len(references),"male":sum(c["gender"]=="male" for c in data),"female":sum(c["gender"]=="female" for c in data)}
    atomic(state/"discovery-status.json",summary)
    print(json.dumps(summary))
if __name__=="__main__":main()
