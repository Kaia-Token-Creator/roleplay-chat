"""Local English narration for KPOP Shorts. Only speech is processed, never the picture."""
import array
import json
import shutil
import os
from pathlib import Path
import subprocess
import wave

RATE=24000
PITCH=2**(2/12)
SPEED=1.12

def cues(name,role,v):
    # Pronunciation hints affect only the voice.
    spoken={"wonhee":"Won Hee","oa":"Oh Ah","yunah":"Yoo Nah","wooyoung":"Woo Young",
            "minju":"Min Joo","moka":"Moe Kah","iroha":"Ee Ro Ha"}.get(name.lower(),name)
    first=v["firstFrameSeconds"]+v["countdownSeconds"]
    step=v["revealSecondsEach"]
    end=first+3*step
    return [
        (.22,first-.12,f"Let's reimagine {spoken} as {role}!",f"{spoken} as {role}?"),
        *[(first+i*step+.37,first+(i+1)*step-.16,word,None)
          for i,word in enumerate(("One!","Two!","And three!"))],
        (end+.08,end+v["endSeconds"]-.16,"Which one's your favorite? Download the photos from the link in our profile!",
         "Which one's your favorite? Photos are linked in our profile!"),
    ]

def read_pcm(path):
    with wave.open(str(path),"rb") as w:
        if (w.getframerate(),w.getsampwidth(),w.getnchannels())!=(RATE,2,1):
            raise ValueError("Expected 24 kHz mono PCM")
        return array.array("h",w.readframes(w.getnframes()))

def process(path,filters):
    raw=subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(path),"-af",filters,
        "-ar",str(RATE),"-ac","1","-f","s16le","pipe:1"],check=True,timeout=18,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout
    return array.array("h",raw)

def prepare(path,seconds):
    # Raise pitch by two semitones. Preserve internal pauses and trim only edge silence.
    pcm=process(path,f"aresample={RATE},asetrate={round(RATE*PITCH)},aresample={RATE},highpass=f=85")
    peak=max(map(abs,pcm),default=0)
    if peak<120:raise ValueError("Silent voice")
    threshold=max(24,peak//180)
    start=next(i for i,x in enumerate(pcm) if abs(x)>=threshold)
    tail=next(i for i,x in enumerate(reversed(pcm)) if abs(x)>=threshold)
    pcm=pcm[max(0,start-720):min(len(pcm),len(pcm)-tail+1440)]
    if len(pcm)<RATE*.1:raise ValueError("Voice too short")
    speed=max(SPEED/PITCH,len(pcm)/RATE/max(.1,seconds-.10))
    if speed*PITCH>1.32:return None
    trimmed=path.with_suffix(".trimmed.wav")
    save_pcm(trimmed,pcm)
    filters=f"atempo={speed:.6f},loudnorm=I=-17:TP=-2:LRA=7,aresample={RATE}"
    pcm=process(trimmed,filters)
    if len(pcm)>round(seconds*RATE):return None
    # Very short words may not fill the loudness meter's integration window.
    peak=max(map(abs,pcm),default=0)
    if peak<1000:
        pcm=process(trimmed,f"atempo={speed:.6f}")
        peak=max(map(abs,pcm),default=0)
    if peak<100:raise ValueError("Silent voice processing result")
    gain=min(24500/peak,max(1,15500/peak))
    return array.array("h",(round(x*gain) for x in pcm))

def save_pcm(path,pcm):
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,RATE,0,"NONE","not compressed"))
        w.writeframes(pcm.tobytes())

def mix(fx,output,lines,synth):
    track=read_pcm(fx)
    previous=0
    for i,(start,stop,line,short) in enumerate(lines):
        if not previous<=start<stop<=len(track)/RATE:raise ValueError("Voice cue outside timeline")
        previous=stop
        path=output.with_name(f"line-{i}.wav")
        for phrase in (line,short):
            if not phrase:break
            synth(phrase,path)
            pcm=prepare(path,stop-start)
            if pcm is not None:break
        if pcm is None:raise ValueError(f"Voice cue {i} too long")
        pos=round(start*RATE)
        for j,x in enumerate(pcm):
            fade=min(1,(j+1)/120,(len(pcm)-j)/240)
            track[pos+j]=round(track[pos+j]*(1-.58*fade)+x*fade)
        print("VOICE cue",i,round(start,2),round(start+len(pcm)/RATE,3),phrase,flush=True)
    save_pcm(output,track)
    print("VOICE peak",max(map(abs,track)),"duration",round(len(track)/RATE,3),flush=True)

def f2_speech(lines,folder):
    python=Path.home()/".cache"/"eolma-tts-v1"/"venv"/"bin"/"python"
    phrases=list(dict.fromkeys(text for _,_,line,short in lines for text in (line,short) if text))
    subprocess.run([str(python),"-I",str(Path(__file__).resolve().with_name("voice_f2.py"))],
        cwd=folder,timeout=75,check=True,text=True,input=json.dumps(phrases),
        env={k:v for k,v in os.environ.items() if k in ("HOME","PATH","LANG","LD_LIBRARY_PATH")})
    def fetch(text,path):
        shutil.copyfile(folder/f"speech-{phrases.index(text)}.wav",path)
    return fetch

def add_voice(fx,name,role,video):
    # Never lose a scheduled slot or original chimes to an unavailable voice.
    try:
        output=fx.with_name("narrated.wav")
        lines=cues(name,role,video)
        if os.environ.get("KPOP_ENGLISH_VOICE")=="1":
            try:
                mix(fx,output,lines,f2_speech(lines,fx.parent))
                output.replace(fx)
                print("VOICE English F2 ready",flush=True)
                return True
            except (OSError,RuntimeError,ValueError,EOFError,subprocess.SubprocessError,wave.Error,OverflowError) as exc:
                print("::warning::F2 unavailable, using local SLT",type(exc).__name__,flush=True)
        mix(fx,output,lines,synth)
        output.replace(fx)
        return True
    except (OSError,RuntimeError,ValueError,EOFError,subprocess.SubprocessError,wave.Error,OverflowError) as exc:
        print("::warning::KPOP English voice unavailable, preserved effects:",type(exc).__name__,str(exc)[:180],flush=True)
        return False

def synth(phrase,path):
    # ffmpeg's CMU US SLT female voice runs entirely locally.
    path.with_suffix(".txt").write_text(phrase,encoding="utf-8")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-f","lavfi","-i",
                    f"flite=textfile={path.stem}.txt:voice=slt",path.name],
                   cwd=path.parent,timeout=12,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
