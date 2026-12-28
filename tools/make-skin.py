#!/usr/bin/env python3
"""Draw assets/padlink/nes.png: the phone's NES skin, the zones of assets/padlink/nes.json made visible.

  python tools/make-skin.py          needs: pip install pillow

A dark slab with the NES red, the stick on the left like the unit's own pad, the two round
buttons right, SELECT and START in the middle. Zone rectangles are not drawn - the phone can
outline them itself. Keep the PNG small: it rides to the phone over a hotspot."""
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "padlink", "nes.png")
W, H = 960, 480

BASE = (22, 19, 18)
SLAB = (37, 32, 29)
RIM = (74, 58, 50)
INK = (110, 92, 80)
RED = (140, 31, 20)
RED2 = (92, 20, 13)


def main():
    im = Image.new("RGB", (W, H), BASE)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([16, 52, 944, 452], 34, fill=SLAB, outline=RIM, width=3)
    d.rectangle([16, 128, 944, 136], fill=RED2)               # the two NES stripes, quiet
    d.rectangle([16, 148, 944, 152], fill=RED2)

    d.ellipse([45, 145, 235, 335], fill=(28, 24, 22), outline=INK, width=3)   # the stick well
    d.line([140, 170, 140, 310], fill=INK, width=2)
    d.line([55, 240, 225, 240], fill=INK, width=2)
    d.ellipse([104, 204, 176, 276], fill=(56, 46, 41), outline=INK, width=2)
    d.ellipse([118, 218, 162, 262], fill=(107, 83, 70))

    d.rounded_rectangle([375, 392, 485, 448], 12, fill=(30, 26, 24), outline=INK, width=2)
    d.rounded_rectangle([505, 392, 615, 448], 12, fill=RED, outline=(180, 60, 44), width=2)
    d.text((430, 420), "SELECT", fill=(150, 130, 116), anchor="mm")
    d.text((560, 420), "START", fill=(255, 233, 168), anchor="mm")

    d.ellipse([645, 245, 755, 355], fill=(30, 26, 24), outline=INK, width=3)  # B
    d.ellipse([775, 185, 885, 295], fill=RED, outline=(180, 60, 44), width=3)  # A
    d.text((700, 300), "B", fill=(190, 168, 150), anchor="mm")
    d.text((830, 240), "A", fill=(255, 233, 168), anchor="mm")

    d.text((300, 92), "NES", fill=(120, 102, 90))
    im.save(OUT, optimize=True)
    print("%s: %d bytes" % (os.path.relpath(OUT, os.path.join(HERE, "..")), os.path.getsize(OUT)))


if __name__ == "__main__":
    main()
