"""Try more individual photos without weakening identity and credit checks."""
import re,time
from urllib.parse import urlencode
from auto_reference import shortlist,source_terms
from international_trends import name_key,entity_info
from collect_candidates import request_json

def values(entity,key):
    for s in entity.get("claims",{}).get(key,[]):
        v=s.get("mainsnak",{}).get("datavalue",{}).get("value")
        if isinstance(v,str) and s.get("rank")!="deprecated" and v:yield v

def pics(row,entity,search_only=False):
    seen={row.get("commons_filename","").replace("_"," ")}
    for name in (() if search_only else values(entity,"P18")):
        if name.replace("_"," ") not in seen:
            yield dict(row,commons_filename=name)
    names=[name_key(row.get(k,"")) for k in ("idol","wikidata_name")]
    names += [name_key(x.get("value","")) for x in entity.get("labels",{}).values()]
    queries=[]
    if not search_only:
        for cat in list(values(entity,"P373"))[:2]:
            if "|" not in cat:
                queries.append(dict(generator="categorymembers",gcmtitle="Category:"+cat,gcmtype="file",gcmsort="timestamp",gcmdir="desc",gcmlimit=40))
    gid=row.get("group_name","")
    if re.fullmatch(r"Q[1-9][0-9]*",row.get("id","")) and gid:
        query="haswbstatement:P180="+row["id"]
        label=row["idol"]
        if len(name_key(label))>=3 and all(re.fullmatch(r"[\w .&'-]+",v) for v in (label,gid)):
            query+=f' OR (intitle:"{gid}" intitle:"{label}")'
        queries.append(dict(generator="search",gsrnamespace=6,gsrlimit=40,gsrsearch=query))
    for params in queries:
        opts=dict(action="query",**params,prop="imageinfo",iiprop="url|extmetadata|mime|size",
                  iiurlwidth=1200,iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Credit|Restrictions",format="json",formatversion=2)
        time.sleep(.45)
        try:pages=request_json("https://commons.wikimedia.org/w/api.php?"+urlencode(opts),20).get("query",{}).get("pages",[])
        except (OSError,ValueError,TypeError):continue
        for p in pages:
            name=p.get("title","").partition(":")[2]
            if name in seen or not p.get("imageinfo"):continue
            seen.add(name)
            info=p["imageinfo"][0]
            if info.get("width",0)>info.get("height",0)*1.08 or info.get("mime") not in ("image/jpeg","image/png","image/webp"):continue
            if not any(len(k)>=3 and k in name_key(name) for k in names):continue
            if params["generator"]=="search" and " OR " in query:
                if name_key(gid) not in name_key(name):continue
                if not re.search(r"(?<!\w)"+re.escape(label)+r"(?!\w)",name.replace("_"," "),re.I):continue
            if re.search(r"\b(and|with|group|duo|logo|signature|montage)\b",name,re.I):continue
            meta={k:v.get("value") for k,v in info.get("extmetadata",{}).items()}
            item=dict(row,commons_filename=name,commons_file=info.get("descriptionurl"),file_page=info.get("descriptionurl"),
                      reference_url=info.get("thumburl") or info.get("url"),license_metadata=meta)
            if source_terms(item):yield item

def extend(state,approved,ready,entities=None,search_only=False):
    ids={(r["group_id"],r["id"]) for r in ready}
    pending=[r for r in approved if (r["group_id"],r["id"]) not in ids]
    if entities is None:entities=entity_info(sorted({r["id"] for r in pending}))
    result=list(ready)
    for row in pending:
        try:
            for item in pics(row,entities.get(row["id"],{}),search_only):
                got=shortlist([item],state)
                if got:
                    result.extend(got)
                    break
        except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError):continue
    print("POOL extra photos",len(result)-len(ready),"total",len(result),flush=True)
    return result
