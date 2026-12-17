"""Apply the supplied transparent brand logo after AI image generation."""
from pathlib import Path
from PIL import Image

def apply_watermark(pic, settings, root):
    pic = pic.convert("RGBA")
    with Image.open(Path(root) / settings["asset"]) as source:
        mark = source.convert("RGBA")
    w = max(1, round(pic.width * settings["widthFraction"]))
    margin = round(pic.width * settings["marginFraction"])
    top = round(pic.height * settings["topFraction"]) if "topFraction" in settings else margin
    if settings["position"]=="top_right" and pic.size==(1080,1920):
        from render import face_box
        x,y,fw,fh=face_box(pic)
        # Keep the logo above the face or entirely to its right.
        if x+fw+24>pic.width-margin-w:
            above=int((y-24-top)*mark.width/mark.height)
            right=pic.width-margin-x-fw-24
            w=min(w,max(above,right))
            if w<120:return pic.convert("RGB")
    h = max(1, round(mark.height * w / mark.width))
    mark = mark.resize((w,h), Image.Resampling.LANCZOS)
    opacity = settings["opacity"]
    mark.putalpha(mark.getchannel("A").point(lambda v: round(v*opacity)))
    positions={"top_right":(pic.width-w-margin,top),"bottom_left":(margin,pic.height-h-margin)}
    pic.alpha_composite(mark, positions[settings["position"]])
    return pic.convert("RGB")
