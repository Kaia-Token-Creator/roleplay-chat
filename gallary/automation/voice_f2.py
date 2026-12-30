"""Isolated batch inference using the runner's existing Supertonic F2 model."""
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.request import urlopen
import wave

REV="1e9799e964ea4c0dad7cde993b65c3c813a7b373"
DIGEST="b14b1da8a018aa4db6ca8cbb927c32590bfc889b49116ea344c56e8351d94279"

def helper():
    # Pin the official inference helper independently of the shared model install.
    import importlib.util
    folder=Path.home()/".cache"/"kpop-voice"
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=folder/("helper_"+REV+".py")
    if not path.exists():
        with urlopen(f"https://raw.githubusercontent.com/supertone-inc/supertonic/{REV}/py/helper.py",timeout=15) as req:
            code=req.read(250000)
        if hashlib.sha256(code).hexdigest()!=DIGEST:raise ValueError("Unexpected inference helper")
        tmp=path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(code)
        tmp.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=DIGEST:raise ValueError("Invalid cached inference helper")
    spec=importlib.util.spec_from_file_location("kpop_supertonic",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    import numpy as np
    model=Path.home()/".cache"/"eolma-tts-v1"/"model"
    lib=helper()
    engine=lib.load_text_to_speech(str(model/"onnx"),use_gpu=False)
    style=lib.load_voice_style([str(model/"voice_styles"/"F2.json")])
    np.random.seed(143)
    for i,line in enumerate(json.load(sys.stdin)):
        audio,duration=engine(line,"en",style,total_step=7,speed=1.0)
        data=audio.reshape(-1)[:int(engine.sample_rate*float(duration.reshape(-1)[0]))]
        if not np.isfinite(data).all():raise ValueError("Invalid samples")
        with wave.open(f"speech-{i}.wav","wb") as output:
            output.setparams((1,2,engine.sample_rate,0,"NONE",""))
            output.writeframes((np.clip(data,-1,1)*32767).astype("<i2").tobytes())

if __name__=="__main__":main()
