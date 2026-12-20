"""Recurring public KPOP episodes on the existing private Vultr runner."""
import argparse,datetime as dt,fcntl,hashlib,io,json,os,random,re,sys,time
from pathlib import Path
from subprocess import run
from zoneinfo import ZoneInfo
from urllib.request import Request,build_opener
from PIL import Image
from activity import active_rows,draw
from episode_slots import HOURS
from select_idol import connect,manifest,selection_weight,trend_is_fresh
from generate import SETTINGS,generate,validate,write_image
from age_style import eligible_concepts
from render import render,episode_title,concept_phrase
from refresh_trends import atomic
from gallery_auth import ingest_token
from gallery_report import send
from worker_image import NoRedirect,health,image as worker_image
from instagram import publish as instagram_publish
KST=ZoneInfo("Asia/Seoul")
ROOT=Path(__file__).resolve().parent
BASIS="owner_requested_public_fan_art_with_licensed_reference_not_subject_consent"
BASE="https://gallary.roleplay-chat.com"
FIRST_PUBLIC="2026-12-16-male"
FIRST_FEMALE="2026-12-16-female"
ILLIT_DAY="2026-12-17"
def member_key(row):
    # Stable Wikidata person ID, independent of stage-name or group-name changes.
    match=re.fullmatch(r"https://www.wikidata.org/wiki/(Q[1-9][0-9]*)",str(row.get("profile_source","")))
    if not match:raise ValueError("Missing stable member identity")
    return match.group(1)
def seed_first_public(db,state):
    path=state/"public-samples"/FIRST_PUBLIC/"manifest.json"
    if not path.is_file():raise RuntimeError("Existing public sample history missing; refusing to reset dedup ledger")
    m=json.loads(path.read_text())
    if m.get("id")!=FIRST_PUBLIC or m.get("concept")!="gender swap":raise RuntimeError("Unexpected original public sample")
    key=member_key(m)
    old=db.execute("SELECT idol_key,concept FROM slots WHERE day=? AND gender=?",("2026-12-16","male")).fetchone()
    if old and old!=(key,m["concept"]):raise RuntimeError("Original slot conflicts with existing ledger")
    if not old:db.execute("INSERT INTO slots VALUES(?,?,?,?,?)",("2026-12-16","male",key,m["concept"],json.dumps(m,ensure_ascii=False)))
def available_pairs(rows,used,gender,day):
    out=[];seen=set()
    for row in rows:
        try:
            key=member_key(row)
            if row["gender"] not in ("male","female") or (gender is not None and row["gender"]!=gender) or key in seen or not trend_is_fresh(row,day):continue
            if row.get("reference_approved") is not True or row.get("reference_review")!="automatic_source_license_filter" or not Path(row["reference"]).is_file():continue
            if not all(row.get(k) for k in ("source_credit","source_license","source_license_url","source_url","rights_reference","popularity_source")):continue
            options=[c for c in eligible_concepts(row,SETTINGS["concepts"]) if (key,c) not in used]
            if options:out.append((row,options));seen.add(key)
        except (KeyError,ValueError,TypeError):continue
    return out
def preview_public_manifest(state):
    folder=state/"private-previews"/FIRST_FEMALE
    p=json.loads((folder/"manifest.json").read_text())
    if p.get("id")!=FIRST_FEMALE or p.get("gender")!="female" or p.get("private_preview") is not True or p.get("distribution_approved") is not False:
        raise RuntimeError("Unexpected original preview manifest")
    validate(p)
    usage=json.loads((folder/"generation.json").read_text())["usage"]
    if any(usage.get(str(i),{}).get("status")!="done" for i in range(4)):
        raise RuntimeError("Preview generation incomplete")
    m={**p,"private_preview":False,"distribution_approved":True,"publication_basis":BASIS,"member_id":member_key(p)}
    m["title"]=episode_title(m)
    return p,validate(m)
def reserve_first_female(db,state,used):
    _,m=preview_public_manifest(state)
    key=m["member_id"]
    if (key,m["concept"]) in used:raise RuntimeError("Preview pair already used publicly")
    db.execute("INSERT INTO slots VALUES(?,?,?,?,?)",("2026-12-16","female",key,m["concept"],json.dumps(m,ensure_ascii=False)))
    return m
def reuse_preview(state,episode,m):
    p,expected=preview_public_manifest(state)
    if expected!=m:raise RuntimeError("Preview identity changed")
    ref=Path(p["reference"]).read_bytes()
    with Image.open(io.BytesIO(ref)) as im:
        ext={"JPEG":"jpg","PNG":"png","WEBP":"webp"}[im.format]
    usage={}
    for i in range(4):
        raw=worker_image(p,i,ref,ext,cached_only=True)
        write_image(raw,episode/f"image{i}.webp",episode/f"thumb{i}.webp",position=i)
        usage[str(i)]={"status":"done","watermarked":i in SETTINGS["image"]["watermark"]["positions"],"cached_preview":True}
    atomic(episode/"generation.json",{"usage":usage,"cached_preview":True})
    meta={k:m[k] for k in ("id","idol","group_name","gender","birth_date","features","profile_source","concept","title","tags","rights_reference","distribution_approved")}
    for k in ("korean_name","private_preview","source_credit","source_license","source_license_url","source_url","feature_sources","publication_basis","member_id"):
        if k in m:meta[k]=m[k]
    atomic(episode/"metadata.json",meta)
    print("Reused four private cached images with current watermark; zero new paid image requests",flush=True)
def reserve(state,gender,day,release_weights=None):
    ledger=state/"slots.sqlite3"
    with connect(ledger) as db:
        db.execute("BEGIN IMMEDIATE")
        seed_first_public(db,state)
        existing=db.execute("SELECT manifest FROM slots WHERE day=? AND gender=?",(day.isoformat(),gender)).fetchone()
        if existing:return json.loads(existing[0])
        if day.isoformat()==ILLIT_DAY:
            from illit_override import prepare
            rows=prepare(state,day)
        else:rows=active_rows(state,json.loads((state/"auto-reference-roster.json").read_text()),day)
        used=set(db.execute("SELECT idol_key,concept FROM slots").fetchall())
        if day.isoformat()+"-"+gender==FIRST_FEMALE:return reserve_first_female(db,state,used)
        candidates=available_pairs(rows,used,None,day)
        if day.isoformat()==ILLIT_DAY:
            candidates=[x for x in candidates if x[0]["group_name"].casefold()=="illit"]
            today_members={r[0] for r in db.execute("SELECT idol_key FROM slots WHERE day=?",(day.isoformat(),))}
            distinct=[x for x in candidates if member_key(x[0]) not in today_members]
            if distinct:candidates=distinct
        rng=random.SystemRandom()
        while candidates:
            pool=candidates
            if day.isoformat()>ILLIT_DAY:
                recent={key for key, in db.execute("SELECT idol_key FROM slots WHERE day>=?",((day-dt.timedelta(days=2)).isoformat(),))}
                pool=[p for p in candidates if member_key(p[0]) not in recent] or candidates
            row,options=draw(pool,rng,release_weights) if day.isoformat()>ILLIT_DAY else rng.choice(pool)
            try:
                row={**row,"distribution_approved":True,"private_preview":False,"publication_basis":BASIS}
                concept=rng.choice(options)
                if day.isoformat()==ILLIT_DAY and row.get("one_day_verified_facts") is True:
                    m={**row,"id":day.isoformat()+"-"+gender,"concept":concept}
                    m["title"]=episode_title(m)
                    m["tags"]=[m["idol"],m["group_name"],concept,concept_phrase(m),"KPOP","AI fan art","What If",m["gender"]]
                    validate(m)
                else:m=manifest(row,day,gender,concept)
                m["member_id"]=member_key(row)
            except (RuntimeError,ValueError,OSError,KeyError) as exc:
                print("Skipped insufficient profile facts:",row["idol"],type(exc).__name__,flush=True)
                candidates=[x for x in candidates if member_key(x[0])!=member_key(row)]
                continue
            db.execute("INSERT INTO slots VALUES(?,?,?,?,?)",(day.isoformat(),gender,m["member_id"],m["concept"],json.dumps(m,ensure_ascii=False)))
            return m
        raise RuntimeError("No fresh usable member/concept combination; no paid generation or full trend refresh")
def request(slot,name,data,ctype):
    req=Request(BASE+"/api/admin/public-sample/"+slot+"/"+name,data=data,method="PUT",headers={"Authorization":"Bearer "+ingest_token(),"Content-Type":ctype,"User-Agent":"Roleplay-Gallary-Worker/1"})
    with build_opener(NoRedirect()).open(req,timeout=180) as r:
        if not json.load(r).get("ok"):raise RuntimeError("Gallery transfer rejected")
def stage_youtube(episode,m):
    if (episode/"transfer-ready.json").exists():return
    meta=json.loads((episode/"metadata.json").read_text())
    # Final public assets only: no original reference, private paths, evidence excerpts or credentials.
    meta={k:v for k,v in meta.items() if k!="feature_sources"}
    assets={}
    for name,ctype in (("short.mp4","video/mp4"),("thumbnail.jpg","image/jpeg"),("metadata.json","application/json")):
        raw=json.dumps(meta,ensure_ascii=False).encode() if name=="metadata.json" else (episode/name).read_bytes()
        request(m["id"],name,raw,ctype)
        assets[name]={"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
    ready={"id":m["id"],"assets":assets}
    request(m["id"],"ready",json.dumps(ready).encode(),"application/json")
    atomic(episode/"transfer-ready.json",ready)
def schedule_slot(gender,now=None):
    now=now or dt.datetime.now(KST)
    target=now.replace(hour=HOURS[gender],minute=0,second=0,microsecond=0)
    if not target-dt.timedelta(minutes=25)<=now<target+dt.timedelta(minutes=90):
        raise RuntimeError("Outside scheduled slot window; refusing paid generation")
    return now.date(),target
def main():
    p=argparse.ArgumentParser();p.add_argument("--state",type=Path,required=True);p.add_argument("--gender",choices=tuple(HOURS),required=True);p.add_argument("--preflight",action="store_true");a=p.parse_args()
    os.umask(0o077);state=a.state.resolve()
    if not SETTINGS["enabled"] or not SETTINGS["publish"]["youtube"]["automaticEnabled"]:raise RuntimeError("Automatic operation disabled")
    if a.preflight:
        with connect(state/"slots.sqlite3") as db:
            db.execute("BEGIN IMMEDIATE");seed_first_public(db,state)
            used=set(db.execute("SELECT idol_key,concept FROM slots").fetchall())
            rows=json.loads((state/"auto-reference-roster.json").read_text())
            if dt.datetime.now(KST).date().isoformat()=="2026-12-16":
                _,preview=preview_public_manifest(state)
                print("Today female preview verified:",preview["idol"],preview["concept"])
            today=dt.datetime.now(KST).date()
            if today.isoformat()==ILLIT_DAY:
                from illit_override import prepare
                rows=prepare(state,today)
            if today.isoformat()>ILLIT_DAY:rows=active_rows(state,rows,today)
            options=available_pairs(rows,used,None,today)
            print("Mixed-gender eligible members:",len(options),"unused pairs:",sum(len(cs) for _,cs in options))
            if not options:raise RuntimeError("Cached roster unavailable")
        print("Existing public combination seeded; no image or publishing calls")
        return
    day,target=schedule_slot(a.gender)
    slot=day.isoformat()+"-"+a.gender
    if slot==FIRST_PUBLIC:raise RuntimeError("Original public sample must not be generated again")
    episode=state/"episodes"/slot;episode.mkdir(parents=True,exist_ok=True)
    with (state/"scheduled.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (episode/"published.json").exists():
            print("Slot already completed; no duplicate publication",flush=True)
            return
        if not health().get("paidGenerationEnabled"):raise RuntimeError("Production bridge disabled")
        weights={}
        if day.isoformat()>ILLIT_DAY:
            from release_priority import boosts
            with connect(state/"slots.sqlite3") as db:
                reserved=db.execute("SELECT 1 FROM slots WHERE day=? AND gender=?",(day.isoformat(),a.gender)).fetchone()
            if not reserved:
                rows=active_rows(state,json.loads((state/"auto-reference-roster.json").read_text()),day)
                weights=boosts(state,rows,day)
        m=reserve(state,a.gender,day,weights)
        print("Reserved:",m["id"],m["idol"],m["concept"],flush=True)
        def report(stage,error=None):
            try:
                st=json.loads((episode/"generation.json").read_text()) if (episode/"generation.json").exists() else {"usage":{}}
                data={"date":day.isoformat(),"kind":a.gender,"stage":stage,"idol":m["idol"],"group_name":m["group_name"],"concept":m["concept"],"successful_images":sum(v.get("status")=="done" for v in st["usage"].values())}
                if error:data["error"]=str(error)[:160]
                send(data)
            except Exception as e:print("Dashboard report unavailable:",type(e).__name__)
        try:
            report("generating")
            if not (episode/"rendered.json").exists():
                if slot==FIRST_FEMALE:reuse_preview(state,episode,m)
                else:generate(validate(m),episode,True)
                for i in range(4):
                    with Image.open(episode/f"image{i}.webp") as im:
                        if im.size!=(1080,1920):raise RuntimeError("Unexpected image size")
                        im.verify()
                duration=render(episode)
                if not 10<=duration<=180:raise RuntimeError("Unexpected video duration")
                atomic(episode/"rendered.json",{"duration":duration})
            (episode/".cover-top.png").unlink(missing_ok=True)
            report("rendered")
            delay=(target-dt.datetime.now(KST)).total_seconds()
            if delay>0:time.sleep(delay)
            if dt.datetime.now(KST).date()!=day:raise RuntimeError("Slot expired before publication")
            run([sys.executable,str(ROOT/"publish.py"),str(episode),"--approved"],check=True)
            stage_youtube(episode,m)
            instagram_publish(episode,m)
            atomic(episode/"published.json",{"id":slot,"gallery":True,"reel":True,"story":True})
            report("published")
            print("Gallery, Reel, Story published; YouTube released to channel workflow",flush=True)
        except Exception as e:
            report("failed",type(e).__name__);raise
if __name__=="__main__":main()
