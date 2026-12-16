"""Weighted non-repeating selection from a verified, rights-cleared local roster."""
import datetime as dt
import json
import math
import random
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo
from generate import SETTINGS,validate
from render import concept_phrase

KST=ZoneInfo("Asia/Seoul")

def now_date():return dt.datetime.now(KST).date()

def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=30)
    db.execute("""CREATE TABLE IF NOT EXISTS slots(
        day TEXT NOT NULL, gender TEXT NOT NULL, idol_key TEXT NOT NULL,
        concept TEXT NOT NULL, manifest TEXT NOT NULL,
        PRIMARY KEY(day,gender), UNIQUE(idol_key,concept))""")
    db.commit()
    return db

def load_roster(path,day):
    data=json.loads(path.read_text())
    if not isinstance(data,list):raise ValueError("Roster must be a JSON array")
    eligible=[]
    for row in data:
        try:
            if row.get("active") is not True:continue
            if not row.get("id") or not isinstance(row["id"],str):continue
            if not row.get("popularity_source"):continue
            if not 0 <= (day-dt.date.fromisoformat(row["verified_date"])).days <= 35:continue
            rank=float(row["group_rank"])
            if rank<1 or not math.isfinite(rank):continue
            if row.get("trend_date") and not 0 <= (day-dt.date.fromisoformat(row["trend_date"])).days <= 2:continue
            row={**row,"reference":str((path.parent/row["reference"]).resolve())}
            # Validate one temporary manifest before entering the selection pool.
            validate({**row,"id":"preflight","concept":"knight","title":"Preflight","tags":["KPOP"]})
            eligible.append(row)
        except (KeyError,ValueError,TypeError,OverflowError):continue
    return eligible

def manifest(row,day,gender,concept):
    m={**row,"id":day.isoformat()+"-"+gender,"concept":concept}
    name=m["idol"]; korean=m.get("korean_name","").strip()
    if korean and korean.casefold()!=name.casefold():name+=" ("+korean+")"
    m["title"]=m["group_name"]+" "+name+": What if "+m["idol"]+" were "+concept_phrase(m)+"? + Idol Profile"
    m["tags"]=list(dict.fromkeys([m["idol"],m["group_name"],concept,concept_phrase(m),"KPOP","AI fan art","What If",gender]+([korean] if korean else [])))
    return validate(m)

def selection_weight(row):
    rank=float(row["group_rank"])
    # Keep a nonzero chance for every approved candidate; emphasize recent growth.
    growth=float(row.get("group_growth_7d",0))
    if not math.isfinite(growth):growth=0
    growth=max(-1,min(3,growth))
    return .10+.45/math.sqrt(rank)+.45*(growth+1)/4

def plan(roster,ledger,gender,day=None):
    day=day or now_date()
    if day!=now_date():raise ValueError("Only current KST day can reserve new slots")
    if gender not in ("male","female"):raise ValueError("Invalid slot")
    with connect(ledger) as db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT manifest FROM slots WHERE day=? AND gender=?",(day.isoformat(),gender)).fetchone()
        if old:return json.loads(old[0])
        eligible=load_roster(roster,day)
        used=set(db.execute("SELECT idol_key,concept FROM slots").fetchall())
        recent={x[0] for x in db.execute("SELECT idol_key FROM slots WHERE day>=?",((day-dt.timedelta(days=14)).isoformat(),)).fetchall()}
        candidates=[]
        for row in eligible:
            if row["gender"]!=gender:continue
            options=[c for c in SETTINGS["concepts"] if (row["id"],c) not in used]
            if options:candidates.append((row,options))
        if not candidates:raise RuntimeError("No eligible verified adult with documented rights and unused concept; no paid calls")
        preferred=[x for x in candidates if x[0]["id"] not in recent]
        if preferred:candidates=preferred
        rng=random.SystemRandom()
        row,choices=rng.choices(candidates,weights=[selection_weight(x[0]) for x in candidates],k=1)[0]
        m=manifest(row,day,gender,rng.choice(choices))
        db.execute("INSERT INTO slots VALUES(?,?,?,?,?)",(day.isoformat(),gender,row["id"],m["concept"],json.dumps(m,ensure_ascii=False)))
        return m
