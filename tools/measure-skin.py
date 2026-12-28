#!/usr/bin/env python3
"""Measure the drawn elements of a PadLink skin art file so nes.json zones land on them.

  python tools/measure-skin.py <art.png>

Prints bounding boxes for the red buttons, the SELECT/START pills and the dpad cross,
and writes a zones-preview PNG next to the input. Needs: pip install pillow."""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def boxes(mask, min_px=400):
    """connected-ish boxes by column split: good enough for a handful of blobs."""
    w, h = mask.size
    px = mask.load()
    seen = set()
    out = []
    for y in range(h):
        for x in range(w):
            if px[x, y] and (x, y) not in seen:
                stack, xs, ys = [(x, y)], [], []
                px[x, y] = 0
                while stack:
                    cx, cy = stack.pop()
                    xs.append(cx); ys.append(cy)
                    seen.add((cx, cy))
                    for nx, ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
                        if 0 <= nx < w and 0 <= ny < h and px[nx, ny] and (nx, ny) not in seen:
                            px[nx, ny] = 0
                            stack.append((nx, ny))
                if len(xs) >= min_px:
                    out.append((min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1))
    return sorted(out)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "assets", "padlink", "NES_PAD.png")
    im = Image.open(src).convert("RGB")
    w, h = im.size
    print("art: %dx%d" % (w, h))
    px = im.load()

    red = Image.new("1", (w, h))
    pills = Image.new("1", (w, h))
    cross = Image.new("1", (w, h))
    for y in range(0, h):
        for x in range(0, w):
            r, g, b = px[x, y][:3]
            red.putpixel((x, y), r > 170 and g < 90 and b < 90)
            dark = r < 70 and g < 70 and b < 70
            if dark and 0.3 * w < x < 0.65 * w and 0.5 * h < y < 0.85 * h:
                pills.putpixel((x, y), True)                      # the two black pills
            if dark and x < 0.32 * w:
                cross.putpixel((x, y), True)                      # the dpad cross area

    print("red blobs:  ", boxes(red))
    print("pills:      ", boxes(pills, 1500))
    print("cross:      ", boxes(cross, 3000))


if __name__ == "__main__":
    main()
