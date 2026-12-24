"""Short-lived release signals for eligible groups. No changes to publication history."""
import datetime as dt
import json
import re
import time
from http.client import HTTPException
from urllib.parse import urlencode, urlparse, parse_qs
from collect_candidates import request_json
from international_trends import name_key
from refresh_trends import atomic

VARIANT = re.compile(r"\b(remix(?:es)?|remaster(?:ed)?|reissue|repackag(?:e|ed)|live|instrumental|karaoke|acoustic|sped up|slowed|version|ver|edit|demo|deluxe|anniversary|greatest hits|best of|tour|compilation|rerelease|re-release)\b|리믹스|버전",re.I)

def multiplier(date, day):
    if not date:return 1
    age=(day-dt.date.fromisoformat(date)).days
    if not 0<=age<14:return 1
    return 8 if age<3 else 4 if age<7 else 2

def newest(items, artist, name, day):
    if artist=="1794043761" and name_key(name)=="a2olite":
        if not items or str(items[0].get("artistId"))!=artist or name_key(items[0].get("artistName","")) not in ("a2o","a2olite"):
            raise ValueError("A2O artist mismatch")
        items=[dict(items[0],artistName=name)]+[x for x in items[1:] if "a2olite" in [name_key(part) for part in x.get("artistName","").split("&")]]
    if not items or str(items[0].get("artistId"))!=artist or name_key(items[0].get("artistName",""))!=name_key(name):
        raise ValueError("Artist mismatch")
    first={}
    for x in items[1:]:
        if x.get("kind")!="song" or str(x.get("artistId"))!=artist:continue
        title=x.get("trackName","").strip()
        key=name_key(title)
        if not key or VARIANT.search(title):continue
        try:date=dt.date.fromisoformat(x["releaseDate"][:10])
        except (ValueError,KeyError,TypeError):continue
        if date>day:continue
        if key not in first or date<first[key][0]:
            first[key]=(date,not VARIANT.search(x.get("collectionName","")))
    if not first:raise ValueError("No comparable tracks")
    return max((date.isoformat() for date,ok in first.values() if ok),default=None)

def refresh_music(state,rows,day):
    path=state/"recent-songs.json"
    cache=json.loads(path.read_text()) if path.exists() else {}
    groups={r["group_id"]:r for r in rows}
    start=time.monotonic()
    checked=0
    for gid,row in groups.items():
        aid=parse_qs(urlparse(row.get("release_source","")).query).get("id",[""])[0]
        if not aid.isdigit() or time.monotonic()-start>180:continue
        old=cache.get(gid,{})
        if old.get("artist")==aid and 0<=time.time()-old.get("at",0)<3600:
            checked+=1
            continue
        url="https://itunes.apple.com/lookup?"+urlencode(dict(id=aid,entity="song",country="us",limit=200,sort="recent"))
        try:
            items=request_json(url,9)["results"]
            date=newest(items,aid,row["group_name"],day)
            cache[gid]=dict(artist=aid,at=time.time(),date=date)
            checked+=1
        except (OSError,HTTPException,KeyError,ValueError,TypeError,IndexError,AttributeError) as exc:
            print("Song lookup unavailable",gid,type(exc).__name__,flush=True)
        time.sleep(3.1)
    atomic(path,cache)
    print("CHECK song catalogs",checked,"of",len(groups),flush=True)
    return cache

def boosts(state,rows,day):
    try:cache=refresh_music(state,rows,day)
    except (OSError,ValueError,TypeError,AttributeError) as exc:
        print("Release check unavailable",type(exc).__name__,flush=True)
        return {}
    weights={}
    for r in rows:
        gid=r["group_id"]
        entry=cache.get(gid,{})
        if not 0<=time.time()-entry.get("at",0)<86400:continue
        if entry.get("artist")!=parse_qs(urlparse(r.get("release_source","")).query).get("id",[""])[0]:continue
        try:value=multiplier(entry.get("date"),day)
        except (TypeError,ValueError):continue
        if value>1 and gid not in weights:
            weights[gid]=value
            print("CHECK new song",r["group_name"],entry["date"],value,flush=True)
    return weights
