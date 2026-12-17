"""Create a clearly labelled synthetic fixture; never real-person imagery or paid requests."""
import json
import sys
from pathlib import Path
from PIL import Image,ImageDraw
from render import render,font,W,H

def main():
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    m={"id":"private-technical-fixture","idol":"Sample Star","group_name":"FICTIONAL TEST GROUP","gender":"male","birth_date":"2000-01-01","concept":"knight","title":"PRIVATE TECHNICAL TEST — K-POP WHAT IF (not for publication)","features":["Synthetic software test only.","No actual idol or AI image generation."],"tags":["technical test"],"rights_reference":"Original procedural shapes created by the test script","distribution_approved":True}
    (out/"metadata.json").write_text(json.dumps(m))
    for i in range(4):
        im=Image.new("RGB",(W,H),("#2c2447","#3d284f","#35465a","#4c354b")[i])
        d=ImageDraw.Draw(im)
        d.ellipse((340,330,740,730),fill="#e2b8d8")
        d.rounded_rectangle((250,720,830,1420),radius=120,fill="#786ca0")
        d.text((540,1520),"TECHNICAL FIXTURE",font=font(53),anchor="mm",fill="#ffffff")
        d.text((540,1600),f"TEST PANEL {i}",font=font(37),anchor="mm",fill="#ffffff")
        im.save(out/f"image{i}.webp")
    render(out)
if __name__=="__main__":main()
