"""Recent international signals and stage-name normalization; no fixed artist roster."""
import datetime as dt
import math
import re
import unicodedata
from urllib.parse import urlencode,unquote,urlsplit
from urllib.error import HTTPError,URLError
from collect_candidates import request_json

COUNTRIES=("us","gb","jp","ca","au","de","fr","ph","id","br")
def name_key(s):
    return "".join(c for c in unicodedata.normalize("NFKC",str(s)).casefold() if c.isalnum())
def page_name(url):
    return re.sub(r"\s+\([^()]+\)$","",unquote(urlsplit(url).path.rsplit("/",1)[-1]).replace("_"," ")).strip()
def stage_name(entity,article,label):
    claims=entity.get("claims",{})
    values=[]
    for statement in claims.get("P742",[]):
        if statement.get("rank")=="deprecated":continue
        v=statement.get("mainsnak",{}).get("datavalue",{}).get("value",{})
        if isinstance(v,dict) and v.get("language")=="en" and v.get("text"):values.append(v["text"])
    title=page_name(article)
    # English article title distinguishes established public names from full birth labels.
    if title and any(name_key(title)==name_key(v) for v in values):return title,"wikidata_pseudonym_and_en_article"
    if len(set(values))==1:return values[0],"wikidata_english_pseudonym"
    if title:return title,"english_article_public_name"
    return label,"wikidata_label_unverified"
def group_start(entity,day):
    years=[]
    for s in entity.get("claims",{}).get("P571",[]):
        v=s.get("mainsnak",{}).get("datavalue",{}).get("value",{})
        if not isinstance(v,dict) or v.get("precision",0)<9:continue
        m=re.match(r"\+(\d{4})-",v.get("time",""))
        if m and 1990<=int(m[1])<=day.year:years.append(int(m[1]))
    return min(years) if years else None
def entity_info(ids):
    out={}
    for i in range(0,len(ids),40):
        url="https://www.wikidata.org/w/api.php?"+urlencode({"action":"wbgetentities","ids":"|".join(ids[i:i+40]),"props":"claims|labels","languages":"en","format":"json"})
        try:out.update(request_json(url,35).get("entities",{}))
        except (HTTPError,URLError,TimeoutError,ValueError):continue
    return out
def chart_signals():
    scores={};sources={}
    for country in COUNTRIES:
        url=f"https://rss.marketingtools.apple.com/api/v2/{country}/music/most-played/100/songs.json"
        try:results=request_json(url,15)["feed"]["results"]
        except (HTTPError,URLError,TimeoutError,ValueError,KeyError,TypeError):continue
        if not isinstance(results,list) or len(results)<10:continue
        sources[country]=url
        for rank,song in enumerate(results,1):
            k=name_key(song.get("artistName",""))
            if not k:continue
            scores.setdefault(k,{})[country]=max(scores.get(k,{}).get(country,0),max(0,(101-rank)/100))
    return scores,sources
def chart_score(row,scores):
    # Exact normalized artist or group names, not substring matches.
    a=scores.get(name_key(row["group_name"]),{})
    b=scores.get(name_key(row["idol"]),{}) if row.get("stage_name_source")=="wikidata_english_pseudonym" else {}
    return {c:max(a.get(c,0),b.get(c,0)) for c in set(a)|set(b)}
def weight(row):
    rank=max(1,float(row.get("group_rank",100)))
    growth=max(0,min(3,float(row.get("group_growth_7d",0))))
    individual=max(0,min(3,float(row.get("idol_growth_7d",0))))
    debut=row.get("group_start_year")
    year=int(str(row.get("trend_date","2026"))[:4])
    recent=max(0,1-(year-debut)/8) if isinstance(debut,int) else 0
    overseas=min(1,sum(row.get("overseas_chart_scores",{}).values())/2)
    # Strong priority for actual international chart presence, growth, newer groups.
    return .03+.10/math.sqrt(rank)+.32*growth/3+.15*individual/3+.20*recent+.55*overseas
def enrich(candidates,day):
    ids=sorted({c["id"] for c in candidates}|{c["group_id"] for c in candidates})
    entities=entity_info(ids)
    charts,sources=chart_signals()
    for c in candidates:
        e=entities.get(c["id"],{})
        name,source=stage_name(e,c["profile_article"],c["idol"])
        # Retain legal/alternate label separately, never use it as the headline if public name is known.
        c["wikidata_name"]=c["idol"];c["idol"]=name;c["stage_name_source"]=source
        c["group_name"]=page_name(c["group_article"]) or c["group_name"]
        c["group_start_year"]=group_start(entities.get(c["group_id"],{}),day)
        c["overseas_chart_scores"]=chart_score(c,charts)
        c["overseas_chart_sources"]={k:sources[k] for k in c["overseas_chart_scores"] if k in sources}
        c["chart_countries_checked"]=len(sources)
    print("International Apple Music storefronts retrieved:",len(sources),flush=True)
    return candidates
