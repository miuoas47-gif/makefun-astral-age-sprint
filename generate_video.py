#!/usr/bin/env python3
"""Astral Age — The Hooded Traveller.
Procedural generator for the pilot video: a 54-second vertical MP4
(1080x1920, H.264 + AAC) for the make.fun "Astral Age Sprint" bounty.

Everything is original and generated here: nebula skies, chrome geometry,
glowing sigils, crystals, a hooded traveller who opens the pilot and
returns in the final shot, and a synthesized synth-pad soundtrack.
No borrowed footage, art, music, logos or characters.

Render: frames are drawn at 540x960 with PIL/numpy, piped to ffmpeg,
upscaled to 1080x1920. Audio is synthesized with numpy and muxed in.
"""
import math
import subprocess
import wave

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 540, 960          # render resolution (ffmpeg upscales to 1080x1920)
BW, BH = 600, 1067       # background canvas (slightly oversize for Ken Burns)
FPS = 24
DURATION = 54.0
SHOTS = 8
SHOT_LEN = DURATION / SHOTS
FRAMES = int(DURATION * FPS)

FONT_BIG = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# ---------------------------------------------------------------- helpers
def vgrad(w, h, top, bottom):
    """Vertical gradient as an RGB numpy array."""
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top = np.array(top, dtype=np.float32)
    bottom = np.array(bottom, dtype=np.float32)
    arr = top[None, None, :] * (1 - t) + bottom[None, None, :] * t
    return np.repeat(np.repeat(arr, w, axis=1), 1, axis=1).astype(np.uint8)


def make_nebula(seed, palette, dark_top, dark_bottom):
    """Starry nebula background, oversize for slow camera moves."""
    rng = np.random.default_rng(seed)
    img = Image.fromarray(vgrad(BW, BH, dark_top, dark_bottom))
    # soft colour blobs at low res, then blurred and screened on
    small = Image.new("RGB", (150, 267), (0, 0, 0))
    d = ImageDraw.Draw(small)
    for _ in range(34):
        x = rng.uniform(-20, 170)
        y = rng.uniform(-20, 287)
        rx = rng.uniform(14, 62)
        ry = rx * rng.uniform(0.45, 0.8)
        c = palette[int(rng.integers(0, len(palette)))]
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=c)
    small = small.filter(ImageFilter.GaussianBlur(16)).resize((BW, BH), Image.BICUBIC)
    img = ImageChops.screen(img, small)
    # fine grain of faint dust
    dust = Image.new("RGB", (150, 267), (0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(260):
        x = rng.uniform(0, 150)
        y = rng.uniform(0, 267)
        r = rng.uniform(0.5, 2.2)
        c = palette[int(rng.integers(0, len(palette)))]
        dd.ellipse([x - r, y - r, x + r, y + r], fill=c)
    dust = dust.filter(ImageFilter.GaussianBlur(1.2)).resize((BW, BH), Image.BICUBIC)
    img = ImageChops.screen(img, dust)
    return img


def add_stars(img, seed, n, bright=1.0):
    """Draw twinkle-ready stars onto an RGB image; returns star list."""
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    stars = []
    for _ in range(n):
        x = rng.uniform(0, BW)
        y = rng.uniform(0, BH)
        r = rng.uniform(0.6, 2.1)
        b = rng.uniform(0.35, 1.0) * bright
        tint = tuple(int(v) for v in rng.choice(
            [(255, 255, 255), (200, 220, 255), (255, 225, 200)]))
        stars.append((x, y, r, b, tint))
        a = int(255 * b)
        d.ellipse([x - r, y - r, x + r, y + r], fill=tint + (a,))
        if r > 1.6:  # cross flare on the brightest
            d.line([x - r * 3, y, x + r * 3, y], fill=tint + (int(a * 0.5),), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=tint + (int(a * 0.5),), width=1)
    return stars


def glow_circle(layer, cx, cy, r, color, alpha=160):
    """Soft radial glow: concentric circles, fading out."""
    d = ImageDraw.Draw(layer)
    steps = 14
    for k in range(steps, 0, -1):
        rr = r * k / steps
        a = int(alpha * (1 - k / steps) ** 1.6)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=color + (a,))


def chrome_gradient(w, h, light=(235, 242, 250), mid=(120, 135, 160), dark=(28, 34, 52)):
    """Vertical metallic gradient strip."""
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    t = np.linspace(0, 1, h)
    # banded chrome: bright top, dark middle, bright band, dark bottom
    prof = np.clip(
        0.25 + 0.75 * np.abs(np.sin(t * math.pi * 2.2)) ** 1.5, 0, 1
    )
    for i in range(3):
        arr[:, :, i] = (dark[i] + (light[i] - dark[i]) * prof)[:, None].astype(np.uint8)
    return Image.fromarray(arr)


def draw_sigil(layer, cx, cy, r, angle_deg, color, alpha=210):
    """A glowing magical sigil: rings, ticks, triangle, inner star."""
    size = int(r * 2.6)
    s = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    c = size // 2
    a = int(alpha)
    d.ellipse([c - r, c - r, c + r, c + r], outline=color + (a,), width=3)
    d.ellipse([c - r * 0.78, c - r * 0.78, c + r * 0.78, c + r * 0.78],
              outline=color + (int(a * 0.7),), width=2)
    for k in range(12):
        ang = math.radians(k * 30)
        x1 = c + math.cos(ang) * r * 0.86
        y1 = c + math.sin(ang) * r * 0.86
        x2 = c + math.cos(ang) * r * 1.0
        y2 = c + math.sin(ang) * r * 1.0
        d.line([x1, y1, x2, y2], fill=color + (a,), width=3)
    # triangle
    pts = []
    for k in range(3):
        ang = math.radians(-90 + k * 120)
        pts.append((c + math.cos(ang) * r * 0.62, c + math.sin(ang) * r * 0.62))
    d.polygon(pts, outline=color + (a,), width=3)
    # inner four-point star
    for k in range(4):
        ang = math.radians(k * 90 + 45)
        x1 = c + math.cos(ang) * r * 0.12
        y1 = c + math.sin(ang) * r * 0.12
        x2 = c + math.cos(ang) * r * 0.42
        y2 = c + math.sin(ang) * r * 0.42
        d.line([x1, y1, x2, y2], fill=color + (a,), width=3)
    d.ellipse([c - r * 0.1, c - r * 0.1, c + r * 0.1, c + r * 0.1],
              fill=color + (a,))
    s = s.rotate(angle_deg, resample=Image.BICUBIC, center=(c, c))
    layer.alpha_composite(s, (int(cx - size / 2), int(cy - size / 2)))


def draw_traveller(layer, cx, feet_y, s, rim, bob=0.0, staff=True):
    """The hooded traveller: dark silhouette with a coloured rim light.

    s = height in pixels. Origin at the feet. Returns the head position.
    """
    y0 = feet_y + bob
    # faint halo behind the figure (kept small so it never reads as a disc
    # against the dark foreground)
    glow_circle(layer, cx, y0 - s * 0.55, s * 0.5, rim, alpha=38)
    d = ImageDraw.Draw(layer)
    # cloak silhouette (local units of s, origin at feet centre)
    pts = [
        (cx - 0.30 * s, y0),
        (cx - 0.33 * s, y0 - 0.12 * s),
        (cx - 0.20 * s, y0 - 0.62 * s),
        (cx - 0.13 * s, y0 - 0.92 * s),
        (cx - 0.05 * s, y0 - 1.06 * s),
        (cx, y0 - 1.12 * s),          # hood tip
        (cx + 0.05 * s, y0 - 1.06 * s),
        (cx + 0.13 * s, y0 - 0.92 * s),
        (cx + 0.20 * s, y0 - 0.62 * s),
        (cx + 0.33 * s, y0 - 0.12 * s),
        (cx + 0.30 * s, y0),
        (cx + 0.15 * s, y0 - 0.03 * s),
        (cx, y0 + 0.02 * s),
        (cx - 0.15 * s, y0 - 0.03 * s),
    ]
    # rim light: draw the shape slightly offset, then the dark fill over it
    rim_pts = [(x - 2.5, y) for x, y in pts]
    d.polygon(rim_pts, fill=rim + (200,))
    d.polygon(pts, fill=(8, 6, 18, 255))
    # hood rim outline on the lit side
    d.line([(cx - 0.05 * s, y0 - 1.06 * s), (cx, y0 - 1.12 * s),
            (cx + 0.05 * s, y0 - 1.06 * s)], fill=rim + (255,), width=3)
    # face shadow with two glowing eyes
    d.ellipse([cx - 0.055 * s, y0 - 0.98 * s, cx + 0.055 * s, y0 - 0.86 * s],
              fill=(4, 3, 10, 255))
    for ex in (-0.022, 0.022):
        d.ellipse([cx + ex * s - 2, y0 - 0.93 * s - 2,
                   cx + ex * s + 2, y0 - 0.93 * s + 2], fill=rim + (255,))
    if staff:
        sx = cx + 0.34 * s
        d.line([sx, y0 - 0.05 * s, sx + 0.06 * s, y0 - 1.02 * s],
               fill=(16, 12, 30, 255), width=max(3, int(s * 0.02)))
        ox, oy = sx + 0.06 * s, y0 - 1.06 * s
        glow_circle(layer, ox, oy, s * 0.11, rim, alpha=200)
        d.ellipse([ox - 5, oy - 5, ox + 5, oy + 5], fill=(255, 255, 255, 255))
    return (cx, y0 - 1.0 * s)


def ridge(layer, y_base, amp, seed, color=(10, 8, 22)):
    """A jagged mountain ridge silhouette across the bottom."""
    rng = np.random.default_rng(seed)
    pts = [(0, BH)]
    x = 0
    while x < BW:
        pts.append((x, y_base - rng.uniform(0, amp)))
        x += rng.uniform(28, 70)
    pts.append((BW, BH))
    d = ImageDraw.Draw(layer)
    d.polygon(pts, fill=color + (255,))


def vignette():
    """Precomputed dark-corner overlay (frame size)."""
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    r2 = dx * dx + dy * dy
    a = np.clip((r2 - 0.55) * 120, 0, 90).astype(np.uint8)
    arr[:, :, 3] = a
    return Image.fromarray(arr, "RGBA")


VIGNETTE = vignette()


def tracked_text(draw, xy, text, font, fill, spacing=6):
    """Draw text with letterspacing."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + spacing
    return x


# ---------------------------------------------------------------- shots
# Each shot function takes (t, frame) where t is seconds into the shot,
# and returns a PIL RGB image 540x960.

def shot_bg(seed, palette, top, bottom, stars=170):
    img = make_nebula(seed, palette, top, bottom)
    add_stars(img, seed + 7, stars)
    return img


BG = {}


def build_backgrounds():
    BG[0] = shot_bg(11, [(150, 60, 200), (230, 90, 160), (90, 40, 140)],
                    (16, 6, 42), (58, 16, 70))
    BG[1] = shot_bg(23, [(40, 120, 190), (90, 220, 220), (60, 60, 180)],
                    (6, 14, 40), (20, 40, 78))
    BG[2] = shot_bg(37, [(190, 60, 180), (60, 220, 200), (140, 40, 160)],
                    (10, 8, 36), (52, 14, 66))
    BG[3] = shot_bg(51, [(240, 170, 60), (150, 70, 220), (90, 50, 170)],
                    (14, 8, 44), (60, 26, 70))
    BG[4] = shot_bg(67, [(255, 90, 140), (255, 150, 60), (120, 40, 160)],
                    (24, 6, 44), (70, 20, 60))
    BG[5] = shot_bg(83, [(170, 80, 230), (90, 60, 200), (230, 120, 200)],
                    (8, 4, 30), (46, 12, 62))
    BG[6] = shot_bg(97, [(80, 200, 230), (160, 220, 255), (60, 90, 190)],
                    (6, 16, 44), (18, 46, 86))
    BG[7] = shot_bg(113, [(255, 170, 90), (255, 110, 150), (200, 90, 190)],
                    (30, 10, 48), (80, 30, 66))


def ken_burns(bg, t, zoom0, zoom1, driftx, drifty):
    """Slow zoom + drift: crop a window of the oversize background."""
    z = zoom0 + (zoom1 - zoom0) * (t / SHOT_LEN)
    cw, ch = BW / z, BH / z
    cx = BW / 2 + driftx * (t / SHOT_LEN)
    cy = BH / 2 + drifty * (t / SHOT_LEN)
    box = (int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))
    return bg.crop(box).resize((W, H), Image.BICUBIC)


def finish(frame, layer):
    frame = Image.alpha_composite(frame.convert("RGBA"), layer)
    frame = Image.alpha_composite(frame, VIGNETTE)
    return frame.convert("RGB")


def shot0(t, f):  # Opening: traveller on a ridge, dawn nebula, title
    frame = ken_burns(BG[0], t, 1.0, 1.08, 12, -8).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_circle(layer, W // 2, H // 3, 260, (230, 90, 160), alpha=60)
    draw_sigil(layer, W // 2, H // 3 - 30, 150,
               t * 4, (255, 180, 120), alpha=150)
    ridge(layer, H - 130, 90, 5)
    bob = math.sin(t * 1.4) * 3
    draw_traveller(layer, W // 2 + 10, H - 150, 330, (255, 190, 130), bob=bob)
    d = ImageDraw.Draw(layer)
    font = ImageFont.truetype(FONT_BIG, 64)
    title = "ASTRAL AGE"
    tw = sum(d.textlength(c, font=font) + 6 for c in title) - 6
    tracked_text(d, ((W - tw) / 2, H - 118), title, font,
                 (255, 236, 200, 255), spacing=6)
    font2 = ImageFont.truetype(FONT, 21)
    sub = "ONE MINUTE OF STAR MAGIC"
    tw2 = sum(d.textlength(c, font=font2) + 4 for c in sub) - 4
    tracked_text(d, ((W - tw2) / 2, H - 52), sub, font2,
                 (255, 190, 220, 230), spacing=4)
    return finish(frame, layer)


def shot1(t, f):  # Chrome pyramid over a nebula sea
    frame = ken_burns(BG[1], t, 1.06, 1.0, -10, 6).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # pyramid: chrome gradient masked to a triangle
    grad = chrome_gradient(300, 300)
    mask = Image.new("L", (300, 300), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(150, 10), (290, 290), (10, 290)], fill=255)
    pyr = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    pyr.paste(grad, (0, 0), mask)
    pd = ImageDraw.Draw(pyr)
    pd.line([(150, 10), (290, 290), (10, 290), (150, 10)],
            fill=(255, 255, 255, 220), width=3)
    pd.line([(150, 10), (150, 290)], fill=(255, 255, 255, 140), width=2)
    hover = math.sin(t * 1.1) * 10
    glow_circle(layer, W // 2, 400 + hover, 200, (90, 220, 220), alpha=70)
    layer.alpha_composite(pyr, (W // 2 - 150, int(250 + hover)))
    # reflection pool below
    d = ImageDraw.Draw(layer)
    for k in range(5):
        y = 620 + k * 26
        wdt = 200 - k * 22
        a = int(120 - k * 20)
        d.line([W // 2 - wdt // 2, y, W // 2 + wdt // 2, y],
               fill=(120, 230, 230, a), width=3)
    ridge(layer, H - 60, 60, 9)
    draw_traveller(layer, W // 2 - 130, H - 80, 150, (140, 230, 230),
                   bob=math.sin(t * 1.4) * 2)
    return finish(frame, layer)


def shot2(t, f):  # Crystal cluster with floating sigils
    frame = ken_burns(BG[2], t, 1.0, 1.07, 8, 10).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_circle(layer, W // 2, H // 2, 300, (190, 60, 180), alpha=55)
    rng = np.random.default_rng(41)
    crystals = []
    for _ in range(7):
        bx = rng.uniform(50, W - 50)
        bh = rng.uniform(170, 380)
        bw = rng.uniform(56, 100)
        crystals.append((bx, bh, bw))
    crystals.sort(key=lambda c: c[1])
    d = ImageDraw.Draw(layer)
    for bx, bh, bw in crystals:
        base_y = H - 40
        top_y = base_y - bh
        grad = chrome_gradient(int(bw), int(bh),
                               light=(255, 170, 230), mid=(120, 60, 160),
                               dark=(30, 10, 50))
        mask = Image.new("L", (int(bw), int(bh)), 0)
        md = ImageDraw.Draw(mask)
        md.polygon([(bw / 2, 0), (bw, bh * 0.75), (bw * 0.62, bh),
                    (bw * 0.38, bh), (0, bh * 0.75)], fill=255)
        cr = Image.new("RGBA", (int(bw), int(bh)), (0, 0, 0, 0))
        cr.paste(grad, (0, 0), mask)
        cd = ImageDraw.Draw(cr)
        cd.line([(bw / 2, 0), (bw, bh * 0.75)], fill=(255, 220, 250, 230), width=2)
        cd.line([(bw / 2, 0), (0, bh * 0.75)], fill=(255, 220, 250, 160), width=2)
        layer.alpha_composite(cr, (int(bx - bw / 2), int(top_y)))
    draw_sigil(layer, W // 2 + 90, 250 + math.sin(t) * 8, 62,
               -t * 6, (120, 240, 220), alpha=180)
    draw_sigil(layer, W // 2 - 110, 330 - math.sin(t * 0.8) * 8, 44,
               t * 8, (255, 150, 220), alpha=170)
    draw_traveller(layer, W // 2 + 40, H - 60, 165, (255, 150, 220),
                   bob=math.sin(t * 1.3) * 2)
    return finish(frame, layer)


def shot3(t, f):  # Portal ring, traveller walking toward it
    frame = ken_burns(BG[3], t, 1.08, 1.0, 0, -12).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx, cy = W // 2, H // 2 - 60
    pulse = 1 + 0.05 * math.sin(t * 2.0)
    glow_circle(layer, cx, cy, 240 * pulse, (240, 170, 60), alpha=90)
    d = ImageDraw.Draw(layer)
    for k, (rr, a, wdt) in enumerate([(205, 230, 10), (185, 160, 5), (150, 120, 3)]):
        d.ellipse([cx - rr * pulse, cy - rr * pulse, cx + rr * pulse, cy + rr * pulse],
                  outline=(255, 200, 110, a), width=wdt)
    # star streaks rushing past
    rng = np.random.default_rng(77)
    for _ in range(26):
        sx = rng.uniform(0, W)
        sy = rng.uniform(0, H)
        ln = rng.uniform(14, 60)
        a = int(rng.uniform(60, 200))
        d.line([sx, sy, sx + ln * 0.25, sy + ln], fill=(255, 220, 160, a), width=2)
    # portal interior glow
    glow_circle(layer, cx, cy, 150, (255, 210, 120), alpha=110)
    draw_sigil(layer, cx, cy, 95, t * 5, (255, 220, 140), alpha=190)
    # traveller approaching, growing slightly
    s = 150 + t * 6
    draw_traveller(layer, cx, H - 90, s, (255, 200, 110),
                   bob=math.sin(t * 2.2) * 2.5)
    return finish(frame, layer)

def shot4(t, f):  # Synthwave sun over a neon grid
    frame = ken_burns(BG[4], t, 1.0, 1.05, 0, 8).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx, cy, r = W // 2, 330, 170
    glow_circle(layer, cx, cy, r + 90, (255, 110, 120), alpha=80)
    # sun: gradient disc with horizontal cut stripes in the lower half
    sun = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    arr = np.zeros((r * 2, r * 2, 4), dtype=np.uint8)
    yy = np.linspace(0, 1, r * 2)[:, None]
    arr[:, :, 0] = (255 - 60 * yy).astype(np.uint8)
    arr[:, :, 1] = (90 + 120 * yy).astype(np.uint8)
    arr[:, :, 2] = (120 + 40 * yy).astype(np.uint8)
    arr[:, :, 3] = 255
    sun = Image.fromarray(arr, "RGBA")
    sd = ImageDraw.Draw(sun)
    mask = Image.new("L", (r * 2, r * 2), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, r * 2, r * 2], fill=255)
    # stripe gaps widen toward the bottom
    for k in range(7):
        y = r + 10 + k * 16
        hgt = 3 + k * 2
        md.rectangle([0, y, r * 2, y + hgt], fill=0)
    sun.putalpha(ImageChops.multiply(sun.split()[3], mask))
    layer.alpha_composite(sun, (cx - r, cy - r))
    # neon grid horizon
    d = ImageDraw.Draw(layer)
    horizon = 640
    for k in range(-6, 7):
        x0 = W // 2 + k * 46
        d.line([x0, horizon, W // 2 + k * 220, H], fill=(255, 90, 160, 170), width=2)
    off = (t * 26) % 34
    for k in range(9):
        y = horizon + k * 34 + off
        if y > H:
            continue
        a = int(60 + 140 * (y - horizon) / (H - horizon))
        d.line([0, y, W, y], fill=(255, 90, 160, a), width=2)
    ridge(layer, horizon + 6, 46, 13, color=(16, 6, 30))
    draw_traveller(layer, W // 2 - 120, H - 70, 170, (255, 120, 170),
                   bob=math.sin(t * 1.5) * 2)
    return finish(frame, layer)


def shot5(t, f):  # Sigil ritual: huge rotating sigil, staff raised
    frame = ken_burns(BG[5], t, 1.05, 1.0, -8, 0).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx, cy = W // 2, H // 2 - 110
    pulse = 1 + 0.04 * math.sin(t * 1.8)
    glow_circle(layer, cx, cy, 260 * pulse, (170, 80, 230), alpha=75)
    draw_sigil(layer, cx, cy, 210, t * 7, (200, 140, 255), alpha=200)
    draw_sigil(layer, cx, cy, 120, -t * 11, (255, 150, 220), alpha=180)
    # orbiting runes
    d = ImageDraw.Draw(layer)
    for k in range(8):
        ang = math.radians(k * 45 + t * 20)
        x = cx + math.cos(ang) * 250
        y = cy + math.sin(ang) * 250
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(230, 180, 255, 220))
    ridge(layer, H - 110, 70, 17)
    draw_traveller(layer, W // 2, H - 120, 260, (200, 140, 255),
                   bob=math.sin(t * 1.2) * 3)
    return finish(frame, layer)


def shot6(t, f):  # Chrome monolith temple with floating rings
    frame = ken_burns(BG[6], t, 1.0, 1.06, 10, -6).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx = W // 2
    glow_circle(layer, cx, 420, 240, (80, 200, 230), alpha=60)
    # monolith: tall chrome slab
    grad = chrome_gradient(150, 560, light=(220, 240, 255), mid=(110, 140, 180),
                           dark=(20, 28, 48))
    mask = Image.new("L", (150, 560), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(75, 0), (150, 60), (150, 560), (0, 560), (0, 60)], fill=255)
    mono = Image.new("RGBA", (150, 560), (0, 0, 0, 0))
    mono.paste(grad, (0, 0), mask)
    md2 = ImageDraw.Draw(mono)
    md2.line([(75, 0), (150, 60), (150, 560), (0, 560), (0, 60), (75, 0)],
             fill=(255, 255, 255, 200), width=3)
    layer.alpha_composite(mono, (cx - 75, 190))
    # floating rings around the monolith
    d = ImageDraw.Draw(layer)
    for k, (ry, rx, a) in enumerate([(300, 210, 200), (380, 260, 150), (470, 300, 110)]):
        tilt = 0.32
        d.ellipse([cx - rx, ry - rx * tilt, cx + rx, ry + rx * tilt],
                  outline=(150, 220, 255, a), width=4)
    draw_sigil(layer, cx, 240, 46, t * 9, (160, 225, 255), alpha=190)
    ridge(layer, H - 90, 80, 21)
    draw_traveller(layer, cx + 130, H - 100, 175, (140, 220, 255),
                   bob=math.sin(t * 1.4) * 2)
    return finish(frame, layer)


def shot7(t, f):  # Finale: traveller returns, dawn breaks
    frame = ken_burns(BG[7], t, 1.06, 1.0, 0, -10).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx = W // 2
    glow_circle(layer, cx, H // 3, 300, (255, 170, 90), alpha=85)
    draw_sigil(layer, cx, H // 3 - 40, 130, -t * 5, (255, 200, 120), alpha=185)
    # light rays
    d = ImageDraw.Draw(layer)
    for k in range(-4, 5):
        ang = math.radians(-90 + k * 9)
        x2 = cx + math.cos(ang) * 700
        y2 = H // 3 - 40 + math.sin(ang) * 700
        a = int(46 - abs(k) * 8)
        d.line([cx, H // 3 - 40, x2, y2], fill=(255, 210, 140, a), width=10)
    ridge(layer, H - 130, 90, 25)
    bob = math.sin(t * 1.4) * 3
    draw_traveller(layer, cx, H - 150, 330, (255, 190, 130), bob=bob)
    font2 = ImageFont.truetype(FONT, 22)
    sub = "TO BE CONTINUED"
    tw2 = sum(d.textlength(c, font=font2) + 5 for c in sub) - 5
    tracked_text(d, ((W - tw2) / 2, H - 56), sub, font2,
                 (255, 220, 180, 235), spacing=5)
    return finish(frame, layer)


SHOT_FUNCS = [shot0, shot1, shot2, shot3, shot4, shot5, shot6, shot7]


# ---------------------------------------------------------------- audio
def make_audio(path):
    """Synthesized New Age synth pads: chord progression, arpeggio, bass."""
    sr = 48000
    n = int(DURATION * sr)
    t = np.arange(n, dtype=np.float32) / sr
    out = np.zeros(n, dtype=np.float32)
    # Am9 - Fmaj7 - Cmaj7 - Gadd9, one chord per two shots (13.5 s each)
    chords = [
        [110.00, 164.81, 246.94, 261.63, 329.63],
        [87.31, 130.81, 174.61, 220.00, 261.63],
        [130.81, 164.81, 246.94, 329.63, 392.00],
        [98.00, 146.83, 196.00, 246.94, 293.66],
    ]
    chord_len = DURATION / len(chords)
    for ci, notes in enumerate(chords):
        start = int(ci * chord_len * sr)
        end = int(min((ci + 1) * chord_len, DURATION) * sr)
        seg = np.arange(end - start, dtype=np.float32) / sr
        env = np.ones_like(seg)
        atk = int(2.0 * sr)
        rel = int(2.0 * sr)
        env[:atk] = np.linspace(0, 1, atk) ** 1.5
        env[-rel:] = np.linspace(1, 0, rel) ** 1.5
        pad = np.zeros_like(seg)
        for note in notes:
            for det in (-0.997, 1.003):
                f = note * det
                pad += (np.sin(2 * np.pi * f * seg)
                        + 0.45 * np.sin(2 * np.pi * f * 2 * seg)
                        + 0.18 * np.sin(2 * np.pi * f * 3 * seg))
        # gentle one-pole smoothing = soft lowpass shimmer
        pad = np.convolve(pad, np.ones(24) / 24, mode="same")
        pad *= 0.05 * env
        out[start:end] += pad
        # sub bass on the root
        root = notes[0]
        out[start:end] += 0.10 * np.sin(2 * np.pi * root * seg) * env
    # sparkling arpeggio: pentatonic plucks, one every 0.45 s
    scale = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
    step = 0.45
    k = 0
    while k * step < DURATION:
        onset = int(k * step * sr)
        f = scale[(k * 3 + (k // 7)) % len(scale)]
        ln = int(0.6 * sr)
        seg = np.arange(ln, dtype=np.float32) / sr
        pluck = (np.sin(2 * np.pi * f * seg)
                 + 0.3 * np.sin(2 * np.pi * f * 2 * seg)) * np.exp(-seg * 6)
        e = min(ln, n - onset)
        out[onset:onset + e] += 0.045 * pluck[:e]
        k += 1
    # slow swell: whole-piece breathing
    out *= 0.85 + 0.15 * np.sin(2 * np.pi * t / DURATION * 2 + 0.6)
    out /= np.max(np.abs(out)) / 0.85
    stereo = np.column_stack([out, out * 0.97]).astype(np.float32)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print("audio written:", path)


# ---------------------------------------------------------------- render
def main():
    build_backgrounds()
    make_audio("audio.wav")
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-",
        "-i", "audio.wav",
        "-vf", "scale=1080:1920:flags=lanczos",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        "video.mp4",
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(FRAMES):
        shot_idx = min(SHOTS - 1, int(i / FPS / SHOT_LEN))
        t = (i / FPS) - shot_idx * SHOT_LEN
        frame = SHOT_FUNCS[shot_idx](t, i)
        try:
            proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            break
        if i % 216 == 0:
            print(f"frame {i}/{FRAMES} (shot {shot_idx + 1})", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed with code {proc.returncode}")
    print("video written: video.mp4")


if __name__ == "__main__":
    main()
