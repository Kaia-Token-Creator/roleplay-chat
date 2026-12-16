"""Relevant, episode-specific discovery metadata; avoid unrelated trending names."""
import re
URL="https://gallary.roleplay-chat.com"
CTA="To download the photos featured in this video, tap the link in our profile.\n영상속사진 다운로드는 프로필 링크를 눌러주세요\n"+URL
def unique(items):
    seen=set();out=[]
    for item in items:
        s=" ".join(str(item or "").split()).strip(" ,#")
        if not s or len(s)>100 or s.casefold() in seen:continue
        seen.add(s.casefold());out.append(s)
    return out
def keywords(m):
    idol=m.get("idol","");group=m.get("group_name","");concept=m.get("concept","");name=f"{group} {idol}".strip()
    extra=["gender swap","gender transformation","alternate gender fan art"] if concept=="gender swap" else [f"{concept} concept",f"{idol} as a {concept}"]
    return unique([name,idol,group,m.get("korean_name"),f"{idol} profile",f"{idol} fun facts",f"{group} members",f"{idol} AI fan art",f"{name} what if",f"{idol} {concept}",f"{group} AI art",f"{idol} photos",concept,*extra,"K-pop idols","K-pop idol profile","K-pop fan art","K-pop AI transformation","AI portrait","AI generated images","AI makeover","K-pop concept photos","K-pop shorts","K-pop edits","K-pop idol facts","K-pop what if","K-pop stars","Korean pop music",*(m.get("tags") or [])])
def hashtag(s):
    return "#"+re.sub(r"[^\w]","",str(s),flags=re.UNICODE)
def hashtags(m,instagram=False):
    idol=m.get("idol","");group=m.get("group_name","");concept=m.get("concept","")
    items=unique([hashtag(x) for x in (group,idol,"Kpop","AIFanArt",concept,"KpopWhatIf","KpopIdol","KpopShorts","IdolProfile","KpopFacts","AITransformation","Shorts") if x])
    return " ".join("#"+x for x in items[:5 if instagram else 12])
def credit(m):
    if not m.get("source_url"):return ""
    return "Reference: "+ " | ".join(str(m.get(k,"")) for k in ("source_credit","source_url","source_license","source_license_url") if m.get(k))+" (AI-transformed reference)."
def description(m,instagram=False):
    title=m.get("title","").strip()
    features=[str(x).strip() for x in (m.get("features") or [])[:3] if str(x).strip()]
    facts="Idol fun facts:\n"+"\n".join("• "+x for x in features) if features else ""
    terms=keywords(m)
    parts=[title,"Fictional AI fan art, not an official photograph or endorsement.",CTA,facts,credit(m)]
    # Captions have a smaller budget; reserve the credit, CTA and hashtags before adding terms.
    tail=hashtags(m,instagram)
    limit=2100 if instagram else 4800
    base="\n\n".join(x for x in parts if x)
    while terms and len((base+"\n\nExplore: "+", ".join(terms)+"\n\n"+tail).encode("utf-8"))>limit:terms.pop()
    return base+("\n\nExplore: "+", ".join(terms) if terms else "")+"\n\n"+tail
def youtube_tags(m):
    out=[]
    for x in keywords(m):
        if len(x)>80:continue
        if sum(len(t)+3 for t in out)+len(x)+3>450:break
        out.append(x)
    return out
