"""Render a vertical K-POP What If episode from reviewed generated images. No network or AI calls."""
import argparse
from episode_slots import HOURS,SLOT_ID
import datetime as dt
import hashlib
import re
import json
import math
import os
import shutil
import subprocess
import tempfile
import wave
from array import array
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter, ImageColor

ROOT=Path(__file__).resolve().parent
SETTINGS=json.loads((ROOT/"settings.json").read_text())
W,H=1080,1920
THEMES=SETTINGS["video"]["colorThemes"]
DEFAULT_THEME=THEMES[0]

def theme_for(m):
    # Keep historical palettes and continue the five-color cycle at six-hour intervals.
    key=str(m.get("id",""))
    slot=SLOT_ID.fullmatch(key)
    if slot:
        day=dt.date.fromisoformat(slot[1])
        transition=dt.date(2026,12,17)
        if day<transition:
            index=2*day.toordinal()+(slot[2]=="female")
        else:
            index=2*transition.toordinal()+4*(day-transition).days+(HOURS[slot[2]]-9)//6
    else:
        index=int.from_bytes(hashlib.sha256(key.encode()).digest()[:4],"big")
    return THEMES[index%len(THEMES)]

def rgba(color,alpha):
    return (*ImageColor.getrgb(color),alpha)

CJK=re.compile(r"[\u1100-\u11ff\u3000-\u318f\u3400-\u9fff\uac00-\ud7ff\uf900-\ufaff\uff65-\uff9f]")
FONT_CACHE=Path.home()/".local/share/kpop-whatif/fonts"

@lru_cache(maxsize=16)
def korean_font(size,bold):
    name="NotoSansCJK-"+("Bold" if bold else "Regular")+".ttc"
    for path in (FONT_CACHE/name, Path("/usr/share/fonts/opentype/noto")/name):
        if path.is_file():
            face=ImageFont.truetype(str(path),size,index=1)
            if face.getname()[0]=="Noto Sans CJK KR":
                return face
    raise RuntimeError("Korean font missing. Install fonts-noto-cjk or run prepare_fonts.sh")

@lru_cache(maxsize=2048)
def check_character(bold,ch):
    face=korean_font(44,bold)
    glyph=face.getmask(ch)
    if not glyph.getbbox() or bytes(glyph)==bytes(face.getmask("\U0010ffff")):
        raise RuntimeError(f"Missing Korean/CJK glyph U+{ord(ch):04X}")

def font(size,bold=True,text=""):
    chars=set(CJK.findall(text))
    if chars:
        for ch in chars:check_character(bold,ch)
        return korean_font(size,bold)
    env=os.environ.get("KPOP_FONT_BOLD" if bold else "KPOP_FONT_REGULAR")
    filename="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(env or filename,size)

def wrap(draw,text,f,width):
    lines=[]
    for paragraph in str(text).splitlines() or [""]:
        line=""
        for word in paragraph.split():
            test=(line+" "+word).strip()
            if draw.textlength(test,font=f)<=width:
                line=test
            else:
                if line: lines.append(line)
                line=""
                for ch in word:
                    if line and draw.textlength(line+ch,font=f)>width:
                        lines.append(line);line=""
                    line+=ch
        lines.append(line)
    return lines

def centered(draw,text,y,size,color=None,width=880,max_lines=4,theme=None):
    t=theme or DEFAULT_THEME
    color=color or t["text"]
    for sz in range(size,23,-2):
        f=font(sz,text=text)
        lines=wrap(draw,text,f,width)
        if len(lines)<=max_lines:break
    for line in lines:
        draw.text((W//2,y),line,font=f,fill=color,anchor="mt",stroke_width=1,stroke_fill=t["background"])
        y+=int(sz*1.25)
    return y

def concept_phrase(m):
    c=m["concept"]
    if c=="gender swap":
        from age_style import age_years
        youth=bool(m.get("birth_date")) and age_years(m)<18
        return ("a girl" if m["gender"]=="male" else "a boy") if youth else ("a woman" if m["gender"]=="male" else "a man")
    if c=="royalty":return "a king" if m["gender"]=="male" else "a queen"
    if c.startswith("politician"):return "a fictional politician"
    if c=="student":
        from age_style import age_years
        return "a student" if m.get("birth_date") and age_years(m)<18 else "a university student"
    return ("an " if c[0].lower() in "aeiou" else "a ")+c

def episode_title(m):
    name=display_name(m)
    group=english_label(m["group_name"])
    question="What if "+name+" were "+concept_phrase(m)+"?"
    title=question+" : "+group+" "+name+" + Profile"
    if len(title)<=100:return title
    # Preserve the hook and profile suffix even for unusually long names.
    title=question+" : "+group+" + Profile"
    if len(title)<=100:return title
    return question[:88].rstrip()+" + Profile"

def english_label(value):
    # Use the existing romanized label, never append a Korean alias.
    value=re.sub(r"\([^()]*\)|\[[^\[\]]*\]",lambda x: "" if CJK.search(x[0]) else x[0],str(value))
    value=CJK.sub("",value)
    value=re.sub(r"\s+"," ",value).strip(" /=-,;()[]")
    if not value:raise ValueError("Missing English stage/group label")
    return value

def display_name(m):
    return english_label(m["idol"])

def face_box(pic):
    """Find the largest central portrait face; no identity recognition."""
    try:
        import cv2
        import numpy as np
        gray=cv2.cvtColor(np.asarray(pic.convert("RGB")),cv2.COLOR_RGB2GRAY)
        detector=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
        faces=detector.detectMultiScale(cv2.equalizeHist(gray),scaleFactor=1.08,minNeighbors=5,minSize=(70,70))
        candidates=[tuple(map(int,b)) for b in faces if b[1]+b[3]/2<H*.68]
        if candidates:return max(candidates,key=lambda b:b[2]*b[3]/(1+abs(b[0]+b[2]/2-W/2)/W))
    except (ImportError,RuntimeError,ValueError):pass
    # Composition fallback for the upper-third portrait prompt; never blur the image.
    return (W//2-110,int(H*.34)-110,220,220)

def question_overlay(draw,pic,theme,box=None):
    x,y,w,h=box or face_box(pic)
    size=max(100,min(250,round(h*.88)))
    draw.text((x+w/2,y+h/2),"?",font=font(size),anchor="mm",fill=theme["highlight"],stroke_width=max(4,round(size*.045)),stroke_fill=theme["background"])

def cover(m,pic,theme=None):
    t=theme or theme_for(m)
    canvas=pic.copy().convert("RGB")
    d=ImageDraw.Draw(canvas,"RGBA")
    def block(text,size,width,max_lines):
        for sz in range(size,23,-2):
            f=font(sz,text=text); lines=wrap(d,text,f,width)
            if len(lines)<=max_lines:return f,lines,int(sz*1.15)
        return f,lines,int(sz*1.15)
    def draw_block(spec,y,color):
        f,lines,step=spec
        for line in lines:
            d.text((W//2,y),line,font=f,fill=color,anchor="mt",stroke_width=1,stroke_fill=t["background"])
            y+=step
        return y
    g=block(english_label(m["group_name"]),94,950,1)
    n=block(display_name(m),90,950,2)
    top=58
    x,fy,fw,fh=face_box(pic)
    if fy<top+48+g[2]*len(g[1])+n[2]*len(n[1])+24:
        g=block(english_label(m["group_name"]),68,950,1)
        n=block(display_name(m),68,950,1)
    top_end=top+36+g[2]*len(g[1])+n[2]*len(n[1])+6
    shift=max(0,top_end+24-fy)
    if shift:
        canvas.paste(t["background"],(0,0,W,shift))
        canvas.paste(pic,(0,shift))
    d.text((48,12),"AI FAN ART",font=font(28),fill=t["text"],stroke_width=2,stroke_fill=t["background"])
    d.rounded_rectangle((38,top,1042,top_end),radius=36,fill=rgba(t["card"],150))
    y=draw_block(g,top+16,t["accent"])
    draw_block(n,y+8,t["text"])
    question_overlay(d,pic,t,(x,fy+shift,fw,fh))
    q=block("What if "+display_name(m)+" were "+concept_phrase(m)+"?",100,940,3)
    p=block("+ IDOL PROFILE",58,940,1)
    bottom=1680; top=bottom-(q[2]*len(q[1])+p[2]+76)
    d.rounded_rectangle((38,top,1042,bottom),radius=42,fill=rgba(t["card"],150))
    y=draw_block(q,top+30,t["text"])
    draw_block(p,y+12,t["accent"])
    return canvas

def profile_pages(m):
    probe=ImageDraw.Draw(Image.new("RGB",(W,H)))
    facts=["Group: "+english_label(m["group_name"]),"Name: "+display_name(m),"Born: "+m["birth_date"]]
    from profile_facts import usable
    facts.extend("• "+x for x in m["features"] if usable(x) and not CJK.search(x))
    lines=[]
    for item in facts:lines.extend(wrap(probe,item,font(44,False,item),890))
    return ["\n".join(lines[i:i+8]) for i in range(0,len(lines),8)]

def profile_frame(pic,full_text,visible,page,total,theme=None):
    t=theme or DEFAULT_THEME
    im=Image.new("RGB",(W,H),t["background"])
    # Full portrait fits without cropping; blurred backdrop fills the sides.
    top=pic.resize((W,H)).crop((0,0,W,980)).filter(ImageFilter.GaussianBlur(40))
    im.paste(top,(0,0))
    portrait=ImageOps.contain(pic,(W,1040),Image.Resampling.LANCZOS)
    im.paste(portrait,((W-portrait.width)//2,0))
    d=ImageDraw.Draw(im)
    d.rectangle((0,1030,W,H),fill=t["background"])
    d.text((88,1070),"IDOL PROFILE & FUN FACTS",font=font(43),fill=t["accent"])
    d.text((990,1080),f"{page}/{total}",font=font(30),fill=t["text"],anchor="ra")
    d.text((88,1138),"AI-recreated portrait",font=font(29,False),fill=t["muted"])
    remaining=visible
    for i,line in enumerate(full_text.split("\n")):
        n=max(0,min(len(line),remaining))
        d.text((88,1210+i*65),line[:n],font=font(44,False,line),fill=t["text"])
        remaining-=len(line)+1
    return im

def interstitial(m,number=None,theme=None):
    t=theme or theme_for(m)
    im=Image.new("RGB",(W,H),t["background"])
    d=ImageDraw.Draw(im)
    for radius in (390,420,455):
        d.ellipse((540-radius,960-radius,540+radius,960+radius),outline=t["line"],width=4)
    if number is None:
        centered(d,"Let's reimagine "+display_name(m)+" as "+concept_phrase(m)+"!",620,82,max_lines=5,theme=t)
    else:
        d.text((540,950),str(number),font=font(420),fill=t["highlight"],anchor="mm",stroke_width=6,stroke_fill=t["line"])
    centered(d,"FICTIONAL AI TRANSFORMATION",1510,35,t["muted"],max_lines=1,theme=t)
    return im

def revealed(pic,i,theme=None):
    t=theme or DEFAULT_THEME
    im=pic.copy().convert("RGB")
    d=ImageDraw.Draw(im,"RGBA")
    d.rounded_rectangle((50,75,298,247),radius=24,fill=rgba(t["card"],235))
    d.text((174,92),"AI FAN ART",font=font(28),fill=t["text"],anchor="mt")
    d.text((174,143),f"{i}/3",font=font(86),fill=t["highlight"],anchor="mt",stroke_width=2,stroke_fill=t["background"])
    # Keep the download CTA visible throughout each reveal, clear of the face,
    # upper watermark and the Shorts/Reels controls near the bottom/right.
    ad=SETTINGS["video"]["endAd"].strip()
    d.rounded_rectangle((50,1390,900,1605),radius=28,fill=rgba(t["card"],235))
    for sz in range(39,23,-2):
        f=font(sz,text=ad);lines=wrap(d,ad,f,790)
        if len(lines)<=3:break
    step=int(sz*1.27)
    y=1390+(215-step*len(lines))//2
    for line in lines:
        d.text((475,y),line,font=f,fill=t["highlight"],anchor="mt",stroke_width=1,stroke_fill=t["background"])
        y+=step
    return im

def end_card(theme=None):
    t=theme or DEFAULT_THEME
    im=Image.new("RGB",(W,H),t["background"])
    d=ImageDraw.Draw(im)
    centered(d,"Which version is your favorite?",560,73,max_lines=3,theme=t)
    centered(d,"1, 2 or 3?",840,110,t["highlight"],theme=t)
    centered(d,"LIKE  •  COMMENT",1080,56,max_lines=2,theme=t)
    centered(d,"SHARE  •  SUBSCRIBE",1170,54,max_lines=2,theme=t)
    centered(d,"Turn on notifications!",1290,49,theme=t)
    ad=SETTINGS["video"]["endAd"].strip()
    d.rounded_rectangle((70,1480,1010,1755),radius=35,fill=t["card"])
    centered(d,ad,1530,44,t["highlight"],width=840,max_lines=4,theme=t)
    return im

def audio(path,duration,events):
    rate=24000
    samples=array("h",[0])*int(math.ceil(duration*rate))
    def tone(at,freq,secs,amp,bell=False):
        start=round(at*rate)
        for j in range(min(round(secs*rate),len(samples)-start)):
            t=j/rate
            envelope=(1-j/(secs*rate))**2
            phase=2*math.pi*freq*t
            signal=math.sin(phase)
            if bell:
                envelope*=min(1,t/.004)
                signal=.80*signal+.15*math.sin(phase*2)+.05*math.sin(phase*3)
            value=int(amp*envelope*signal)
            samples[start+j]=max(-32767,min(32767,samples[start+j]+value))
    for at,kind in events:
        if kind=="chime":
            # Bright ascending C5-E5-G5 bell, with a short overlapping tail.
            for offset,freq in ((0,523.251),(0.095,659.255),(0.190,783.991)):
                tone(at+offset,freq,.28,5500,True)
        else:
            freq,secs,amp={"key":(840,0.035,1100),"count":(530,0.16,4200)}[kind]
            tone(at,freq,secs,amp)
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(samples.tobytes())

def cover_source(episode,photo):
    clean=photo.copy()
    strip=episode/".cover-top.png"
    if strip.is_file():
        with Image.open(strip) as edge:
            clean.paste(edge,(0,0))
    return clean

def render(episode):
    m=json.loads((episode/"metadata.json").read_text())
    for field in ("group_name","idol","gender","birth_date","concept","features"):
        if not m.get(field):raise ValueError("Metadata missing "+field)
    images=[]
    for i in range(4):
        with Image.open(episode/f"image{i}.webp") as pic:
            if pic.size!=(W,H):raise ValueError("Expected 1080x1920 image "+str(i))
            images.append(pic.convert("RGB"))
    v=SETTINGS["video"]
    theme=theme_for(m)
    print("Color theme:",theme["name"])
    first=cover(m,cover_source(episode,images[1]),theme); first.save(episode/"thumbnail.jpg",quality=92,optimize=True)
    if (episode/"thumbnail.jpg").stat().st_size>2_000_000:
        first.save(episode/"thumbnail.jpg",quality=80,optimize=True)
    if not shutil.which("ffmpeg"):raise RuntimeError("FFmpeg is required")
    with tempfile.TemporaryDirectory(prefix="kpop-render-") as td:
        tmp=Path(td); rows=[];elapsed=0.0;events=[]
        def add(img,dur,sound=None):
            nonlocal elapsed
            p=tmp/f"{len(rows):05}.jpg";img.save(p,quality=89)
            if sound:events.append((elapsed,sound))
            rows.append((p,dur));elapsed+=dur
        add(first,v["firstFrameSeconds"],"chime")
        pages=profile_pages(m)
        cps=v["profileCharsPerSecond"]
        # The profile photo first appears here; pagination retains the same photo.
        if pages:events.append((elapsed,"chime"))
        for n,page in enumerate(pages,1):
            # Batch 2 characters per tick to limit temporary files.
            for end in range(2,len(page)+2,2):
                count=min(end,len(page))
                add(profile_frame(images[0],page,count,n,len(pages),theme),2/cps,"key")
            add(profile_frame(images[0],page,len(page),n,len(pages),theme),v["profileHoldSeconds"])
        add(interstitial(m,theme=theme),v["transitionSeconds"])
        for n in (3,2,1):add(interstitial(m,n,theme),v["countdownSeconds"]/3,"count")
        for i in (1,2,3):add(revealed(images[i],i,theme),v["revealSecondsEach"],"chime")
        add(end_card(theme),v["endSeconds"])
        timeline=tmp/"frames.txt"
        timeline.write_text("ffconcat version 1.0\n"+"".join(f"file '{p.name}'\nduration {d:.8f}\n" for p,d in rows)+f"file '{rows[-1][0].name}'\n")
        audio(tmp/"sound.wav",elapsed,events)
        dest=episode/"short.tmp.mp4"
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(timeline),"-i",str(tmp/"sound.wav"),"-vf",f"fps={v['fps']},format=yuv420p","-c:v","libx264","-preset","veryfast","-crf","21","-threads","2","-c:a","aac","-b:a","96k","-t",f"{elapsed:.3f}","-movflags","+faststart",str(dest)],check=True)
        dest.replace(episode/"short.mp4")
    print("Rendered",episode/"short.mp4",f"{elapsed:.2f} seconds; thumbnail from opening frame.")
    return elapsed

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("episode",type=Path)
    render(p.parse_args().episode)
