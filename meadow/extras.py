"""Clickable pieces drawn in the meadow's style: link buttons and a strip of project cards.

Each piece is its own picture so the README can wrap each one in a link (GitHub has no image maps).
The cards are cut from one strip, so side by side they read as a single picture, and each slice
links to its own project.
"""
from __future__ import annotations

import math

import numpy as np

from meadow import (BAYER, THEMES, TAU, Canvas, hexes, mix, ramp_at, ramp_field, text_mask,
                    text_width, wave)

CARD_LOOP = 150   # 6 seconds at 25 fps
BUTTON_LOOP = 75  # 3 seconds

PLATE = {'light': hexes('#3b2357', '#4a2d6b'), 'dark': hexes('#070a18', '#0e1530')}
INK = {'light': hexes('#fff4dc')[0], 'dark': hexes('#e6ecff')[0]}
SOFT = {'light': hexes('#f2b9d0')[0], 'dark': hexes('#8fa3d6')[0]}


def scale2(mask):
    return np.repeat(np.repeat(mask, 2, 0), 2, 1)


def rounded_alpha(h, w, r, left=True, right=True):
    ys, xs = np.mgrid[0:h, 0:w]
    a = np.ones((h, w), bool)
    corners = []
    if left:
        corners += [(r, r), (h - 1 - r, r)]
    if right:
        corners += [(r, w - 1 - r), (h - 1 - r, w - 1 - r)]
    for cy, cx in corners:
        zone = (np.abs(ys - cy) <= r) & (np.abs(xs - cx) <= r) & ((ys < r) | (ys > h - 1 - r))
        zone &= (xs < r) if cx == r else (xs > w - 1 - r)
        a &= ~(zone & (np.hypot(ys - cy, xs - cx) > r + 0.25))
    return a


# ---------------------------------------------------------------------------------------------
# Link buttons

ICONS = {
    'x': ['#.....#', '.#...#.', '..#.#..', '...#...', '..#.#..', '.#...#.', '#.....#'],
    'linkedin': ['#######', '#.#####', '#######', '#.#..##', '#.#.#.#', '#.#.#.#', '#######'],
    'website': ['..#.#..', '.##.##.', '#..#..#', '.##o##.', '#..#..#', '.##.##.', '..#.#..'],
    'github': ['.#####.', '#.#.#.#', '#######', '#.....#', '#.....#', '.##.##.', '..#.#..'],
}


class Button:
    def __init__(self, kind, label, theme):
        self.kind, self.theme = kind, theme
        self.label = text_mask(label)
        self.icon = ICONS[kind]
        self.h = 15
        self.w = 6 + 7 + 4 + self.label.shape[1] + 7
        self.alpha = rounded_alpha(self.h, self.w, 4)
        t = THEMES[theme]
        self.fill = (hexes('#fff6dc', '#ffe1a8', '#ffc98a') if theme == 'light'
                     else hexes('#2c4672', '#1d335d', '#132144'))
        self.edge = t['outline'] if theme == 'light' else hexes('#9fb4e6')[0]
        self.ink = t['outline'] if theme == 'light' else hexes('#e6ecff')[0]
        self.accent = {'x': self.ink, 'linkedin': hexes('#2f6fb3')[0],
                       'website': hexes('#d63a55')[0], 'github': self.ink}[kind]

    def draw(self, f):
        h, w = self.h, self.w
        ys, xs = np.mgrid[0:h, 0:w]
        c = Canvas(ramp_field(self.fill, ys / (h - 1), xs, ys))
        edge = ~self.alpha | (ys == 0) | (ys == h - 1) | (xs == 0) | (xs == w - 1)
        ring = np.zeros((h, w), bool)
        a = self.alpha
        ring |= a & ~np.roll(a, 1, 0) | a & ~np.roll(a, -1, 0) | a & ~np.roll(a, 1, 1) | a & ~np.roll(a, -1, 1)
        ring |= a & ((ys == 0) | (ys == h - 1) | (xs == 0) | (xs == w - 1))
        c.px[ring] = self.edge
        # A glint runs across once a loop.
        p = (f / BUTTON_LOOP) * (w + 40) - 20
        band = a & ~ring & (np.abs(xs + ys * 0.7 - p) < 2.5)
        c.px[band] = mix(c.px[band], (255, 255, 255), 0.55)
        for y, row in enumerate(self.icon):
            for x, ch in enumerate(row):
                if ch == '#':
                    c.set(6 + x, 4 + y, self.accent)
                elif ch == 'o':
                    c.set(6 + x, 4 + y, hexes('#ffcf5a')[0])
        if self.kind == 'website':  # the flower nods
            if wave(f / BUTTON_LOOP, 2) > 0.6:
                c.set(9, 3, self.accent)
        c.stamp(self.label, 6 + 7 + 4, 5, self.ink)
        return np.dstack([c.px, np.where(a, 255, 0).astype(np.uint8)])


# ---------------------------------------------------------------------------------------------
# Project cards

CW, CH, SCENE = 108, 100, 62


class Cards:
    """A strip of project cards over one continuous little landscape, cut into one picture each."""

    def __init__(self, projects, theme, small=False):
        self.p, self.theme, self.small = projects, theme, small
        self.t = THEMES[theme]
        self.n = len(projects)
        self.W, self.H = CW * self.n, CH
        W, H = self.W, self.H
        ys, xs = np.mgrid[0:H, 0:W]
        self.ground_y = np.round(SCENE - 12 - 2 * np.sin(xs[0] / 23.0 + 0.6) - 1.5 * np.sin(xs[0] / 9.0)).astype(int)
        base = ramp_field(self.t['sky'], np.clip(ys / SCENE * 0.95 + 0.05, 0, 1), xs, ys)
        g = ys >= self.ground_y[xs]
        base[g] = ramp_field(self.t['ground'], np.clip(1 - (ys - self.ground_y[xs]) / 14, 0, 1), xs, ys)[g]
        rim = g & (ys - self.ground_y[xs] < 1)
        base[rim] = self.t['rim'][0]
        plate = ys >= SCENE
        base[plate] = ramp_field(PLATE[theme], np.clip((ys - SCENE) / 30, 0, 1), xs, ys)[plate]
        base[ys == SCENE] = self.t['rim'][1] if theme == 'light' else hexes('#4a6a9a')[0]
        # Hairline gaps between cards, drawn as darker seams so each card reads as a card.
        for i in range(1, self.n):
            base[:, i * CW] = mix(base[:, i * CW], (0, 0, 0), 0.35)
        self.base = base
        self.alpha = rounded_alpha(H, W, 6)
        self.names = [scale2(text_mask(pr['name'])) for pr in projects]
        self.lines = [[text_mask(line) for line in pr['about']] for pr in projects]
        self.stars = []
        if self.t['night']:
            rnd = np.random.default_rng(3)
            self.stars = [(int(x), int(y), float(p)) for x, y, p in
                          zip(rnd.integers(0, W, W // 6), rnd.integers(0, SCENE - 20, W // 6), rnd.random(W // 6))]

    def draw(self, f):
        u = f / CARD_LOOP
        c = Canvas(self.base)
        for x, y, p in self.stars:
            if wave(u, 3, p) > -0.3:
                c.set(x, y, hexes('#c4d2f4')[0])
        for i, pr in enumerate(self.p):
            x0 = i * CW
            getattr(self, '_' + pr['art'])(c, x0, f, u)
            name = self.names[i]
            nx = x0 + (CW - name.shape[1]) // 2
            ny = SCENE + 5 if not self.small else SCENE + 12
            c.stamp(name, nx + 1, ny + 1, hexes('#000000')[0])
            c.stamp(name, nx, ny, INK[self.theme])
            if not self.small:
                for k, line in enumerate(self.lines[i]):
                    c.stamp(line, x0 + (CW - line.shape[1]) // 2, SCENE + 18 + k * 7, SOFT[self.theme])
            # A little arrow says "this goes somewhere".
            ax, ay = x0 + CW - 9, SCENE + 6 if self.small else CH - 8
            if not self.small:
                bob = 1 if wave(u, 3, i * 0.2) > 0 else 0
                for dx, dy in ((0, 0), (1, 1), (2, 2), (1, 3), (0, 4)):
                    c.set(ax + dx + bob, ay - 2 + dy, INK[self.theme])
        return np.dstack([c.px, np.where(self.alpha, 255, 0).astype(np.uint8)])

    def slices(self, f):
        full = self.draw(f)
        return [full[:, i * CW:(i + 1) * CW] for i in range(self.n)]

    # The art is drawn at double pixel size, so it reads at card size: art units are 2x2 pixels.
    def _art(self, c, x0):
        return Big(c, x0, self.ground_y[x0:x0 + CW])

    def _bouncer(self, c, x0, f, u):
        a = self._art(c, x0)
        gy = a.gy
        gate = 32
        post = hexes('#6b3d30', '#c2834f')
        for gx in (gate, gate + 7):
            for y in range(gy - 9, gy + 1):
                a.set(gx, y, post[1] if gx == gate else post[0])
            a.set(gx, gy - 10, hexes('#ffcf5a')[0])
        for x in range(gate + 1, gate + 7):  # velvet rope
            a.set(x, gy - 6 + (1 if gate + 2 < x < gate + 5 else 0), hexes('#d63a55')[0])
        bx = gate + 10  # the bouncer
        suit, skin = hexes('#2a1f3a')[0], hexes('#e6b67c')[0]
        for y in range(gy - 10, gy + 1):
            for x in range(bx, bx + 5):
                a.set(x, y, skin if y < gy - 7 else suit)
        for x in range(bx, bx + 5):
            a.set(x, gy - 9, hexes('#111111')[0])
        half = CARD_LOOP // 2
        k, t = divmod(f, half)
        allowed = k % 2 == 0
        col = hexes('#5fe39b')[0] if allowed else hexes('#ff6b6b')[0]
        stop = gate - 4
        if t < 36:
            x = 2 + (stop - 2) * t / 36
        elif allowed:
            x = stop + (t - 36) * 0.9
        else:
            x = stop - (t - 36) * 0.8
            if t < 48:
                for ax in range(bx - 3, bx):
                    a.set(ax, gy - 5, suit)
        legs = (f // 3) % 2
        y = gy - 3
        for dx in range(3):  # a little crawler bot with an antenna
            a.set(x + dx, y, col)
            a.set(x + dx, y + 1, col)
        a.set(x + (1 if allowed or t < 36 else 1), y, hexes('#111111')[0])
        a.set(x + 1, y - 1, col)
        a.set(x + (0 if legs else 2), y + 2, col)
        if 34 <= t < 58:
            mark = ['..#', '#.#', '.#.'] if allowed else ['#.#', '.#.', '#.#']
            for j, row in enumerate(mark):
                for i, ch in enumerate(row):
                    if ch == '#':
                        a.set(gate + 2 + i, gy - 15 + j, col)

    def _mail(self, c, x0, f, u):
        a = self._art(c, x0)
        gy = a.gy
        trays = [(8, hexes('#4a8cff')[0]), (23, hexes('#5fe39b')[0]), (38, hexes('#ffb340')[0])]
        for tx, col in trays:
            for x in range(tx, tx + 9):
                a.set(x, gy, mix(col, (0, 0, 0), 0.25))
                a.set(x, gy - 1, col)
            a.set(tx, gy - 2, col)
            a.set(tx + 8, gy - 2, col)
        paper = hexes('#fffbf0')[0]
        third = CARD_LOOP // 3
        for k in range(3):
            t = (f - k * third) % CARD_LOOP
            tx, col = trays[(k * 2) % 3]
            if t >= 50:
                continue
            cx = 27
            if t < 20:
                x, y = cx, 1 + t * 0.55
            else:
                p = min(1.0, (t - 20) / 24)
                x = cx + (tx + 4 - cx) * p
                y = 12 + (gy - 6 - 12) * p
            for dy in range(4):
                for dx in range(-3, 4):
                    a.set(x + dx, y + dy, paper)
            for dx, dy in ((-3, 0), (-2, 1), (-1, 2), (0, 2), (1, 2), (2, 1), (3, 0)):
                a.set(x + dx, y + dy, col)

    def _void(self, c, x0, f, u):
        a = self._art(c, x0)
        cx, cy, r = 27, 12, 6
        for y in range(cy - r - 1, cy + r + 2):
            for x in range(cx - r - 1, cx + r + 2):
                d = math.hypot(x - cx, y - cy)
                if d <= r:
                    a.set(x, y, hexes('#000000')[0])
                elif d <= r + 1.1 and int((math.atan2(y - cy, x - cx) / TAU + u * 2) * 12) % 2 == 0:
                    a.set(x, y, hexes('#7f6bd6')[0])
        for k in range(12):
            p = (u * 2 + k / 12) % 1.0
            rad = r + 1 + (1 - p) * 16
            ang = k * 2.4 + p * 5.0
            a.set(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.6,
                  mix((110, 90, 180), (255, 255, 255), 1 - p))

    def _stack(self, c, x0, f, u):
        a = self._art(c, x0)
        gy, cx = a.gy, 27
        paper, line, edge = hexes('#fffbf0')[0], hexes('#b9a7d6')[0], hexes('#6a5a8a')[0]
        for k in range(3):
            y = gy - 1 - k * 2
            for x in range(cx - 8, cx + 9):
                a.set(x + (k % 2), y, paper)
                a.set(x + (k % 2), y + 1, edge)
        t = f % CARD_LOOP
        top = gy - 1 - 3 * 2
        py0 = top - 11
        # A blank page slides in, gets written, then flies off to the web (out of the card).
        if t < 14:
            px, py = cx, -11 + (py0 + 11) * (t / 14)
        elif t < 104:
            px, py = cx, py0
        else:
            p = (t - 104) / 30
            px, py = cx + 40 * p * p, py0 - 6 * math.sin(math.pi * min(p, 1))
        if px - 7 < CW // 2:
            for y in range(int(py), int(py) + 10):
                for x in range(int(px) - 7, int(px) + 8):
                    a.set(x, y, paper)
            for j in range(3):
                length = 11 if t >= 104 else min(11, max(0, (t - 14 - j * 28) * 0.45))
                for x in range(int(length)):
                    a.set(px - 5 + x, py + 2 + j * 3, line)
            if 14 <= t < 104:
                pen = min(2, (t - 14) // 28)
                pl = min(11, max(0, (t - 14 - pen * 28) * 0.45))
                for d in range(4):
                    a.set(px - 5 + pl + d * 0.5, py + 2 + pen * 3 - d,
                          hexes('#d63a55')[0] if d < 3 else hexes('#2a1f3a')[0])
        if 112 <= t < 140 and (t // 4) % 2 == 0:  # a sparkle as it goes live
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                a.set(cx + 12 + dx, top - 14 + dy, hexes('#ffcf5a')[0])


class Big:
    """Draws in 2x2 blocks inside one card's scene, with its own ground line."""

    def __init__(self, c, x0, ground):
        self.c, self.x0 = c, x0
        self.gy = int(round(float(np.median(ground)) / 2)) - 1

    def set(self, x, y, col):
        x, y = int(round(x)), int(round(y))
        if not (0 <= x < CW // 2 and 0 <= y < SCENE // 2):
            return
        for dy in (0, 1):
            for dx in (0, 1):
                self.c.set(self.x0 + 2 * x + dx, 2 * y + dy, col)
