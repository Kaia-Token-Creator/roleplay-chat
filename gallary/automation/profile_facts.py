"""Evidence-backed short fan facts. No paid model calls or invented filler."""
import re
from urllib.parse import urlencode,urlsplit
from collect_candidates import request_json,page_title

BORING=re.compile(r"wikidata|wikipedia|listed in|^k.pop performer$|^k.pop singer$|^member of |^group:|^name:|^born:|^south korean singer$",re.I)
# Prioritize anecdotes, memorable work, achievements, training, talents.
RULES=[
 ("origin",re.compile(r"\b(secretly|in secret|scouted|street cast|discovered|auditioned|audition|cast as a child|child model)\b",re.I),9),
 ("milestone",re.compile(r"\b(first(?:-ever)?|youngest|record.breaking)\b.{0,95}\b(Billboard|solo|member|award|debut|chart|artist|performer)\b",re.I),9),
 ("talent",re.compile(r"\b(black belt|taekwondo|figure skat|gymnast|fluent|speaks|piano|violin|trained in|ballet|national team|competitive dancer|nickname|nicknamed)\b",re.I),8),
 ("show",re.compile(r"\b(survival show|reality (?:television|TV|competition)|competition show|contestant|final lineup)\b",re.I),7),
 ("music",re.compile(r"\b(solo debut|debuted as a solo|debut EP|lead single|title track|songwriting|co.wrote|wrote the lyrics|composed)\b",re.I),7),
 ("award",re.compile(r"\b(won|received|earned|peaked at|debuted at|reached)\b.{0,100}\b(awards?|Billboard|chart|[Nn]o\. ?[0-9]+|prize|medal|MAMA)\b",re.I),8),
 ("viral",re.compile(r"\b(went viral|became popular on social media|viral dance|dance challenge|trending)\b",re.I),8),
 ("career",re.compile(r"\b(trainee|trained for|pre.debut|debuted|collaborated|featured on)\b",re.I),4),
]
def usable(text):
    return isinstance(text,str) and 12<=len(text)<=155 and not BORING.search(text.strip())
def concise(sentence,name):
    s=re.sub(r"\s+"," ",sentence).strip().rstrip(".")
    s=re.sub(r"^(?:In |On )",lambda m:m.group(0),s)
    s=re.sub(r"^(?:"+re.escape(name)+r"|She|He|They)\s+","",s,flags=re.I)
    if not s:return ""
    return s[0].upper()+s[1:]
def extract(text,name,url):
    text=re.sub(r"\[[0-9, –-]+\]","",text)
    # Skip discography tables, references and personal speculation.
    text=re.split(r"\n\s*={2,}\s*(?:Discography|Filmography|References|Awards and nominations|External links|See also)\s*={2,}",text,flags=re.I)[0]
    found=[]
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith("="):continue
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])",line.strip()):
            if len(s)>190 or len(s)<25:continue
            if re.search(r"\b(rumou?rs?|alleged|dating|controversy|accused|illness|injury|diagnosed|religion|political views)\b",s,re.I):continue
            if not (re.search(r"\b"+re.escape(name)+r"\b",s,re.I) or re.match(r"^(She|He|They)\b",s)):continue
            hits=[(category,score) for category,pattern,score in RULES if pattern.search(s)]
            if not hits:continue
            category,score=max(hits,key=lambda x:x[1])
            fact=concise(s,name)
            if not usable(fact):continue
            found.append((score,category,{"text":fact,"source":url,"evidence":s}))
    out=[];seen=set();categories=set()
    for score,category,fact in sorted(found,key=lambda x:-x[0]):
        words=set(re.findall(r"[a-z0-9]+",fact["text"].lower()))
        if category in categories or any(len(words&old)/max(1,len(words|old))>.5 for old in seen):continue
        out.append(fact);seen.add(frozenset(words));categories.add(category)
        if len(out)>=3:break
    return out
def biography(row):
    url=row.get("profile_article","")
    title=page_title(url)
    api="https://en.wikipedia.org/w/api.php?"+urlencode({"action":"query","prop":"extracts|info","inprop":"url","explaintext":"1","exsectionformat":"wiki","redirects":"1","titles":title,"format":"json","formatversion":"2"})
    pages=request_json(api,30).get("query",{}).get("pages",[])
    if len(pages)!=1 or not pages[0].get("extract"):raise RuntimeError("No sourced artist biography")
    p=pages[0]
    result=extract(p["extract"][:60000],row["idol"],p.get("fullurl",url))
    if len(result)<2:raise RuntimeError("Not enough distinctive sourced facts; skip this candidate")
    return {**row,"features":[f["text"] for f in result],"feature_sources":result}

def research(row):
    try:
        if row.get("profile_article"):return biography(row)
    except (RuntimeError,ValueError,KeyError,OSError,TypeError):
        if not row.get("releases"):raise
    source=row.get("release_source","")
    if not source.startswith("https://itunes.apple.com/lookup?"):
        raise RuntimeError("No verified catalog for group facts")
    facts=[]
    for date,title in row.get("releases",[]):
        text=f'{row["group_name"]} released "{title}" on {date}.'
        if usable(text) and not any(title==f["evidence"] for f in facts):
            facts.append(dict(text=text,source=source,evidence=title))
        if len(facts)==2:break
    if not facts:raise RuntimeError("No verified artist or group facts")
    return {**row,"features":[f["text"] for f in facts],"feature_sources":facts}
