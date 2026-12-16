"""Apply the supplied transparent brand logo after AI image generation."""
from pathlib import Path
from PIL import Image

def apply_watermark(pic, settings, root):
    pic = pic.convert("RGBA")
    with Image.open(Path(root) / settings["asset"]) as source:
        mark = source.convert("RGBA")
    w = max(1, round(pic.width * settings["widthFraction"]))
    h = max(1, round(mark.height * w / mark.width))
    mark = mark.resize((w,h), Image.Resampling.LANCZOS)
    opacity = settings["opacity"]
    mark.putalpha(mark.getchannel("A").point(lambda v: round(v*opacity)))
    margin = round(pic.width * settings["marginFraction"])
    pic.alpha_composite(mark, (margin,pic.height-h-margin))
    return pic.convert("RGB")
