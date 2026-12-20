"""Filter the licensed roster by current membership, releases and recent international interest."""
import datetime as dt
import json, re, time
from urllib.parse import urlencode
from collect_candidates import request_json, views
from international_trends import entity_info, name_key, page_name
from refresh_trends import atomic

def claims(entity,prop):
    return [s for s in entity.get("claims",{}).get(prop,[]) if s.get("rank")!="deprecated"]

def current_names(article):
    url="https://en.wikipedia.org/w/api.php?"+urlencode(dict(action="query",titles=page_name_full(article),redirects=1,prop="revisions",rvprop="content",rvslots="main",format="json",formatversion=2))
    raw=request_json(url,12)["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]
    raw=re.sub(r"<!--.*?-->|<ref\b[^>]*?/>|<ref\b.*?</ref>","",raw,flags=re.S|re.I)
    match=re.search(r"(?ims)^\s*\|\s*(?:current_)?members\s*=(.*?)(?=^\s*\|\s*[\w ]+\s*=|\Z)",raw)
    if not match:return set()
    section=match[1].split("\n}}\n|")[0].split("\n}}\n\n")[0]
    names=set()
    for part in re.split(r"[\n*|,{}]|<br\s*/?>",section):
        key=name_key(re.sub(r"\([^)]*\)","",part))
        if len(key)>=2:names.add(key)
    return names

def page_name_full(url):
    from urllib.parse import unquote,urlsplit
    return unquote(urlsplit(url).path.rsplit("/",1)[-1]).replace("_"," ")

def is_member(row,entity,names):
    links=[s for s in claims(entity,"P463") if s.get("mainsnak",{}).get("datavalue",{}).get("value",{}).get("id")==row["group_id"]]
    if links and all(s.get("qualifiers",{}).get("P582") for s in links):return False
    keys={name_key(row.get(k,"")) for k in ("idol","wikidata_name")}
    keys.add(name_key(page_name(row["profile_article"])))
    return bool(names & keys)

def last_release(group,entity,day,details=None):
    if claims(entity,"P576"):return None
    for s in claims(entity,"P2850"):
        aid=str(s["mainsnak"].get("datavalue",{}).get("value",""))
        if not aid.isdigit():continue
        url="https://itunes.apple.com/lookup?"+urlencode(dict(id=aid,entity="album",limit=100,country="us"))
        items=request_json(url,15)["results"]
        if not items or name_key(items[0].get("artistName",""))!=name_key(group):continue
        dates=[dt.date.fromisoformat(x["releaseDate"][:10]) for x in items[1:] if str(x.get("artistId"))==aid and x.get("releaseDate")]
        recent=[d for d in dates if 0<=(day-d).days<=180]
        if recent:
            if details is not None:
                details["release_source"]=url
                details["releases"]=sorted({(x["releaseDate"][:10],x["collectionName"]) for x in items[1:]
                    if str(x.get("artistId"))==aid and x.get("releaseDate") and x["releaseDate"][:10]<=str(day)
                    and x.get("collectionName") and x["collectionName"].isascii() and len(x["collectionName"])<=65},reverse=True)[:5]
            return max(recent).isoformat()
    return None

def popular(r):
    return r.get("group_views_7d",0)>=2000 or bool(r.get("overseas_chart_scores"))

def score(row):
    chart=sum(row.get("overseas_chart_scores",{}).values())
    group=min(3,row.get("group_views_7d",0)/6000)
    idol=min(3,row.get("idol_views_7d",0)/2500)
    growth=sum(max(0,min(1,row.get(k,0))) for k in ("group_growth_7d","idol_growth_7d"))
    return (0.3+group+idol+growth+4*min(2,chart))**2

def refresh(state,day):
    rows=json.loads((state/"auto-reference-roster.json").read_text())
    stamp=dt.date.fromisoformat(rows[0]["trend_date"]).isoformat()
    groups={}
    for r in rows:
        if popular(r):groups.setdefault(r["group_id"],[]).append(r)
    entities=entity_info(sorted(set(groups)|{r["id"] for g in groups.values() for r in g}))
    signals={}
    for gid,group in groups.items():
        first=group[0]
        try:
            time.sleep(.5)
            details={}
            date=last_release(first["group_name"],entities.get(gid,{}),day,details)
            if not date:continue
            names=current_names(first["group_article"])
            for row in group:
                if not is_member(row,entities.get(row["id"],{}),names):continue
                metrics={**details,"last_release":date,"checked":str(day),"trend":row["trend_date"]}
                try:
                    time.sleep(.2)
                    v=views(row["profile_article"],day)
                    metrics.update(idol_views_7d=v[2],idol_growth_7d=v[4])
                except (OSError,ValueError,KeyError,TypeError):pass
                signals[gid+":"+row["id"]]=metrics
            print("CHECK activity",first["group_name"],date,[r["idol"] for r in group if gid+":"+r["id"] in signals],flush=True)
        except (OSError,ValueError,KeyError,TypeError,IndexError) as e:
            print("CHECK unavailable",gid,type(e).__name__,flush=True)
    if not signals:raise RuntimeError("No current releases and members verified")
    atomic(state/("current-activity-"+stamp+".json"),signals)
    print("CHECK verified",len(signals),flush=True)

def active_rows(state,rows,day):
    if not rows:return []
    stamp=dt.date.fromisoformat(rows[0]["trend_date"]).isoformat()
    path=state/("current-activity-"+stamp+".json")
    if not path.is_file():refresh(state,day)
    evidence=json.loads(path.read_text())
    out=[]
    for row in rows:
        m=evidence.get(row["group_id"]+":"+row["id"])
        if not m or m["trend"]!=row["trend_date"] or not popular(row):continue
        if not 0<=(day-dt.date.fromisoformat(m["checked"])).days<=7:continue
        if not 0<=(day-dt.date.fromisoformat(m["last_release"])).days<=180:continue
        out.append({**row,**{k:v for k,v in m.items() if k.startswith("idol_") or k in ("releases","release_source")}})
    extra=state/"recent-members.json"
    if extra.is_file():
        for row in json.loads(extra.read_text()):
            if not popular(row) or not 0<=(day-dt.date.fromisoformat(row["trend_date"])).days<=7:continue
            if not 0<=(day-dt.date.fromisoformat(row["last_release"])).days<=180:continue
            out.append(row)
    # Prefer the newest verified membership for a given artist and group.
    return list({(r["group_id"],r["id"]):r for r in sorted(out,key=lambda r:r["trend_date"])}.values())

def draw(candidates,rng,release_weights=None):
    # Give groups a vote independent of roster size, then favor trending members.
    groups={}
    for pair in candidates:groups.setdefault(pair[0]["group_id"],[]).append(pair)
    pools=list(groups.values())
    group=rng.choices(pools,weights=[max(score(r) for r,c in g)*(release_weights or {}).get(g[0][0]["group_id"],1) for g in pools],k=1)[0]
    return rng.choices(group,weights=[score(r) for r,c in group],k=1)[0]
