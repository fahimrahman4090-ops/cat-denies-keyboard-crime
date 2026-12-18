"""Who, Me? The Cat Denies Everything.

One-frame picture gag for the make.fun bounty: a ginger tabby sits
squarely on a keyboard at 3:47 AM, one paw raised in a solemn oath,
the other still pressing Enter, insisting it has never seen this
keyboard in its life -- while the monitor behind it shows the
gibberish email it just sent to the boss.

Everything is drawn procedurally with Pillow at 2x and downscaled to
the 1024x1024 gate size. Running this script regenerates entry.png
next to itself and writes the same picture to /output/entry.png.
"""

import math
import os
import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2  # supersampling factor; drawn at 2048, delivered at 1024
W = H = 1024 * S
HERE = Path(__file__).resolve().parent
LOCAL = HERE / "entry.png"
OUTPUT = Path("/output/entry.png")
MAX_BYTES = 1048576  # 1 MiB gate limit

# --- palette -------------------------------------------------------------
WALL_TOP = (24, 38, 66)
WALL_BOT = (52, 44, 84)
DESK = (94, 58, 40)
DESK_EDGE = (70, 42, 29)
MONITOR = (28, 30, 40)
SCREEN = (238, 242, 235)
INK = (38, 42, 58)
RED = (214, 64, 64)
FUR = (232, 138, 52)        # ginger tabby (was: grey)
FUR_DARK = (196, 102, 34)
FUR_LIGHT = (250, 205, 150)
CREAM = (255, 240, 214)
PINK = (244, 150, 160)
EYE = (64, 160, 96)
KEY = (226, 228, 236)
KEY_DARK = (176, 180, 196)
BOARD = (44, 46, 62)
GLOW = (255, 196, 64)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
]
FONT_REGULAR = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
]


def font(size, bold=True):
    for path in FONT_CANDIDATES if bold else FONT_REGULAR:
        if Path(path).exists():
            return ImageFont.truetype(path, size * S)
    return ImageFont.load_default()


def rr(d, box, radius, **kw):
    d.rounded_rectangle([c * S for c in box], radius * S, **kw)


def el(d, box, **kw):
    d.ellipse([c * S for c in box], **kw)


def poly(d, pts, **kw):
    d.polygon([(x * S, y * S) for x, y in pts], **kw)


def line(d, pts, fill, width):
    d.line([(x * S, y * S) for x, y in pts], fill=fill, width=width * S,
           joint="curve")


def text(d, xy, s, size, fill=INK, bold=True, anchor="mm"):
    d.text((xy[0] * S, xy[1] * S), s, font=font(size, bold), fill=fill,
           anchor=anchor)


def shadow(img, draw_fn, blur=14, offset=(0, 10), alpha=110):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    layer = layer.filter(ImageFilter.GaussianBlur(blur * S // 2))
    img.alpha_composite(layer, (offset[0] * S, offset[1] * S))


# --- scene pieces --------------------------------------------------------

def background(img, d):
    for y in range(H):  # wall gradient
        t = y / H
        d.line([(0, y), (W, y)],
               fill=tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                          for i in range(3)))
    rng = random.Random(47)  # faint stars / dust on the wall
    for _ in range(90):
        x, y, r = rng.uniform(0, 1024), rng.uniform(0, 620), rng.uniform(1, 2.6)
        el(d, (x - r, y - r, x + r, y + r), fill=(255, 244, 200, 90))
    # string of fairy lights sagging across the top
    for sag, y0 in ((46, 26), (60, 66)):
        pts = [(x, y0 + sag * math.sin(math.pi * x / 1024)) for x in range(0, 1025, 32)]
        line(d, pts, (16, 20, 36), 3)
        for i, (x, y) in enumerate(pts[1:-1:2]):
            c = [(255, 205, 90), (255, 140, 140), (140, 220, 255),
                 (170, 255, 190)][i % 4]
            el(d, (x - 13, y + 2, x + 13, y + 28), fill=c + (60,))
            el(d, (x - 6, y + 6, x + 6, y + 24), fill=c)
    # framed poster, top-left: the cat's legal defence
    rr(d, (22, 116, 162, 336), 8, fill=(250, 246, 232), outline=(18, 20, 34), width=6 * S)
    text(d, (92, 152), "INNOCENT", 21)
    text(d, (92, 184), "UNTIL", 19)
    text(d, (92, 212), "PROVEN", 19)
    text(d, (92, 252), "FLUFFY", 27, fill=RED)
    el(d, (68, 284, 116, 318), fill=FUR)  # tiny paw print on the poster
    for dx in (-27, -10, 8, 25):
        el(d, (92 + dx - 7, 270, 92 + dx + 7, 286), fill=FUR)
    # wall clock: 3:47 AM, the hour of the crime
    el(d, (838, 108, 986, 256), fill=(250, 246, 232), outline=(18, 20, 34), width=7 * S)
    for a in range(12):
        x = 912 + 58 * math.sin(a * math.pi / 6)
        y = 182 - 58 * math.cos(a * math.pi / 6)
        el(d, (x - 4, y - 4, x + 4, y + 4), fill=INK)
    line(d, [(912, 182), (912 + 34 * math.sin(3.78 * math.pi / 6),
                            182 - 34 * math.cos(3.78 * math.pi / 6))], INK, 9)
    line(d, [(912, 182), (912 + 50 * math.sin(47 * math.pi / 30),
                            182 - 50 * math.cos(47 * math.pi / 30))], RED, 6)
    el(d, (904, 174, 920, 190), fill=INK)
    # desk
    d.rectangle([0, 806 * S, W, H], fill=DESK)
    d.rectangle([0, 806 * S, W, 824 * S], fill=DESK_EDGE)
    for x in range(60, 1024, 170):  # wood grain
        line(d, [(x, 852), (x + 90, 852)], (110, 70, 48), 4)
        line(d, [(x + 30, 968), (x + 140, 968)], (110, 70, 48), 4)


def monitor(img, d):
    shadow(img, lambda sd: rr(sd, (176, 206, 722, 668), 22, fill=(0, 0, 0, 120)))
    rr(d, (176, 206, 722, 668), 22, fill=MONITOR)
    rr(d, (198, 228, 700, 606), 10, fill=SCREEN)
    rr(d, (396, 668, 488, 742), 6, fill=MONITOR)          # stand neck
    rr(d, (328, 736, 556, 762), 10, fill=MONITOR)         # stand foot
    # email window chrome
    rr(d, (198, 228, 700, 272), 10, fill=(214, 220, 228))
    d.rectangle([198 * S, 250 * S, 700 * S, 272 * S], fill=(214, 220, 228))
    for i, c in enumerate((RED, GLOW, (96, 200, 120))):
        el(d, (216 + i * 30, 238, 236 + i * 30, 258), fill=c)
    text(d, (482, 251), "New message — to: boss@work.com", 18, anchor="mm")
    text(d, (220, 300), "Dear Boss,", 24, anchor="lm")
    gibberish = ["asdfghjkl; qwertyuiop zxcvbnm",
                 "pppppppppppppppppppppppppppppp",
                 "i resign asdf asdf asdf asdf",
                 ";;;;;;;;;;;; 9999999999999999",
                 "meow meow meow meow meow",
                 "qqqqwwwwweeeeerrrrrttttyyyy"]
    for i, gline in enumerate(gibberish):
        text(d, (220, 342 + i * 38), gline, 22,
             fill=(90, 96, 116) if i % 2 else INK, bold=False, anchor="lm")
    text(d, (220, 578), "✓ sent", 20, fill=(46, 140, 80), anchor="lm")
    # sticky note the human left, ignored
    note = Image.new("RGBA", (150 * S, 150 * S), (0, 0, 0, 0))
    nd = ImageDraw.Draw(note)
    nd.rounded_rectangle([4 * S, 4 * S, 146 * S, 146 * S], 6 * S,
                         fill=(255, 224, 92))
    nd.text((75 * S, 46 * S), "CAT:", font=font(26), fill=INK, anchor="mm")
    nd.text((75 * S, 84 * S), "DO NOT", font=font(26), fill=RED, anchor="mm")
    nd.text((75 * S, 118 * S), "SIT HERE", font=font(23), fill=RED, anchor="mm")
    img.alpha_composite(note.rotate(-6, resample=Image.BICUBIC, expand=False),
                        (824 * S, 462 * S))


def keyboard(img, d):
    # board in slight perspective, cat sitting on top of it
    shadow(img, lambda sd: poly(sd, [(150, 742), (874, 742), (952, 946),
                                     (72, 946)], fill=(0, 0, 0, 130)))
    poly(d, [(150, 742), (874, 742), (952, 946), (72, 946)], fill=BOARD)
    poly(d, [(150, 742), (874, 742), (886, 772), (138, 772)], fill=(64, 67, 88))
    rows = ["1234567890-=", "QWERTYUIOP[]", "ASDFGHJKL;'", "ZXCVBNM,./"]
    rng = random.Random(9)
    for r, row in enumerate(rows):
        y = 782 + r * 36
        inset = 196 - r * 12
        kw = (1024 - 2 * inset) / len(row)
        for i, ch in enumerate(row):
            x = inset + i * kw
            pressed = (r == 2 and ch in "ASDF") or (r == 1 and ch in "UIOP")
            rr(d, (x + 3, y + (5 if pressed else 0), x + kw - 3, y + 30),
               6, fill=GLOW if pressed else KEY,
               outline=KEY_DARK, width=2 * S)
            text(d, (x + kw / 2, y + 15 + (5 if pressed else 0)), ch, 17,
                 fill=(120, 80, 8) if pressed else (96, 100, 118))
    # Enter key, glowing under the guilty paw
    rr(d, (838, 850, 928, 886), 7, fill=RED, outline=(150, 36, 36), width=3 * S)
    text(d, (883, 869), "ENTER", 19, fill=(255, 255, 255))
    # spacebar, held down by the tail, labelled honestly
    rr(d, (330, 928, 700, 962), 8, fill=GLOW, outline=KEY_DARK, width=2 * S)
    text(d, (468, 946), "spacebar (not pressed)", 17, fill=(120, 80, 8))
    for x in (150, 240, 740, 800):  # flanking bottom keys
        rr(d, (x, 928, x + 70, 962), 8, fill=KEY, outline=KEY_DARK, width=2 * S)
    _ = rng


def cat(img, d):
    cx = 580  # cat sits centre-right, monitor peeks out on the left
    # tail curling round the front, tip resting on the spacebar
    tail = [(cx + 210, 800), (cx + 300, 856), (cx + 250, 922),
            (cx + 130, 946), (cx + 40, 944)]
    line(d, tail, FUR_DARK, 52)
    line(d, tail, FUR, 40)
    for t in (0.25, 0.5, 0.75):  # tail stripes
        i = t * (len(tail) - 1)
        x = tail[int(i)][0] + (tail[int(i) + 1][0] - tail[int(i)][0]) * (i % 1)
        y = tail[int(i)][1] + (tail[int(i) + 1][1] - tail[int(i)][1]) * (i % 1)
        el(d, (x - 17, y - 17, x + 17, y + 17), fill=FUR_DARK)
    el(d, (cx + 8, 922, cx + 76, 962), fill=CREAM)  # cream tail tip on spacebar

    # body: a loaf of pure innocence planted on the keys
    shadow(img, lambda sd: el(sd, (cx - 238, 556, cx + 238, 884),
                              fill=(0, 0, 0, 110)), offset=(0, 14))
    el(d, (cx - 238, 556, cx + 238, 884), fill=FUR)
    el(d, (cx - 112, 638, cx + 112, 880), fill=CREAM)  # belly
    for dx, dy, ln in ((-196, 660, 70), (196, 660, 70), (-210, 740, 60),
                       (210, 740, 60)):  # flank stripes
        line(d, [(cx + dx, dy), (cx + dx - math.copysign(ln, dx), dy + 26)],
             FUR_DARK, 15)

    # left foreleg stretched out to the ENTER key (the smoking gun)
    line(d, [(cx + 150, 700), (cx + 240, 806), (cx + 272, 854)], FUR, 74)
    el(d, (cx + 230, 824, cx + 314, 886), fill=CREAM)  # paw on ENTER
    for dx in (-22, 0, 22):
        line(d, [(cx + 272 + dx, 846), (cx + 272 + dx, 874)], FUR_DARK, 5)

    # right foreleg raised in a solemn oath of denial
    line(d, [(cx - 168, 676), (cx - 286, 560), (cx - 300, 452)], FUR, 74)
    el(d, (cx - 348, 372, cx - 252, 468), fill=CREAM)  # raised paw pad
    el(d, (cx - 322, 420, cx - 278, 458), fill=PINK)
    for dx in (-30, 0, 30):
        el(d, (cx - 300 + dx - 13, 382, cx - 300 + dx + 13, 410), fill=PINK)

    # hind paws splayed over the home row
    for dx in (-168, 168):
        el(d, (cx + dx - 62, 826, cx + dx + 62, 886), fill=CREAM)
        for tdx in (-30, 0, 30):
            line(d, [(cx + dx + tdx, 850), (cx + dx + tdx, 878)], FUR_DARK, 5)

    # head
    hy = 452
    for sgn in (-1, 1):  # ears, one flopped in feigned confusion
        tip_y = hy - 218 if sgn < 0 else hy - 142
        tip_x = cx + sgn * (168 if sgn < 0 else 258)
        poly(d, [(cx + sgn * 96, hy - 128), (tip_x, tip_y),
                 (cx + sgn * 216, hy - 66)], fill=FUR)
        poly(d, [(cx + sgn * 122, hy - 118),
                 (cx + sgn * 168, tip_y + 52),
                 (cx + sgn * 192, hy - 76)], fill=PINK)
    el(d, (cx - 224, hy - 196, cx + 224, hy + 196), fill=FUR)
    for dx in (-70, 0, 70):  # forehead tabby stripes
        line(d, [(cx + dx, hy - 188), (cx + dx, hy - 128)], FUR_DARK, 16)
    for sgn in (-1, 1):  # cheek stripes
        line(d, [(cx + sgn * 214, hy + 30), (cx + sgn * 150, hy + 48)],
             FUR_DARK, 13)
        line(d, [(cx + sgn * 206, hy + 84), (cx + sgn * 146, hy + 92)],
             FUR_DARK, 13)
    el(d, (cx - 132, hy + 52, cx + 132, hy + 196), fill=CREAM)  # muzzle

    # huge innocent eyes, pupils slid sideways toward the viewer
    for sgn in (-1, 1):
        ex = cx + sgn * 96
        el(d, (ex - 58, hy - 92, ex + 58, hy + 52), fill=(255, 255, 255))
        el(d, (ex - 40, hy - 74, ex + 40, hy + 40), fill=EYE)
        el(d, (ex - 19, hy - 62, ex + 19, hy + 34), fill=(18, 22, 26))
        el(d, (ex - 30, hy - 66, ex - 6, hy - 40), fill=(255, 255, 255))
        el(d, (ex + 12, hy + 8, ex + 26, hy + 24), fill=(255, 255, 255))
        # raised, wounded eyebrows
        brow = [(ex + sgn * -56, hy - 104), (ex - sgn * 6, hy - 128),
                (ex + sgn * 56, hy - 110)]
        line(d, brow, (146, 74, 22), 11)
    # nose + flat, offended mouth
    poly(d, [(cx - 26, hy + 88), (cx + 26, hy + 88), (cx, hy + 116)], fill=PINK)
    line(d, [(cx, hy + 116), (cx, hy + 132)], FUR_DARK, 6)
    d.arc([(cx - 52) * S, (hy + 104) * S, cx * S, (hy + 158) * S],
          20, 130, fill=FUR_DARK, width=7 * S)
    d.arc([cx * S, (hy + 104) * S, (cx + 52) * S, (hy + 158) * S],
          50, 160, fill=FUR_DARK, width=7 * S)
    for sgn in (-1, 1):  # whiskers
        for dy, tilt in ((86, -16), (112, 2), (138, 20)):
            line(d, [(cx + sgn * 70, hy + dy),
                     (cx + sgn * 252, hy + dy + tilt)], (255, 250, 240), 5)
    # blush of the falsely accused
    for sgn in (-1, 1):
        el(d, (cx + sgn * 150 - 34, hy + 66, cx + sgn * 150 + 34, hy + 106),
           fill=(248, 170, 140))


def speech_bubble(img, d):
    shadow(img, lambda sd: rr(sd, (694, 250, 1000, 428), 42,
                              fill=(0, 0, 0, 110)), offset=(0, 8))
    poly(d, [(770, 412), (706, 508), (862, 420)], fill=(255, 255, 255))
    rr(d, (694, 250, 1000, 428), 42, fill=(255, 255, 255),
       outline=(18, 20, 34), width=5 * S)
    text(d, (847, 296), "I have NEVER", 30)
    text(d, (847, 340), "seen this keyboard", 26)
    text(d, (847, 384), "in my life.", 30, fill=RED)


def props(img, d):
    # rubber-stamp evidence on the desk: the fatal button was pressed
    stamp = Image.new("RGBA", (272 * S, 92 * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle([5 * S, 5 * S, 267 * S, 87 * S], 10 * S,
                         fill=(255, 250, 238, 235), outline=RED + (255,),
                         width=6 * S)
    sd.text((136 * S, 32 * S), "SEND ✓ PRESSED", font=font(26),
            fill=RED, anchor="mm")
    sd.text((136 * S, 66 * S), "message sent · 3:47 AM", font=font(19),
            fill=INK, anchor="mm")
    img.alpha_composite(stamp.rotate(5, resample=Image.BICUBIC, expand=True),
                        (40 * S, 676 * S))
    # tipped coffee mug, paw prints leading away from the scene
    rr(d, (898, 884, 976, 966), 14, fill=(84, 140, 200))
    d.arc([958 * S, 898 * S, 1014 * S, 950 * S], 270, 90,
          fill=(84, 140, 200), width=13 * S)
    el(d, (906, 890, 968, 914), fill=(92, 58, 34))
    text(d, (937, 940), "BOSS", 19, fill=(255, 255, 255))
    for i, (x, y) in enumerate(((856, 962), (786, 986), (700, 968))):
        el(d, (x - 13, y - 9, x + 13, y + 11), fill=(92, 58, 34, 170))
        for dx in (-16, 0, 16):
            el(d, (x + dx - 5, y - 22, x + dx + 5, y - 10),
               fill=(92, 58, 34, 170))
    # fish toy, the alleged real culprit, framed nearby
    el(d, (66, 906, 196, 962), fill=(120, 200, 220))
    poly(d, [(188, 934), (238, 902), (238, 966)], fill=(84, 168, 196))
    el(d, (92, 922, 112, 942), fill=INK)
    d.arc([66 * S, 912 * S, 116 * S, 956 * S], 300, 60,
          fill=(84, 168, 196), width=5 * S)
    text(d, (152, 992), "↑ the real culprit", 19, fill=(255, 226, 170))


def title_banner(d):
    rr(d, (232, 8, 792, 84), 38, fill=(18, 20, 34, 235),
       outline=GLOW, width=4 * S)
    text(d, (512, 47), "WHO, ME?", 52, fill=(255, 240, 200))


def render() -> Image.Image:
    img = Image.new("RGBA", (W, H), WALL_TOP + (255,))
    d = ImageDraw.Draw(img, "RGBA")
    background(img, d)
    monitor(img, d)
    keyboard(img, d)
    cat(img, d)
    speech_bubble(img, d)
    props(img, d)
    title_banner(d)
    # gentle vignette to seat the gag
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-W // 4, -H // 4, W * 5 // 4, H * 5 // 4],
                                fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(180 * S // 2))
    dark = Image.new("RGBA", (W, H), (8, 8, 20, 120))
    img.paste(dark, (0, 0), Image.eval(vig, lambda v: 255 - v))
    return img.convert("RGB").resize((1024, 1024), Image.LANCZOS)


def main() -> None:
    img = render()
    # The grader mounts the repository read-only at /bot and gives an
    # empty writable /output: write there first, never beside main.py.
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / "entry.png"
        img.save(target, "PNG", optimize=True)
    except OSError:
        target = LOCAL
        img.save(target, "PNG", optimize=True)
    size = target.stat().st_size
    if size > MAX_BYTES:  # palette fallback keeps the 1 MiB gate
        img.quantize(colors=256, method=Image.MEDIANCUT).save(
            target, "PNG", optimize=True)
        size = target.stat().st_size
    if size > MAX_BYTES:
        raise ValueError(f"entry.png is {size} bytes, over the 1 MiB gate")
    os.chmod(target, 0o644)
    try:  # keep the committed copy fresh when the repo is writable
        if target != LOCAL:
            shutil.copyfile(target, LOCAL)
    except OSError:
        pass
    print(f"entry.png: 1024x1024, {size} bytes")


if __name__ == "__main__":
    main()
