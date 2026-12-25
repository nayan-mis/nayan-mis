#!/usr/bin/env python3
"""Draws the name in heavy letters once, into lettering.png, so the GitHub runner needs no fonts.

    python3 meadow/lettering.py "Nayan" --font /path/to/Inter-Black.otf
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

ap = argparse.ArgumentParser()
ap.add_argument('name')
ap.add_argument('--font', default='/usr/share/fonts/opentype/inter/Inter-Black.otf')
ap.add_argument('--size', type=int, default=240)
a = ap.parse_args()
font = ImageFont.truetype(a.font, a.size)
box = font.getbbox(a.name)
img = Image.new('L', (box[2] - box[0] + 8, box[3] - box[1] + 8), 0)
ImageDraw.Draw(img).text((4 - box[0], 4 - box[1]), a.name, font=font, fill=255)
info = PngImagePlugin.PngInfo()
info.add_text('name', a.name)
out = Path(__file__).resolve().parent / 'lettering.png'
img.save(out, pnginfo=info, optimize=True)
print(f'wrote {out} ({img.width}x{img.height}) for {a.name!r}')
