#!/usr/bin/env python3
"""Meadow: a year of GitHub contributions drawn as a wildflower meadow.

Every day with a contribution is a flower, taller and fuller on busier days, coloured by its month.
The loop: the meadow sways in the wind, a gust blows the petals off, and the year blooms again from
January to today. Golden hour for light mode, a moonlit night with fireflies for dark mode.

Drawn as pixel art on a small canvas, each pixel blown up to a 4x4 block, written as lossless
animated WebP, a PNG still for people who turn motion off, and a narrower cut for phones.

    python3 meadow/meadow.py --login nayan-mis --out dist
    python3 meadow/meadow.py --calendar sample.json --out dist      # offline, from a saved calendar
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import re
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

TAU = 2 * math.pi
ZOOM = 4
FPS = 25
# The loop, in frames: full meadow, the gust, bare stems, the year blooming, full meadow again.
HOLD, GUST, BARE, BLOOM, REST = 60, 34, 12, 84, 35
LOOP = HOLD + GUST + BARE + BLOOM + REST  # 225 frames, 9 seconds
HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------------------------
# Colour


def hexes(*codes):
    return np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in codes], dtype=np.uint8)


BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16


def mix(a, b, t):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return np.clip(a + (b - a) * t, 0, 255).astype(np.uint8)


THEMES = {
    'light': {
        'sky': hexes('#2a2160', '#3b2c7a', '#56388f', '#7c459d', '#a9529e', '#d6618f',
                     '#f27c80', '#fb9d77', '#ffc07c', '#ffdf9e', '#fff1c7'),
        'sun': hexes('#ffb45e', '#ffd27e', '#ffeaa8', '#fffbe6'),
        'ring': hexes('#ffcf86')[0],
        'cloud': hexes('#9a5a92', '#d27e95', '#f6b2a2', '#ffe3cc'),
        'far': hexes('#7a4f93', '#8b5c9b'),
        'mid': hexes('#5a5f86', '#6a7190'),
        'ground': hexes('#203f33', '#2b5539', '#386d3f', '#4a8644', '#64a04b', '#88b952'),
        'rim': hexes('#c9d36a', '#f2e08a'),
        'blade': hexes('#2e5d3a', '#4d8a45', '#7fb455'),
        'stem': hexes('#2f6a3c', '#4f9247'),
        'bird': hexes('#3d2650')[0],
        'name': hexes('#ffd27e', '#ffe7a6', '#fff6d8', '#ffffff'),
        'outline': hexes('#3b2357')[0],
        'shadow': hexes('#a9529e')[0],
        'text': hexes('#fff4dc')[0],
        'textshade': hexes('#20382c')[0],
        'tag': hexes('#fff1c7')[0],
        'night': 0.0,
    },
    'dark': {
        'sky': hexes('#04050d', '#070a1a', '#0a1028', '#0e1836', '#132144', '#182a52',
                     '#1d335d', '#243c68', '#2c4672', '#35507b', '#3f5a82'),
        'sun': hexes('#c7cbe0', '#e2e4ef', '#f4f4f6', '#ffffff'),
        'ring': hexes('#4d5f8c')[0],
        'cloud': hexes('#151c36', '#1e2747', '#2a3558', '#3a466a'),
        'far': hexes('#121a35', '#172040'),
        'mid': hexes('#0f1a2c', '#142236'),
        'ground': hexes('#06130f', '#0a1d17', '#0f281f', '#143327', '#1a3f2f', '#224b38'),
        'rim': hexes('#4a6a9a', '#7f9cc8'),
        'blade': hexes('#0c231b', '#16392b', '#28543d'),
        'stem': hexes('#123426', '#1f4a35'),
        'bird': hexes('#0b0f1f')[0],
        'name': hexes('#9fb4e6', '#c4d2f4', '#e6ecff', '#ffffff'),
        'outline': hexes('#070a18')[0],
        'shadow': hexes('#2c3f78')[0],
        'text': hexes('#dfe6ff')[0],
        'textshade': hexes('#040a08')[0],
        'tag': hexes('#c4d2f4')[0],
        'night': 1.0,
    },
}

# One flower kind for each month: petals light, mid, dark, and the heart.
MONTHS = {
    1: ('#f6f8ff', '#cdd8f6', '#8f9fd0', '#ffcf5a'),   # snowdrop
    2: ('#ffd6e8', '#f49ac1', '#c4588f', '#ffe07a'),   # pink
    3: ('#e9d8ff', '#b994f0', '#7d5bc0', '#ffe07a'),   # crocus
    4: ('#fff0f5', '#ffc2d6', '#e889a8', '#ffcf5a'),   # blossom
    5: ('#fff6a8', '#ffd84d', '#e0a222', '#8a4b1c'),   # buttercup
    6: ('#ffd2a8', '#ff9f57', '#e06a2c', '#ffe7a0'),   # marigold
    7: ('#ffb3b0', '#ff5d5d', '#c73244', '#2b1a1a'),   # poppy
    8: ('#ffc4f2', '#f06bd4', '#b23aa0', '#ffe07a'),   # cosmos
    9: ('#dcd2ff', '#9b86f5', '#5f49c4', '#fff2a8'),   # aster
    10: ('#ffe1a3', '#ffb340', '#d67a1c', '#5a2e14'),  # sunflower
    11: ('#ffc7c0', '#e8706a', '#a83a4a', '#ffd27a'),  # chrysanthemum
    12: ('#ffffff', '#ff7b8a', '#d63a55', '#ffd45a'),  # winter rose
}
MONTH_RGB = {m: hexes(*c) for m, c in MONTHS.items()}

# ---------------------------------------------------------------------------------------------
# A small pixel font for the words on the picture.

GLYPHS = {
    'A': ['.#.', '#.#', '###', '#.#', '#.#'], 'B': ['##.', '#.#', '##.', '#.#', '##.'],
    'C': ['.##', '#..', '#..', '#..', '.##'], 'D': ['##.', '#.#', '#.#', '#.#', '##.'],
    'E': ['###', '#..', '##.', '#..', '###'], 'F': ['###', '#..', '##.', '#..', '#..'],
    'G': ['.##', '#..', '#.#', '#.#', '.##'], 'H': ['#.#', '#.#', '###', '#.#', '#.#'],
    'I': ['###', '.#.', '.#.', '.#.', '###'], 'J': ['..#', '..#', '..#', '#.#', '.#.'],
    'K': ['#.#', '#.#', '##.', '#.#', '#.#'], 'L': ['#..', '#..', '#..', '#..', '###'],
    'M': ['#...#', '##.##', '#.#.#', '#...#', '#...#'], 'N': ['#..#', '##.#', '#.##', '#..#', '#..#'],
    'O': ['.#.', '#.#', '#.#', '#.#', '.#.'], 'P': ['##.', '#.#', '##.', '#..', '#..'],
    'Q': ['.#.', '#.#', '#.#', '##.', '.##'], 'R': ['##.', '#.#', '##.', '#.#', '#.#'],
    'S': ['.##', '#..', '.#.', '..#', '##.'], 'T': ['###', '.#.', '.#.', '.#.', '.#.'],
    'U': ['#.#', '#.#', '#.#', '#.#', '###'], 'V': ['#.#', '#.#', '#.#', '#.#', '.#.'],
    'W': ['#...#', '#...#', '#.#.#', '##.##', '#...#'], 'X': ['#.#', '#.#', '.#.', '#.#', '#.#'],
    'Y': ['#.#', '#.#', '.#.', '.#.', '.#.'], 'Z': ['###', '..#', '.#.', '#..', '###'],
    '0': ['###', '#.#', '#.#', '#.#', '###'], '1': ['.#.', '##.', '.#.', '.#.', '###'],
    '2': ['##.', '..#', '.#.', '#..', '###'], '3': ['##.', '..#', '.#.', '..#', '##.'],
    '4': ['#.#', '#.#', '###', '..#', '..#'], '5': ['###', '#..', '##.', '..#', '##.'],
    '6': ['.##', '#..', '###', '#.#', '###'], '7': ['###', '..#', '.#.', '.#.', '.#.'],
    '8': ['###', '#.#', '###', '#.#', '###'], '9': ['###', '#.#', '###', '..#', '##.'],
    ',': ['.', '.', '.', '#', '#'], '.': ['.', '.', '.', '.', '#'], "'": ['#', '#', '.', '.', '.'],
    '!': ['#', '#', '#', '.', '#'], '-': ['...', '...', '###', '...', '...'],
    ':': ['.', '#', '.', '#', '.'], '?': ['##.', '..#', '.#.', '...', '.#.'],
    ' ': ['..', '..', '..', '..', '..'], '&': ['.#.', '#.#', '.#.', '#.#', '.##'],
    '+': ['...', '.#.', '###', '.#.', '...'], '@': ['.###.', '#..##', '#.#.#', '#..##', '.##..'], '/': ['..#', '..#', '.#.', '#..', '#..'],
}


def text_width(s):
    return sum(len(GLYPHS.get(ch, GLYPHS['?'])[0]) + 1 for ch in s.upper()) - 1


def text_mask(s):
    s = s.upper()
    m = np.zeros((5, max(text_width(s), 1)), bool)
    x = 0
    for ch in s:
        g = GLYPHS.get(ch, GLYPHS['?'])
        for y, row in enumerate(g):
            for i, c in enumerate(row):
                if c == '#':
                    m[y, x + i] = True
        x += len(g[0]) + 1
    return m


# ---------------------------------------------------------------------------------------------
# The contribution calendar, from the same page GitHub draws the graph from.


def parse_calendar(page):
    heading = re.search(r'([\d,]+)\s+contributions?\s+in (?:the last year|\d{4})', page)
    if heading is None:
        raise ValueError('the contribution heading is missing from the page')
    tips = {}
    for m in re.finditer(r'<tool-tip\b([^>]*)>(.*?)</tool-tip>', page, re.S):
        for_id = re.search(r'\bfor="([^"]+)"', m.group(1))
        if for_id:
            tips[for_id.group(1)] = html.unescape(m.group(2)).strip()
    days = []
    for m in re.finditer(r'<td\b([^>]*)>', page):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(1)))
        if 'data-date' not in attrs:
            continue
        tip = tips.get(attrs.get('id', ''), '')
        found = re.match(r'(No|[\d,]+) contributions? on ', tip)
        if found is None:
            level = int(attrs.get('data-level', '0'))
            raise ValueError(f'no count for {attrs["data-date"]} (level {level}); the page changed')
        count = 0 if found.group(1) == 'No' else int(found.group(1).replace(',', ''))
        days.append({'date': attrs['data-date'], 'count': count})
    days.sort(key=lambda d: d['date'])
    total = sum(d['count'] for d in days)
    if len(days) < 300 or total != int(heading.group(1).replace(',', '')):
        raise ValueError('the daily counts do not add up to the total on the page')
    return {'days': days, 'total': total}


def fetch_calendar(login, tries=5):
    url = f'https://github.com/users/{login}/contributions'
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'meadow-profile-header'})
            with urllib.request.urlopen(req, timeout=20) as r:
                return parse_calendar(r.read().decode('utf-8'))
        except Exception as error:  # GitHub answers with a 502 now and then
            if attempt == tries:
                raise
            print(f'  try {attempt} failed ({error}); trying again', file=sys.stderr)
            time.sleep(3 * attempt)


KINDS_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      commitContributionsByRepository(maxRepositories: 100) {
        contributions(first: 100) { nodes { occurredAt commitCount } }
      }
      pullRequestContributions(first: 100) { nodes { occurredAt } }
      pullRequestReviewContributions(first: 100) { nodes { occurredAt } }
      issueContributions(first: 100) { nodes { occurredAt } }
      repositoryContributions(first: 100) { nodes { occurredAt } }
    }
  }
}"""


def fetch_kinds(login, year):
    """What kind of work each day held this year: commits, pull requests (and reviews), new repos and issues.
    Asks GitHub's API with the Action's own token; public work only. Returns {} if it can't, and every
    flower is then drawn as a commit."""
    import os
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        return {}
    body = json.dumps({'query': KINDS_QUERY, 'variables': {
        'login': login, 'from': f'{year}-01-01T00:00:00Z', 'to': f'{year}-12-31T23:59:59Z'}}).encode()
    try:
        req = urllib.request.Request('https://api.github.com/graphql', data=body, headers={
            'Authorization': f'Bearer {token}', 'User-Agent': 'meadow-profile-header',
            'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=30) as r:
            got = json.loads(r.read().decode('utf-8'))
        cc = got['data']['user']['contributionsCollection']
    except Exception as error:
        print(f'  could not read the kinds of work ({error}); every flower is a commit', file=sys.stderr)
        return {}
    kinds = {}
    def add(day, kind, n=1):
        kinds.setdefault(day[:10], {}).setdefault(kind, 0)
        kinds[day[:10]][kind] += n
    for repo in cc['commitContributionsByRepository']:
        for node in repo['contributions']['nodes']:
            add(node['occurredAt'], 'commit', node['commitCount'])
    for key, kind in (('pullRequestContributions', 'pr'), ('pullRequestReviewContributions', 'pr'),
                      ('issueContributions', 'issue'), ('repositoryContributions', 'repo')):
        for node in cc[key]['nodes']:
            add(node['occurredAt'], kind)
    return kinds


def lay_out(cal):
    """Columns are weeks (Sunday first), rows are weekdays, as on the GitHub graph."""
    days = cal['days']
    lead = (dt.date.fromisoformat(days[0]['date']).weekday() + 1) % 7  # Sunday = 0
    out = []
    for i, d in enumerate(days):
        out.append({**d, 'col': (lead + i) // 7, 'row': (lead + i) % 7,
                    'month': int(d['date'][5:7]), 'order': i})
    return out, (lead + len(days) + 6) // 7


# ---------------------------------------------------------------------------------------------
# Drawing


class Canvas:
    def __init__(self, base):
        self.px = base.copy()
        self.h, self.w = base.shape[:2]

    def set(self, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y, x] = c

    def stamp(self, mask, x0, y0, c):
        h, w = mask.shape
        x0, y0 = int(round(x0)), int(round(y0))
        ys, xs = np.nonzero(mask)
        ys, xs = ys + y0, xs + x0
        ok = (xs >= 0) & (xs < self.w) & (ys >= 0) & (ys < self.h)
        self.px[ys[ok], xs[ok]] = c


def ramp_at(ramp, level, x, y):
    """The ramp colour for a level 0..1 at a pixel, dithered between neighbours."""
    v = min(max(level, 0.0), 0.9999) * (len(ramp) - 1)
    i = int(v)
    return ramp[i + 1] if v - i > BAYER[y & 3, x & 3] else ramp[i]


def ramp_field(ramp, level, xs, ys):
    v = np.clip(level, 0, 0.9999) * (len(ramp) - 1)
    i = v.astype(int)
    up = (v - i) > BAYER[ys & 3, xs & 3]
    return ramp[np.minimum(i + up, len(ramp) - 1)]


def lcg(seed):
    s = [seed & 0xffffffff or 1]

    def nxt():
        s[0] = (s[0] * 1664525 + 1013904223) & 0xffffffff
        return s[0] / 4294967296
    return nxt


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def wave(u, n=1, phase=0.0):
    return math.sin(TAU * (n * u + phase))


def name_mask(name, height):
    """The name in heavy letters, from the lettering file kept next to this script."""
    path = HERE / 'lettering.png'
    src = Image.open(path).convert('L')
    if src.info.get('name', name) != name:
        print(f'  lettering.png was made for {src.info.get("name")!r}; run lettering.py', file=sys.stderr)
    w = max(1, round(src.width * height / src.height))
    small = src.resize((w, height), Image.Resampling.BOX)
    return np.asarray(small) >= 128


class Scene:
    def __init__(self, cal, profile, theme='light', W=420, H=210, weeks=None):
        self.W, self.H = W, H
        self.t = THEMES[theme]
        self.night = self.t['night']
        days, cols = lay_out(cal)
        if weeks and weeks < cols:
            days = [{**d, 'col': d['col'] - (cols - weeks)} for d in days if d['col'] >= cols - weeks]
            cols = weeks
        self.cols = cols
        self.total = cal['total']
        self.profile = profile
        xs = np.arange(W)
        # The meadow's crest: a long gentle swell, highest a little left of centre.
        self.crest = np.round(128 - 5 * np.sin((xs / W) * math.pi * 1.05 + 0.1)
                              - 2.2 * np.sin(xs / 37.0 + 1.3)).astype(int)
        self.far = np.round(103 - 9 * np.sin(xs / 61.0 + 0.4) - 4 * np.sin(xs / 23.0 + 2.1)
                            - 2 * np.sin(xs / 9.0)).astype(int)
        self.mid = np.round(114 - 6 * np.sin(xs / 47.0 + 2.6) - 3 * np.sin(xs / 17.0 + 0.7)).astype(int)
        self.sun = (round(W * 0.74), self.far[round(W * 0.74)] - 6, 15 if W > 300 else 11)
        self._plant(days)
        self._background()
        self._words()
        self._sprites()

    # ---- The flowers ------------------------------------------------------------------------
    def _plant(self, days):
        W = self.W
        pitch = max(4, min(8, (W - 24) // self.cols))
        x0 = (W - (self.cols - 1) * pitch) // 2
        counts = sorted(d['count'] for d in days if d['count'] > 0)

        def rank(n):
            return sum(1 for c in counts if c <= n) / len(counts)
        rnd = lcg(7)
        self.flowers, self.tufts = [], []
        active = [d for d in days if d['count'] > 0]
        n_active = max(1, len(active))
        order_of = {id(d): i for i, d in enumerate(active)}
        for d in days:
            jitter = rnd() * 2 - 1
            x = x0 + d['col'] * pitch + round(jitter)
            row = d['row']
            y = int(self.crest[min(max(x, 0), W - 1)]) + 7 + row * 6 + row * row // 6
            if d['count'] == 0:
                self.tufts.append({'x': x, 'y': y, 'h': 1 + int(rnd() * 2), 'lean': rnd() * 2 - 1,
                                   'shade': int(rnd() * 3)})
                continue
            r = rank(d['count'])
            tier = sum(1 for cut in (0.25, 0.55, 0.85) if r > cut)
            k = order_of[id(d)]
            self.flowers.append({
                'x': x, 'y': y, 'row': row, 'tier': tier, 'pal': MONTH_RGB[d['month']], 'date': d['date'],
                'h': (6, 9, 13, 17)[tier] + int(rnd() * 3),
                'leaf': rnd() < 0.6, 'leafside': 1 if rnd() < 0.5 else -1,
                # The gust takes it when the wind front passes; it opens again in date order.
                'stripped': None, 'opens': HOLD + GUST + BARE + 6 + (k / n_active) * (BLOOM - 22)
                + rnd() * 4,
                'petals': [(1.6 + rnd() * 1.6, -0.9 + rnd() * 0.9, rnd()) for _ in range(1 + tier * 2)],
                'phase': rnd(),
            })
        self.flowers.sort(key=lambda f: (f['row'], f['x']))
        self.tufts.sort(key=lambda f: (f['y'], f['x']))
        self.front_speed = (W + 60) / GUST

    def gust_front(self, f):
        return -30 + (f - HOLD) * self.front_speed

    # ---- Everything that never moves ----------------------------------------------------------
    def _background(self):
        W, H, t = self.W, self.H, self.t
        ys, xs = np.mgrid[0:H, 0:W]
        base = np.zeros((H, W, 3), np.uint8)
        sx, sy, sr = self.sun
        horizon = self.far.max() + 4
        # Sky: deep at the top, warm and bright toward the sun.
        lvl = (ys / horizon) ** 1.15
        glow = np.exp(-((xs - sx) ** 2 + ((ys - sy) * 1.6) ** 2) / (2 * (W * 0.23) ** 2))
        lvl = np.clip(lvl * 0.86 + glow * (0.32 if not self.night else 0.18), 0, 1)
        base[:] = ramp_field(t['sky'], lvl, xs, ys)
        self.sky = base.copy()
        # Hills and ground are a layer in front of the sun and clouds.
        over = np.zeros((H, W, 3), np.uint8)
        solid = np.zeros((H, W), bool)
        far = ys >= self.far[xs]
        over[far] = ramp_field(t['far'], np.clip((ys - self.far[xs]) / 10, 0, 1), xs, ys)[far]
        solid |= far
        mid = ys >= self.mid[xs]
        over[mid] = ramp_field(t['mid'], np.clip((ys - self.mid[xs]) / 8, 0, 1), xs, ys)[mid]
        solid |= mid
        meadow = ys >= self.crest[xs]
        depth = (ys - self.crest[xs]) / (H - self.crest.min())
        streak = 0.07 * np.sin(xs / 6.0 + ys * 0.9) + 0.05 * np.sin(xs / 2.3 - ys * 1.7)
        g = np.clip(1 - depth * 1.25 + streak, 0, 1)
        over[meadow] = ramp_field(t['ground'], g, xs, ys)[meadow]
        rim = meadow & (ys - self.crest[xs] < 2)
        over[rim] = ramp_field(t['rim'], np.clip((xs - sx + 200) / 260, 0, 1) * 0.5
                               + 0.5 * (ys == self.crest[xs]), xs, ys)[rim]
        solid |= meadow
        self.over, self.solid = over, solid
        # The corners are see-through, so the picture sits on any page.
        r = 7
        alpha = np.ones((H, W), bool)
        for cy, cx in ((r, r), (r, W - 1 - r), (H - 1 - r, r), (H - 1 - r, W - 1 - r)):
            box = ((np.abs(ys - cy) <= r) & (np.abs(xs - cx) <= r)
                   & (((ys < r) | (ys > H - 1 - r)) & ((xs < r) | (xs > W - 1 - r))))
            alpha &= ~(box & (np.hypot(ys - cy, xs - cx) > r + 0.25))
        self.alpha = alpha
        rnd = lcg(11)
        self.stars = [(int(rnd() * W), int(rnd() ** 1.4 * (horizon - 8)), rnd(), 2 + int(rnd() * 5),
                       rnd() < 0.08) for _ in range(int(W * 0.5))] if self.night else []
        self.clouds = [
            {'x': W * 0.12, 'y': 36, 'w': 34, 'amp': 7, 'ph': 0.1},
            {'x': W * 0.86, 'y': 24, 'w': 26, 'amp': 5, 'ph': 0.55},
            {'x': W * 0.55, 'y': 84, 'w': 44, 'amp': 6, 'ph': 0.3},
            {'x': W * 0.30, 'y': 90, 'w': 30, 'amp': 5, 'ph': 0.8},
        ]
        if W < 300:
            self.clouds = [self.clouds[0], self.clouds[2]]
        rnd = lcg(3)
        self.blades = [(x, H - 1 - int(rnd() * 2), 2 + int(rnd() * 4), rnd(), int(rnd() * 3))
                       for x in range(0, W, 2)]

    def _words(self):
        W, t = self.W, self.t
        big = 34 if W > 300 else 26
        self.name = name_mask(self.profile['name'], big)
        self.name_at = ((W - self.name.shape[1]) // 2, 15 if W > 300 else 14)
        tag = self.profile.get('tagline', '')
        self.tag = text_mask(tag) if tag else None
        line = f"{self.total:,} contributions in the last year"
        self.line = text_mask(line)

    def _sprites(self):
        W, H = self.W, self.H
        rnd = lcg(5)
        lo, hi = int(self.crest.min()) - 30, H - 26
        n_flies = 3 if W > 300 else 2
        self.butterflies = [{
            'cx': W * (0.2 + 0.6 * i / max(1, n_flies - 1)), 'cy': (lo + hi) / 2 - 8,
            'ax': W * 0.12 + rnd() * 20, 'ay': 10 + rnd() * 6, 'a': 1 + i % 2, 'b': 2 + (i % 3),
            'p': rnd(), 'q': rnd(), 'flap': 40 + 5 * i, 'col': (hexes('#fff1a6', '#ffb347', '#8a4a1a'),
                                                               hexes('#d9f2ff', '#7cc6ff', '#2f5f9a'),
                                                               hexes('#ffd6f0', '#ff7ac8', '#9a2a6a'))[i % 3],
        } for i in range(n_flies)]
        self.fireflies = [{
            'cx': rnd() * W, 'cy': lo + 20 + rnd() * (hi - lo - 10), 'ax': 6 + rnd() * 14,
            'ay': 3 + rnd() * 6, 'a': 1 + int(rnd() * 2), 'b': 1 + int(rnd() * 3), 'p': rnd(),
            'blink': 2 + int(rnd() * 4), 'q': rnd()} for _ in range(int(W / 22))] if self.night else []

    # ---- One frame ---------------------------------------------------------------------------
    def draw(self, f):
        W, H, t = self.W, self.H, self.t
        u = f / LOOP
        c = Canvas(self.sky)
        self._sun(c, u)
        for s in self.stars:
            x, y, ph, sp, big = s
            tw = round((0.5 + 0.5 * wave(u, sp, ph)) * 3) / 3  # few steps keep the colour count low
            col = mix(t['sky'][3], (255, 255, 255), 0.35 + 0.65 * tw)
            c.set(x, y, col)
            if big and tw > 0.6:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    c.set(x + dx, y + dy, mix(t['sky'][3], (190, 205, 255), tw * 0.8))
        if self.night:
            self._shooting_star(c, u)
        for cl in self.clouds:
            self._cloud(c, cl, u)
        self._birds(c, f)
        c.px[self.solid] = self.over[self.solid]
        self._name(c, u)
        if self.tag is not None:
            tx = (W - self.tag.shape[1]) // 2
            ty = self.name_at[1] + self.name.shape[0] + 6
            c.stamp(self.tag, tx + 1, ty + 1, t['outline'])
            c.stamp(self.tag, tx, ty, t['tag'])
        for tf in self.tufts:
            self._tuft(c, tf, f, u)
        for fl in self.flowers:
            self._flower(c, fl, f, u)
        for fl in self.flowers:
            self._petals(c, fl, f)
        self._foreground(c, u)
        self._bloom_label(c, f)
        lx = (W - self.line.shape[1]) // 2
        ly = H - 15
        c.stamp(self.line, lx + 1, ly + 1, t['textshade'])
        c.stamp(self.line, lx, ly, t['text'])
        for b in self.butterflies:
            self._butterfly(c, b, u)
        for ff in self.fireflies:
            self._firefly(c, ff, u)
        rgba = np.dstack([c.px, np.where(self.alpha, 255, 0).astype(np.uint8)])
        return rgba

    def _sun(self, c, u):
        sx, sy, r = self.sun
        ramp = self.t['sun']
        y0, y1 = sy - r - 1, sy + r + 1
        for y in range(max(0, y0), min(self.H, y1 + 1)):
            for x in range(max(0, sx - r - 1), min(self.W, sx + r + 2)):
                d = math.hypot(x - sx, y - sy)
                if d <= r:
                    if self.night:  # a crescent moon: the disc less a disc set to one side
                        if math.hypot(x - sx - r * 0.45, y - sy + r * 0.25) < r * 0.88:
                            continue
                    c.set(x, y, ramp_at(ramp, 1.25 * (1 - d / r) + 0.2 - 0.25 * (y - sy) / r, x, y))
        beat = (u * 5) % 1.0
        for a in range(0, 360, 6):
            if (a // 6) % 2 != int(u * 30) % 2:
                continue
            ring = r + 3 + ((a // 6) % 3) + beat * 3
            x = sx + math.cos(math.radians(a)) * ring
            y = sy + math.sin(math.radians(a)) * ring
            c.set(x, y, self.t['ring'])

    def _shooting_star(self, c, u):
        p = ((u - 0.3) % 1.0) / 0.035
        if p > 1.4:
            return
        x0, y0, reach = self.W * 0.15, 10, self.W * 0.3
        for i in range(18):
            d = p * reach - i * 1.5
            if 0 <= d <= reach:
                c.set(x0 + d, y0 + d * 0.38, mix((60, 80, 140), (255, 255, 255), round((1 - i / 18) * 4) / 4))

    def _cloud(self, c, cl, u):
        ramp = self.t['cloud']
        cx = cl['x'] + cl['amp'] * wave(u, 1, cl['ph'])
        cy = cl['y'] + 1.0 * wave(u, 2, cl['ph'])
        w = cl['w']
        puffs = [(-0.32 * w, 1, 0.3 * w), (0, -2, 0.36 * w), (0.3 * w, 1, 0.28 * w), (-0.05 * w, 3, 0.4 * w)]
        for y in range(int(cy - 0.5 * w), int(cy + 6)):
            for x in range(int(cx - 0.75 * w), int(cx + 0.75 * w)):
                inside = 0
                for px, py, pr in puffs:
                    dx, dy = (x - cx - px) / pr, (y - cy - py) / (pr * 0.55)
                    inside = max(inside, 1 - (dx * dx + dy * dy))
                if inside > 0 and y <= cy + 4:
                    lit = 0.25 + 0.6 * inside - 0.05 * (y - cy) + 0.15 * (x - cx) / w
                    c.set(x, y, ramp_at(ramp, lit, x, y))

    def _birds(self, c, f):
        W = self.W
        p = f / LOOP
        for i, (dx, dy) in enumerate(((0, 0), (-7, 3), (-12, -2), (-17, 5), (-22, 1))):
            if W < 300 and i > 2:
                break
            x = -30 + p * (W + 60) + dx
            y = 72 + 5 * math.sin(TAU * p) + dy
            up = ((f // 4) + i) % 2 == 0
            for ox, oy in (((-2, -1), (-1, 0), (0, 0), (1, 0), (2, -1)) if up else
                           ((-2, 1), (-1, 0), (0, 0), (1, 0), (2, 1))):
                c.set(x + ox, y + oy, self.t['bird'])

    def _name(self, c, u):
        t = self.t
        x0, y0 = self.name_at
        m = self.name
        h, w = m.shape
        pad = np.zeros((h + 2, w + 2), bool)
        pad[1:-1, 1:-1] = m
        ring = (np.roll(pad, 1, 0) | np.roll(pad, -1, 0) | np.roll(pad, 1, 1) | np.roll(pad, -1, 1)) & ~pad
        c.stamp(pad | ring, x0 - 1 + 1, y0 - 1 + 2, t['shadow'])
        c.stamp(ring, x0 - 1, y0 - 1, t['outline'])
        ys, xs = np.nonzero(m)
        # Light falls from the top; a glint crosses the letters once a loop.
        sweep = -40 + ((u * 1.0) % 1.0) * (w + 160)
        for y, x in zip(ys, xs):
            lvl = 1 - y / h * 0.85
            band = x + y * 0.6 - sweep
            if 0 <= band < 5:
                lvl = 1.0
            c.set(x0 + x, y0 + y, ramp_at(t['name'], lvl, x0 + x, y0 + y))

    def _sway(self, x, y, f, u, depth=1.0):
        s = 1.1 * wave(u, 3, -x / 90.0) + 0.5 * wave(u, 7, -x / 40.0 + 0.3)
        if HOLD - 4 <= f < HOLD + GUST + 6:
            d = (x - self.gust_front(f)) / 16.0
            s += 3.2 * math.exp(-d * d) + (1.0 if d < 0 and d > -6 else 0)
        return s * depth

    def _tuft(self, c, tf, f, u):
        ramp = self.t['blade']
        sway = self._sway(tf['x'], tf['y'], f, u, 0.5)
        for side in (-1, 1):
            for i in range(tf['h']):
                c.set(tf['x'] + side * (i > 0) + sway * (i / 4), tf['y'] - i, ramp[1 + (i > 0)])
        c.set(tf['x'], tf['y'], ramp[0])

    def _bloom(self, fl, f):
        """How open a flower is: 1 full, 0 a closed bud."""
        if f < HOLD:
            return 1.0
        front = self.gust_front(f)
        if f < HOLD + GUST + BARE:
            if fl['x'] < front:
                return 0.0
            return 1.0
        return smooth((f - fl['opens']) / 7.0)

    def _bloom_label(self, c, f):
        """While the year blooms, the month being replayed rides above the bloom front."""
        start = HOLD + GUST + BARE
        if not (start <= f < LOOP - 8) or not self.flowers:
            return
        opened = [fl for fl in self.flowers if fl['opens'] <= f]
        if not opened:
            return
        last = max(opened, key=lambda fl: fl['opens'])
        names = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
        label = text_mask(f"{names[int(last['date'][5:7]) - 1]} {last['date'][:4]}")
        x = min(max(last['x'] - label.shape[1] // 2, 4), self.W - label.shape[1] - 4)
        y = int(self.crest[min(max(last['x'], 0), self.W - 1)]) - 26
        fade = f > LOOP - 20
        pad = np.zeros((7, label.shape[1] + 4), bool)
        pad[:, :] = True
        if not fade:
            c.stamp(pad, x - 2, y - 1, self.t['outline'])
            c.stamp(label, x, y, self.t['text'])
        c.set(last['x'], y + 7, self.t['outline'])
        c.set(last['x'], y + 8, self.t['outline'])

    def _flower(self, c, fl, f, u):
        stem = self.t['stem']
        x, y, h = fl['x'], fl['y'], fl['h']
        o = self._bloom(fl, f)
        depth = 0.6 + 0.12 * fl['row'] / 6
        sway = self._sway(x, y, f, u, depth) * (h / 10)
        grow = 0.65 + 0.35 * o
        top = max(2, round(h * grow))
        for i in range(top + 1):
            c.set(x + sway * (i / top) ** 1.4, y - i, stem[1 if i > top * 0.5 else 0])
        if fl['leaf'] and top > 4:
            ly = y - top // 3
            c.set(x + sway * (1 / 3) ** 1.4 + fl['leafside'], ly, stem[1])
            c.set(x + sway * (1 / 3) ** 1.4 + 2 * fl['leafside'], ly - 1, stem[1])
        hx, hy = x + sway, y - top
        self._head(c, fl, hx, hy, o)

    def _head(self, c, fl, hx, hy, o):
        light, mid, dark, heart = fl['pal']
        if self.night:
            moon = np.array([120, 140, 200], float)
            light, mid, dark = (mix(col, moon, 0.4) for col in (light, mid, dark))
            heart = mix(heart, moon, 0.3)
        hx, hy = int(round(hx)), int(round(hy))
        tier = fl['tier']
        if o < 0.2:
            c.set(hx, hy, dark if o > 0.05 else self.t['stem'][1])
            return
        if tier == 0:
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, -1), (0, 1)) if o > 0.6 else ((0, 0),):
                c.set(hx + dx, hy + dy, heart if (dx, dy) == (0, 0) else mid)
            return
        scale = 0.82 + 0.18 * fl['row'] / 6
        r = (0.0, 1.8, 2.8, 3.9)[tier] * scale * (0.45 + 0.55 * o)
        lobes = (0, 4, 5, 6)[tier]
        R = int(math.ceil(r))
        spin = fl['phase'] * TAU
        for dy in range(-R, R + 1):
            for dx in range(-R, R + 1):
                d = math.hypot(dx, dy)
                if d > r + 0.3:
                    continue
                ang = math.atan2(dy, dx) + spin
                edge = r * (0.62 + 0.38 * abs(math.cos(lobes * ang / 2)))
                if d > edge + 0.35 and d > 1.0:
                    continue
                shade = 0.72 - 0.2 * (dx + dy) / max(r, 1) - 0.3 * (d / max(r, 1)) ** 2
                c.set(hx + dx, hy + dy, ramp_at((dark, mid, light), shade, hx + dx, hy + dy))
        c.set(hx, hy, heart)
        if tier == 3 and o > 0.7:
            dk = mix(heart, (40, 20, 10), 0.35)
            for dx, dy in ((1, 0), (0, 1)):
                c.set(hx + dx, hy + dy, dk)
            c.set(hx - 1, hy, heart)
            c.set(hx, hy - 1, mix(heart, (255, 255, 255), 0.5))

    def _petals(self, c, fl, f):
        if not (HOLD <= f < HOLD + GUST + BARE + 30):
            return
        front = self.gust_front(f)
        if front < fl['x']:
            return
        start = HOLD + (fl['x'] + 30) / self.front_speed
        age = f - start
        if age < 0 or age > 34:
            return
        light, mid, _, _ = fl['pal']
        if self.night:
            light, mid = mix(light, (120, 140, 200), 0.4), mix(mid, (120, 140, 200), 0.4)
        hx, hy = fl['x'], fl['y'] - fl['h']
        for vx, vy, ph in fl['petals']:
            px = hx + vx * age + 1.5 * math.sin(age * 0.45 + ph * TAU)
            py = hy + vy * age + 0.018 * age * age + 1.2 * math.cos(age * 0.38 + ph * TAU)
            c.set(px, py, light if int(age + ph * 4) % 4 < 2 else mid)

    def _foreground(self, c, u):
        ramp = self.t['blade']
        for x, y, h, ph, shade in self.blades:
            s = 1.3 * wave(u, 3, -x / 90.0 + ph * 0.2)
            for i in range(h):
                c.set(x + s * (i / h) ** 1.5, y - i, ramp[min(2, shade if i < h - 1 else shade + 1)])

    def _butterfly(self, c, b, u):
        x = b['cx'] + b['ax'] * wave(u, b['a'], b['p'])
        y = b['cy'] + b['ay'] * wave(u, b['b'], b['q'])
        light, mid, dark = b['col']
        if self.night:
            return
        flap = wave(u, b['flap'])
        x, y = int(round(x)), int(round(y))
        if flap > 0.3:      # wings spread
            wing = ['##...##', '#L#.#L#', '.###.#.', '.##.##.']
            wing = ['MM...MM', 'MLM.MLM', '.MLDLM.', '.MM.MM.']
        elif flap > -0.4:   # half
            wing = ['.M...M.', '.LM.ML.', '..MDM..', '..M.M..']
        else:               # folded up
            wing = ['..M.M..', '..L.L..', '...D...', '.......']
        for j, row in enumerate(wing):
            for i, ch in enumerate(row):
                col = {'M': mid, 'L': light, 'D': dark}.get(ch)
                if col is not None:
                    c.set(x + i - 3, y + j - 2, col)
        c.set(x, y + 2, dark)

    def _firefly(self, c, ff, u):
        x = ff['cx'] + ff['ax'] * wave(u, ff['a'], ff['p'])
        y = ff['cy'] + ff['ay'] * wave(u, ff['b'], ff['q'])
        glow = round((0.5 + 0.5 * wave(u, ff['blink'], ff['p'])) * 4) / 4
        if glow < 0.25:
            return
        core = mix((80, 110, 40), (255, 250, 170), glow)
        c.set(x, y, core)
        if glow > 0.7:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c.set(x + dx, y + dy, (150, 190, 90))


# ---------------------------------------------------------------------------------------------
# Files


def blow_up(rgba):
    return np.repeat(np.repeat(rgba, ZOOM, 0), ZOOM, 1)


def save_anim(draw, frames, path, fps=FPS):
    imgs = [Image.fromarray(blow_up(draw(f)), 'RGBA') for f in range(frames)]
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=1000 // fps, loop=0,
                 lossless=True, quality=100, method=4)


def save_still(rgba, path):
    Image.fromarray(blow_up(rgba), 'RGBA').save(path, optimize=True)


def write_webp(scene, path, frames=LOOP):
    save_anim(scene.draw, frames, path)


def write_png(scene, path, f=0):
    save_still(scene.draw(f), path)


class Ribbon:
    """The meadow band alone, cut from the bottom of the scene: flowers, count, the bloom and its month."""

    def __init__(self, cal, profile, theme='light', W=420, H=210, weeks=None, top=96):
        self.scene = Scene(cal, {**profile, 'tagline': ''}, theme, W=W, H=H, weeks=weeks)
        self.top = top
        h = H - top
        ys, xs = np.mgrid[0:h, 0:W]
        r = 7
        a = np.ones((h, W), bool)
        for cy, cx in ((r, r), (r, W - 1 - r), (h - 1 - r, r), (h - 1 - r, W - 1 - r)):
            zone = (np.abs(ys - cy) <= r) & (np.abs(xs - cx) <= r) & ((ys < r) | (ys > h - 1 - r))
            zone &= (xs < r) if cx == r else (xs > W - 1 - r)
            a &= ~(zone & (np.hypot(ys - cy, xs - cx) > r + 0.25))
        self.alpha = a

    def draw(self, f):
        rgba = self.scene.draw(f)[self.top:].copy()
        rgba[..., 3] = np.where(self.alpha, 255, 0)
        return rgba


def save_soft(draw, frames, path, fps=15, still_at=None, q=74, lossless=False, loop=0):
    """Smooth pictures compress far better lossy; the still is a PNG for people who turn motion off."""
    imgs = [draw(f) for f in range(frames)]
    if lossless:
        imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=1000 // fps, loop=0,
                     lossless=True, quality=100, method=4)
    else:
        imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=1000 // fps, loop=loop,
                     lossless=False, quality=q, method=4, allow_mixed=True, minimize_size=True)
    imgs[still_at if still_at is not None else 0].save(Path(str(path)[:-5] + '.png'), optimize=True)


def write_garden(cal, profile, out):
    import garden as g
    for i, b in enumerate(profile.get('buttons', []), 1):
        save_soft(g.Button(b['kind'], b['label']).draw, g.BUTTON_FRAMES, out / f'button-{i}-light.webp')
    if profile.get('branch'):  # plays once when the page opens and stays in bloom
        br = g.Branch(cal)
        frames = [br.draw(f) for f in range(g.BRANCH_FRAMES)]
        cuts = br.month_cuts()
        for m in range(12):  # twelve pieces, one per month, so each can open that month's activity
            piece = [im.crop((cuts[m], 0, cuts[m + 1], im.height)) for im in frames]
            save_soft(lambda f: piece[f], g.BRANCH_FRAMES, out / f'branch-{m + 1:02d}-light.webp',
                      fps=g.BRANCH_FPS, still_at=g.BRANCH_FRAMES - 1, loop=1, q=80)
        (out / 'branch-cuts.json').write_text(json.dumps({'year': br.year, 'cuts': cuts}))
        g.Legend().draw().save(out / 'legend-light.png', optimize=True)
    elif profile.get('intro_lines'):
        save_soft(g.Intro(cal, profile).draw, g.INTRO_FRAMES, out / 'intro-light.webp')
    else:
        save_soft(g.Year(cal).draw, g.YEAR_FRAMES, out / 'garden-light.webp', still_at=g.YEAR_FRAMES - 1)
    for i, pr in enumerate(profile.get('projects', []), 1):
        save_soft(g.Card(pr).draw, g.CARD_FRAMES, out / f'card-{i}-light.webp', still_at=g.CARD_FRAMES // 3)


def write_extras(profile, theme, out, small=True):
    """Link buttons and project cards, each its own picture so each can be its own link."""
    from extras import BUTTON_LOOP, CARD_LOOP, Button, Cards
    for i, b in enumerate(profile.get('buttons', []), 1):
        btn = Button(b['kind'], b['label'], theme)
        save_anim(btn.draw, BUTTON_LOOP, out / f'button-{i}-{theme}.webp')
        save_still(btn.draw(0), out / f'button-{i}-{theme}.png')
    projects = profile.get('projects', [])
    if not projects:
        return
    for cut, suffix in ((False, ''), (True, '-small')) if small else ((False, ''),):
        cards = Cards(projects, theme, small=cut)
        frames = [cards.slices(f) for f in range(CARD_LOOP)]
        for i in range(len(projects)):
            imgs = [Image.fromarray(blow_up(fr[i]), 'RGBA') for fr in frames]
            imgs[0].save(out / f'card-{i + 1}-{theme}{suffix}.webp', save_all=True, append_images=imgs[1:],
                         duration=1000 // FPS, loop=0, lossless=True, quality=100, method=4)
            if not cut:
                imgs[len(imgs) // 2 - 15].save(out / f'card-{i + 1}-{theme}.png', optimize=True)


def attr(s):
    return (str(s).replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;'))


def picture(base, name, alt, size, small=False, dark=True):
    """Still for reduced motion, a phone cut if there is one, light or dark by the reader's theme."""
    f = lambda n: f'{base}/{n}'
    if not dark:  # one look in both themes
        srcs = [f'<source media="(prefers-reduced-motion: reduce)" srcset="{f(name + "-light.png")}">']
        if small:
            srcs.append(f'<source media="(max-width: 543px)" srcset="{f(name + "-light-small.webp")}">')
        return f'<picture>{"".join(srcs)}<img alt="{attr(alt)}" src="{f(name + "-light.webp")}" {size}></picture>'
    srcs = [f'<source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="{f(name + "-dark.png")}">',
            f'<source media="(prefers-reduced-motion: reduce)" srcset="{f(name + "-light.png")}">']
    if small:
        srcs += [f'<source media="(max-width: 543px) and (prefers-color-scheme: dark)" srcset="{f(name + "-dark-small.webp")}">',
                 f'<source media="(max-width: 543px)" srcset="{f(name + "-light-small.webp")}">']
    srcs.append(f'<source media="(prefers-color-scheme: dark)" srcset="{f(name + "-dark.webp")}">')
    return f'<picture>{"".join(srcs)}<img alt="{attr(alt)}" src="{f(name + "-light.webp")}" {size}></picture>'


def link(href, inner):
    return f'<a href="{attr(href)}">{inner}</a>'


MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']


def branch_row(login, profile, base):
    """The branch as twelve pieces with no space between them; each opens that month on the profile's
    activity list. The year and widths come from the drawing, so they stay right as the year turns."""
    import calendar
    year = int(profile.get('_branch_year') or dt.date.today().year)
    cuts = profile.get('_branch_cuts') or [round(1125 * m / 12) for m in range(13)]
    full = cuts[-1]
    parts = []
    for m in range(12):
        last = calendar.monthrange(year, m + 1)[1]
        href = (f'https://github.com/{login}?tab=overview&from={year}-{m + 1:02d}-01'
                f'&to={year}-{m + 1:02d}-{last:02d}')
        pct = (cuts[m + 1] - cuts[m]) / full * 99.6
        alt = f'{MONTHS[m]} {year} on my branch: open what I built that month'
        parts.append(link(href, picture(base, f'branch-{m + 1:02d}', alt, f'width="{pct:.2f}%"', dark=False)))
    return ''.join(parts)


def readme(login, profile, base):
    alt = (f"{profile['name']}. A year of GitHub contributions growing as a wildflower meadow, "
           f"one flower for every day with a contribution.")
    painting = profile.get('style') == 'painting'
    dark = not painting
    if painting:
        h = profile['hero']
        hero = (f'<picture><source media="(prefers-reduced-motion: reduce)" srcset="{attr(h["still"])}">'
                f'<img alt="{attr(h["alt"])}" src="{attr(h["src"])}" width="100%"></picture>')
    else:
        hero = picture(base, 'meadow', alt, 'width="100%"', small=True)
    if profile.get('hero_link'):
        hero = link(profile['hero_link'], hero)
    lines = ['<!-- Drawn by meadow/meadow.py from profile.json. Edit profile.json, not this file. -->', '',
             f'<p align="center">{hero}</p>', '']
    if painting and profile.get('branch'):
        lines += [f'<h3 align="center">{attr(profile.get("tagline", ""))}</h3>', '']
        for ln in profile.get('lines', []):
            lines += [f'<p align="center">{attr(ln)}</p>', '']
        lines += [f'<p align="center">{branch_row(login, profile, base)}</p>', '']
        legend = ('<img alt="Flower colours: pink for commits, gold for pull requests, blue for new repos, '
                  f'violet for issues. Tap a month to see that work." src="{base}/legend-light.png" width="62%">')
        lines += [f'<p align="center">{legend}</p>', '']
    elif painting and profile.get('intro_lines'):  # the introduction picture follows the painting directly
        intro_alt = (f"{profile.get('full_name', profile['name'])}. " + ' '.join(profile['intro_lines']) +
                     " Along the bottom, one flower for each week I built something, bigger in busier weeks.")
        intro = picture(base, 'intro', intro_alt, 'width="100%"', dark=False)
        if profile.get('intro_link'):
            intro = link(profile['intro_link'], intro)
        lines += [f'<p align="center">{intro}</p>', '']
    elif painting and profile.get('tagline'):
        lines += [f'<h3 align="center">{attr(profile["tagline"])}</h3>', '']
    for para in profile.get('intro', []):
        lines += [para, '']
    buttons = [(link if b.get('url') else (lambda u, x: x))(b.get('url'), picture(base, f'button-{i}', b.get('alt', b['label']),
                                      'height="40"' if painting else 'height="36"', dark=dark))
               for i, b in enumerate(profile.get('buttons', []), 1)]
    if buttons:
        lines += [f'<p{" align=\"center\"" if painting else ""}>{"&nbsp;".join(buttons)}</p>', '']
    if profile.get('visitor_garden'):  # drawn live by a small Cloudflare Worker that keeps only a count
        lines += [f'<p align="center"><img alt="Visitor garden: every visit to this page plants one tiny flower" '
                  f'src="{attr(profile["visitor_garden"])}" width="100%"></p>', '']
    for title, items in profile.get('sections', {}).items():
        lines += [f'**{title}**', ''] + [f'- {i}' for i in items] + ['']
    if painting and not profile.get('intro_lines') and not profile.get('branch'):
        garden_alt = (f"My last year on GitHub as a meadow: one flower for every day with a contribution. "
                      f"Redrawn every 6 hours.")
        garden = picture(base, 'garden', garden_alt, 'width="100%"', dark=False)
        lines += [f'<p>{link(profile.get("garden_link", f"https://github.com/{login}"), garden)}</p>', '']
    projects = profile.get('projects', [])
    if projects and painting:
        if profile.get('projects_title'):
            lines += [f"### {profile['projects_title']}", '']
        cards = [link(pr['url'], picture(base, f'card-{i}', f"{pr['name']}: {' '.join(pr['about'])}", 'width="49%"', dark=False))
                 for i, pr in enumerate(projects, 1)]
        rows = [' '.join(cards[k:k + 2]) for k in range(0, len(cards), 2)]
        lines += [f'<p align="center">{"<br>".join(rows)}</p>', '']
        projects = []
    if projects:
        width = f'width="{100 // len(projects)}%"'
        if profile.get('projects_title'):
            lines += [f"**{profile['projects_title']}**", '']
        # One line with no spaces, so the slices meet as one picture.
        cards = ''.join(link(pr['url'], picture(base, f'card-{i}', f"{pr['name']}: {' '.join(pr['about']).lower()}",
                                                width, small=True, dark=dark))
                        for i, pr in enumerate(projects, 1))
        lines += [f'<p>{cards}</p>', '']
    return '\n'.join(lines).rstrip() + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--login', help='GitHub login (default: $LOGIN or profile.json "login")')
    ap.add_argument('--profile', default='profile.json')
    ap.add_argument('--calendar', help='a saved calendar JSON instead of fetching from GitHub')
    ap.add_argument('--save-calendar', help='write the fetched calendar to this JSON file')
    ap.add_argument('--out', default='dist')
    ap.add_argument('--readme', help='also write the README here')
    ap.add_argument('--only', choices=['light', 'dark'], help='draw one theme (for quick previews)')
    ap.add_argument('--no-small', action='store_true', help='skip the phone cut')
    ap.add_argument('--kinds', help='a saved kinds-of-work JSON instead of asking the API (for previews)')
    a = ap.parse_args()

    import os
    profile = json.loads(Path(a.profile).read_text())
    login = a.login or os.environ.get('LOGIN') or profile.get('login')
    if a.calendar:
        cal = json.loads(Path(a.calendar).read_text())
    else:
        cal = fetch_calendar(login)
    if profile.get('branch'):
        year = cal['days'][-1]['date'][:4]
        cal['kinds'] = json.loads(Path(a.kinds).read_text()) if a.kinds else fetch_kinds(login, year)
        if cal['kinds']:
            print(f"  kinds of work: {sum(sum(v.values()) for v in cal['kinds'].values())} public contributions sorted")
    if a.save_calendar:
        Path(a.save_calendar).write_text(json.dumps(cal))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    painting = profile.get('style') == 'painting'
    themes = ['light'] if painting else ['light', 'dark']
    for theme in ([a.only] if a.only else themes):
        if painting:  # the painting stays on top; the soft pieces under it match its look
            write_garden(cal, profile, out)
            print(f'  drew the painted pieces ({time.time() - started:.0f}s)')
            continue
        wide = Scene(cal, profile, theme)
        write_png(wide, out / f'meadow-{theme}.png')
        write_webp(wide, out / f'meadow-{theme}.webp')
        if not a.no_small:
            phone = Scene(cal, profile, theme, W=240, H=210, weeks=28)
            write_webp(phone, out / f'meadow-{theme}-small.webp')
        write_extras(profile, theme, out, small=not a.no_small)
        print(f'  drew {theme} ({time.time() - started:.0f}s)')
    if a.readme:
        base = f'https://raw.githubusercontent.com/{login}/{login}/output'
        cuts_file = out / 'branch-cuts.json'
        if cuts_file.exists():
            got = json.loads(cuts_file.read_text())
            profile['_branch_year'], profile['_branch_cuts'] = got['year'], got['cuts']
        Path(a.readme).write_text(readme(login, profile, base))
    print(f'Drew {login}: {cal["total"]:,} contributions, {sum(1 for d in cal["days"] if d["count"])} days with flowers.')


if __name__ == '__main__':
    main()
