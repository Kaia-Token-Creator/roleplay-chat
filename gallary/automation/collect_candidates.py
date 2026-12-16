"""Discover public adult K-pop profiles, rank by 30-day English Wikipedia views.
Candidates are never marked rights-cleared or active automatically. No image downloads."""
import argparse
import datetime as dt
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode,quote,unquote,urlsplit
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError

UA="KPOPWhatIfGallery/1.0 (https://gallary.roleplay-chat.com/; contact: showmetheaitools@gmail.com)"
QUERY="""SELECT DISTINCT ?person ?personLabel ?group ?groupLabel ?birth ?sex ?article ?groupArticle ?image WHERE {
  ?group wdt:P136 wd:Q213665 .
  ?person wdt:P31 wd:Q5; wdt:P463 ?group; wdt:P569 ?birth; wdt:P21 ?sex; wdt:P18 ?image .
  VALUES ?sex { wd:Q6581097 wd:Q6581072 }
  FILTER(?birth <= "{cutoff}T00:00:00Z"^^xsd:dateTime)
  FILTER NOT EXISTS { ?person wdt:P570 ?death }
  FILTER NOT EXISTS { ?group wdt:P576 ?dissolved }
  ?article schema:about ?person; schema:isPartOf <https://en.wikipedia.org/> .
  ?groupArticle schema:about ?group; schema:isPartOf <https://en.wikipedia.org/> .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
} ORDER BY ?group ?person LIMIT 300 OFFSET {offset}"""

def request_json(url,timeout=75):
    with urlopen(Request(url,headers={"User-Agent":UA,"Accept":"application/json"}),timeout=timeout) as r:
        return json.load(r)

def age_cutoff(day):
    try:return day.replace(year=day.year-19)
    except ValueError:return day.replace(year=day.year-19,day=28)

def discover(day):
    # Always sample the first page plus a rotating next page. No permanently fixed roster.
    offset=300*(1+day.toordinal()%5)
    rows=[]
    for start in (0,offset):
        query=QUERY.replace("{cutoff}",age_cutoff(day).isoformat()).replace("{offset}",str(start))
        url="https://query.wikidata.org/sparql?"+urlencode({"query":query,"format":"json"})
        try:rows.extend(request_json(url)["results"]["bindings"])
        except (HTTPError,URLError,TimeoutError):
            if start==0:raise
            print("Additional discovery page unavailable; retry next refresh")
        time.sleep(.2)
    return rows

def value(row,key):
    return row.get(key,{}).get("value","")

def qid(url):
    v=url.rsplit("/",1)[-1]
    if not re.fullmatch(r"Q[1-9][0-9]*",v):raise ValueError("Invalid Wikidata entity")
    return v

def page_title(url):
    p=urlsplit(url)
    if p.hostname!="en.wikipedia.org" or not p.path.startswith("/wiki/"):raise ValueError("Unexpected wiki URL")
    return unquote(p.path[6:]).replace(" ","_")

def view_url(article,day):
    # Two-day lag reduces incomplete reporting; 30 complete calendar days.
    end=day-dt.timedelta(days=2);start=end-dt.timedelta(days=29)
    return "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia.org/all-access/user/"+quote(page_title(article),safe="")+"/daily/"+start.strftime("%Y%m%d")+"/"+end.strftime("%Y%m%d")

def views(article,day):
    url=view_url(article,day)
    data=request_json(url,25)
    items=data.get("items",[])
    if len(items)<28:raise ValueError("Insufficient pageview coverage")
    byday={str(i["timestamp"])[:8]:int(i["views"]) for i in items}
    end=day-dt.timedelta(days=2)
    recent=[byday.get((end-dt.timedelta(days=n)).strftime("%Y%m%d")) for n in range(14)]
    if any(v is None for v in recent):raise ValueError("Missing recent trend days")
    last7=sum(recent[:7]);prior7=sum(recent[7:])
    # Smoothed and bounded trend multiplier, avoiding tiny-baseline spikes.
    growth=max(-1.,min(3.,(last7-prior7)/(prior7+100)))
    return sum(byday.values()),url,last7,prior7,growth

def normalize(row,day):
    born=dt.date.fromisoformat(value(row,"birth")[:10])
    if born>age_cutoff(day):return None
    sex=qid(value(row,"sex"))
    if sex not in ("Q6581097","Q6581072"):return None
    image=value(row,"image")
    p=urlsplit(image)
    if p.hostname!="commons.wikimedia.org" or "/Special:FilePath/" not in p.path:return None
    file_name=unquote(p.path.split("/Special:FilePath/",1)[1])
    if not file_name:return None
    person=qid(value(row,"person"));group=qid(value(row,"group"))
    return {"id":person,"idol":value(row,"personLabel"),"group_name":value(row,"groupLabel"),"group_id":group,
        "gender":"male" if sex=="Q6581097" else "female","birth_date":born.isoformat(),
        "profile_source":"https://www.wikidata.org/wiki/"+person,"profile_article":value(row,"article"),
        "group_article":value(row,"groupArticle"),"commons_file":"https://commons.wikimedia.org/wiki/File:"+quote(file_name.replace(" ","_"),safe=""),
        "commons_filename":file_name,"discovered_date":day.isoformat(),"active":False,
        "reference_approved":False,"distribution_approved":False,"review_status":"pending_activity_and_rights_review"}

def license_info(name):
    url="https://commons.wikimedia.org/w/api.php?"+urlencode({"action":"query","titles":"File:"+name,"prop":"imageinfo","iiprop":"url|extmetadata|mime|size","iiurlwidth":"1200","format":"json","formatversion":"2"})
    pages=request_json(url,25).get("query",{}).get("pages",[])
    info=next((p["imageinfo"][0] for p in pages if p.get("imageinfo")),None)
    if not info:return {}
    meta=info.get("extmetadata",{})
    fields=("LicenseShortName","LicenseUrl","Artist","Credit","AttributionRequired","Restrictions")
    return {"file_page":info.get("descriptionurl"),"reference_url":info.get("thumburl") or info.get("url"),"license_metadata":{k:meta.get(k,{}).get("value") for k in fields}}

def collect(day,limit=40,license_limit=20):
    rows=discover(day);pool={};groups={}
    for row in rows:
        try:c=normalize(row,day)
        except (ValueError,TypeError):continue
        if not c:continue
        pool.setdefault((c["id"],c["group_id"]),c)
        groups.setdefault(c["group_id"],c["group_article"])
    # Bound API use. Group selection is by candidate coverage, not a fabricated rank.
    counts={g:sum(c["group_id"]==g for c in pool.values()) for g in groups}
    scores={}
    ordered=sorted(groups,key=lambda g:(-counts[g],g))
    anchor=ordered[:limit//2]
    rest=ordered[limit//2:]
    start=(day.toordinal()*max(1,limit-len(anchor)))%max(1,len(rest))
    chosen=anchor+(rest[start:]+rest[:start])[:limit-len(anchor)]
    for g in chosen:
        try:scores[g]=views(groups[g],day)
        except (HTTPError,URLError,TimeoutError,ValueError):continue
        time.sleep(.2)
    ranks={g:i+1 for i,g in enumerate(sorted(scores,key=lambda g:(-scores[g][0],g)))}
    candidates=[{**c,"group_rank":ranks[c["group_id"]],"group_views_30d":scores[c["group_id"]][0],"popularity_source":scores[c["group_id"]][1],"group_views_7d":scores[c["group_id"]][2],"group_views_previous_7d":scores[c["group_id"]][3],"group_growth_7d":scores[c["group_id"]][4],"trend_date":day.isoformat()} for c in pool.values() if c["group_id"] in ranks]
    from international_trends import enrich,weight
    enrich(candidates,day)
    # Measure individual interest for a diverse top sample after overseas/group scoring.
    for gender in ("male","female"):
        ranked=sorted((c for c in candidates if c["gender"]==gender),key=weight,reverse=True)
        seen=set()
        for c in ranked:
            if c["group_id"] in seen:continue
            if len(seen)>=12:break
            seen.add(c["group_id"])
            try:
                v=views(c["profile_article"],day);c["idol_views_7d"]=v[2];c["idol_growth_7d"]=v[4]
            except (HTTPError,URLError,TimeoutError,ValueError):pass
            time.sleep(.2)
    candidates.sort(key=weight,reverse=True)
    for c in candidates[:license_limit]:
        try:c.update(license_info(c["commons_filename"]))
        except (HTTPError,URLError,TimeoutError,ValueError):c["license_lookup"]="unavailable"
        time.sleep(.2)
    if not candidates:raise RuntimeError("No ranked candidates retrieved; do not fabricate roster or start generation")
    return candidates

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--max-groups",type=int,default=40);p.add_argument("--license-limit",type=int,default=20)
    a=p.parse_args()
    if not 1<=a.max_groups<=40 or not 0<=a.license_limit<=20:p.error("Request limits exceeded")
    data=collect(dt.datetime.now(dt.timezone.utc).date(),a.max_groups,a.license_limit)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print("Discovered",len(data),"ranked candidate profiles; all require review before generation.")
