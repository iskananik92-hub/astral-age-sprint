#!/usr/bin/env python3
"""Generate the Astral Age pilot video v2 (54.75 s vertical) from scratch.

Concept (picked after drafting 6 candidates, see CONCEPTS.md): Vesper, the
Star-Sailor of the Seventh Tide — she collects the last light of dying suns
in 12 glass bottles; the twist is the 13th bottle is empty, it is for her
own sun, and she pours all twelve lights back into it. Lead character met
in shot 1 and back in the final shot.

Everything is generated here: 8 original shots drawn procedurally with
PIL/numpy (nebula skies, stars, a chrome star-sail ship, a star-sailor,
glowing bottles, a sigil star-chart, twin moons, a rainbow light beam),
assembled with ffmpeg (slow zoom + crossfades), and an original synth-pad
soundtrack synthesized with ffmpeg sine sources. Nothing is borrowed: no
footage, no stock art, no existing music, no real people, no other
property's characters or logos.

Outputs in this directory:
  video.mp4    - H.264 + AAC, 1080x1920, 54.75 s, vertical
  keyframes.jpg - the 8-still sheet, made with the exact commands from
                  the bounty spec (ffprobe/awk/ffmpeg tile 4x2)

Intermediates live in /tmp/astral-v2-build and are not part of the entry.
"""
import math
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = "/tmp/astral-v2-build"
os.makedirs(BUILD, exist_ok=True)

TOTAL = 54.75          # 8 shots x 7.5 s minus 7 x 0.75 s crossfades
SHOT_LEN = 7.5
FADE = 0.75


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def palette_lut(dark, mid, bright):
    lut = np.zeros((256, 3), dtype=np.uint8)
    for ch in range(3):
        lut[:, ch] = np.interp(np.arange(256), [0, 128, 255],
                               [dark[ch], mid[ch], bright[ch]])
    return lut


def nebula(seed, dark, mid, bright, glow=None):
    """Cloudy nebula sky from two octaves of smoothed random noise."""
    rng = np.random.default_rng(seed)
    base = rng.random((150, 84), dtype=np.float32)
    img = Image.fromarray((base * 255).astype("uint8")).resize((W, H), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(50))
    a = np.asarray(img).astype(np.float32) / 255.0
    fine = rng.random((300, 168), dtype=np.float32)
    img2 = Image.fromarray((fine * 255).astype("uint8")).resize((W, H), Image.BICUBIC)
    img2 = img2.filter(ImageFilter.GaussianBlur(18))
    b = np.asarray(img2).astype(np.float32) / 255.0
    v = np.clip(a * 0.75 + b * 0.45, 0, 1)
    lut = palette_lut(dark, mid, bright)
    out = Image.fromarray(lut[(v * 255).astype(np.uint8)])
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.25, -H * 0.2, W * 1.25, H * 1.2], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220))
    out = Image.composite(out, Image.new("RGB", (W, H), (2, 2, 8)), vig)
    if glow:
        gx, gy, gr, col = glow
        layer = Image.new("RGB", (W, H), (0, 0, 0))
        ImageDraw.Draw(layer).ellipse([gx - gr, gy - gr, gx + gr, gy + gr], fill=col)
        layer = layer.filter(ImageFilter.GaussianBlur(gr * 0.6))
        arr = np.clip(np.asarray(out).astype(int) + np.asarray(layer).astype(int) * 0.6,
                      0, 255).astype("uint8")
        out = Image.fromarray(arr)
    return out


def stars(img, seed, n=380, ymax=None):
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img)
    ymax = ymax or H
    for _ in range(n):
        x = int(rng.integers(0, W))
        y = int(rng.integers(0, ymax))
        r = rng.random()
        b = int(120 + r * 135)
        col = (b, b, min(255, b + 20)) if rng.random() < 0.7 else (b, int(b * 0.85), int(b * 0.9))
        s = 1 if r < 0.85 else (2 if r < 0.97 else 3)
        d.ellipse([x - s, y - s, x + s, y + s], fill=col)
        if r > 0.97:
            d.line([x - 7, y, x + 7, y], fill=col, width=1)
            d.line([x, y - 7, x, y + 7], fill=col, width=1)
    return img


def ridge(img, seed, y0, color):
    rng = np.random.default_rng(seed)
    pts = [(0, H)]
    x = 0
    while x < W:
        pts.append((x, y0 + int(rng.integers(-60, 60))))
        x += int(rng.integers(90, 220))
    pts += [(W, H)]
    ImageDraw.Draw(img).polygon(pts, fill=color)
    return img


def glow_ellipse(img, cx, cy, rx, ry, color, blur=30, strength=1.0):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                                 fill=color + (255,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    base = img.convert("RGBA")
    arr = np.asarray(base).astype(int)
    la = np.asarray(layer).astype(int)
    alpha = (la[:, :, 3:4] / 255.0) * strength
    arr[:, :, :3] = np.clip(arr[:, :, :3] + la[:, :, :3] * alpha, 0, 255)
    return Image.fromarray(arr.astype("uint8")).convert("RGB")


def bottle(img, cx, cy, wdt, hgt, color, lit=True):
    """A small glass bottle with glowing contents; (cx, cy) is its centre."""
    if lit:
        img = glow_ellipse(img, cx, cy, wdt * 1.6, hgt * 1.1, color, blur=18)
    d = ImageDraw.Draw(img)
    body = (int(color[0] * 0.55), int(color[1] * 0.55), int(color[2] * 0.55)) if lit else (70, 80, 95)
    d.rounded_rectangle([cx - wdt // 2, cy - hgt // 2 + hgt // 6,
                         cx + wdt // 2, cy + hgt // 2], radius=wdt // 3, fill=body)
    d.rectangle([cx - wdt // 6, cy - hgt // 2, cx + wdt // 6, cy - hgt // 2 + hgt // 5],
                fill=(200, 210, 230))
    if lit:
        d.rounded_rectangle([cx - wdt // 3, cy - hgt // 4,
                             cx + wdt // 3, cy + hgt // 3], radius=8, fill=color)
        d.line([cx - wdt // 4, cy - hgt // 3, cx - wdt // 4, cy + hgt // 4],
               fill=(255, 255, 255), width=3)
    return img


def vesper(img, cx, feet_y, s, rim=(90, 230, 240), bottle_color=None, raise_arm=True):
    """Vesper, the star-sailor: wide-brim hat, long coat, cyan rim light.
    Optionally raises one arm holding a glowing bottle."""
    d = ImageDraw.Draw(img)
    coat = (10, 12, 30)
    # long coat, flared at the hem
    d.polygon([(cx - 0.30 * s, feet_y - 2.30 * s), (cx + 0.30 * s, feet_y - 2.30 * s),
               (cx + 0.78 * s, feet_y), (cx - 0.78 * s, feet_y)], fill=coat)
    # shoulders / torso
    d.ellipse([cx - 0.34 * s, feet_y - 2.75 * s, cx + 0.34 * s, feet_y - 2.25 * s], fill=coat)
    # head (shadowed face under the hat)
    d.ellipse([cx - 0.20 * s, feet_y - 3.05 * s, cx + 0.20 * s, feet_y - 2.65 * s],
              fill=(4, 4, 10))
    # wide-brim hat: dome + brim
    d.ellipse([cx - 0.26 * s, feet_y - 3.42 * s, cx + 0.26 * s, feet_y - 2.92 * s], fill=coat)
    d.ellipse([cx - 0.62 * s, feet_y - 3.02 * s, cx + 0.62 * s, feet_y - 2.82 * s], fill=coat)
    # hat band glint
    d.arc([cx - 0.26 * s, feet_y - 3.42 * s, cx + 0.26 * s, feet_y - 2.92 * s],
          start=200, end=340, fill=(255, 210, 120), width=5)
    # cyan rim light down the right side
    d.line([cx + 0.30 * s, feet_y - 2.30 * s, cx + 0.78 * s, feet_y], fill=rim, width=5)
    d.arc([cx - 0.34 * s, feet_y - 2.75 * s, cx + 0.34 * s, feet_y - 2.25 * s],
          start=-70, end=60, fill=rim, width=5)
    if raise_arm and bottle_color is not None:
        hx, hy = cx + 0.85 * s, feet_y - 3.35 * s
        d.line([cx + 0.28 * s, feet_y - 2.55 * s, hx, hy], fill=coat, width=int(0.09 * s))
        img = bottle(img, hx, hy - 0.35 * s, int(0.34 * s), int(0.55 * s), bottle_color)
        d = ImageDraw.Draw(img)
    return img


def ship(img, cx, base_y, scale=1.0, sail_col=(120, 230, 245)):
    """Chrome star-sail ship: curved hull, tall mast, glowing triangular sail."""
    d = ImageDraw.Draw(img)
    hull = (150, 160, 190)
    hull_dark = (60, 70, 95)
    # hull: crescent prow
    d.polygon([(cx - 320 * scale, base_y - 60 * scale),
               (cx + 320 * scale, base_y - 60 * scale),
               (cx + 260 * scale, base_y + 60 * scale),
               (cx - 260 * scale, base_y + 60 * scale)], fill=hull_dark)
    d.polygon([(cx - 320 * scale, base_y - 60 * scale),
               (cx + 320 * scale, base_y - 60 * scale),
               (cx + 300 * scale, base_y - 10 * scale),
               (cx - 300 * scale, base_y - 10 * scale)], fill=hull)
    # prow tip curling up
    d.polygon([(cx + 320 * scale, base_y - 60 * scale),
               (cx + 400 * scale, base_y - 190 * scale),
               (cx + 360 * scale, base_y - 40 * scale)], fill=hull)
    # mast
    d.line([cx, base_y - 60 * scale, cx, base_y - 780 * scale], fill=(210, 220, 240), width=10)
    # glowing sail (big triangle)
    sail = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sail)
    ds.polygon([(cx, base_y - 780 * scale), (cx - 300 * scale, base_y - 90 * scale),
                (cx + 300 * scale, base_y - 90 * scale)], fill=sail_col + (90,))
    ds.line([cx, base_y - 780 * scale, cx + 300 * scale, base_y - 90 * scale],
            fill=(255, 255, 255, 230), width=6)
    ds.line([cx, base_y - 780 * scale, cx - 300 * scale, base_y - 90 * scale],
            fill=(255, 255, 255, 180), width=4)
    sail = sail.filter(ImageFilter.GaussianBlur(4))
    img = Image.alpha_composite(img.convert("RGBA"), sail).convert("RGB")
    # sail ribs
    d = ImageDraw.Draw(img)
    for t in (0.33, 0.66):
        y = base_y - 780 * scale + (690 * scale) * t
        half = 300 * scale * t
        d.line([cx - half, y, cx + half, y], fill=(240, 250, 255), width=3)
    return img


def planet(img, cx, cy, r, base_col, band_cols, ring=True):
    ring_l = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if ring:
        ImageDraw.Draw(ring_l).ellipse([cx - r * 1.7, cy - r * 0.28, cx + r * 1.7, cy + r * 0.28],
                                       outline=(220, 200, 255, 230), width=10)
        ring_l = ring_l.rotate(-18, center=(cx, cy), resample=Image.BICUBIC)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=base_col + (255,))
    bands = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(bands)
    for i, bc in enumerate(band_cols):
        y0 = cy - r + i * (2 * r) // len(band_cols)
        db.rectangle([cx - r, y0, cx + r, y0 + (2 * r) // len(band_cols)], fill=bc + (90,))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    layer = Image.composite(Image.alpha_composite(layer, bands),
                            Image.new("RGBA", (W, H), (0, 0, 0, 0)), mask)
    out = img.convert("RGBA")
    out = Image.alpha_composite(out, ring_l)
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def sigil_chart(img, cx, cy, r, color, seed, empty_slot=4):
    """Glowing star-chart: concentric rings, 12 bottle marks, one empty slot."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for rr, w in [(r, 6), (r * 0.82, 4), (r * 0.55, 8), (r * 0.3, 4)]:
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=color + (255,), width=w)
    rng = np.random.default_rng(seed)
    for k in range(24):
        a = 2 * math.pi * k / 24
        x1, y1 = cx + r * 0.88 * math.cos(a), cy + r * 0.88 * math.sin(a)
        x2, y2 = cx + r * 0.98 * math.cos(a), cy + r * 0.98 * math.sin(a)
        d.line([x1, y1, x2, y2], fill=color + (255,), width=4)
    # 12 bottle marks around the ring; slot `empty_slot` is an empty dashed circle
    bottle_cols = [(255, 120, 190), (255, 200, 110), (110, 230, 255), (150, 255, 170),
                   (255, 150, 110), (200, 140, 255), (255, 220, 140), (120, 255, 230),
                   (255, 110, 140), (170, 200, 255), (255, 190, 200), (140, 255, 190)]
    for k in range(12):
        a = 2 * math.pi * k / 12 - math.pi / 2
        bx, by = cx + r * 0.68 * math.cos(a), cy + r * 0.68 * math.sin(a)
        if k == empty_slot:
            d.ellipse([bx - 26, by - 26, bx + 26, by + 26],
                      outline=(255, 80, 80, 255), width=5)
            d.line([bx - 12, by - 12, bx + 12, by + 12], fill=(255, 80, 80, 255), width=4)
            d.line([bx - 12, by + 12, bx + 12, by - 12], fill=(255, 80, 80, 255), width=4)
        else:
            d.ellipse([bx - 18, by - 18, bx + 18, by + 18], fill=bottle_cols[k] + (255,))
    glow = layer.filter(ImageFilter.GaussianBlur(12))
    base = img.convert("RGBA")
    base = Image.alpha_composite(base, glow)
    base = Image.alpha_composite(base, layer)
    return base.convert("RGB")


def crystals(img, seed, y_base, c1, c2, n=7):
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img)
    xs = sorted(rng.integers(40, W - 40, size=n))
    for x in xs:
        hgt = int(rng.integers(180, 520))
        wdt = int(rng.integers(50, 130))
        col = lerp(c1, c2, float(rng.random()))
        d.polygon([(x - wdt // 2, y_base), (x, y_base - hgt), (x + wdt // 2, y_base)], fill=col)
        d.line([x, y_base - hgt, x, y_base], fill=(255, 255, 255), width=2)
    return img


BOTTLE_COLS = [(255, 120, 190), (255, 200, 110), (110, 230, 255), (150, 255, 170),
               (255, 150, 110), (200, 140, 255), (255, 220, 140), (120, 255, 230),
               (255, 110, 140), (170, 200, 255), (255, 190, 200), (140, 255, 190)]


# ---- the 8 shots (each plays ~7.5 s; the sheet samples one frame per shot) ----
def shot0():
    # OPENING GRAB: Vesper on the prow, bottle #1 held high, ringed planet.
    img = nebula(111, (6, 8, 34), (40, 60, 130), (110, 220, 235),
                 glow=(760, 480, 420, (40, 110, 140)))
    img = stars(img, 112)
    img = planet(img, 800, 430, 210, (150, 110, 190), [(110, 70, 150), (200, 150, 220)])
    img = ship(img, 540, 1620, scale=0.9)
    img = vesper(img, 880, 1440, 120, bottle_color=BOTTLE_COLS[0])
    img = ridge(img, 113, 1620, (5, 6, 20))
    return img


def shot1():
    # Sailing a neon nebula canyon: chrome cliffs left and right, ship mid-frame.
    img = nebula(121, (8, 6, 36), (120, 40, 110), (255, 120, 170),
                 glow=(540, 900, 380, (140, 40, 110)))
    img = stars(img, 122)
    d = ImageDraw.Draw(img)
    d.polygon([(0, 0), (300, 0), (180, 1920), (0, 1920)], fill=(30, 26, 60))
    d.polygon([(1080, 0), (780, 0), (900, 1920), (1080, 1920)], fill=(24, 22, 52))
    d.line([300, 0, 180, 1920], fill=(255, 140, 190), width=5)
    d.line([780, 0, 900, 1920], fill=(110, 230, 255), width=5)
    img = ship(img, 540, 1450, scale=0.75)
    img = vesper(img, 700, 1300, 95, bottle_color=BOTTLE_COLS[1])
    return img


def shot2():
    # Bottling a dying amber sun: close on Vesper, bottle filling with gold.
    img = nebula(131, (14, 8, 28), (120, 70, 40), (255, 200, 110),
                 glow=(540, 800, 420, (170, 110, 30)))
    img = stars(img, 132)
    img = glow_ellipse(img, 540, 700, 330, 330, (255, 200, 110), blur=60)
    d = ImageDraw.Draw(img)
    d.ellipse([300, 460, 780, 940], fill=(255, 215, 130))
    d.ellipse([360, 520, 720, 880], fill=(255, 235, 170))
    img = vesper(img, 540, 1750, 300, bottle_color=(255, 205, 110))
    img = ridge(img, 133, 1700, (10, 8, 18))
    return img


def shot3():
    # The sigil star-chart: 12 bottles marked, one empty slot in red.
    img = nebula(141, (6, 10, 34), (30, 80, 130), (110, 210, 255),
                 glow=(540, 800, 380, (30, 100, 150)))
    img = stars(img, 142, n=520)
    img = sigil_chart(img, 540, 820, 360, (120, 220, 255), 143, empty_slot=4)
    img = vesper(img, 540, 1700, 150, bottle_color=None, raise_arm=False)
    img = ridge(img, 144, 1620, (5, 7, 20))
    return img


def shot4():
    # Crystal plain under twin moons: 12 glowing bottles in a row.
    img = nebula(151, (8, 8, 36), (60, 50, 120), (190, 150, 255),
                 glow=(540, 600, 400, (90, 70, 150)))
    img = stars(img, 152)
    d = ImageDraw.Draw(img)
    d.ellipse([180, 180, 330, 330], fill=(235, 240, 255))
    d.ellipse([760, 120, 980, 340], fill=(200, 220, 255))
    d.ellipse([800, 160, 940, 300], fill=(235, 240, 255))
    img = crystals(img, 153, 1560, (60, 90, 160), (150, 220, 255), n=8)
    for k, col in enumerate(BOTTLE_COLS):
        x = 90 + k * 82
        img = bottle(img, x, 1520, 44, 78, col)
    img = vesper(img, 540, 1500, 130, bottle_color=None, raise_arm=False)
    img = ridge(img, 154, 1560, (6, 6, 20))
    return img


def shot5():
    # TWIST: the empty 13th bottle raised to her own dimming blue-white sun.
    img = nebula(161, (10, 10, 34), (40, 50, 100), (150, 170, 220),
                 glow=(540, 700, 300, (60, 70, 110)))
    img = stars(img, 162, n=260)
    img = glow_ellipse(img, 540, 560, 150, 150, (180, 200, 255), blur=40)
    d = ImageDraw.Draw(img)
    d.ellipse([420, 440, 660, 680], fill=(200, 215, 255))
    d.ellipse([470, 490, 610, 630], fill=(235, 242, 255))
    # dim bottles at her feet
    for k, col in enumerate(BOTTLE_COLS[:6]):
        x = 180 + k * 70
        img = bottle(img, x, 1680, 40, 70, col, lit=False)
    img = vesper(img, 620, 1700, 260, bottle_color=None, raise_arm=False)
    # empty bottle raised high in her hand
    img = bottle(img, 880, 820, 60, 100, (120, 130, 150), lit=False)
    d = ImageDraw.Draw(img)
    d.line([700, 1080, 870, 860], fill=(10, 12, 30), width=22)
    return img


def shot6():
    # Pouring the light back: a rainbow beam arcs from the bottles into the sun.
    img = nebula(171, (8, 8, 36), (90, 60, 130), (255, 190, 120),
                 glow=(540, 700, 420, (170, 100, 60)))
    img = stars(img, 172)
    # rainbow beam: concentric arcs from the bottles (bottom) to the sun (top)
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(beam)
    beam_cols = [(255, 80, 120), (255, 170, 60), (255, 230, 120),
                 (120, 255, 170), (110, 220, 255), (190, 140, 255)]
    for i, bc in enumerate(beam_cols):
        r0 = 620 - i * 26
        db.arc([540 - r0, 560 - r0, 540 + r0, 560 + r0], start=55, end=125,
               fill=bc + (230,), width=22)
    beam = beam.filter(ImageFilter.GaussianBlur(10))
    img = Image.alpha_composite(img.convert("RGBA"), beam).convert("RGB")
    img = glow_ellipse(img, 540, 560, 260, 260, (255, 210, 130), blur=50)
    d = ImageDraw.Draw(img)
    d.ellipse([380, 400, 700, 720], fill=(255, 220, 140))
    d.ellipse([430, 450, 650, 670], fill=(255, 240, 190))
    for k, col in enumerate(BOTTLE_COLS):
        x = 90 + k * 82
        img = bottle(img, x, 1560, 44, 78, col)
    img = vesper(img, 540, 1500, 130, bottle_color=None, raise_arm=False)
    img = ridge(img, 173, 1560, (8, 7, 20))
    return img


def shot7():
    # FINAL: Vesper on the prow again, all 13 bottles glowing, her sun blazing.
    img = nebula(181, (10, 8, 36), (90, 60, 130), (255, 200, 120),
                 glow=(540, 500, 460, (180, 110, 50)))
    img = stars(img, 182)
    img = planet(img, 800, 430, 210, (150, 110, 190), [(110, 70, 150), (200, 150, 220)])
    img = glow_ellipse(img, 300, 480, 240, 240, (255, 210, 130), blur=55)
    d = ImageDraw.Draw(img)
    d.ellipse([170, 350, 430, 610], fill=(255, 220, 140))
    d.ellipse([210, 390, 390, 570], fill=(255, 240, 190))
    img = ship(img, 540, 1620, scale=0.9)
    # all 13 bottles glowing along the deck
    for k, col in enumerate(BOTTLE_COLS + [(255, 215, 130)]):
        x = 150 + k * 62
        img = bottle(img, x, 1560, 40, 70, col)
    img = vesper(img, 880, 1440, 120, bottle_color=(255, 215, 130))
    img = ridge(img, 183, 1620, (7, 6, 20))
    return img


SHOTS = [shot0, shot1, shot2, shot3, shot4, shot5, shot6, shot7]


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def build_video():
    shots = []
    for i, fn in enumerate(SHOTS):
        p = os.path.join(BUILD, f"shot-{i}.png")
        fn().save(p)
        print(f"shot {i}: {p}", flush=True)
        shots.append(p)

    # --- video: slow zoom per shot + crossfades ---
    args = ["ffmpeg", "-y"]
    for p in shots:
        args += ["-loop", "1", "-framerate", "30", "-t", str(SHOT_LEN), "-i", p]
    # --- audio: original synth-pad chords, one sine per note ---
    chords = [
        [146.83, 174.61, 220.00, 261.63, 329.63],  # Dm9
        [116.54, 146.83, 174.61, 220.00],          # Bbmaj7
        [174.61, 220.00, 261.63, 329.63],          # Fmaj7
        [130.81, 164.81, 196.00, 293.66],          # Cadd9
    ]
    cd = TOTAL / 4
    audio_inputs = []  # (freq, start, duration)
    for ci, chord in enumerate(chords):
        for f in chord:
            audio_inputs.append((f, ci * cd, cd))
    audio_inputs.append((55.0, 0.0, TOTAL))   # low bass root
    audio_inputs.append((1174.66, 0.0, TOTAL))  # high shimmer
    base = len(shots)
    for j, (f, start, dur) in enumerate(audio_inputs):
        args += ["-f", "lavfi", "-t", str(dur), "-i",
                 f"sine=frequency={f}:sample_rate=44100"]
    fc = []
    for i in range(len(shots)):
        z = "1+0.0006*on" if i % 2 == 0 else "1.14-0.0006*on"
        fc.append(f"[{i}]zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                  f":d=1:s={W}x{H}:fps=30[v{i}]")
    prev = "v0"
    for k in range(1, len(shots)):
        off = round(SHOT_LEN * k - FADE * k, 3)
        fc.append(f"[{prev}][v{k}]xfade=transition=fade:duration={FADE}:offset={off}[x{k}]")
        prev = f"x{k}"
    fc.append(f"[{prev}]format=yuv420p[vout]")
    amix_labels = []
    for j, (f, start, dur) in enumerate(audio_inputs):
        idx = base + j
        vol = 0.18 if f == 1174.66 else 0.5
        fc.append(f"[{idx}]afade=t=in:st=0:d=2.5,"
                  f"afade=t=out:st={dur - 2.5:.3f}:d=2.5,"
                  f"adelay={int(start * 1000)}|{int(start * 1000)},volume={vol}[a{j}]")
        amix_labels.append(f"[a{j}]")
    n_audio = len(audio_inputs)
    fc.append(f"{''.join(amix_labels)}amix=inputs={n_audio}:normalize=0[mix]")
    fc.append("[mix]aecho=0.8:0.7:45|90:0.25|0.18,lowpass=f=3600,"
              "volume=0.85,alimiter=limit=0.9:level=false,aresample=44100[aout]")
    args += ["-filter_complex", ";".join(fc),
             "-map", "[vout]", "-map", "[aout]",
             "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30",
             "-c:a", "aac", "-b:a", "192k", "-ac", "2",
             "-t", str(TOTAL), os.path.join(HERE, "video.mp4")]
    run(args)

    # --- keyframes sheet: the exact commands from the bounty spec ---
    key_cmds = r"""
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
"""
    run(["bash", "-c", key_cmds], cwd=HERE)
    for i in range(8):
        os.remove(os.path.join(HERE, f"still-{i}.png"))

    # --- verify ---
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                           "format=duration,size", "-show_entries",
                           "stream=codec_name,codec_type,width,height",
                           "-of", "default=noprint_wrappers=1",
                           os.path.join(HERE, "video.mp4")],
                          capture_output=True, text=True, check=True).stdout
    print(info)
    kf = Image.open(os.path.join(HERE, "keyframes.jpg"))
    print("keyframes.jpg:", kf.size,
          os.path.getsize(os.path.join(HERE, "keyframes.jpg")), "bytes")
    print("video.mp4:", os.path.getsize(os.path.join(HERE, "video.mp4")), "bytes")


if __name__ == "__main__":
    build_video()
    print("done")
