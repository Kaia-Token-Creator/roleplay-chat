"""One-day ILLIT override for 2026-12-17 KST. References must pass existing license checks."""
import datetime as dt
from pathlib import Path
from collect_candidates import license_info
from auto_reference import source_terms,fetch_reference
from refresh_trends import atomic
from generate import validate
from urllib.error import HTTPError,URLError

DAY="2026-12-17"
GROUP="https://en.wikipedia.org/wiki/Illit"
SHOW="https://en.wikipedia.org/wiki/R_U_Next%3F"
MEMBERS=[
 ("Q126923756","Yunah","윤아","2004-01-15",["ILLIT Yunah at Canada Goose Photo Call.png","ILLIT Yunah February 2024.png","03102026 ILLIT Yunah Airport Departure 1.png"],"Former Source Music, Fantagio, Stardium and TS Entertainment trainee"),
 ("Q126923757","Minju","민주","2004-05-11",["ILLIT Minju at Canada Goose Photo Call.png","ILLIT Minju February 2024.png","251106 Park Minju from ILLIT.png"],"Former YG Entertainment trainee"),
 ("Q126923760","Wonhee","원희","2007-06-26",["251106 Lee Wonhee from ILLIT.png","ILLIT Wonhee April 2024.jpg","ILLIT Wonhee March 2024.jpg"],"Placed first in the finale of R U Next?"),
]
def prepare(state,day):
    if day.isoformat()!=DAY:raise ValueError("ILLIT override expired")
    path=state/("illit-"+DAY+".json")
    if path.is_file():
        import json
        rows=json.loads(path.read_text())
        if rows and all(Path(r["reference"]).is_file() for r in rows):return rows
    rows=[]
    for qid,name,kr,born,files,fact in MEMBERS:
        for filename in files:
            try:
                terms=source_terms(license_info(filename))
                if not terms:continue
                ref=fetch_reference(terms,state/"references")
            except (HTTPError,URLError,TimeoutError,ValueError,OSError,TypeError) as e:
                print("ILLIT reference skipped:",name,type(e).__name__,flush=True);continue
            facts=[{"text":fact,"source":"https://en.wikipedia.org/wiki/Wonhee" if name=="Wonhee" else SHOW},{"text":"Selected for ILLIT in the 2023 R U Next? final lineup","source":GROUP},{"text":"Debuted with Super Real Me and Magnetic in March 2024","source":GROUP}]
            rows.append({"id":qid,"idol":name,"korean_name":kr,"group_name":"ILLIT","group_id":"ILLIT","gender":"female","birth_date":born,"profile_source":"https://www.wikidata.org/wiki/"+qid,"profile_article":"https://en.wikipedia.org/wiki/Wonhee" if name=="Wonhee" else GROUP,"group_article":GROUP,"trend_date":DAY,"discovered_date":DAY,"popularity_source":GROUP,"group_rank":1,"reference":ref,"reference_approved":True,"distribution_approved":False,"reference_review":"automatic_source_license_filter","personality_rights_status":"not_independently_verified","rights_reference":terms["source"]+" | "+terms["license"]+" | "+terms["license_url"]+" | Credit: "+terms["credit"],"source_credit":terms["credit"],"source_license":terms["license"],"source_license_url":terms["license_url"],"source_url":terms["source"],"features":[f["text"] for f in facts],"feature_sources":facts,"one_day_verified_facts":True})
            print("ILLIT licensed reference ready:",name,terms["license"],flush=True)
            break
    if not rows:raise RuntimeError("No licensed ILLIT source passed checks; no substitute group or paid calls")
    atomic(path,rows)
    return rows
