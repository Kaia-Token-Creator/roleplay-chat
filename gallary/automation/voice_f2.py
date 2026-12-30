"""Use the existing Supertonic 3 installation without fetching models or calling an API."""
import json
from pathlib import Path
import sys
import wave

def main():
    import numpy as np
    from supertonic import TTS
    folder=Path.home()/".cache"/"eolma-tts-v1"/"model"
    engine=TTS(model="supertonic-3",model_dir=folder,auto_download=False,
               intra_op_num_threads=2,inter_op_num_threads=1)
    style=engine.get_voice_style(voice_name="F2")
    np.random.seed(143)
    for i,text in enumerate(json.load(sys.stdin)):
        audio,_=engine.synthesize(text,voice_style=style,lang="en",total_steps=7,speed=1.0)
        data=np.asarray(audio).reshape(-1)
        if not np.isfinite(data).all():raise ValueError("Invalid audio")
        with wave.open(f"speech-{i}.wav","wb") as output:
            output.setparams((1,2,engine.sample_rate,0,"NONE",""))
            output.writeframes((np.clip(data,-1,1)*32767).astype("<i2").tobytes())

if __name__=="__main__":main()
