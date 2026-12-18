"""Who, Me? The Cat Denies Everything.

One-frame picture gag for the make.fun bounty: a ginger tabby sits
squarely on a keyboard at 3:47 AM, one paw raised in a solemn oath,
the other still pressing Enter, insisting it has never seen this
keyboard in its life -- while the monitor behind it shows the
gibberish email it just sent to the boss.

Pure Python standard library only: a small scanline rasteriser
(rectangles, rounded rectangles, ellipses, polygons, thick lines),
a hand-drawn stroke font, 2x supersampling with a box downsample,
and a PNG writer built on zlib + struct.  No third-party imports,
so it runs anywhere python3 does.

The grader mounts the repository read-only and provides a writable
output directory, so the picture is written to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png) and only
copied beside this file when that happens to be writable.
"""

import math
import os
import random
import shutil
import struct
import zlib
from pathlib import Path

S = 2                    # supersampling factor: draw 2048, deliver 1024
OUT = 1024               # delivered picture is OUT x OUT
N = OUT * S              # internal canvas edge
MAX_BYTES = 1048576      # 1 MiB gate limit
HERE = Path(__file__).resolve().parent

# --- palette -------------------------------------------------------------
WALL_TOP = (24, 38, 66)
WALL_BOT = (52, 44, 84)
DESK = (94, 58, 40)
DESK_EDGE = (70, 42, 29)
GRAIN = (110, 70, 48)
MONITOR = (28, 30, 40)
SCREEN = (238, 242, 235)
CHROME = (214, 220, 228)
INK = (38, 42, 58)
GREY_INK = (90, 96, 116)
RED = (214, 64, 64)
DARK_RED = (150, 36, 36)
FUR = (232, 138, 52)        # ginger tabby
FUR_DARK = (196, 102, 34)
BROW = (146, 74, 22)
CREAM = (255, 240, 214)
PINK = (244, 150, 160)
BLUSH = (248, 170, 140)
EYE = (64, 160, 96)
PUPIL = (18, 22, 26)
WHITE = (255, 255, 255)
PAPER = (250, 246, 232)
KEY = (226, 228, 236)
KEY_DARK = (176, 180, 196)
KEY_INK = (96, 100, 118)
BOARD = (44, 46, 62)
BOARD_TOP = (64, 67, 88)
GLOW = (255, 196, 64)
GLOW_INK = (120, 80, 8)
SHADOW = (16, 20, 38)
STICKY = (255, 224, 92)
GREEN = (46, 140, 80)
COFFEE = (92, 58, 34)
MUG = (84, 140, 200)
FISH = (120, 200, 220)
FISH_DARK = (84, 168, 196)
TITLE_BG = (18, 20, 34)
TITLE_INK = (255, 240, 200)


# --- tiny rasteriser -----------------------------------------------------
class Canvas:
    """RGB pixel buffer with scanline fills.  All public coordinates
    are in delivered-picture units (0..1024) and scaled by S inside."""

    def __init__(self, size):
        self.size = size
        self.buf = bytearray(size * size * 3)

    def _span(self, y, x0, x1, colour):
        """Fill one horizontal run on internal row y (inclusive)."""
        if y < 0 or y >= self.size:
            return
        x0 = max(0, x0)
        x1 = min(self.size - 1, x1)
        if x1 < x0:
            return
        off = (y * self.size + x0) * 3
        width = x1 - x0 + 1
        if len(colour) == 3:
            self.buf[off:off + width * 3] = bytes(colour) * width
        else:  # alpha blend, used only for small soft details
            r, g, b, a = colour
            inv = 255 - a
            buf = self.buf
            for i in range(off, off + width * 3, 3):
                buf[i] = (r * a + buf[i] * inv) // 255
                buf[i + 1] = (g * a + buf[i + 1] * inv) // 255
                buf[i + 2] = (b * a + buf[i + 2] * inv) // 255

    @staticmethod
    def _i(value):
        return int(round(value * S))

    def rect(self, x0, y0, x1, y1, colour):
        xa, xb = self._i(x0), self._i(x1)
        for y in range(self._i(y0), self._i(y1) + 1):
            self._span(y, xa, xb, colour)

    def ellipse(self, x0, y0, x1, y1, colour):
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return
        for y in range(self._i(y0), self._i(y1) + 1):
            dy = (y / S - cy) / ry
            if abs(dy) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._span(y, self._i(cx - dx), self._i(cx + dx), colour)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx - r, cy - r, cx + r, cy + r, colour)

    def rrect(self, x0, y0, x1, y1, radius, colour, outline=None, ow=4):
        """Rounded rectangle; outline drawn as a larger shape beneath."""
        if outline is not None:
            self.rrect(x0, y0, x1, y1, radius, outline)
            inner = max(1.0, radius - ow)
            self.rrect(x0 + ow, y0 + ow, x1 - ow, y1 - ow, inner, colour)
            return
        r = min(radius, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        for y in range(self._i(y0), self._i(y1) + 1):
            py = y / S
            if py < y0 + r:
                dy = (y0 + r) - py
            elif py > y1 - r:
                dy = py - (y1 - r)
            else:
                dy = 0.0
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
            self._span(y, self._i(x0 + inset), self._i(x1 - inset), colour)

    def polygon(self, points, colour):
        """Even-odd scanline polygon fill."""
        ys = [p[1] for p in points]
        edges = list(zip(points, points[1:] + points[:1]))
        for y in range(self._i(min(ys)), self._i(max(ys)) + 1):
            py = y / S + 0.25 / S
            hits = []
            for (ax, ay), (bx, by) in edges:
                if (ay <= py < by) or (by <= py < ay):
                    hits.append(ax + (py - ay) * (bx - ax) / (by - ay))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(y, self._i(hits[i]), self._i(hits[i + 1]), colour)

    def line(self, points, colour, width):
        """Thick polyline: stamp filled circles along each segment,
        which gives round caps and joins for free."""
        r = width / 2.0
        step = max(1.0, r * 0.45)
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            dist = math.hypot(bx - ax, by - ay)
            stamps = max(1, int(dist / step))
            for i in range(stamps + 1):
                t = i / stamps
                self.circle(ax + (bx - ax) * t, ay + (by - ay) * t,
                            r, colour)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, colour, width):
        steps = max(8, int(abs(end_deg - start_deg) / 6))
        pts = []
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, colour, width)

    def downsample(self):
        """Box-average the 2x canvas down to OUT x OUT RGB bytes."""
        src, stride = self.buf, self.size * 3
        out = bytearray(OUT * OUT * 3)
        for y in range(OUT):
            row0 = (2 * y) * stride
            row1 = row0 + stride
            dst = y * OUT * 3
            for x in range(OUT):
                i = x * 6
                j = dst + x * 3
                out[j] = (src[row0 + i] + src[row0 + i + 3]
                          + src[row1 + i] + src[row1 + i + 3]) >> 2
                out[j + 1] = (src[row0 + i + 1] + src[row0 + i + 4]
                              + src[row1 + i + 1] + src[row1 + i + 4]) >> 2
                out[j + 2] = (src[row0 + i + 2] + src[row0 + i + 5]
                              + src[row1 + i + 2] + src[row1 + i + 5]) >> 2
        return bytes(out)


# --- stroke font ---------------------------------------------------------
# Each glyph is a tuple of polylines on a 4-wide, 6-tall grid
# (y grows downward, like screen coordinates).  Lowercase is folded
# to uppercase: the whole gag is lettered in caps anyway.
GLYPHS = {
    "A": (((0, 6), (2, 0), (4, 6)), ((1, 4), (3, 4))),
    "B": (((0, 0), (0, 6)), ((0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)),
          ((3, 3), (4, 4), (4, 5), (3, 6), (0, 6))),
    "C": (((4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5)),),
    "D": (((0, 0), (0, 6)), ((0, 0), (2, 0), (4, 2), (4, 4), (2, 6), (0, 6))),
    "E": (((4, 0), (0, 0), (0, 6), (4, 6)), ((0, 3), (3, 3))),
    "F": (((4, 0), (0, 0), (0, 6)), ((0, 3), (3, 3))),
    "G": (((4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6),
           (4, 5), (4, 3), (2.5, 3)),),
    "H": (((0, 0), (0, 6)), ((4, 0), (4, 6)), ((0, 3), (4, 3))),
    "I": (((1, 0), (3, 0)), ((2, 0), (2, 6)), ((1, 6), (3, 6))),
    "J": (((4, 0), (4, 5), (3, 6), (1, 6), (0, 5)),),
    "K": (((0, 0), (0, 6)), ((4, 0), (0.4, 3)), ((1.3, 2.5), (4, 6))),
    "L": (((0, 0), (0, 6), (4, 6)),),
    "M": (((0, 6), (0, 0), (2, 3), (4, 0), (4, 6)),),
    "N": (((0, 6), (0, 0), (4, 6), (4, 0)),),
    "O": (((1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5),
           (0, 1), (1, 0)),),
    "P": (((0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)),),
    "Q": (((1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5),
           (0, 1), (1, 0)), ((2.4, 4), (4, 6))),
    "R": (((0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)),
          ((2, 3), (4, 6))),
    "S": (((4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3),
           (4, 4), (4, 5), (3, 6), (1, 6), (0, 5)),),
    "T": (((0, 0), (4, 0)), ((2, 0), (2, 6))),
    "U": (((0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)),),
    "V": (((0, 0), (2, 6), (4, 0)),),
    "W": (((0, 0), (1, 6), (2, 2), (3, 6), (4, 0)),),
    "X": (((0, 0), (4, 6)), ((4, 0), (0, 6))),
    "Y": (((0, 0), (2, 3), (4, 0)), ((2, 3), (2, 6))),
    "Z": (((0, 0), (4, 0), (0, 6), (4, 6)),),
    "0": (((1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5),
           (0, 1), (1, 0)), ((0.6, 5), (3.4, 1))),
    "1": (((1, 1), (2.5, 0), (2.5, 6)), ((1, 6), (4, 6))),
    "2": (((0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (0, 6), (4, 6)),),
    "3": (((0, 1), (1, 0), (3, 0), (4, 1), (3, 3), (1, 3)),
          ((3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5))),
    "4": (((3, 6), (3, 0), (0, 4), (4, 4)),),
    "5": (((4, 0), (0, 0), (0, 3), (3, 3), (4, 4), (4, 5), (3, 6),
           (1, 6), (0, 5)),),
    "6": (((4, 1), (3, 0), (1, 1), (0, 3), (0, 5), (1, 6), (3, 6),
           (4, 5), (4, 4), (3, 3), (0, 3)),),
    "7": (((0, 0), (4, 0), (2, 6)),),
    "8": (((1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (1, 3), (0, 2),
           (0, 1), (1, 0)),
          ((1, 3), (3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5),
           (0, 4), (1, 3))),
    "9": (((0, 5), (1, 6), (3, 5), (4, 3), (4, 1), (3, 0), (1, 0),
           (0, 1), (0, 2), (1, 3), (4, 3)),),
    ".": (((2, 5.6), (2, 6)),),
    ",": (((2.2, 5), (1.8, 6.2)),),
    ":": (((2, 1.4), (2, 1.8)), ((2, 4.6), (2, 5))),
    ";": (((2, 1.4), (2, 1.8)), ((2.2, 4.4), (1.8, 6.2))),
    "'": (((2, 0), (2, 1.4)),),
    "!": (((2, 0), (2, 4)), ((2, 5.6), (2, 6))),
    "?": (((0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (2, 3.4), (2, 4.2)),
          ((2, 5.6), (2, 6))),
    "-": (((0.5, 3), (3.5, 3)),),
    "@": (((3.4, 4.6), (3.4, 2), (2.6, 1.2), (1.4, 1.2), (0.6, 2),
           (0.6, 4.4), (1.4, 5.2), (2.6, 5.2), (3.4, 4.4)),),
    "/": (((0.4, 6), (3.6, 0)),),
    "(": (((3, 0), (1.6, 1.4), (1.6, 4.6), (3, 6)),),
    ")": (((1, 0), (2.4, 1.4), (2.4, 4.6), (1, 6)),),
    "[": (((3, 0), (1.4, 0), (1.4, 6), (3, 6)),),
    "]": (((1, 0), (2.6, 0), (2.6, 6), (1, 6)),),
    "=": (((0.5, 2.2), (3.5, 2.2)), ((0.5, 3.8), (3.5, 3.8))),
    "^": (((0.6, 3.4), (2, 1.4), (3.4, 3.4)),),
    "+": (((2, 1), (2, 5)), ((0, 3), (4, 3))),
    "*": (((2, 0.6), (2, 5.4)), ((0.4, 1.6), (3.6, 4.4)),
          ((3.6, 1.6), (0.4, 4.4))),
}
ADVANCE = 5.3  # glyph grid units per character, including spacing


def text_width(string, size):
    if not string:
        return 0.0
    return (len(string) * ADVANCE - (ADVANCE - 4.0)) * size / 6.0


def draw_text(cv, x, y, string, size, colour=INK, align="center",
              weight=0.17):
    """Letter `string` with cap height `size`, centred vertically on y.
    align is "center" or "left" (x is then the left edge)."""
    string = string.upper()
    unit = size / 6.0
    width = text_width(string, size)
    left = x - width / 2.0 if align == "center" else x
    top = y - size / 2.0
    stroke = max(1.6, size * weight)
    for index, char in enumerate(string):
        glyph = GLYPHS.get(char)
        if glyph is None:  # space or unknown: just advance
            continue
        ox = left + index * ADVANCE * unit
        for stroke_pts in glyph:
            pts = [(ox + gx * unit, top + gy * unit)
                   for gx, gy in stroke_pts]
            if len(pts) == 1:
                cv.circle(pts[0][0], pts[0][1], stroke / 2.0, colour)
            else:
                cv.line(pts, colour, stroke)


# --- scene pieces --------------------------------------------------------
def background(cv):
    for row in range(N):  # wall gradient, one internal row at a time
        t = row / N
        colour = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                       for i in range(3))
        cv._span(row, 0, N - 1, colour)
    rng = random.Random(47)  # faint stars / dust on the wall
    for _ in range(90):
        x = rng.uniform(0, 1024)
        y = rng.uniform(0, 620)
        r = rng.uniform(1.0, 2.6)
        cv.circle(x, y, r, (255, 244, 200, 90))
    # strings of fairy lights sagging across the top
    bulb_colours = [(255, 205, 90), (255, 140, 140),
                    (140, 220, 255), (170, 255, 190)]
    for sag, y0 in ((46, 26), (60, 66)):
        pts = [(x, y0 + sag * math.sin(math.pi * x / 1024))
               for x in range(0, 1025, 32)]
        cv.line(pts, (16, 20, 36), 3)
        for i, (x, y) in enumerate(pts[1:-1:2]):
            colour = bulb_colours[i % 4]
            cv.ellipse(x - 13, y + 2, x + 13, y + 28, colour + (60,))
            cv.ellipse(x - 6, y + 6, x + 6, y + 24, colour)
    # framed poster, top-left: the cat's legal defence
    cv.rrect(22, 116, 162, 336, 8, PAPER, outline=TITLE_BG, ow=6)
    draw_text(cv, 92, 152, "INNOCENT", 17)
    draw_text(cv, 92, 184, "UNTIL", 19)
    draw_text(cv, 92, 212, "PROVEN", 19)
    draw_text(cv, 92, 252, "FLUFFY", 22, RED)
    cv.ellipse(68, 284, 116, 318, FUR)  # tiny paw print on the poster
    for dx in (-27, -10, 8, 25):
        cv.ellipse(92 + dx - 7, 270, 92 + dx + 7, 286, FUR)
    # wall clock: 3:47 AM, the hour of the crime
    cv.ellipse(838, 108, 986, 256, PAPER)
    cv.arc(912, 182, 74, 74, 0, 360, TITLE_BG, 7)
    for a in range(12):
        x = 912 + 58 * math.sin(a * math.pi / 6)
        y = 182 - 58 * math.cos(a * math.pi / 6)
        cv.circle(x, y, 4, INK)
    hour = 3.78 * math.pi / 6
    cv.line([(912, 182), (912 + 34 * math.sin(hour),
                          182 - 34 * math.cos(hour))], INK, 9)
    minute = 47 * math.pi / 30
    cv.line([(912, 182), (912 + 50 * math.sin(minute),
                          182 - 50 * math.cos(minute))], RED, 6)
    cv.circle(912, 182, 8, INK)
    # desk
    cv.rect(0, 806, 1024, 1024, DESK)
    cv.rect(0, 806, 1024, 824, DESK_EDGE)
    for x in range(60, 1024, 170):  # wood grain
        cv.line([(x, 852), (x + 90, 852)], GRAIN, 4)
        cv.line([(x + 30, 968), (x + 140, 968)], GRAIN, 4)


def monitor(cv):
    cv.rrect(184, 216, 730, 678, 22, SHADOW)       # drop shadow
    cv.rrect(176, 206, 722, 668, 22, MONITOR)
    cv.rrect(198, 228, 700, 606, 10, SCREEN)
    cv.rrect(396, 668, 488, 742, 6, MONITOR)       # stand neck
    cv.rrect(328, 736, 556, 762, 10, MONITOR)      # stand foot
    # email window chrome
    cv.rrect(198, 228, 700, 272, 10, CHROME)
    cv.rect(198, 250, 700, 272, CHROME)
    for i, colour in enumerate((RED, GLOW, (96, 200, 120))):
        cv.circle(226 + i * 30, 248, 10, colour)
    draw_text(cv, 505, 251, "NEW MESSAGE - TO: BOSS@WORK.COM", 14)
    draw_text(cv, 220, 302, "DEAR BOSS,", 25, align="left")
    gibberish = ["ASDFGHJKL; QWERTYUIOP",
                 "PPPPPPPPPPPPPPPPPPPPPP",
                 "I RESIGN ASDF ASDF ASDF",
                 ";;;;;;;; 9999999999999",
                 "MEOW MEOW MEOW MEOW",
                 "QQQQWWWWEEEERRRRTTTT"]
    for i, gline in enumerate(gibberish):
        colour = GREY_INK if i % 2 else INK
        draw_text(cv, 220, 344 + i * 38, gline, 21, colour,
                  align="left", weight=0.13)
    # the fatal tick: it really was sent
    cv.line([(222, 578), (232, 588), (250, 564)], GREEN, 6)
    draw_text(cv, 258, 578, "SENT", 21, GREEN, align="left")
    # sticky note the human left, ignored
    cv.rrect(830, 468, 980, 618, 6, SHADOW)
    cv.rrect(824, 462, 974, 612, 6, STICKY)
    draw_text(cv, 899, 500, "CAT:", 26)
    draw_text(cv, 899, 542, "DO NOT", 24, RED)
    draw_text(cv, 899, 584, "SIT HERE", 20, RED)


def keyboard(cv):
    # board in slight perspective, cat sitting on top of it
    cv.polygon([(158, 752), (882, 752), (960, 956), (80, 956)], SHADOW)
    cv.polygon([(150, 742), (874, 742), (952, 946), (72, 946)], BOARD)
    cv.polygon([(150, 742), (874, 742), (886, 772), (138, 772)], BOARD_TOP)
    rows = ["1234567890-=", "QWERTYUIOP[]", "ASDFGHJKL;'", "ZXCVBNM,./"]
    for r, row in enumerate(rows):
        y = 782 + r * 36
        inset = 196 - r * 12
        kw = (1024 - 2 * inset) / len(row)
        for i, char in enumerate(row):
            x = inset + i * kw
            pressed = (r == 2 and char in "ASDF") or (r == 1 and char in "UIOP")
            drop = 5 if pressed else 0
            cv.rrect(x + 3, y + drop, x + kw - 3, y + 30, 6,
                     GLOW if pressed else KEY, outline=KEY_DARK, ow=2)
            draw_text(cv, x + kw / 2, y + 15 + drop, char, 17,
                      GLOW_INK if pressed else KEY_INK, weight=0.14)
    # Enter key, glowing red under the guilty paw
    cv.rrect(838, 848, 950, 890, 7, RED, outline=DARK_RED, ow=3)
    draw_text(cv, 910, 876, "ENTER", 16, WHITE)
    # spacebar, held down by the tail, labelled honestly
    cv.rrect(330, 928, 700, 962, 8, GLOW, outline=KEY_DARK, ow=2)
    draw_text(cv, 468, 946, "SPACEBAR (NOT PRESSED)", 14, GLOW_INK,
              weight=0.14)
    for x in (150, 240, 740, 800):  # flanking bottom keys
        cv.rrect(x, 928, x + 70, 962, 8, KEY, outline=KEY_DARK, ow=2)


def cat(cv):
    cx = 580  # cat sits centre-right, monitor peeks out on the left
    # tail curling round the front, tip resting on the spacebar
    tail = [(cx + 210, 800), (cx + 300, 856), (cx + 250, 922),
            (cx + 130, 946), (cx + 40, 944)]
    cv.line(tail, FUR_DARK, 52)
    cv.line(tail, FUR, 40)
    for t in (0.25, 0.5, 0.75):  # tail stripes
        i = t * (len(tail) - 1)
        x = tail[int(i)][0] + (tail[int(i) + 1][0] - tail[int(i)][0]) * (i % 1)
        y = tail[int(i)][1] + (tail[int(i) + 1][1] - tail[int(i)][1]) * (i % 1)
        cv.circle(x, y, 17, FUR_DARK)
    cv.ellipse(cx + 8, 922, cx + 76, 962, CREAM)  # cream tip on spacebar

    # body: a loaf of pure innocence planted on the keys
    cv.ellipse(cx - 230, 572, cx + 246, 898, SHADOW)
    cv.ellipse(cx - 238, 556, cx + 238, 884, FUR)
    cv.ellipse(cx - 112, 638, cx + 112, 880, CREAM)  # belly
    for dx, dy, ln in ((-196, 660, 70), (196, 660, 70),
                       (-210, 740, 60), (210, 740, 60)):  # flank stripes
        cv.line([(cx + dx, dy),
                 (cx + dx - math.copysign(ln, dx), dy + 26)], FUR_DARK, 15)

    # left foreleg stretched out to the ENTER key (the smoking gun);
    # paw sits high on the key so the ENTER label stays readable
    cv.line([(cx + 150, 700), (cx + 240, 790), (cx + 272, 822)], FUR, 74)
    cv.ellipse(cx + 230, 790, cx + 314, 852, CREAM)  # paw on ENTER
    for dx in (-22, 0, 22):
        cv.line([(cx + 272 + dx, 816), (cx + 272 + dx, 842)], FUR_DARK, 5)

    # right foreleg raised in a solemn oath of denial
    cv.line([(cx - 168, 676), (cx - 286, 560), (cx - 300, 452)], FUR, 74)
    cv.ellipse(cx - 348, 372, cx - 252, 468, CREAM)  # raised paw pad
    cv.ellipse(cx - 322, 420, cx - 278, 458, PINK)
    for dx in (-30, 0, 30):
        cv.ellipse(cx - 300 + dx - 13, 382, cx - 300 + dx + 13, 410, PINK)

    # hind paws splayed over the home row
    for dx in (-168, 168):
        cv.ellipse(cx + dx - 62, 826, cx + dx + 62, 886, CREAM)
        for tdx in (-30, 0, 30):
            cv.line([(cx + dx + tdx, 850), (cx + dx + tdx, 878)],
                    FUR_DARK, 5)

    # head
    hy = 452
    for sgn in (-1, 1):  # ears, one flopped in feigned confusion
        tip_y = hy - 218 if sgn < 0 else hy - 142
        tip_x = cx + sgn * (168 if sgn < 0 else 258)
        cv.polygon([(cx + sgn * 96, hy - 128), (tip_x, tip_y),
                    (cx + sgn * 216, hy - 66)], FUR)
        cv.polygon([(cx + sgn * 122, hy - 118),
                    (cx + sgn * 168, tip_y + 52),
                    (cx + sgn * 192, hy - 76)], PINK)
    cv.ellipse(cx - 224, hy - 196, cx + 224, hy + 196, FUR)
    for dx in (-70, 0, 70):  # forehead tabby stripes
        cv.line([(cx + dx, hy - 188), (cx + dx, hy - 128)], FUR_DARK, 16)
    for sgn in (-1, 1):  # cheek stripes
        cv.line([(cx + sgn * 214, hy + 30), (cx + sgn * 150, hy + 48)],
                FUR_DARK, 13)
        cv.line([(cx + sgn * 206, hy + 84), (cx + sgn * 146, hy + 92)],
                FUR_DARK, 13)
    cv.ellipse(cx - 132, hy + 52, cx + 132, hy + 196, CREAM)  # muzzle
    for sgn in (-1, 1):  # blush of the falsely accused
        cv.ellipse(cx + sgn * 150 - 34, hy + 66,
                   cx + sgn * 150 + 34, hy + 106, BLUSH)

    # huge innocent eyes, pupils slid sideways toward the viewer
    for sgn in (-1, 1):
        ex = cx + sgn * 96
        cv.ellipse(ex - 58, hy - 92, ex + 58, hy + 52, WHITE)
        cv.ellipse(ex - 40, hy - 74, ex + 40, hy + 40, EYE)
        cv.ellipse(ex - 19, hy - 62, ex + 19, hy + 34, PUPIL)
        cv.ellipse(ex - 30, hy - 66, ex - 6, hy - 40, WHITE)
        cv.ellipse(ex + 12, hy + 8, ex + 26, hy + 24, WHITE)
        brow = [(ex - sgn * 56, hy - 104), (ex + sgn * 6, hy - 128),
                (ex + sgn * 56, hy - 110)]  # raised, wounded eyebrows
        cv.line(brow, BROW, 11)
    # nose + flat, offended mouth
    cv.polygon([(cx - 26, hy + 88), (cx + 26, hy + 88), (cx, hy + 116)],
               PINK)
    cv.line([(cx, hy + 116), (cx, hy + 132)], FUR_DARK, 6)
    cv.arc(cx - 26, hy + 118, 26, 24, 15, 165, FUR_DARK, 7)
    cv.arc(cx + 26, hy + 118, 26, 24, 15, 165, FUR_DARK, 7)
    for sgn in (-1, 1):  # whiskers
        for dy, tilt in ((86, -16), (112, 2), (138, 20)):
            cv.line([(cx + sgn * 70, hy + dy),
                     (cx + sgn * 252, hy + dy + tilt)], (255, 250, 240), 5)


def speech_bubble(cv):
    cv.rrect(702, 258, 1008, 436, 42, SHADOW)
    cv.polygon([(770, 412), (706, 508), (862, 420)], WHITE)
    cv.rrect(694, 250, 1000, 428, 42, WHITE, outline=TITLE_BG, ow=5)
    draw_text(cv, 847, 290, "I HAVE NEVER", 25)
    draw_text(cv, 847, 328, "SEEN THIS", 25)
    draw_text(cv, 847, 366, "KEYBOARD", 25)
    draw_text(cv, 847, 404, "IN MY LIFE.", 23, RED)


def props(cv):
    # rubber-stamp evidence on the desk: the fatal button was pressed
    cv.rrect(32, 684, 344, 776, 10, SHADOW)
    cv.rrect(24, 676, 336, 768, 10, (255, 250, 238), outline=RED, ow=6)
    cv.line([(44, 706), (54, 716), (72, 692)], RED, 6)
    draw_text(cv, 208, 706, "SEND PRESSED", 24, RED)
    draw_text(cv, 180, 742, "MESSAGE SENT - 3:47 AM", 14, INK,
              weight=0.14)
    # coffee mug of the boss, paw prints leading away from the scene
    cv.arc(982, 924, 30, 26, -80, 80, MUG, 13)
    cv.rrect(898, 884, 976, 966, 14, MUG)
    cv.ellipse(906, 890, 968, 914, COFFEE)
    draw_text(cv, 937, 942, "BOSS", 19, WHITE)
    for x, y in ((856, 962), (786, 986), (700, 968)):
        cv.ellipse(x - 13, y - 9, x + 13, y + 11, COFFEE + (170,))
        for dx in (-16, 0, 16):
            cv.ellipse(x + dx - 5, y - 22, x + dx + 5, y - 10,
                       COFFEE + (170,))
    # fish toy, the alleged real culprit, framed nearby
    cv.ellipse(66, 906, 196, 962, FISH)
    cv.polygon([(188, 934), (238, 902), (238, 966)], FISH_DARK)
    cv.circle(102, 932, 10, INK)
    cv.arc(92, 934, 26, 22, -55, 55, FISH_DARK, 5)
    draw_text(cv, 152, 992, "^ THE REAL CULPRIT", 18, (255, 226, 170),
              weight=0.14)


def title_banner(cv):
    cv.rrect(232, 8, 792, 84, 38, TITLE_BG, outline=GLOW, ow=4)
    draw_text(cv, 512, 47, "WHO, ME?", 50, TITLE_INK, weight=0.19)


def render():
    cv = Canvas(N)
    background(cv)
    monitor(cv)
    keyboard(cv)
    cat(cv)
    speech_bubble(cv)
    props(cv)
    title_banner(cv)
    return cv.downsample()


# --- PNG writer (zlib + struct, no imaging library) ----------------------
def png_bytes(rgb, width, height):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    stride = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter type: none, flat colour compresses well
        raw += rgb[y * stride:(y + 1) * stride]
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    data = png_bytes(render(), OUT, OUT)
    if len(data) > MAX_BYTES:
        raise ValueError(f"entry.png is {len(data)} bytes, "
                         "over the 1 MiB gate")
    # Write to the grader's output directory first; the repository
    # itself is mounted read-only there, so never rely on writing
    # beside this file.
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "entry.png"
    target.write_bytes(data)
    os.chmod(target, 0o644)
    try:  # keep the committed copy fresh when the repo is writable
        local = HERE / "entry.png"
        if target.resolve() != local:
            shutil.copyfile(target, local)
    except OSError:
        pass
    print(f"entry.png: {OUT}x{OUT}, {len(data)} bytes")


if __name__ == "__main__":
    main()
