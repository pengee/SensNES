#!/usr/bin/env python3
"""Turn a finished skin artwork into assets/padlink/nes.png (+ a zone preview to check).

  python tools/fit-skin.py <art.png>

The image is NEVER resized: nes.json coordinates are image pixels and the shipped PNG must be
the exact canvas they were measured on (the phone maps touch through the bitmap it received).
Only the palette shrinks to fit ~200 KB, which rides to the phone over a hotspot; if 16 colors
still busts the budget the script says so and ships as-is rather than skewing the zones.
This script draws the nes.json zones as an outline preview so a human can check the fit."""
import json
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets", "padlink")
BUDGET = 200_000


def main():
    src = sys.argv[1]
    im = Image.open(src).convert("RGB")
    out = os.path.join(ASSETS, "nes.png")

    size = 0
    for nc in (256, 64, 32, 16):
        q = im.convert("P", palette=Image.Palette.ADAPTIVE, colors=nc, dither=Image.Dither.NONE)
        q.save(out, optimize=True)
        size = os.path.getsize(out)
        if size < BUDGET:
            break
    print("nes.png: %dx%d, %d colors -> %d bytes%s" %
          (im.width, im.height, nc, size, "" if size < BUDGET else "  (!! over budget)"))

    man = json.load(open(os.path.join(ASSETS, "nes.json")))
    view = im.convert("RGB")
    d = ImageDraw.Draw(view, "RGBA")
    for z in man["zones"]:
        box = [z["x"], z["y"], z["x"] + z["w"], z["y"] + z["h"]]
        if z["kind"] == "dpad" and z.get("shape") == "cross":
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            arm, arm2 = min(z["w"], z["h"]) / 2, min(z["w"], z["h"]) / 6
            d.rectangle([cx - arm, cy - arm2, cx + arm, cy + arm2], outline=(0, 255, 0, 255), width=4)
            d.rectangle([cx - arm2, cy - arm, cx + arm2, cy + arm], outline=(0, 255, 0, 255), width=4)
        elif z.get("shape") == "circle":
            d.ellipse(box, outline=(0, 255, 0, 255), width=4)
        else:
            d.rounded_rectangle(box, 12, outline=(0, 255, 0, 255), width=4)
        d.text((box[0] + 6, box[1] - 26), z.get("label") or z["kind"], fill=(0, 255, 0, 255))
    prev = os.path.join(os.environ.get("TEMP", "/tmp"), "padlink-zones-preview.png")
    view.save(prev)
    print("preview: " + prev)


if __name__ == "__main__":
    main()
