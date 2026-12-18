"""Find licensed reference photos automatically; source licenses do not grant likeness rights."""
import hashlib
import io
import json
import re
import time
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from collect_candidates import license_info,UA
from international_trends import weight

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("Unexpected image redirect")

def plain(value):
    return " ".join(unescape(re.sub(r"<[^>]*>"," ",str(value or ""))).split())[:240]

def allowed_url(url,host):
    p=urlsplit(str(url or ""))
    return p.scheme=="https" and p.hostname==host and not p.username and not p.password and p.port in (None,443)

def source_terms(info):
    """Allow only unambiguous CC0, public-domain or CC BY sources; retain credit.
    Skip unclear, NC, ND, SA, and explicit restrictions in this pipeline."""
    m=info.get("license_metadata") or {}
    name=plain(m.get("LicenseShortName"))
    url=str(m.get("LicenseUrl") or "").replace("http://","https://",1)
    if plain(m.get("Restrictions")).lower() not in ("","none","no restrictions"):return None
    if name=="CC0" or name=="CC0 1.0":
        if url.rstrip("/")!="https://creativecommons.org/publicdomain/zero/1.0":return None
    elif name in ("Public domain","Public Domain"):
        if url.rstrip("/")!="https://creativecommons.org/publicdomain/mark/1.0":return None
    elif re.fullmatch(r"CC BY (2\.0|2\.5|3\.0|4\.0)",name):
        if url.rstrip("/")!="https://creativecommons.org/licenses/by/"+name.split()[-1]:return None
    else:return None
    page=info.get("file_page")
    image=info.get("reference_url")
    if not allowed_url(page,"commons.wikimedia.org") or not allowed_url(image,"upload.wikimedia.org"):return None
    if not urlsplit(page).path.startswith("/wiki/File:") or not urlsplit(image).path.startswith("/wikipedia/commons/"):return None
    artist=plain(m.get("Artist")) or plain(m.get("Credit"))
    if name.startswith("CC BY ") and not artist:return None
    return {"source":page,"license":name,"license_url":url,"credit":artist or "Wikimedia Commons contributor","image":image}

def fetch_reference(terms,directory):
    from PIL import Image,ImageOps
    url=terms["image"]
    # URLs come only from Wikimedia's structured file API. No arbitrary search-result scraping.
    if not allowed_url(url,"upload.wikimedia.org"):raise ValueError("Untrusted image origin")
    with build_opener(NoRedirect()).open(Request(url,headers={"User-Agent":UA}),timeout=30) as r:
        if r.headers.get_content_type() not in ("image/jpeg","image/png","image/webp"):raise ValueError("Unsupported source image")
        if int(r.headers.get("Content-Length") or 0)>12_000_000:raise ValueError("Source too large")
        raw=r.read(12_000_001)
    if len(raw)>12_000_000:raise ValueError("Source too large")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("JPEG","PNG","WEBP") or min(im.size)<250 or im.width*im.height>24_000_000:raise ValueError("Unusable source")
        pic=ImageOps.exif_transpose(im).convert("RGB")
        pic.thumbnail((1600,1600))
        directory.mkdir(parents=True,exist_ok=True,mode=0o700)
        dest=directory/(hashlib.sha256(raw).hexdigest()+".jpg")
        if not dest.exists():
            tmp=dest.with_suffix(".tmp")
            pic.save(tmp,"JPEG",quality=94)
            tmp.chmod(0o600);tmp.replace(dest)
    return str(dest.resolve())

def shortlist(candidates,state,per_gender=None,max_checks=None):
    """Automatic search/download for private reference preparation, never fake distribution permission."""
    out=[]
    for gender in ("male","female"):
        count=0
        pool=sorted((c for c in candidates if c["gender"]==gender),key=weight,reverse=True)
        # Interleave groups: do not fill all available slots with the same established group.
        distinct=[];others=[];seen=set()
        for c in pool:
            if c["group_id"] in seen:others.append(c)
            else:distinct.append(c);seen.add(c["group_id"])
        for c in (distinct+others)[:max_checks]:
            if per_gender is not None and count>=per_gender:break
            time.sleep(.25)
            try:
                info=c if c.get("reference_url") and c.get("license_metadata") else license_info(c["commons_filename"])
                terms=source_terms(info)
                if not terms:continue
                path=fetch_reference(terms,state/"references")
            except (HTTPError,URLError,TimeoutError,ValueError,OSError,TypeError):continue
            row={**c,"reference":path,"reference_approved":True,"distribution_approved":False,
                 "reference_review":"automatic_source_license_filter",
                 "personality_rights_status":"not_independently_verified",
                 "rights_reference":terms["source"]+" | "+terms["license"]+" | "+terms["license_url"]+" | Credit: "+terms["credit"],
                 "source_credit":terms["credit"],"source_license":terms["license"],"source_license_url":terms["license_url"],
                 "source_url":terms["source"],"review_status":"reference_ready_public_distribution_not_verified"}
            out.append(row);count+=1
        print("Reference scan",gender,"candidates",len(pool),"accepted",count,flush=True)
    return out
