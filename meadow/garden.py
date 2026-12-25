"""The painted look: soft, smooth pieces that sit under the flower field painting.

Everything is drawn at twice its size and scaled down, so edges are smooth, in the painting's own
golden-hour colours. Three kinds of picture, each its own link in the README:

- buttons: a cream pill with an icon and a label, a soft shine passing over it
- "My year in flowers": your last year as a timeline of flowers, one per day with a contribution,
  taller on busier days; a warm light sweeps across it from January to today
- project cards: one card each, with a small moving illustration of what the project does
"""
from __future__ import annotations

import datetime as dt
import math
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

TAU = 2 * math.pi
HERE = Path(__file__).resolve().parent
FONTS = HERE / 'fonts'
S = 4  # drawing scale: drawn at 4x, saved at 2x for sharp screens
OUT = 2

INK = (58, 42, 30)
INK_SOFT = (122, 92, 70)
CREAM = (255, 248, 236)
SKY = [(168, 197, 222), (214, 214, 224), (246, 214, 178), (255, 205, 140)]
FIELD = [(150, 182, 80), (112, 152, 60), (78, 118, 44)]
MONTH = {  # petals, heart: the flowers in the painting
    1: ((255, 250, 240), (247, 200, 70)), 2: ((246, 160, 190), (255, 226, 120)),
    3: ((200, 170, 235), (255, 226, 120)), 4: ((255, 214, 226), (247, 200, 70)),
    5: ((250, 214, 70), (196, 120, 30)), 6: ((242, 150, 40), (255, 222, 140)),
    7: ((232, 72, 47), (40, 26, 20)), 8: ((236, 120, 190), (255, 226, 120)),
    9: ((170, 140, 230), (255, 236, 160)), 10: ((246, 170, 50), (110, 60, 20)),
    11: ((226, 104, 96), (255, 214, 120)), 12: ((236, 64, 70), (255, 214, 90)),
}


def font(weight, size):
    name = {'bold': 'Inter-Bold.otf', 'semi': 'Inter-SemiBold.otf', 'regular': 'Inter-Regular.otf'}[weight]
    return ImageFont.truetype(str(FONTS / name), size * S)


def lerp(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def ramp(cols, t):
    t = min(max(t, 0.0), 1.0) * (len(cols) - 1)
    i = min(int(t), len(cols) - 2)
    return lerp(cols[i], cols[i + 1], t - i)


def wave(u, n=1, p=0.0):
    return math.sin(TAU * (n * u + p))


def vgrad(w, h, cols):
    col = Image.new('RGB', (1, h))
    for y in range(h):
        col.putpixel((0, y), ramp(cols, y / max(1, h - 1)))
    return col.resize((w, h))


def rounded_mask(w, h, r):
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    return m


def finish(img, w, h, out=OUT):
    """Scale the supersampled RGBA picture down to its real size."""
    return img.resize((round(w * out), round(h * out)), Image.Resampling.LANCZOS)


def flower(d, x, y, r, petals, col, heart, spin=0.0, glow=0.0):
    col = lerp(col, (255, 255, 255), glow * 0.35)
    for k in range(petals):
        a = spin + k * TAU / petals
        px, py = x + math.cos(a) * r * 0.62, y + math.sin(a) * r * 0.62
        pr = r * 0.48
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=col)
    hr = r * 0.34
    d.ellipse([x - hr, y - hr, x + hr, y + hr], fill=heart)


# ---------------------------------------------------------------------------------------------
# Buttons

ICON_DRAW = {}


def _icon_x(d, x, y, s, col):
    w = max(2, int(s * 0.16))
    d.line([x - s / 2, y - s / 2, x + s / 2, y + s / 2], fill=col, width=w)
    d.line([x - s / 2, y + s / 2, x + s / 2, y - s / 2], fill=col, width=w)


def _icon_linkedin(d, x, y, s, col):
    d.rounded_rectangle([x - s / 2, y - s / 2, x + s / 2, y + s / 2], s * 0.18, fill=(10, 102, 194))
    f = ImageFont.truetype(str(FONTS / 'Inter-Bold.otf'), int(s * 0.62))
    d.text((x, y + s * 0.04), 'in', font=f, fill=(255, 255, 255), anchor='mm')


def _icon_flower(d, x, y, s, col):
    flower(d, x, y, s * 0.55, 6, (236, 64, 70), (255, 214, 90))


ICON_DRAW.update(x=_icon_x, linkedin=_icon_linkedin, website=_icon_flower, github=_icon_x)
BUTTON_FRAMES = 30  # 2 s at 15 fps


class Button:
    def __init__(self, kind, label):
        self.kind, self.label = kind, label
        self.f = font('semi', 22)
        tw = ImageDraw.Draw(Image.new('L', (1, 1))).textlength(label, font=self.f) / S
        self.h = 52
        self.w = int(20 + 24 + 12 + tw + 24)

    def draw(self, i):
        w, h = self.w * S, self.h * S
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        body = vgrad(w, h, [(255, 250, 238), (255, 230, 196)]).convert('RGBA')
        # a soft shine passes over once a loop
        shine = Image.new('L', (w, h), 0)
        p = (i / BUTTON_FRAMES) * (w + h * 3) - h * 1.5
        ImageDraw.Draw(shine).polygon([(p, 0), (p + h * 0.6, 0), (p + h * 0.2, h), (p - h * 0.4, h)], fill=110)
        shine = shine.filter(ImageFilter.GaussianBlur(6 * S))
        body = Image.composite(Image.new('RGBA', (w, h), (255, 255, 255, 255)), body, shine)
        mask = rounded_mask(w, h, h // 2)
        img.paste(body, (0, 0), mask)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([S, S, w - 1 - S, h - 1 - S], h // 2, outline=(214, 160, 110), width=2 * S)
        ICON_DRAW[self.kind](d, (20 + 12) * S, h / 2, 20 * S, INK)
        d.text(((20 + 24 + 12) * S, h / 2), self.label, font=self.f, fill=INK, anchor='lm')
        return finish(img, self.w, self.h)


# ---------------------------------------------------------------------------------------------
# My year in flowers

YEAR_FRAMES = 90  # 6 s at 15 fps


class Year:
    def __init__(self, cal, W=900, H=300):
        self.W, self.H = W, H
        days = cal['days']
        self.total = cal['total']
        self.n = len(days)
        counts = sorted(d['count'] for d in days if d['count'])
        rank = lambda c: sum(1 for x in counts if x <= c) / len(counts)
        self.x0, self.x1 = 56, W - 56
        self.ground = 218
        self.flowers = []
        for i, d in enumerate(days):
            if not d['count']:
                continue
            r = rank(d['count'])
            m = int(d['date'][5:7])
            col, heart = MONTH[m]
            self.flowers.append({
                'x': self.x0 + (self.x1 - self.x0) * i / max(1, self.n - 1), 'i': i,
                'h': 26 + 70 * r, 'r': 5 + 9 * r, 'col': col, 'heart': heart,
                'petals': 5 + (i % 3), 'row': i % 2, 'phase': (i * 0.137) % 1,
            })
        self.flowers.sort(key=lambda f: f['row'])
        start = dt.date.fromisoformat(days[0]['date'])
        self.months = []
        for i, d in enumerate(days):
            day = dt.date.fromisoformat(d['date'])
            if day.day == 1:
                self.months.append((self.x0 + (self.x1 - self.x0) * i / max(1, self.n - 1), day.strftime('%b')))
        self.title = font('bold', 26)
        self.sub = font('regular', 16)
        self.tick = font('semi', 12)
        self.base = self._base()

    def _base(self):
        W, H = self.W * S, self.H * S
        img = vgrad(W, H, SKY).convert('RGBA')
        d = ImageDraw.Draw(img)
        sun = Image.new('L', (W, H), 0)
        ImageDraw.Draw(sun).ellipse([W * 0.78 - 90 * S, 120 * S - 90 * S, W * 0.78 + 90 * S, 120 * S + 90 * S], fill=200)
        img = Image.composite(Image.new('RGBA', (W, H), (255, 236, 190, 255)), img, sun.filter(ImageFilter.GaussianBlur(40 * S)))
        d = ImageDraw.Draw(img)
        for base, amp, col in ((168, 14, (196, 176, 150)), (186, 10, (160, 170, 110))):
            pts = [(x * S, (base - amp * math.sin(x / 120 + base) - amp * 0.4 * math.sin(x / 43)) * S)
                   for x in range(0, self.W + 1, 6)]
            d.polygon(pts + [(W, H), (0, H)], fill=col)
        field = vgrad(W, H - (self.ground - 14) * S, FIELD).convert('RGBA')
        img.paste(field, (0, (self.ground - 14) * S))
        d = ImageDraw.Draw(img)
        d.text((28 * S, 22 * S), 'My year in flowers', font=self.title, fill=INK)
        d.text((28 * S, 58 * S), f"{self.total:,} contributions in the last year  ·  one flower for every day I built something",
               font=self.sub, fill=INK_SOFT)
        for x, name in self.months:
            d.text((x * S, (self.H - 22) * S), name, font=self.tick, fill=(245, 236, 210), anchor='mm')
        return img

    def draw(self, i):
        u = i / YEAR_FRAMES
        W, H = self.W * S, self.H * S
        img = self.base.copy()
        d = ImageDraw.Draw(img)
        # the year's light: a warm glow sweeps from the first day to today
        sweep = self.x0 - 80 + (self.x1 - self.x0 + 160) * ((u * 1.0) % 1.0)
        d = ImageDraw.Draw(img)
        for f in self.flowers:
            near = max(0.0, 1 - abs(f['x'] - sweep) / 60)
            gy = self.ground + (10 if f['row'] else 0)
            sway = 4 * wave(u, 2, f['phase'] - f['x'] / 900) + 2 * wave(u, 5, f['phase'])
            h = f['h'] * (1 + 0.12 * near)
            tx, ty = f['x'] + sway, gy - h
            mx, my = f['x'] + sway * 0.4, gy - h * 0.5
            pts = [(f['x'] * S, gy * S), (mx * S, my * S), (tx * S, ty * S)]
            d.line(pts, fill=(70, 110, 40), width=max(2, int(1.6 * S)), joint='curve')
            d.ellipse([(mx - 5) * S, (my - 2) * S, (mx + 1) * S, (my + 2) * S], fill=(96, 140, 52))
            flower(d, tx * S, ty * S, f['r'] * (1 + 0.25 * near) * S, f['petals'], f['col'], f['heart'],
                   spin=u * TAU * 0.25 + f['phase'] * TAU, glow=near)
        for k in range(9):  # drifting petals
            p = (u + k / 9) % 1.0
            x = (k * 113 % self.W) + p * 160 - 60
            y = 90 + 120 * p + 10 * wave(u, 2, k * 0.3)
            if 0 < x < self.W:
                col = MONTH[(k % 12) + 1][0]
                d.ellipse([(x - 3) * S, (y - 2) * S, (x + 3) * S, (y + 2) * S], fill=col)
        for k, (cx, cy) in enumerate(((0.3, 0.42), (0.62, 0.36))):  # butterflies
            x = self.W * cx + 60 * wave(u, 1, k * 0.5)
            y = self.H * cy + 18 * wave(u, 2, k * 0.2)
            o = abs(wave(u, 12 + k * 2))
            col = ((255, 236, 150), (255, 190, 220))[k]
            for side in (-1, 1):
                d.ellipse([(x + side * 7 * o - 5) * S, (y - 6) * S, (x + side * 7 * o + 5) * S, (y + 2) * S], fill=col)
                d.ellipse([(x + side * 5 * o - 3) * S, (y) * S, (x + side * 5 * o + 3) * S, (y + 6) * S], fill=col)
            d.line([x * S, (y - 5) * S, x * S, (y + 5) * S], fill=INK, width=S * 2)
        out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        out.paste(img, (0, 0), rounded_mask(W, H, 22 * S))
        return finish(out, self.W, self.H, out=1.5)


# ---------------------------------------------------------------------------------------------
# Project cards

CARD_FRAMES = 60  # 4 s at 15 fps
CARD_W, CARD_H, ART_H = 440, 260, 150
ART_SKY = {'bouncer': [(255, 226, 190), (246, 178, 130)], 'mail': [(214, 232, 246), (176, 206, 236)],
           'void': [(64, 52, 100), (20, 16, 36)], 'stack': [(246, 236, 214), (232, 206, 160)]}


class Card:
    def __init__(self, project):
        self.p = project
        self.title = font('bold', 24)
        self.body = font('regular', 15)
        self.pill = font('semi', 13)

    def draw(self, i):
        u = i / CARD_FRAMES
        W, H = CARD_W * S, CARD_H * S
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        card = Image.new('RGBA', (W, H), CREAM + (255,))
        art = vgrad(W, ART_H * S, ART_SKY[self.p['art']]).convert('RGBA')
        card.paste(art, (0, 0))
        d = ImageDraw.Draw(card)
        getattr(self, '_' + self.p['art'])(d, u)
        d.text((22 * S, (ART_H + 16) * S), self.p['name'], font=self.title, fill=INK)
        d.text((22 * S, (ART_H + 50) * S), ' '.join(self.p['about']), font=self.body, fill=INK_SOFT)
        label = 'Open the repo  →'
        tw = d.textlength(label, font=self.pill) / S
        x, y = 22, CARD_H - 38
        d.rounded_rectangle([x * S, y * S, (x + tw + 24) * S, (y + 26) * S], 13 * S, fill=(255, 226, 190))
        d.text(((x + 12) * S, (y + 13) * S), label, font=self.pill, fill=INK, anchor='lm')
        img.paste(card, (0, 0), rounded_mask(W, H, 20 * S))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([S, S, W - 1 - S, H - 1 - S], 20 * S, outline=(226, 200, 166), width=2 * S)
        return finish(img, CARD_W, CARD_H)

    # Each illustration lives in the top 150 px of the card.
    def _ground(self, d, col=(150, 182, 80)):
        d.rectangle([0, 118 * S, CARD_W * S, ART_H * S], fill=col)

    def _bouncer(self, d, u):
        self._ground(d)
        gx = 250
        for x in (gx, gx + 40):
            d.rounded_rectangle([(x - 4) * S, 64 * S, (x + 4) * S, 120 * S], 3 * S, fill=(176, 122, 70))
            d.ellipse([(x - 6) * S, 56 * S, (x + 6) * S, 68 * S], fill=(247, 200, 70))
        d.arc([gx * S, 70 * S, (gx + 40) * S, 100 * S], 0, 180, fill=(214, 50, 70), width=4 * S)
        bx = gx + 60  # the bouncer
        d.rounded_rectangle([bx * S, 70 * S, (bx + 28) * S, 120 * S], 8 * S, fill=(50, 40, 64))
        d.ellipse([(bx + 2) * S, 44 * S, (bx + 26) * S, 70 * S], fill=(232, 182, 124))
        d.rounded_rectangle([(bx + 3) * S, 52 * S, (bx + 25) * S, 58 * S], 2 * S, fill=(30, 24, 30))
        half = (u * 2) % 1.0
        allowed = u < 0.5
        col = (95, 200, 130) if allowed else (232, 90, 90)
        stop = gx - 30
        if half < 0.45:
            x = 20 + (stop - 20) * half / 0.45
        elif allowed:
            x = stop + (half - 0.45) / 0.55 * 230
        else:
            x = stop - (half - 0.45) / 0.55 * 230
            if half < 0.6:
                d.rounded_rectangle([(bx - 24) * S, 86 * S, bx * S, 94 * S], 4 * S, fill=(50, 40, 64))
        hop = abs(math.sin(half * TAU * 4)) * 4
        d.rounded_rectangle([(x - 12) * S, (96 - hop) * S, (x + 12) * S, (118 - hop) * S], 7 * S, fill=col)
        d.ellipse([(x - 2) * S, (102 - hop) * S, (x + 6) * S, (110 - hop) * S], fill=(255, 255, 255))
        d.line([x * S, (96 - hop) * S, x * S, (88 - hop) * S], fill=col, width=3 * S)
        d.ellipse([(x - 3) * S, (84 - hop) * S, (x + 3) * S, (90 - hop) * S], fill=col)
        if 0.42 < half < 0.7:
            mark = '✓' if allowed else '✕'
            f = ImageFont.truetype(str(FONTS / 'Inter-Bold.otf'), 30 * S)
            d.text(((gx + 20) * S, 34 * S), mark, font=f, fill=col, anchor='mm')

    def _mail(self, d, u):
        self._ground(d, (180, 206, 120))
        trays = [(100, (74, 140, 255)), (220, (95, 200, 130)), (340, (255, 170, 60))]
        for tx, col in trays:
            d.rounded_rectangle([(tx - 40) * S, 108 * S, (tx + 40) * S, 126 * S], 6 * S, fill=col)
        for k in range(3):
            t = (u - k / 3) % 1.0
            if t > 0.7:
                continue
            tx, col = trays[(k * 2) % 3]
            if t < 0.3:
                x, y = 220, 10 + t / 0.3 * 40
            else:
                p = (t - 0.3) / 0.4
                x, y = 220 + (tx - 220) * p, 50 + 46 * p
            d.rounded_rectangle([(x - 22) * S, y * S, (x + 22) * S, (y + 28) * S], 4 * S, fill=(255, 252, 244), outline=col, width=2 * S)
            d.line([(x - 22) * S, (y + 2) * S, x * S, (y + 16) * S, (x + 22) * S, (y + 2) * S], fill=col, width=2 * S)

    def _void(self, d, u):
        cx, cy, r = CARD_W / 2, 74, 34
        for k in range(26):
            p = (u + k / 26) % 1.0
            rad = r + 6 + (1 - p) * 120
            a = k * 2.4 + p * 6
            x, y = cx + math.cos(a) * rad, cy + math.sin(a) * rad * 0.5
            s = 1 + 2.5 * (1 - p)
            col = lerp((140, 120, 220), (255, 255, 255), 1 - p)
            d.ellipse([(x - s) * S, (y - s) * S, (x + s) * S, (y + s) * S], fill=col)
        d.ellipse([(cx - r - 4) * S, (cy - r - 4) * S, (cx + r + 4) * S, (cy + r + 4) * S], fill=(126, 108, 214))
        d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=(0, 0, 0))

    def _stack(self, d, u):
        cx = CARD_W / 2
        for k in range(3):
            y = 118 - k * 9
            d.rounded_rectangle([(cx - 60 + k * 3) * S, y * S, (cx + 60 + k * 3) * S, (y + 8) * S], 3 * S,
                                fill=(255, 252, 244), outline=(190, 170, 140), width=S)
        if u < 0.15:
            px, py = cx, -60 + (u / 0.15) * 80
        elif u < 0.75:
            px, py = cx, 20
        else:
            p = (u - 0.75) / 0.25
            px, py = cx + 320 * p * p, 20 - 30 * math.sin(math.pi * p)
        d.rounded_rectangle([(px - 52) * S, py * S, (px + 52) * S, (py + 66) * S], 6 * S, fill=(255, 252, 244),
                            outline=(190, 170, 140), width=S)
        for j in range(4):
            t = max(0.0, min(1.0, (u - 0.15 - j * 0.14) / 0.14)) if u < 0.75 else 1.0
            if t > 0:
                d.line([(px - 38) * S, (py + 14 + j * 12) * S, (px - 38 + 76 * t) * S, (py + 14 + j * 12) * S],
                       fill=(180, 150, 210), width=3 * S)
        if 0.15 <= u < 0.75:
            j = min(3, int((u - 0.15) / 0.14))
            t = max(0.0, min(1.0, (u - 0.15 - j * 0.14) / 0.14))
            x, y = px - 38 + 76 * t, py + 14 + j * 12
            d.line([x * S, y * S, (x + 10) * S, (y - 16) * S], fill=(214, 50, 70), width=4 * S)


# ---------------------------------------------------------------------------------------------
# The introduction: who you are, in the painting's light, with your contributions as a calm row of
# flowers along the bottom: one flower for each week you built something, a little bigger in busier
# weeks, so no month ever crowds.

INTRO_FRAMES = 90  # 6 s at 15 fps


def wrap(text, fnt, width):
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    lines, line = [], ''
    for word in text.split():
        trial = (line + ' ' + word).strip()
        if d.textlength(trial, font=fnt) <= width:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + ([line] if line else [])


class Intro:
    def __init__(self, cal, profile, W=900, H=330):
        self.W, self.H = W, H
        days = cal['days']
        weeks = [sum(d['count'] for d in days[i:i + 7]) for i in range(0, len(days), 7)]
        months = [int(days[min(i + 3, len(days) - 1)]['date'][5:7]) for i in range(0, len(days), 7)]
        active = sorted(w for w in weeks if w)
        rank = lambda c: sum(1 for x in active if x <= c) / len(active)
        self.ground = H - 64
        x0, x1 = 40, W - 40
        self.plants = []
        for k, (total, m) in enumerate(zip(weeks, months)):
            x = x0 + (x1 - x0) * k / max(1, len(weeks) - 1)
            if total:
                r = rank(total)
                col, heart = MONTH[m]
                self.plants.append({'x': x, 'h': 20 + 30 * r, 'r': 4.5 + 4.5 * r, 'col': col, 'heart': heart,
                                    'petals': 5 + k % 3, 'phase': (k * 0.173) % 1, 'flower': True, 'k': k})
            else:
                self.plants.append({'x': x, 'h': 8 + (k * 7) % 9, 'phase': (k * 0.173) % 1, 'flower': False, 'k': k})
        self.name = profile.get('full_name', profile['name'])
        self.lines = profile.get('intro_lines') or [
            ln for para in profile.get('intro', []) for ln in [para.replace('[', '').split('](')[0]]]
        self.h1 = font('bold', 30)
        self.body = font('regular', 17)
        self.base = self._base()

    def _base(self):
        W, H = self.W * S, self.H * S
        img = vgrad(W, H, [(176, 202, 224), (226, 218, 216), (248, 216, 176), (255, 206, 146)]).convert('RGBA')
        sun = Image.new('L', (W, H), 0)
        ImageDraw.Draw(sun).ellipse([W * 0.8 - 120 * S, 60 * S - 120 * S, W * 0.8 + 120 * S, 60 * S + 120 * S], fill=210)
        img = Image.composite(Image.new('RGBA', (W, H), (255, 240, 200, 255)), img, sun.filter(ImageFilter.GaussianBlur(50 * S)))
        d = ImageDraw.Draw(img)
        for base, amp, col in ((self.ground - 34, 10, (204, 186, 160)), (self.ground - 18, 8, (172, 178, 118))):
            pts = [(x * S, (base - amp * math.sin(x / 140 + base) - amp * 0.4 * math.sin(x / 51)) * S)
                   for x in range(0, self.W + 1, 6)]
            d.polygon(pts + [(W, H), (0, H)], fill=col)
        field = vgrad(W, H - (self.ground - 6) * S, FIELD).convert('RGBA')
        img.paste(field, (0, (self.ground - 6) * S))
        d = ImageDraw.Draw(img)
        y = 34
        d.text((36 * S, y * S), self.name, font=self.h1, fill=INK)
        y += 48
        for para in self.lines:
            for ln in wrap(para, self.body, (self.W - 72) * S * 0.78):
                d.text((36 * S, y * S), ln, font=self.body, fill=INK_SOFT)
                y += 26
            y += 8
        return img

    def draw(self, i):
        u = i / INTRO_FRAMES
        W, H = self.W * S, self.H * S
        img = self.base.copy()
        d = ImageDraw.Draw(img)
        g = self.ground
        for p in self.plants:
            sway = 3 * wave(u, 2, p['phase'] - p['x'] / 900) + 1.2 * wave(u, 5, p['phase'])
            if not p['flower']:  # a soft tuft of grass for a quiet week
                for dx, lean in ((-3, -1), (0, 0), (3, 1)):
                    d.line([((p['x'] + dx) * S, g * S), ((p['x'] + dx + lean * 3 + sway) * S, (g - p['h']) * S)],
                           fill=(92, 134, 50), width=int(1.4 * S))
                continue
            tx, ty = p['x'] + sway, g - p['h']
            d.line([(p['x'] * S, g * S), ((p['x'] + sway * 0.4) * S, (g - p['h'] * 0.5) * S), (tx * S, ty * S)],
                   fill=(70, 110, 40), width=int(1.6 * S), joint='curve')
            flower(d, tx * S, ty * S, p['r'] * S, p['petals'], p['col'], p['heart'], spin=u * TAU * 0.2 + p['phase'] * TAU)
        for k in range(5):  # a few petals drifting low over the field
            q = (u + k / 5) % 1.0
            x = (k * 181 % self.W) + q * 140 - 70
            y = g - 70 + 40 * q + 6 * wave(u, 2, k * 0.3)
            if 0 < x < self.W:
                c = MONTH[(k * 5 % 12) + 1][0]
                d.ellipse([(x - 3) * S, (y - 2) * S, (x + 3) * S, (y + 2) * S], fill=c)
        x = self.W * 0.55 + 140 * wave(u, 1)  # one butterfly over the flowers
        y = g - 80 + 14 * wave(u, 2, 0.25)
        o = abs(wave(u, 14))
        for side in (-1, 1):
            d.ellipse([(x + side * 7 * o - 5) * S, (y - 6) * S, (x + side * 7 * o + 5) * S, (y + 2) * S], fill=(255, 236, 150))
            d.ellipse([(x + side * 5 * o - 3) * S, y * S, (x + side * 5 * o + 3) * S, (y + 6) * S], fill=(255, 236, 150))
        d.line([x * S, (y - 5) * S, x * S, (y + 5) * S], fill=INK, width=S * 2)
        out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        out.paste(img, (0, 0), rounded_mask(W, H, 22 * S))
        return finish(out, self.W, self.H, out=1.5)


# ---------------------------------------------------------------------------------------------
# The branch: a green stem draws itself from left to right across the page, leaves unfurl along it
# and flowers of different kinds bloom from it, one for each week you built something (a little
# bigger in busier weeks). No background: it sits on the page itself, in light or dark mode, and it
# plays once and stays in full bloom.

BRANCH_GROW, BRANCH_TWIG, BRANCH_BLOOM, BRANCH_HOLD = 12, 4, 6, 2  # frames at 20 fps: about 1.2 s
BRANCH_FPS = 20
BRANCH_FRAMES = BRANCH_GROW + BRANCH_TWIG + BRANCH_BLOOM + BRANCH_HOLD
STEM = [(58, 104, 38), (86, 140, 52)]
LEAF = [(74, 128, 46), (118, 170, 70), (150, 196, 92)]


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def pop(t):  # a little overshoot as a flower opens
    t = min(max(t, 0.0), 1.0)
    return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2 if t > 0 else 0.0



# Many colours, mixed: the month colour is only a bias, so the end of the year reads as a mixed bouquet.
BOUQUET = [(236, 64, 70), (246, 160, 190), (255, 250, 240), (200, 170, 235), (250, 214, 70), (242, 150, 40),
           (236, 120, 190), (170, 140, 230), (226, 104, 96), (255, 214, 226), (120, 160, 235), (255, 190, 120),
           (190, 60, 120), (255, 236, 160)]
HEARTS = [(255, 214, 90), (247, 200, 70), (110, 60, 20), (40, 26, 20), (255, 236, 160)]
KINDS = ['round', 'daisy', 'cup', 'star', 'rose', 'bell', 'spike', 'cluster', 'bud']
# The colour of a flower says what kind of work it stands for; shades keep the bouquet lively.
WORK = {
    'commit': [(246, 160, 190), (236, 120, 190), (255, 190, 210), (226, 96, 156), (250, 140, 170)],
    'pr': [(250, 214, 70), (246, 176, 50), (255, 200, 90), (240, 150, 40)],
    'repo': [(120, 160, 235), (150, 190, 250), (92, 132, 222)],
    'issue': [(170, 140, 230), (200, 170, 235), (140, 110, 210)],
}
WORK_NAMES = [('commit', 'commits'), ('pr', 'pull requests'), ('repo', 'new repos'), ('issue', 'issues')]
WORK_HEART = {'commit': (255, 226, 120), 'pr': (110, 60, 20), 'repo': (255, 250, 240), 'issue': (255, 226, 120)}


def week_kinds(days, kinds, year):
    """For each of the 53 weeks of the year: how many of its contributions were each kind of work.
    Whatever the API could not sort (private work, for one) counts as commits."""
    out = [dict() for _ in range(53)]
    for d in days:
        if d['date'][:4] != year or not d['count']:
            continue
        k = min(52, (date.fromisoformat(d['date']).timetuple().tm_yday - 1) // 7)
        known = kinds.get(d['date'], {})
        sorted_n = 0
        for kind, n in known.items():
            n = min(n, d['count'] - sorted_n)
            if n > 0:
                out[k][kind] = out[k].get(kind, 0) + n
                sorted_n += n
        if d['count'] > sorted_n:
            out[k]['commit'] = out[k].get('commit', 0) + d['count'] - sorted_n
    return out


def pick_work(mix, rng):
    total = sum(mix.values())
    if not total:
        return 'commit'
    x = rng.uniform(0, total)
    for kind, n in sorted(mix.items()):
        x -= n
        if x <= 0:
            return kind
    return 'commit'


class Branch:
    """A see-through branch of one calendar year, January at the left end and December at the right.
    Side branches split off the main stem; flowers of many kinds and colours open on both, in two
    layers (a softer one behind the stem and a bright one in front), fuller in busy weeks and toward December."""

    def __init__(self, cal, W=900, H=200):
        import random
        self.W, self.H = W, H
        days = cal['days']
        year = days[-1]['date'][:4]
        weeks = [0] * 53
        for d in days:
            if d['date'][:4] == year and d['count']:
                doy = date.fromisoformat(d['date']).timetuple().tm_yday
                weeks[min(52, (doy - 1) // 7)] += d['count']
        active = sorted(w for w in weeks if w) or [1]
        rank = lambda c: sum(1 for x in active if x <= c) / len(active)
        self.year = year
        self.mix = week_kinds(days, cal.get('kinds') or {}, year)
        self.x0, self.x1 = 20, W - 46
        self.full = [self.point(j / 400) for j in range(401)]
        rng = random.Random(7)
        # side branches: more and longer toward December
        self.twigs = []
        t = 0.05
        while t < 0.97:
            side = -1 if len(self.twigs) % 2 else 1
            length = 30 + 50 * t + rng.uniform(-6, 6)
            x, y = self.point(t)
            a = self.tangent(t) + side * (0.6 + rng.uniform(-0.1, 0.15))
            while True:  # keep every side branch inside the picture
                ex, ey = x + math.cos(a) * length, y + math.sin(a) * length
                if 14 < ex < W - 14 and 22 < ey < H - 22:
                    break
                length *= 0.9
            cx, cy = (x + ex) / 2 - side * math.sin(a) * 8, (y + ey) / 2 + side * math.cos(a) * 8 * -1
            pts = [((1 - u) ** 2 * x + 2 * (1 - u) * u * cx + u * u * ex,
                    (1 - u) ** 2 * y + 2 * (1 - u) * u * cy + u * u * ey) for u in [j / 30 for j in range(31)]]
            self.twigs.append({'t': t, 'side': side, 'pts': pts, 'w': 2.6 + 1.2 * t})
            t += 0.115 - 0.06 * t + rng.uniform(-0.01, 0.01)
        self.blooms, self.leaves = [], []
        for k, total in enumerate(weeks):
            t = (k + 0.5) / 53
            m = min(12, k * 12 // 53 + 1)
            for j in range(1 + int(t * 2)):  # leaves along the main stem, more toward the end
                self.leaves.append(self._stem_anchor(t + j * 0.005, 1 if (k + j) % 2 == 0 else -1)
                                   | {'s': 10 + (k * 7 + j * 3) % 5, 'bend': ((k * 13 + j * 5) % 7 - 3) * 0.07,
                                      'layer': (k + j) % 3 == 0})
            if not total:
                continue
            r = rank(total)
            count = 3 + int(r * 4) + int(t * t * 8)
            near = [tw for tw in self.twigs if abs(tw['t'] - t) < 0.06]
            for c in range(count):
                if near and rng.random() < 0.45 + 0.35 * t:  # out on a side branch
                    tw = rng.choice(near)
                    u = rng.uniform(0.3, 1.0)
                    anc = self._twig_anchor(tw, u)
                else:
                    anc = self._stem_anchor(t + (c - (count - 1) / 2) * 0.0042, 1 if (k + c) % 2 else -1)
                    anc['stalk'] = 5 + 6 * r + 5 * (c % 4) + 4 * t
                work = pick_work(self.mix[k], rng)
                col, heart = rng.choice(WORK[work]), WORK_HEART[work]
                back = rng.random() < 0.3
                self.blooms.append(anc | {'r': (7 + 7 * r) * rng.uniform(0.75, 1.1) * (0.8 if back else 1),
                                          'col': lerp(col, (60, 90, 50), 0.22) if back else col, 'heart': heart,
                                          'kind': rng.choice(KINDS), 'spin': rng.random(), 'back': back})
        if weeks[-6:] and any(weeks[-6:]):  # the tip of the year ends in a bouquet
            tip = self._stem_anchor(0.995, 1)
            for c in range(14):
                a = rng.uniform(0, TAU)
                rr = rng.uniform(4, 30)
                late = {}
                for wk in self.mix[-6:]:
                    for kind, n in wk.items():
                        late[kind] = late.get(kind, 0) + n
                work = pick_work(late, rng)
                col = rng.choice(WORK[work])
                self.blooms.append({'x0': tip['x0'] + math.cos(a) * rr * 0.9, 'y0': tip['y0'] + math.sin(a) * rr * 0.7,
                                    't': 0.995, 'side': 1, 'ang': 0.0, 'stalk': 0,
                                    'at': BRANCH_GROW + rng.uniform(0, BRANCH_TWIG), 'r': rng.uniform(7, 12),
                                    'col': col, 'heart': WORK_HEART[work], 'kind': rng.choice(KINDS),
                                    'spin': rng.random(), 'back': c % 3 == 0})
            for c in range(6):
                a = rng.uniform(-1.2, 1.2) + (0 if c % 2 else math.pi)
                self.leaves.append({'x0': tip['x0'], 'y0': tip['y0'], 't': 0.99, 'side': 1, 'ang': a, 'bend': 0,
                                    'at': BRANCH_GROW, 's': 12, 'layer': c % 2 == 0})
        for tw in self.twigs:  # leaves along every side branch
            for u in (0.3, 0.55, 0.8, 1.0):
                self.leaves.append(self._twig_anchor(tw, u) | {'s': 9 + 3 * tw['t'], 'bend': 0.4 * tw['side'],
                                                               'layer': u == 0.55})
        self.blooms.sort(key=lambda b: (not b['back'], b['y0']))

    def month_cuts(self):
        """Where each month begins along the picture, in output pixels, so the branch can be cut into
        twelve pieces that each open that month's activity. Cuts fall halfway between the months' first weeks."""
        out = 1.25
        cuts = [0]
        for m in range(2, 13):
            doy = date(int(self.year), m, 1).timetuple().tm_yday
            t = ((doy - 1) / 7) / 53
            cuts.append(round((self.x0 + (self.x1 - self.x0) * t) * out))
        cuts.append(round(self.W * out))
        return cuts

    # --- anchors: where a leaf or flower sits and when it appears ---
    def _stem_anchor(self, t, side):
        t = min(0.995, max(0.005, t))
        x, y = self.point(t)
        return {'x0': x, 'y0': y, 't': t, 'side': side, 'ang': self.tangent(t), 'at': t * BRANCH_GROW, 'stalk': 0}

    def _twig_anchor(self, tw, u):
        j = min(30, int(u * 30))
        (x, y), (px, py) = tw['pts'][j], tw['pts'][max(0, j - 1)]
        return {'x0': x, 'y0': y, 't': tw['t'], 'side': tw['side'], 'ang': math.atan2(y - py, x - px) if j else 0.0,
                'at': tw['t'] * BRANCH_GROW + u * BRANCH_TWIG, 'stalk': 0}

    def point(self, t):
        x = self.x0 + (self.x1 - self.x0) * t
        y = self.H * 0.55 + 18 * math.sin(t * TAU * 1.15 + 0.6) + 7 * math.sin(t * TAU * 3.1)
        return x, y

    def tangent(self, t):
        a, b = self.point(max(0, t - 0.002)), self.point(min(1, t + 0.002))
        return math.atan2(b[1] - a[1], b[0] - a[0])

    def _leaf(self, d, lf, grow, dim=False):
        if grow <= 0:
            return
        x, y = lf['x0'], lf['y0']
        side = lf['side']
        a = lf['ang'] + side * 0.9 + lf.get('bend', 0)
        L = lf['s'] * grow
        tipx, tipy = x + math.cos(a) * L * 1.6, y + math.sin(a) * L * 1.6
        nx, ny = -math.sin(a), math.cos(a)
        pts = []
        for j in range(13):
            q = j / 12
            w = math.sin(q * math.pi) * L * 0.42
            pts.append((x + (tipx - x) * q + nx * w, y + (tipy - y) * q + ny * w))
        for j in range(12, -1, -1):
            q = j / 12
            w = math.sin(q * math.pi) * L * 0.42
            pts.append((x + (tipx - x) * q - nx * w, y + (tipy - y) * q - ny * w))
        base = LEAF[1 if side > 0 else 0]
        if dim:
            base = lerp(base, (40, 70, 34), 0.35)
        d.polygon([(px * S, py * S) for px, py in pts], fill=base)
        half = pts[:13] + [(x + (tipx - x) * q, y + (tipy - y) * q) for q in (1.0, 0.5, 0.0)]
        d.polygon([(px * S, py * S) for px, py in half], fill=lerp(base, LEAF[2], 0.35))
        d.line([(x * S, y * S), (tipx * S, tipy * S)], fill=LEAF[0], width=max(1, int(0.9 * S)))

    def _bloom(self, d, b, o):
        if o <= 0:
            return
        o = min(o, 1.0)
        x, y = b['x0'], b['y0']
        fx, fy = x, y
        if b['stalk']:
            L = b['stalk'] * min(1.0, o * 1.6)
            fx, fy = x + b['side'] * L * 0.35, y - L * (1 if b['side'] > 0 else -1)
            d.line([(x * S, y * S), (fx * S, fy * S)], fill=STEM[1], width=int(1.4 * S))
        size = b['r'] * pop((o - 0.15) / 0.85)
        if size <= 0.5:
            d.ellipse([(fx - 2) * S, (fy - 2) * S, (fx + 2) * S, (fy + 2) * S], fill=LEAF[0])
            return
        col, heart, spin = b['col'], b['heart'], b['spin'] * TAU + o * 0.6
        X, Y, R = fx * S, fy * S, size * S
        kind = b['kind']
        if kind == 'round':
            flower(d, X, Y, R, 5, col, heart, spin)
        elif kind == 'daisy':
            for k in range(12):
                aa = spin + k * TAU / 12
                d.line([(X + math.cos(aa) * R * 0.25, Y + math.sin(aa) * R * 0.25),
                        (X + math.cos(aa) * R, Y + math.sin(aa) * R)], fill=col, width=max(2, int(R * 0.26)))
            d.ellipse([X - R * 0.3, Y - R * 0.3, X + R * 0.3, Y + R * 0.3], fill=heart)
        elif kind == 'cup':
            dark = lerp(col, (0, 0, 0), 0.18)
            d.pieslice([X - R, Y - R * 1.1, X + R, Y + R * 0.9], 0, 180, fill=dark)
            for k, dx in enumerate((-0.55, 0.0, 0.55)):
                d.ellipse([X + (dx - 0.38) * R, Y - R * 0.95, X + (dx + 0.38) * R, Y + R * 0.2],
                          fill=col if k != 1 else lerp(col, (255, 255, 255), 0.15))
        elif kind == 'star':
            for k in range(4):
                aa = spin + k * TAU / 4
                tip = (X + math.cos(aa) * R, Y + math.sin(aa) * R)
                l = (X + math.cos(aa + 0.6) * R * 0.38, Y + math.sin(aa + 0.6) * R * 0.38)
                r = (X + math.cos(aa - 0.6) * R * 0.38, Y + math.sin(aa - 0.6) * R * 0.38)
                d.polygon([(X, Y), l, tip, r], fill=col)
            d.ellipse([X - R * 0.22, Y - R * 0.22, X + R * 0.22, Y + R * 0.22], fill=heart)
        elif kind == 'rose':  # rings of petals, darker toward the middle
            for ring, (rr, shade) in enumerate(((1.0, 0.0), (0.72, 0.14), (0.45, 0.28))):
                c2 = lerp(col, (0, 0, 0), shade)
                n = 6 - ring
                for k in range(n):
                    aa = spin + ring * 0.5 + k * TAU / n
                    px, py = X + math.cos(aa) * R * rr * 0.45, Y + math.sin(aa) * R * rr * 0.45
                    pr = R * rr * 0.5
                    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=c2)
            d.ellipse([X - R * 0.14, Y - R * 0.14, X + R * 0.14, Y + R * 0.14], fill=lerp(col, (0, 0, 0), 0.4))
        elif kind == 'bell':  # a hanging bell
            d.line([(X, Y - R * 0.9), (X, Y - R * 0.2)], fill=STEM[1], width=max(1, int(R * 0.12)))
            d.polygon([(X - R * 0.55, Y + R * 0.5), (X - R * 0.4, Y - R * 0.3), (X, Y - R * 0.55),
                       (X + R * 0.4, Y - R * 0.3), (X + R * 0.55, Y + R * 0.5), (X + R * 0.25, Y + R * 0.35),
                       (X, Y + R * 0.55), (X - R * 0.25, Y + R * 0.35)], fill=col)
            d.ellipse([X - R * 0.1, Y + R * 0.45, X + R * 0.1, Y + R * 0.65], fill=heart)
        elif kind == 'spike':  # a lavender-like spike of small florets
            for k in range(6):
                yy = Y + R * 0.7 - k * R * 0.32
                rr = R * (0.32 - k * 0.03)
                for dx in (-0.22, 0.22):
                    d.ellipse([X + dx * R - rr, yy - rr, X + dx * R + rr, yy + rr],
                              fill=lerp(col, (255, 255, 255), 0.12 * (k % 2)))
        elif kind == 'cluster':  # a head of tiny five-petal florets
            for k in range(6):
                aa = spin + k * TAU / 6
                px, py = X + math.cos(aa) * R * 0.55, Y + math.sin(aa) * R * 0.55
                flower(d, px, py, R * 0.42, 5, col, heart, spin + k)
            flower(d, X, Y, R * 0.42, 5, lerp(col, (255, 255, 255), 0.15), heart, spin)
        else:  # bud: a closed teardrop
            d.ellipse([X - R * 0.38, Y - R * 0.6, X + R * 0.38, Y + R * 0.4], fill=col)
            d.polygon([(X - R * 0.38, Y + R * 0.05), (X, Y + R * 0.7), (X + R * 0.38, Y + R * 0.05)], fill=LEAF[0])

    def draw(self, i):
        W, H = self.W * S, self.H * S
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        grown = ease(i / BRANCH_GROW)
        opened = lambda a: (i - a - 1) / (BRANCH_BLOOM - 1)

        def twigs():
            for tw in self.twigs:  # side branches grow out once the stem passes them
                if grown < tw['t']:
                    continue
                g = ease((i - tw['t'] * BRANCH_GROW) / BRANCH_TWIG)
                n = max(2, int(31 * g))
                pts = tw['pts'][:n]
                for j in range(len(pts) - 1):
                    w = tw['w'] * (1 - 0.55 * j / 30) * S
                    d.line([(pts[j][0] * S, pts[j][1] * S), (pts[j + 1][0] * S, pts[j + 1][1] * S)],
                           fill=STEM[0], width=max(2, int(w)))
                    d.ellipse([pts[j][0] * S - w / 2, pts[j][1] * S - w / 2, pts[j][0] * S + w / 2,
                               pts[j][1] * S + w / 2], fill=STEM[0])
                for j in range(len(pts) - 1):
                    d.line([(pts[j][0] * S, (pts[j][1] - 0.8) * S), (pts[j + 1][0] * S, (pts[j + 1][1] - 0.8) * S)],
                           fill=(130, 180, 80), width=max(1, int(0.7 * S)))

        def twigs_and_back():
            for lf in self.leaves:  # back layer of leaves
                if lf['layer'] and grown >= lf['t']:
                    self._leaf(d, lf, ease((i - lf['at']) / 4), dim=True)
            for b in self.blooms:  # back layer of flowers, softer
                if b['back'] and grown >= b['t']:
                    self._bloom(d, b, opened(b['at']))

        twigs_and_back()
        N = 400
        upto = int(N * grown)
        pts = [self.full[j] for j in range(upto + 1)]
        for j in range(len(pts) - 1):  # the main stem tapers toward its far end
            w = (5.2 - 2.6 * (j / N)) * S
            d.line([(pts[j][0] * S, pts[j][1] * S), (pts[j + 1][0] * S, pts[j + 1][1] * S)],
                   fill=lerp(STEM[0], STEM[1], 0.3 + 0.4 * math.sin(j / N * 9) ** 2), width=int(w))
            d.ellipse([pts[j][0] * S - w / 2, pts[j][1] * S - w / 2, pts[j][0] * S + w / 2, pts[j][1] * S + w / 2],
                      fill=STEM[0])
        for j in range(len(pts) - 1):  # a light edge along the top, so it reads on dark pages too
            d.line([(pts[j][0] * S, (pts[j][1] - 1.3) * S), (pts[j + 1][0] * S, (pts[j + 1][1] - 1.3) * S)],
                   fill=(150, 196, 92), width=max(1, int(1.1 * S)))
        twigs()
        for lf in self.leaves:  # front leaves
            if not lf['layer'] and grown >= lf['t']:
                self._leaf(d, lf, ease((i - lf['at']) / 4))
        for b in self.blooms:  # front flowers
            if not b['back'] and grown >= b['t']:
                self._bloom(d, b, opened(b['at']))
        return finish(img, self.W, self.H, out=1.25)


def _icon_house(d, x, y, s, col):
    green = (86, 140, 52)
    d.polygon([(x - s * 0.5, y - s * 0.02), (x, y - s * 0.5), (x + s * 0.5, y - s * 0.02)], fill=green)
    d.rectangle([x - s * 0.36, y - s * 0.04, x + s * 0.36, y + s * 0.46], fill=green)
    d.rectangle([x - s * 0.1, y + s * 0.14, x + s * 0.1, y + s * 0.46], fill=(255, 240, 210))


ICON_DRAW['home'] = _icon_house


def _icon_substack(d, x, y, s, col):
    orange = (255, 103, 25)
    w = s * 0.78
    for k in range(2):  # two bars on top
        yy = y - s * 0.45 + k * s * 0.2
        d.rectangle([x - w / 2, yy, x + w / 2, yy + s * 0.12], fill=orange)
    top = y - s * 0.05
    d.polygon([(x - w / 2, top), (x + w / 2, top), (x + w / 2, y + s * 0.5),
               (x, y + s * 0.26), (x - w / 2, y + s * 0.5)], fill=orange)


ICON_DRAW['substack'] = _icon_substack


class Legend:
    """A small key under the branch: one flower in each colour and what it stands for."""

    def __init__(self, W=900, H=26):
        self.W, self.H = W, H

    def draw(self, i=0):
        W, H = self.W * S, self.H * S
        img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        font = ImageFont.truetype(str(FONTS / 'Inter-SemiBold.otf'), 12 * S)
        items = WORK_NAMES + [(None, 'tap a month to see that work')]
        widths = [(16 if k else 0) + d.textlength(name, font=font) / S + 22 for k, name in items]
        x = (self.W - sum(widths) + 22) / 2
        for (kind, name), w in zip(items, widths):
            if kind:
                flower(d, (x + 6) * S, self.H / 2 * S, 6.5 * S, 5, WORK[kind][0], WORK_HEART[kind])
                x += 16
            d.text((x * S, self.H / 2 * S), name, font=font, fill=(139, 148, 158), anchor='lm')
            x += w - (16 if kind else 0)
        return finish(img, self.W, self.H, out=1.25)
