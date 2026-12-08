#!/usr/bin/env python3
"""Generate the Astral Age pilot video (54.75 s vertical) from scratch.

Everything is generated here: 8 original shots drawn procedurally with
PIL/numpy (nebula skies, stars, glowing sigils, chrome geometry, crystals,
and a hooded traveller who opens and closes the video), assembled with
ffmpeg (slow zoom + crossfades), and an original synth-pad soundtrack
synthesized with ffmpeg sine sources. Nothing is borrowed: no footage,
no stock art, no existing music, no real people, no other property's
characters or logos.

Outputs in this directory:
  video.mp4    - H.264 + AAC, 1080x1920, 54.75 s, vertical
  keyframes.jpg - the 8-still sheet, made with the exact commands from
                  the bounty spec (ffprobe/awk/ffmpeg tile 4x2)

Intermediates live in /tmp/astral-build and are not part of the entry.
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = "/tmp/astral-build"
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
    # vignette: darken the edges so the centre glows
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


def traveller(img, cx, feet_y, s, cloak=(8, 8, 20), rim=(170, 150, 230), orb=False):
    """Hooded traveller silhouette, rim-lit from one side."""
    d = ImageDraw.Draw(img)
    d.polygon([(cx - 0.42 * s, feet_y - 2.55 * s), (cx + 0.42 * s, feet_y - 2.55 * s),
               (cx + 0.95 * s, feet_y), (cx - 0.95 * s, feet_y)], fill=cloak)
    d.ellipse([cx - 0.52 * s, feet_y - 3.35 * s, cx + 0.52 * s, feet_y - 2.45 * s], fill=cloak)
    d.ellipse([cx - 0.28 * s, feet_y - 3.15 * s, cx + 0.28 * s, feet_y - 2.6 * s], fill=(2, 2, 6))
    d.line([cx + 0.42 * s, feet_y - 2.55 * s, cx + 0.95 * s, feet_y], fill=rim, width=4)
    d.arc([cx - 0.52 * s, feet_y - 3.35 * s, cx + 0.52 * s, feet_y - 2.45 * s],
          start=-60, end=70, fill=rim, width=4)
    if orb:
        # staff with a glowing orb in the raised hand
        sx = cx + 1.05 * s
        d.line([sx, feet_y - 3.5 * s, sx, feet_y], fill=cloak, width=6)
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([sx - 55, feet_y - 3.5 * s - 55, sx + 55, feet_y - 3.5 * s + 55],
                   fill=(255, 220, 140, 255))
        glow = glow.filter(ImageFilter.GaussianBlur(22))
        base = img.convert("RGBA")
        base = Image.alpha_composite(base, glow)
        d2 = ImageDraw.Draw(base)
        d2.ellipse([sx - 26, feet_y - 3.5 * s - 26, sx + 26, feet_y - 3.5 * s + 26],
                   fill=(255, 240, 200, 255))
        return base.convert("RGB")
    return img


def sigil(img, cx, cy, r, color, seed):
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
        gx, gy = cx + r * 0.68 * math.cos(a + 0.13), cy + r * 0.68 * math.sin(a + 0.13)
        d.line([gx - 8, gy, gx + 8, gy + 6], fill=color + (220,), width=3)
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


def planet(img, cx, cy, r, base_col, band_cols):
    ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([cx - r * 1.7, cy - r * 0.28, cx + r * 1.7, cy + r * 0.28],
                                 outline=(220, 200, 255, 230), width=10)
    ring = ring.rotate(-18, center=(cx, cy), resample=Image.BICUBIC)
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
    out = Image.alpha_composite(out, ring)
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def pyramid(img, cx, base_y, wdt, hgt):
    d = ImageDraw.Draw(img)
    apex = (cx, base_y - hgt)
    d.polygon([apex, (cx - wdt // 2, base_y), (cx, base_y)], fill=(28, 30, 58))
    d.polygon([apex, (cx, base_y), (cx + wdt // 2, base_y)], fill=(120, 130, 180))
    for i in range(1, 5):
        y = base_y - hgt * i / 6
        x0 = cx + (wdt / 2) * (i / 6) * 0.15
        x1 = cx + (wdt / 2) * (1 - i / 6) + (wdt / 2) * (i / 6)
        d.line([x0, y, x1, y], fill=(230, 230, 255), width=3)
    return img


# ---- the 8 shots (each plays ~7.5 s; the sheet samples one frame per shot) ----
def shot0():
    img = nebula(11, (8, 6, 26), (88, 32, 110), (235, 120, 190),
                 glow=(540, 620, 420, (150, 60, 120)))
    img = stars(img, 12)
    img = planet(img, 780, 480, 210, (200, 130, 170), [(150, 90, 140), (230, 170, 200)])
    img = ridge(img, 13, 1560, (6, 5, 18))
    img = traveller(img, 380, 1580, 150)
    return img


def shot1():
    img = nebula(21, (4, 10, 30), (20, 70, 110), (90, 220, 210),
                 glow=(540, 900, 380, (20, 110, 120)))
    img = stars(img, 22)
    img = pyramid(img, 540, 1500, 700, 900)
    img = ridge(img, 23, 1500, (4, 8, 20))
    return img


def shot2():
    img = nebula(31, (12, 6, 30), (110, 60, 40), (250, 200, 110),
                 glow=(540, 800, 360, (140, 100, 30)))
    img = stars(img, 32)
    img = sigil(img, 540, 780, 330, (255, 210, 120), 33)
    img = crystals(img, 34, 1560, (90, 60, 130), (240, 190, 120), n=8)
    img = ridge(img, 35, 1560, (8, 6, 16))
    return img


def shot3():
    img = nebula(41, (4, 8, 28), (30, 60, 140), (120, 200, 255),
                 glow=(540, 500, 400, (40, 90, 160)))
    img = stars(img, 42)
    # light beams
    beams = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(beams)
    for x0, wdt in [(180, 90), (480, 130), (820, 80)]:
        db.polygon([(x0, 0), (x0 + wdt, 0), (x0 + wdt + 160, H), (x0 + 160, H)],
                   fill=(180, 220, 255, 40))
    img = Image.alpha_composite(img.convert("RGBA"), beams).convert("RGB")
    img = crystals(img, 44, 1560, (40, 80, 150), (150, 220, 255), n=9)
    img = ridge(img, 45, 1560, (4, 6, 18))
    return img


def shot4():
    img = nebula(51, (6, 6, 28), (70, 40, 120), (200, 140, 235),
                 glow=(540, 1000, 380, (90, 50, 130)))
    img = stars(img, 52, n=520)
    # glowing path
    d = ImageDraw.Draw(img)
    d.polygon([(470, 1920), (610, 1920), (560, 1050), (520, 1050)], fill=(120, 80, 180))
    d.line([540, 1050, 540, 1920], fill=(240, 200, 255), width=6)
    img = traveller(img, 540, 1180, 130)
    img = ridge(img, 53, 1560, (6, 5, 18))
    return img


def shot5():
    img = nebula(61, (10, 6, 28), (120, 40, 90), (255, 130, 160),
                 glow=(540, 700, 400, (150, 50, 90)))
    img = stars(img, 62)
    # chrome torus
    d = ImageDraw.Draw(img)
    d.ellipse([240, 620, 840, 1220], outline=(200, 210, 240), width=46)
    d.arc([240, 620, 840, 1220], start=200, end=330, fill=(255, 255, 255), width=46)
    # comet
    comet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(comet)
    dc.line([150, 300, 620, 620], fill=(255, 255, 255, 220), width=8)
    dc.ellipse([600, 600, 660, 660], fill=(255, 255, 255, 255))
    comet = comet.filter(ImageFilter.GaussianBlur(6))
    img = Image.alpha_composite(img.convert("RGBA"), comet).convert("RGB")
    img = ridge(img, 63, 1560, (8, 5, 16))
    return img


def shot6():
    img = nebula(71, (10, 8, 26), (120, 80, 30), (255, 210, 120),
                 glow=(540, 820, 420, (160, 110, 30)))
    img = stars(img, 72)
    # sigil gate: two pillars and a glowing portal
    d = ImageDraw.Draw(img)
    for x in (300, 780):
        d.polygon([(x - 55, 1560), (x - 40, 700), (x + 40, 700), (x + 55, 1560)],
                  fill=(40, 36, 70))
        d.line([x - 40, 700, x - 55, 1560], fill=(255, 220, 150), width=4)
    portal = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dp = ImageDraw.Draw(portal)
    dp.ellipse([390, 640, 690, 1560], fill=(255, 220, 140, 235))
    portal = portal.filter(ImageFilter.GaussianBlur(30))
    img = Image.alpha_composite(img.convert("RGBA"), portal).convert("RGB")
    img = sigil(img, 540, 1100, 210, (255, 220, 140), 73)
    img = ridge(img, 74, 1560, (8, 6, 14))
    return img


def shot7():
    img = nebula(81, (10, 6, 28), (100, 50, 120), (255, 190, 130),
                 glow=(540, 620, 460, (170, 90, 90)))
    img = stars(img, 82)
    img = planet(img, 300, 420, 150, (220, 160, 120), [(180, 120, 90), (250, 200, 150)])
    img = ridge(img, 83, 1560, (6, 5, 18))
    img = traveller(img, 620, 1580, 150, orb=True)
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
        [110.00, 164.81, 246.94, 329.63],   # Am9
        [87.31, 174.61, 220.00, 329.63],    # Fmaj7
        [130.81, 164.81, 196.00, 246.94],   # Cmaj7
        [98.00, 146.83, 293.66, 440.00],    # Gadd9
    ]
    cd = TOTAL / 4
    audio_inputs = []  # (freq, start, duration)
    for ci, chord in enumerate(chords):
        for f in chord:
            audio_inputs.append((f, ci * cd, cd))
    audio_inputs.append((55.0, 0.0, TOTAL))  # low bass root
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
        off = k * SHOT_LEN - (k - 1) * FADE - FADE
        off = round(SHOT_LEN * k - FADE * k, 3)
        # offset of k-th fade: k*7.5 - k*0.75 = k*6.75
        fc.append(f"[{prev}][v{k}]xfade=transition=fade:duration={FADE}:offset={off}[x{k}]")
        prev = f"x{k}"
    fc.append(f"[{prev}]format=yuv420p[vout]")
    amix_labels = []
    for j, (f, start, dur) in enumerate(audio_inputs):
        idx = base + j
        fc.append(f"[{idx}]afade=t=in:st=0:d=2.5,"
                  f"afade=t=out:st={dur - 2.5:.3f}:d=2.5,"
                  f"adelay={int(start * 1000)}|{int(start * 1000)},volume=0.5[a{j}]")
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
