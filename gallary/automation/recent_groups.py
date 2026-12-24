from collect_candidates import request_json, QUERY,normalize
from urllib.parse import urlencode
from international_trends import entity_info
from refresh_trends import atomic
from pathlib import Path
import re
import datetime as dt,json,time
PRIORITY_TITLES="A2O Lite|A2O LITE|A2O Lite (group)"
SEED=PRIORITY_TITLES+"|Aespa|Le Sserafim|Ive (group)|Illit|NewJeans|Nmixx|Itzy|I-dle|Babymonster|Kiss of Life (group)|Hearts2Hearts|KiiiKiii|Meovv|Izna|TripleS|StayC|Rescene|Fifty Fifty (group)|Unis (group)|Young Posse|QWER|Katseye|AllDay Project|Blackpink|Twice|Red Velvet (group)|BTS|Stray Kids|Enhypen|Tomorrow X Together|Ateez|Seventeen (South Korean band)|Riize|BoyNextDoor|TWS (group)|Zerobaseone|NCT Wish|NCT Dream|Cortis (group)|KickFlip|P1Harmony|The Boyz (South Korean band)|Treasure (group)|Nexz|Close Your Eyes (group)|Xikers|&Team|XG (group)|I-dle (group)"
SEED+="|Kep1er|NCT 127|WayV|NCT U|NCT (group)|The Wind (South Korean band)|EvNNe|N.SSign|8Turn|Ampers&One|One Pact|Nowadays (group)|NouerA|AHOF|Alpha Drive One|Idid (group)|Lngshot|NCT WISH|NiziU|NEXZ|Zerobaseone|Boy Story|Plave|Xdinary Heroes|Cravity|Tempest (South Korean band)|TNX (group)|Younite|Pow (group)|82Major|All(H)Ours|Whib|ArRc|B.D.U|Lun8|Big Ocean (group)|Xlov|KickFlip (group)|Cortis|AtHeart|Baby DONT Cry (group)|Baby Don't Cry (group)|Ifeye|KiiiKiii (group)|Say My Name (group)|Say My Name (South Korean girl group)|Hearts2Hearts (group)|Kiss of Life (South Korean girl group)|H1-Key|Wooah|Billlie|Purple Kiss|Lightsum|Weeekly|Fromis 9|Viviz|Artms|Loossemble|Madein|BadVillain|IChillin'|Candy Shop (group)|Class:y|CSR (group)|Unis (South Korean group)|Fifty Fifty (South Korean group)|QWER (band)|KiiiKiii|Katseye (group)|Izna (group)|VVUP|Young Posse (group)|Babymonster (group)|KiiiKiii (girl group)|TripleS (group)|X:IN|Genblue|HITGS"
SEED="|".join(dict.fromkeys(SEED.split("|")))
def target_groups(titles=SEED):
    ids={}
    for titles in [titles.split("|")[i:i+35] for i in range(0,len(titles.split("|")),35)]:
        try:data=request_json("https://en.wikipedia.org/w/api.php?"+urlencode(dict(action="query",titles="|".join(titles),redirects=1,prop="pageprops",ppprop="wikibase_item|disambiguation",format="json",formatversion=2)),20)
        except (OSError,ValueError):continue
        for p in data["query"]["pages"]:
            props=p.get("pageprops",{})
            if "wikibase_item" in props and "disambiguation" not in props:ids[props["wikibase_item"]]=p["title"]
    return ids
def discover_more(day,ids):
    found={}
    for i in range(0,len(ids),16):
        batch=list(ids)[i:i+16]
        q=QUERY.split(" ORDER BY")[0].replace("?group wdt:P136 wd:Q213665 .","VALUES ?group { "+" ".join("wd:"+g for g in batch)+" }").replace("wdt:P463 ?group","(wdt:P463|^wdt:P527) ?group").replace("?article schema:about ?person; schema:isPartOf <https://en.wikipedia.org/> .","OPTIONAL { ?article schema:about ?person; schema:isPartOf <https://en.wikipedia.org/> . }").replace("{cutoff}",str(day))
        q=q.replace("; wdt:P18 ?image ."," . OPTIONAL { ?person wdt:P18 ?image . }")
        try:
            data=request_json("https://query.wikidata.org/sparql?"+urlencode(dict(query=q,format="json")),45)
            for row in data["results"]["bindings"]:
                try:r=normalize(row,day,allow_missing_photo=True)
                except (TypeError,ValueError):continue
                if r:found.setdefault((r["group_id"],r["id"]),r)
        except (OSError,ValueError) as exc:print("CHECK query",str(exc)[:80])
        time.sleep(.5)
    return list(found.values())
from collect_candidates import views
from international_trends import stage_name,page_name,group_start,chart_signals,chart_score
from activity import last_release,current_names,is_member,popular
from auto_reference import shortlist

def lite_release(day,info):
    # A2O has multiple acts. Require the exact LITE credit on each song.
    url="https://itunes.apple.com/lookup?"+urlencode(dict(id=1794043761,entity="song",country="us",limit=200,sort="recent"))
    songs=request_json(url,15)["results"]
    releases=set()
    for s in songs:
        if s.get("kind")!="song" or str(s.get("artistId"))!="1794043761":continue
        if "A2O LITE" not in [x.strip().upper() for x in s.get("artistName","").split("&")]:continue
        title=s.get("trackName","")
        if not title or not title.isascii():continue
        try:date=dt.date.fromisoformat(s["releaseDate"][:10])
        except (KeyError,ValueError,TypeError):continue
        if 0<=(day-date).days<=180:releases.add((date.isoformat(),title))
    if releases:
        info.update(releases=sorted(releases,reverse=True)[:5],release_source=url)
        return max(releases)[0]

def expand(state,day,pilot=False,incremental=False,titles=SEED):
    rows=json.loads((state/"recent-pilot.json").read_text()) if pilot else discover_more(day,target_groups(titles))
    def key(r):return r["group_id"],r["id"]
    def prior(name):
        path=state/name
        if not incremental or not path.exists():return []
        return [r for r in json.loads(path.read_text()) if 0<=(day-dt.date.fromisoformat(r["trend_date"])).days<=7]
    ready=prior("recent-members.json")
    existing={key(r) for r in ready}
    previous=prior("recent-qualified.json")
    known={key(r) for r in previous}|existing
    rows=[r for r in rows if key(r) not in known]
    groups={}
    for row in rows:groups.setdefault(row["group_id"],[]).append(row)
    entities=entity_info(sorted(set(groups)|{r["id"] for r in rows}))
    scores,sources=chart_signals()
    print("CHECK discovery",len(groups),len(rows),len(entities),flush=True)
    approved=[]
    for gid,group in groups.items():
        article=group[0]["group_article"]
        name=page_name(article)
        if name.upper()=="A2O LITE":name="A2O LITE"
        try:
            v=views(article,day)
            time.sleep(.25)
            entity=entities.get(gid,{})
            chart=chart_score(dict(group_name=name),scores)
            info=dict(group_name=name,trend_date=str(day),group_start_year=group_start(entity,day),
                      group_views_30d=v[0],popularity_source=v[1],group_views_7d=v[2],group_views_previous_7d=v[3],
                      group_growth_7d=v[4],overseas_chart_scores=chart,chart_countries_checked=len(sources),
                      overseas_chart_sources={k:sources[k] for k in chart if k in sources})
            if not popular(info):continue
            date=lite_release(day,info) if gid=="Q141752366" and name=="A2O LITE" else last_release(name,entity,day,info)
            if not date:continue
            names=current_names(article)
            matched=[]
            for row in group:
                artist=entities.get(row["id"],{})
                label,source=stage_name(artist,row["profile_article"],row["idol"])
                if not artist or not re.search("[a-zA-Z]",label) or re.fullmatch("Q[0-9]+",label):continue
                c={**row,**info,"wikidata_name":row["idol"],"idol":label,"stage_name_source":source,"last_release":date}
                if gid=="Q141752366" and name=="A2O LITE":
                    c["idol"]=label.upper()
                    if row["id"]=="Q141853606" and c["idol"]=="OA" and not row.get("commons_filename"):
                        c["commons_filename"]="A2O Lite - OA 261001.jpg"
                        c["commons_file"]="https://commons.wikimedia.org/wiki/File:A2O_Lite_-_OA_261001.jpg"
                if is_member(c,artist,names):matched.append(c)
            print("CHECK current",name,v[2],date,len(matched),flush=True)
            approved.extend(matched)
        except (ValueError,KeyError,IndexError,TypeError,OSError) as e:
            print("CHECK unavailable",name,type(e).__name__,flush=True)
    if not approved and incremental:return
    if not approved:raise RuntimeError("No verified active additions")
    atomic(state/"recent-qualified.json",previous+approved)
    from portrait_options import extend
    primary=[r for r in approved if r.get("commons_filename")]
    licensed=shortlist(primary,state,per_gender=len(primary),max_checks=len(primary))
    licensed=extend(state,approved,licensed,entities)
    if not licensed and incremental:return
    if not licensed:raise RuntimeError("No verified photos")
    for row in licensed:
        if not row.get("profile_article"):continue
        try:
            time.sleep(.2)
            v=views(row["profile_article"],day)
            row.update(idol_views_7d=v[2],idol_growth_7d=v[4])
        except (OSError,ValueError,KeyError,TypeError):pass
    atomic(state/"recent-members.json",ready+licensed)
    print("CHECK additional licensed",len(licensed),len(set(r["group_id"] for r in licensed)),flush=True)
