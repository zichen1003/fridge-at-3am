#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A program that draws ONE image: the inside of a fridge at 3 a.m., where the
food is living its secret night life -- the pickles' poker game.

Pure standard library (no PIL, no network, no randomness, no wall clock), so
it runs in the grader's python:3.13-slim sandbox exactly as it runs here.
Writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png), 1024x1024,
mode 0644, byte-identical on every run.

The joke, readable in two seconds at thumbnail size: three pickles around a
tiny table on the middle shelf, playing poker under the fridge bulb -- the
dealer in sunglasses, cards fanned, chips stacked -- while the milk carton
stands guard at the shelf's edge, the cake upstairs pretends its missing
slice never happened, and the wall clock says 3:00.
"""

import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette
INK = (28, 32, 44)          # night outside the fridge / frame
FRAME_LINE = (64, 74, 96)
WALL_TOP = (247, 235, 203)
WALL_BOT = (233, 210, 164)
SHELF = (238, 232, 214)
SHELF_EDGE = (255, 255, 255)
SHELF_SHADOW = (201, 183, 143)
WOOD = (160, 106, 53)
WOOD_DARK = (122, 74, 34)
WOOD_LIGHT = (176, 122, 66)
PICKLE = (98, 168, 60)
PICKLE_DARK = (74, 127, 44)
PICKLE_LIGHT = (140, 193, 82)
PICKLE_FACE = (47, 74, 30)
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
RED = (214, 69, 69)
BLUE = (58, 111, 216)
GLOW = (255, 233, 168)
BULB = (255, 243, 196)
MILK = (247, 245, 238)
MILK_SHADE = (220, 230, 238)
CAKE_CREAM = (247, 227, 176)
FROST = (242, 160, 181)
CHERRY = (214, 58, 58)
GLASS = (207, 224, 218)
JAM_RED = (179, 64, 46)
MUSTARD = (217, 164, 65)
GRAPE = (122, 74, 140)
CHEESE = (247, 205, 92)
TOMATO = (214, 72, 48)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


class Canvas:
    """A plain RGB bytearray canvas with fast span fills."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.fill(bg)

    def fill(self, c):
        row = bytes(c) * self.w
        self.px[:] = row * self.h

    def hspan(self, y, x0, x1, c):
        if y < 0 or y >= self.h:
            return
        x0 = clamp(int(x0), 0, self.w)
        x1 = clamp(int(x1), 0, self.w)
        if x1 <= x0:
            return
        row = bytes(c) * (x1 - x0)
        o = (y * self.w + x0) * 3
        self.px[o:o + len(row)] = row

    def rect(self, x0, y0, x1, y1, c):
        for y in range(clamp(int(y0), 0, self.h), clamp(int(y1), 0, self.h)):
            self.hspan(y, x0, x1, c)

    def vgrad(self, x0, y0, x1, y1, c0, c1):
        h = y1 - y0
        for y in range(y0, y1):
            t = (y - y0) / max(1, h - 1)
            c = tuple(int(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
            self.hspan(y, x0, x1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        if rx <= 0 or ry <= 0:
            return
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            if t < 0:
                continue
            dx = int(rx * math.sqrt(t))
            self.hspan(cy + dy, cx - dx, cx + dx, c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def rrect(self, x0, y0, x1, y1, r, c):
        r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
        self.rect(x0 + r, y0, x1 - r, y1, c)
        self.rect(x0, y0 + r, x1, y1 - r, c)
        self.ellipse(x0 + r, y0 + r, r, r, c)
        self.ellipse(x1 - r, y0 + r, r, r, c)
        self.ellipse(x0 + r, y1 - r, r, r, c)
        self.ellipse(x1 - r, y1 - r, r, r, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, ya = pts[i]
                x1, yb = pts[(i + 1) % n]
                if (ya <= y < yb) or (yb <= y < ya):
                    t = (y - ya) / (yb - ya)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self.hspan(y, xs[j], xs[j + 1], c)

    def line(self, x0, y0, x1, y1, w, c):
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        steps = max(1, int(dist / max(1, w // 3)))
        r = max(1, w // 2)
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(int(x0 + dx * t), int(y0 + dy * t), r, r, c)

    def arc(self, cx, cy, r, a0, a1, w, c):
        steps = max(8, int(abs(a1 - a0) * r / 6))
        rr = max(1, w // 2)
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.ellipse(int(cx + r * math.cos(a)),
                         int(cy + r * math.sin(a)), rr, rr, c)

    def glow(self, cx, cy, rx, ry, color, peak):
        """Soft radial glow blended into the pixels already drawn."""
        x0, x1 = clamp(cx - rx, 0, self.w), clamp(cx + rx, 0, self.w)
        y0, y1 = clamp(cy - ry, 0, self.h), clamp(cy + ry, 0, self.h)
        for y in range(y0, y1):
            dy = (y - cy) / ry
            for x in range(x0, x1):
                dx = (x - cx) / rx
                d2 = dx * dx + dy * dy
                if d2 >= 1.0:
                    continue
                a = peak * (1.0 - d2)
                o = (y * self.w + x) * 3
                for k in range(3):
                    self.px[o + k] = int(self.px[o + k] * (1.0 - a)
                                         + color[k] * a)


# ---------------------------------------------------------------- pieces
def rot_card(cv, cx, cy, ang_deg, pip=RED):
    """One playing card, tilted, with a red diamond pip."""
    a = math.radians(ang_deg)
    ca, sa = math.cos(a), math.sin(a)
    hw, hh = 25, 34
    pts = []
    for sx, sy in [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]:
        pts.append((cx + sx * ca - sy * sa, cy + sx * sa + sy * ca))
    # soft grey edge, then the white face
    big = []
    hw2, hh2 = hw + 3, hh + 3
    for sx, sy in [(-hw2, -hh2), (hw2, -hh2), (hw2, hh2), (-hw2, hh2)]:
        big.append((cx + sx * ca - sy * sa, cy + sx * sa + sy * ca))
    cv.poly(big, (201, 201, 201))
    cv.poly(pts, WHITE)
    px, py = cx, cy
    cv.poly([(px, py - 13), (px + 9, py), (px, py + 13), (px - 9, py)], pip)
    # small corner pip, rotated the same way
    ox, oy = -hw + 9, -hh + 10
    qx = cx + ox * ca - oy * sa
    qy = cy + ox * sa + oy * ca
    cv.poly([(qx, qy - 6), (qx + 4, qy), (qx, qy + 6), (qx - 4, qy)], pip)


def chip(cv, cx, cy, r, color):
    cv.ellipse(cx, cy, r, r, color)
    cv.ellipse(cx, cy, int(r * 0.62), int(r * 0.62), WHITE)
    cv.ellipse(cx, cy, int(r * 0.34), int(r * 0.34), color)


def chip_stack(cv, cx, cy, colors):
    for i, col in enumerate(colors):
        chip(cv, cx, cy - i * 11, 17, col)


def pickle(cv, cx, cy, rx, ry, look, sunglasses=False, visor=False):
    """A pickle character. look: -1 glances left, +1 glances right."""
    cv.ellipse(cx, cy, rx, ry, PICKLE)
    # bumpy skin
    for bx, by, br in [(-rx + 8, -ry // 3, 6), (rx - 9, ry // 4, 6),
                       (-rx // 3, -ry + 9, 5), (rx // 2, -ry + 12, 5),
                       (-rx + 10, ry // 2, 5), (rx - 8, -ry // 2, 5)]:
        cv.ellipse(cx + bx, cy + by, br, br, PICKLE_DARK)
    # pale belly
    cv.ellipse(cx, cy + ry // 3, int(rx * 0.62), int(ry * 0.55), PICKLE_LIGHT)
    # eyes, pupils glancing toward the table
    ey = cy - ry // 3
    ex = rx // 3
    for s in (-1, 1):
        cv.circle(cx + s * ex, ey, 14, WHITE)
        cv.circle(cx + s * ex + look * 5, ey + 3, 6, BLACK)
    if sunglasses:
        for s in (-1, 1):
            cv.rrect(cx + s * ex - 13, ey - 9, cx + s * ex + 13, ey + 9, 5, BLACK)
        cv.line(cx - ex, ey, cx + ex, ey, 4, BLACK)
    else:
        # raised eyebrows: this is serious poker
        for s in (-1, 1):
            cv.line(cx + s * ex - 10, ey - 20, cx + s * ex + 10, ey - 24, 4,
                    PICKLE_FACE)
    # smile
    cv.arc(cx, cy + ry // 4, rx // 3, math.pi * 0.15, math.pi * 0.85, 5,
           PICKLE_FACE)
    if visor:
        cv.ellipse(cx, cy - ry + 4, int(rx * 0.85), 12, PICKLE_DARK)
        cv.rect(cx - rx, cy - ry + 2, cx + rx, cy - ry + 10, PICKLE_DARK)


def clock_3am(cv, cx, cy, r):
    cv.circle(cx + 4, cy + 5, r, (120, 100, 60))          # wall shadow
    cv.circle(cx, cy, r, (46, 42, 38))                    # rim
    cv.circle(cx, cy, r - 5, WHITE)                       # face
    for h in range(12):                                    # hour ticks
        a = math.radians(h * 30)
        ln = 12 if h % 3 == 0 else 7
        cv.line(cx + int((r - 12) * math.sin(a)),
                cy - int((r - 12) * math.cos(a)),
                cx + int((r - 12 - ln) * math.sin(a)),
                cy - int((r - 12 - ln) * math.cos(a)),
                4 if h % 3 == 0 else 3, BLACK)
    cv.line(cx, cy, cx + 26, cy, 8, BLACK)                # hour hand -> 3
    cv.line(cx, cy, cx, cy - 38, 6, BLACK)                # minute hand -> 12
    cv.circle(cx, cy, 5, BLACK)


def milk_carton(cv, x, y_base):
    """The milk, standing guard at the shelf's edge, arms crossed."""
    cv.rrect(x, y_base - 190, x + 104, y_base, 8, MILK)
    cv.rect(x + 82, y_base - 190, x + 104, y_base, MILK_SHADE)
    cv.poly([(x, y_base - 190), (x + 104, y_base - 190),
             (x + 78, y_base - 236), (x + 26, y_base - 236)], (232, 237, 242))
    cv.rect(x + 44, y_base - 248, x + 60, y_base - 236, BLUE)   # cap
    cv.rect(x, y_base - 128, x + 104, y_base - 92, RED)         # label band
    cv.circle(x + 52, y_base - 110, 14, WHITE)
    cv.circle(x + 52, y_base - 110, 6, BLUE)
    # stern eyes + angry brows
    for s in (-1, 1):
        cv.circle(x + 52 + s * 20, y_base - 158, 7, BLACK)
        cv.line(x + 52 + s * 20 - 11, y_base - 174,
                x + 52 + s * 20 + 11, y_base - 168, 4, BLACK)
    # crossed arms
    cv.line(x + 12, y_base - 78, x + 92, y_base - 52, 11, (216, 213, 204))
    cv.line(x + 92, y_base - 78, x + 12, y_base - 52, 11, (216, 213, 204))
    cv.rect(x + 14, y_base, x + 34, y_base + 8, (60, 60, 60))
    cv.rect(x + 70, y_base, x + 90, y_base + 8, (60, 60, 60))


def shelf(cv, y):
    cv.rect(56, y, 968, y + 26, SHELF)
    cv.rect(56, y + 20, 968, y + 26, SHELF_EDGE)
    cv.rect(56, y + 26, 968, y + 34, SHELF_SHADOW)
    cv.rect(56, y + 34, 968, y + 38, (222, 206, 168))


# ---------------------------------------------------------------- scene
def draw_scene(cv):
    # night frame around the fridge opening
    cv.fill(INK)
    cv.vgrad(36, 36, 988, 988, WALL_TOP, WALL_BOT)
    cv.rect(36, 36, 988, 42, FRAME_LINE)
    cv.rect(36, 982, 988, 988, FRAME_LINE)
    cv.rect(36, 36, 42, 988, FRAME_LINE)
    cv.rect(982, 36, 988, 988, FRAME_LINE)

    # fridge bulb glow, spilling down over everything
    cv.glow(512, 92, 340, 280, GLOW, 0.65)
    cv.glow(512, 690, 380, 130, GLOW, 0.16)

    # --- wall clock: 3:00 a.m. ---
    clock_3am(cv, 168, 182, 54)

    # --- top shelf: the cake pretending it was never touched ---
    shelf(cv, 396)
    # cake plate + body
    cv.ellipse(240, 398, 100, 16, WHITE)
    cv.rrect(165, 302, 315, 394, 10, CAKE_CREAM)
    cv.rrect(165, 302, 315, 338, 10, FROST)
    for dx in (178, 205, 232, 259, 286, 308):
        cv.circle(dx, 338, 9, FROST)
    # the missing slice: a dark wedge cut out of the cake's right side
    cv.poly([(282, 338), (315, 354), (315, 394), (282, 394)], (185, 138, 78))
    # the slice itself, sitting on the plate, mid-escape
    cv.poly([(330, 394), (374, 394), (352, 358)], FROST)
    cv.poly([(330, 394), (374, 394), (360, 372)], CAKE_CREAM)
    # cherry on top + one guilty candle
    cv.circle(240, 296, 12, CHERRY)
    cv.line(240, 296, 252, 282, 3, PICKLE_FACE)
    cv.rect(196, 272, 202, 296, (150, 200, 235))
    cv.ellipse(199, 266, 5, 8, (255, 214, 90))
    # little fork left behind next to the slice
    cv.line(392, 386, 392, 366, 3, (150, 150, 150))
    cv.line(398, 386, 398, 366, 3, (150, 150, 150))
    cv.line(404, 386, 404, 366, 3, (150, 150, 150))
    cv.line(398, 386, 398, 398, 3, (150, 150, 150))

    # jars on the top shelf
    cv.rrect(700, 300, 770, 396, 10, GLASS)
    cv.rect(700, 288, 770, 306, JAM_RED)
    for cx, cy in ((722, 340), (748, 368), (726, 380)):
        cv.circle(cx, cy, 12, JAM_RED)
    cv.rect(710, 312, 720, 384, (234, 245, 240))
    cv.rrect(800, 312, 870, 396, 10, GLASS)
    cv.rect(800, 300, 870, 318, MUSTARD)
    for cx, cy in ((822, 350), (848, 372), (826, 382)):
        cv.circle(cx, cy, 11, (107, 142, 62))
    cv.rect(810, 322, 819, 384, (234, 245, 240))
    # butter dish
    cv.rrect(590, 368, 660, 396, 6, WHITE)
    cv.rrect(600, 352, 650, 372, 4, (250, 226, 120))

    # --- middle shelf: the pickles' poker game ---
    shelf(cv, 690)
    # grapes and a yoghurt cup, minding their own business
    for cx, cy in ((150, 648), (174, 640), (198, 650), (162, 668),
                   (186, 670), (174, 684)):
        cv.circle(cx, cy, 12, GRAPE)
    cv.circle(cx, cy, 0, GRAPE)  # no-op, keeps the loop honest
    cv.line(174, 634, 190, 612, 4, (90, 120, 60))
    cv.rrect(232, 646, 272, 690, 6, WHITE)
    cv.rect(232, 646, 272, 658, (140, 90, 180))

    # the three players, seated behind the table
    pickle(cv, 512, 520, 58, 74, 0, sunglasses=True, visor=True)   # dealer
    pickle(cv, 330, 548, 58, 78, 1)                                 # left
    pickle(cv, 694, 548, 58, 78, -1)                                # right

    # the table
    cv.ellipse(512, 654, 215, 52, WOOD_DARK)
    cv.ellipse(512, 646, 215, 52, WOOD)
    cv.ellipse(512, 640, 205, 46, WOOD_LIGHT)
    cv.rect(500, 660, 524, 700, WOOD_DARK)
    cv.ellipse(512, 704, 62, 12, WOOD_DARK)

    # arms resting on the table, reaching for the cards
    cv.line(282, 592, 396, 636, 13, PICKLE)
    cv.line(378, 592, 428, 628, 13, PICKLE)
    cv.line(742, 592, 628, 636, 13, PICKLE)
    cv.line(646, 592, 596, 628, 13, PICKLE)

    # cards on the table: the flop, face up
    rot_card(cv, 462, 632, -14)
    rot_card(cv, 512, 626, 0)
    rot_card(cv, 562, 632, 14)
    # each side pickle's hand
    rot_card(cv, 404, 618, -24)
    rot_card(cv, 424, 612, -8)
    rot_card(cv, 620, 618, 24)
    rot_card(cv, 600, 612, 8)
    # chips
    chip_stack(cv, 440, 668, [RED, BLUE, WHITE])
    chip_stack(cv, 590, 668, [BLUE, RED, BLUE])
    chip(cv, 500, 672, 15, RED)
    chip(cv, 528, 676, 15, WHITE)
    chip(cv, 470, 676, 15, BLUE)

    # the milk, standing guard at the shelf's edge
    milk_carton(cv, 828, 690)

    # --- fridge floor: the tipped jar and its escapees ---
    cv.rect(56, 962, 968, 988, (217, 192, 138))
    cv.ellipse(360, 946, 118, 14, (191, 220, 210))          # spilled brine
    cv.rrect(110, 884, 282, 962, 16, GLASS)                 # jar on its side
    cv.rect(272, 884, 292, 962, JAM_RED)                    # lid
    cv.ellipse(292, 923, 8, 39, (74, 58, 40))               # open mouth
    for cx, cy in ((330, 940), (378, 950), (424, 940)):
        cv.ellipse(cx, cy, 27, 18, PICKLE)
        cv.circle(cx - 8, cy - 6, 5, WHITE)
        cv.circle(cx + 8, cy - 6, 5, WHITE)
        cv.circle(cx - 7, cy - 5, 2, BLACK)
        cv.circle(cx + 9, cy - 5, 2, BLACK)
    # cheese wedge + tomato, bottom right
    cv.poly([(790, 950), (880, 950), (880, 900)], CHEESE)
    for cx, cy in ((820, 934), (850, 920), (862, 942)):
        cv.circle(cx, cy, 6, (214, 164, 60))
    cv.circle(920, 928, 24, TOMATO)
    cv.poly([(920, 906), (912, 894), (920, 900), (928, 894)], (90, 140, 60))

    # --- the bulb itself, last so it stays brightest ---
    cv.rect(496, 36, 528, 66, (90, 94, 106))
    cv.circle(512, 88, 30, BULB)
    cv.circle(512, 88, 16, WHITE)


# ---------------------------------------------------------------- png
def write_png(path, px, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out, exist_ok=True)
    cv = Canvas(W, H, INK)
    draw_scene(cv)
    path = os.path.join(out, "entry.png")
    size = write_png(path, cv.px, W, H)
    print("wrote %s (%dx%d, %d bytes)" % (path, W, H, size))


if __name__ == "__main__":
    main()
