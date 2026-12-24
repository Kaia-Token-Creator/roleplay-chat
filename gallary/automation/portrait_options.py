"""Try more individual photos without weakening identity and credit checks."""
import json,re,time
from pathlib import Path
from urllib.parse import urlencode
from auto_reference import shortlist,source_terms
from international_trends import name_key,entity_info
from collect_candidates import request_json
from refresh_trends import atomic

def values(entity,key):
    for s in entity.get("claims",{}).get(key,[]):
        v=s.get("mainsnak",{}).get("datavalue",{}).get("value")
        if isinstance(v,str) and s.get("rank")!="deprecated" and v:yield v

def pics(row,entity):
    seen={row.get("commons_filename","").replace("_"," ")}
    for name in values(entity,"P18"):
        if name.replace("_"," ") not in seen:
            yield dict(row,commons_filename=name)
    names=[name_key(row.get(k,"")) for k in ("idol","wikidata_name")]
    names += [name_key(x.get("value","")) for x in entity.get("labels",{}).values()]
    for cat in list(values(entity,"P373"))[:2]:
        if "|" in cat:continue
        opts=dict(action="query",generator="categorymembers",gcmtitle="Category:"+cat,gcmtype="file",
                  gcmsort="timestamp",gcmdir="desc",gcmlimit=40,prop="imageinfo",iiprop="url|extmetadata|mime|size",
                  iiurlwidth=1200,iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Credit|Restrictions",format="json",formatversion=2)
        time.sleep(.45)
        pages=request_json("https://commons.wikimedia.org/w/api.php?"+urlencode(opts),20).get("query",{}).get("pages",[])
        for p in pages:
            name=p.get("title","").partition(":")[2]
            if name in seen or not p.get("imageinfo"):continue
            seen.add(name)
            info=p["imageinfo"][0]
            if info.get("width",0)>info.get("height",0)*1.08 or info.get("mime") not in ("image/jpeg","image/png","image/webp"):continue
            if not any(len(k)>=3 and k in name_key(name) for k in names):continue
            if re.search(r"\b(and|with|group|duo|logo|signature|montage)\b",name,re.I):continue
            meta={k:v.get("value") for k,v in info.get("extmetadata",{}).items()}
            item=dict(row,commons_filename=name,commons_file=info.get("descriptionurl"),file_page=info.get("descriptionurl"),
                      reference_url=info.get("thumburl") or info.get("url"),license_metadata=meta)
            if source_terms(item):yield item

def extend(state,approved,ready,entities=None):
    ids={(r["group_id"],r["id"]) for r in ready}
    pending=[r for r in approved if (r["group_id"],r["id"]) not in ids]
    if entities is None:entities=entity_info(sorted({r["id"] for r in pending}))
    result=list(ready)
    for row in pending:
        try:
            for item in pics(row,entities.get(row["id"],{})):
                got=shortlist([item],state)
                if got:
                    result.extend(got)
                    break
        except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError):continue
    print("POOL extra photos",len(result)-len(ready),"total",len(result),flush=True)
    return result
