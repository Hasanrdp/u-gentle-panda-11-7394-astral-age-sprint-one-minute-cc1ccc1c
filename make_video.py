#!/usr/bin/env python3
"""Astral Age - Episode One: The First Light.

Builds video.mp4: a 60 s vertical (1080x1920, 24 fps) 80s New Age space
magic fantasy pilot, painted procedurally with numpy + Pillow and scored
with a synthesised pad track (numpy). Everything is original: the hooded
traveller, the nebulae, the chrome, the sigils, the music.

Deterministic: fixed seed, no clock, no network. Two runs write the same
video (same ffmpeg build). Run:  python3 make_video.py
Needs: numpy, Pillow, ffmpeg on PATH.
"""
import hashlib
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 24
DUR = 60
SHOT = 7.5
FRAMES_PER_SHOT = int(FPS * SHOT)
SEED = 20261207
rng = np.random.default_rng(SEED)

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
OUT = os.path.dirname(os.path.abspath(__file__))

# palette
INK = (10, 8, 32)
INDIGO = (38, 24, 86)
VIOLET = (88, 40, 130)
MAGENTA = (214, 74, 190)
CYAN = (64, 224, 240)
TEAL = (32, 180, 170)
GOLD = (255, 196, 110)
ROSE = (255, 150, 150)
CHROME = (232, 238, 250)
CLOAK = (16, 14, 40)
FACE = (4, 3, 10)


def sky(top, mid, low):
    """Vertical gradient + nebula blobs + grain, built at half res."""
    w, h = W // 2, H // 2
    t = np.linspace(0, 1, h)[:, None, None]
    top = np.array(top, float)
    mid = np.array(mid, float)
    low = np.array(low, float)
    base = np.where(t < 0.55,
                    top + (mid - top) * (t / 0.55),
                    mid + (low - mid) * ((t - 0.55) / 0.45))
    base = np.repeat(np.repeat(base, w, axis=1), 1, axis=0)
    base = np.broadcast_to(base, (h, w, 3)).copy()
    # nebula: a few soft gaussian blobs, screen-blended
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    for _ in range(7):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h * 0.75)
        s = rng.uniform(60, 220)
        g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * s * s))
        col = np.array(rng.choice([MAGENTA, CYAN, VIOLET, TEAL, ROSE]),
                       float)
        base += g[..., None] * col[None, None, :] * rng.uniform(0.12, 0.32)
    # fine grain from a tiny noise field, upscaled smooth
    n = rng.random((h // 8, w // 8, 1)).astype(np.float32)
    n = np.array(Image.fromarray((n[..., 0] * 255).astype(np.uint8))
                 .resize((w, h), Image.BICUBIC), float)[..., None]
    base += (n - 127.5) * 0.035
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    img = img.filter(ImageFilter.GaussianBlur(2))
    return img.resize((W, H), Image.BICUBIC).convert("RGBA")


def stars(img, n, ymax=1.0, bright=1.0):
    d = ImageDraw.Draw(img)
    for _ in range(n):
        x, y = rng.uniform(0, W), rng.uniform(0, H * ymax)
        r = rng.uniform(0.6, 2.6)
        a = int(rng.uniform(90, 255) * bright)
        c = tuple(int(v) for v in rng.choice(
            [(255, 255, 255), (200, 230, 255), (255, 220, 180)]))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
        if r > 2.0:  # cross sparkle on the brightest
            d.line([x - r * 3, y, x + r * 3, y], fill=c + (a // 2,), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=c + (a // 2,), width=1)
    return img


def glow(img, draw_fn, blur=18):
    """Draw shapes on a layer, blur, composite additively-ish."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)
    return img


def ring_layer(cx, cy, r, color, width, ticks=0):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color + (255,),
              width=width)
    d.ellipse([cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72],
              outline=color + (200,), width=max(2, width // 2))
    for i in range(ticks):
        a = 2 * math.pi * i / ticks
        x0, y0 = cx + math.cos(a) * r * 0.8, cy + math.sin(a) * r * 0.8
        x1, y1 = cx + math.cos(a) * r * 1.08, cy + math.sin(a) * r * 1.08
        d.line([x0, y0, x1, y1], fill=color + (220,), width=4)
    return layer


def sigil(cx, cy, r, color=(255, 210, 130)):
    """A glowing chrome sigil: rings, ticks, inner star.
    Returns (cropped layer, top-left dest) so it can be rotated cheaply."""
    layer = ring_layer(cx, cy, r, color, 6, ticks=12)
    d = ImageDraw.Draw(layer)
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r * 0.42 if i % 2 else r * 0.2
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, outline=color + (255,), width=4)
    pad = 30
    box = (cx - r - pad, cy - r - pad, cx + r + pad, cy + r + pad)
    return layer.crop(box), (box[0], box[1])


def planet(img, cx, cy, r, c1, c2):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r * 1.7, cy - r * 0.42, cx + r * 1.7, cy + r * 0.42],
              outline=(220, 200, 255, 170), width=5)  # back of ring
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c1 + (255,))
    for i, b in enumerate(np.linspace(-0.7, 0.7, 7)):
        y = cy + b * r
        wdt = math.sqrt(max(0.0, 1 - b * b)) * r
        d.arc([cx - wdt, y - r * 0.16, cx + wdt, y + r * 0.16],
              200, 340, fill=c2 + (140,), width=10)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 90),
              width=3)
    d.arc([cx - r * 1.7, cy - r * 0.42, cx + r * 1.7, cy + r * 0.42],
          0, 180, fill=(255, 220, 160, 220), width=7)  # front of ring
    layer = layer.filter(ImageFilter.GaussianBlur(1))
    img.alpha_composite(layer)
    return img


def crystal(img, cx, base_y, h, wdt, c1, c2):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(cx - wdt, base_y), (cx - wdt * 0.7, base_y - h * 0.62),
           (cx, base_y - h), (cx + wdt * 0.7, base_y - h * 0.62),
           (cx + wdt, base_y)]
    d.polygon(pts, fill=c1 + (235,))
    d.polygon([(cx - wdt * 0.7, base_y - h * 0.62), (cx, base_y - h),
               (cx, base_y)], fill=c2 + (235,))
    d.line([(cx, base_y - h), (cx, base_y)], fill=(255, 255, 255, 200),
           width=3)
    d.line(pts[:3], fill=(255, 255, 255, 160), width=3)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1)))
    glow(img, lambda dd: dd.polygon(pts, fill=c1 + (90,)), blur=26)
    return img


def traveller(img, cx, base_y, h, staff=False, orb=False):
    """Hooded traveller, back/side silhouette with rim light."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    s = h
    pts = [(cx - 0.24 * s, base_y), (cx - 0.17 * s, base_y - 0.55 * s),
           (cx - 0.15 * s, base_y - 0.88 * s), (cx - 0.10 * s, base_y - 0.95 * s),
           (cx + 0.10 * s, base_y - 0.95 * s), (cx + 0.15 * s, base_y - 0.88 * s),
           (cx + 0.17 * s, base_y - 0.55 * s), (cx + 0.24 * s, base_y)]
    d.polygon(pts, fill=CLOAK + (255,))
    # inner panel + folds so the cloak is cloth, not a flat slab
    d.polygon([(cx - 0.10 * s, base_y - 0.86 * s),
               (cx + 0.10 * s, base_y - 0.86 * s),
               (cx + 0.15 * s, base_y - 0.08 * s),
               (cx - 0.15 * s, base_y - 0.08 * s)],
              fill=(26, 22, 58, 255))
    for fx in (-0.05, 0.05):
        d.line([(cx + fx * s, base_y - 0.84 * s),
                (cx + fx * s * 1.3, base_y - 0.08 * s)],
               fill=(8, 7, 22, 180), width=4)
    d.ellipse([cx - 0.13 * s, base_y - 1.10 * s, cx + 0.13 * s,
               base_y - 0.84 * s], fill=CLOAK + (255,))
    d.ellipse([cx - 0.075 * s, base_y - 1.06 * s, cx + 0.075 * s,
               base_y - 0.90 * s], fill=FACE + (255,))
    # glowing eyes
    for ex in (-0.032, 0.032):
        d.ellipse([cx + ex * s - 4, base_y - 0.995 * s,
                   cx + ex * s + 4, base_y - 0.975 * s],
                  fill=(150, 240, 255, 255))
    # rim light, lit side
    d.line([(cx + 0.13 * s, base_y - 1.08 * s), (cx + 0.15 * s, base_y - 0.88 * s),
            (cx + 0.17 * s, base_y - 0.55 * s), (cx + 0.24 * s, base_y)],
           fill=(255, 196, 110, 230), width=5)
    if staff:
        x0, y0 = cx + 0.17 * s, base_y - 0.62 * s
        x1, y1 = cx + 0.22 * s, base_y - 1.18 * s
        d.line([x0, y0, x1, y1], fill=(210, 215, 235, 255), width=6)
        d.polygon([(x1, y1 - 34), (x1 + 16, y1), (x1, y1 + 34), (x1 - 16, y1)],
                  fill=(140, 240, 255, 255))
    if orb:
        # forearm reaching to a small bright star at the chest
        ox, oy = cx - 0.02 * s, base_y - 0.64 * s
        d.line([(cx - 0.13 * s, base_y - 0.52 * s), (ox, oy)],
               fill=(30, 26, 64, 255), width=16)
        d.ellipse([ox - 26, oy - 26, ox + 26, oy + 26],
                  fill=(255, 252, 235, 255))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1)))
    glow(img, lambda dd: dd.ellipse(
        [cx - 0.05 * s, base_y - 1.02 * s, cx + 0.05 * s, base_y - 0.96 * s],
        fill=(120, 220, 255, 70)), blur=12)
    if staff:
        glow(img, lambda dd: dd.ellipse(
            [cx + 0.22 * s - 40, base_y - 1.18 * s - 40,
             cx + 0.22 * s + 40, base_y - 1.18 * s + 40],
            fill=(140, 240, 255, 110)), blur=20)
    if orb:
        glow(img, lambda dd: dd.ellipse(
            [cx - 0.02 * s - 60, base_y - 0.64 * s - 60,
             cx - 0.02 * s + 60, base_y - 0.64 * s + 60],
            fill=(255, 250, 220, 130)), blur=26)
    return img


def ground(img, y, c1, c2):
    """Floor: gradient from a lit horizon down to near-black, plus a glow
    band on the horizon line so the floor is never a flat slab."""
    h = H - y
    top = np.array(c1, float) * 0.55 + np.array(c2, float) * 0.45
    bot = np.array((6, 5, 16), float)
    t = np.linspace(0, 1, h)[:, None]
    grad = top[None, :] * (1 - t) + bot[None, :] * t
    arr = np.repeat(grad[:, None, :], W, axis=1)
    img.alpha_composite(
        Image.fromarray(arr.astype(np.uint8)).convert("RGBA"), (0, y))
    glow(img, lambda dd: dd.rectangle([0, y - 6, W, y + 8],
                                      fill=c2 + (110,)), blur=18)
    return img


def title(img, text, y, size=92, color=(240, 238, 255)):
    f = ImageFont.truetype(FONT, size)
    tw = sum(f.getlength(ch) for ch in text) + 18 * (len(text) - 1)
    x = (W - tw) / 2
    d = ImageDraw.Draw(img)
    for ch in text:
        d.text((x, y), ch, font=f, fill=color + (255,),
               stroke_width=2, stroke_fill=(20, 10, 50, 255))
        x += f.getlength(ch) + 18
    return img


def subtitle(img, text, y, size=34, color=(255, 210, 140)):
    f = ImageFont.truetype(FONT, size)
    tw = sum(f.getlength(ch) for ch in text) + 8 * (len(text) - 1)
    x = (W - tw) / 2
    d = ImageDraw.Draw(img)
    for ch in text:
        d.text((x, y), ch, font=f, fill=color + (230,))
        x += f.getlength(ch) + 8
    return img


def shot1():
    img = sky(INK, INDIGO, VIOLET)
    img = stars(img, 260)
    planet(img, 800, 430, 250, (196, 120, 220), (120, 80, 200))
    glow(img, lambda d: d.ellipse([240, 380, 840, 980],
                                  fill=(255, 210, 130, 60)), blur=40)
    lay, dest = sigil(540, 680, 210)
    img.alpha_composite(lay, dest)
    ground(img, 1560, (30, 20, 70), MAGENTA)
    traveller(img, 540, 1780, 720)
    title(img, "ASTRAL AGE", 170)
    subtitle(img, "EPISODE ONE  ·  THE FIRST LIGHT", 290)
    def anim(fr, t01, t):
        fr.alpha_composite(lay.rotate(t * 24, resample=Image.BICUBIC), dest)
    return img, anim


def shot2():
    img = sky((8, 14, 40), (30, 50, 110), (70, 60, 140))
    img = stars(img, 300)
    # twin moons: crisp discs with a thin halo, not a smudge
    glow(img, lambda d: (d.ellipse([130, 160, 290, 320], fill=(240, 242, 255, 220)),
                         d.ellipse([330, 210, 450, 330], fill=(200, 220, 255, 180))),
         blur=12)
    d = ImageDraw.Draw(img)
    d.ellipse([140, 170, 280, 310], fill=(245, 246, 255, 255))
    d.ellipse([340, 220, 440, 320], fill=(220, 230, 255, 255))
    ground(img, 1500, (24, 30, 80), CYAN)
    crystal(img, 120, 1560, 760, 130, (40, 190, 200), (140, 245, 250))
    crystal(img, 990, 1560, 640, 110, (170, 80, 220), (230, 140, 255))
    crystal(img, 830, 1560, 460, 80, (40, 190, 200), (140, 245, 250))
    # distant spires
    d = ImageDraw.Draw(img)
    for x, hh in ((300, 260), (760, 320), (880, 200)):
        d.polygon([(x - 26, 1500), (x, 1500 - hh), (x + 26, 1500)],
                  fill=(24, 22, 60, 255))
    traveller(img, 540, 1560, 430)
    def anim(fr, t01, t):
        d2 = ImageDraw.Draw(fr)
        cx = 120 + t01 * 900
        cy = 300 + t01 * 130
        for k in range(6):
            a = int(200 * (1 - k / 6))
            d2.line([cx - k * 26, cy + k * 8, cx - (k + 1) * 26, cy + (k + 1) * 8],
                    fill=(255, 240, 200, a), width=4)
        d2.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(255, 250, 220, 255))
    return img, anim


def shot3():
    img = sky((6, 6, 26), (24, 16, 60), (60, 30, 90))
    img = stars(img, 200)
    glow(img, lambda d: d.ellipse([140, 500, 940, 1300],
                                  fill=(255, 190, 110, 55)), blur=60)
    # shoulders + cloak below, then the hood over them
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(120, 1920), (330, 1240), (750, 1240), (960, 1920)],
              fill=(20, 16, 48, 255))
    d.polygon([(330, 1240), (750, 1240), (700, 1920), (380, 1920)],
              fill=(28, 23, 62, 255))
    d.ellipse([210, 430, 870, 1290], fill=(20, 16, 48, 255))
    d.arc([210, 430, 870, 1290], 150, 390, fill=(90, 60, 140, 200), width=4)
    d.ellipse([330, 620, 750, 1150], fill=FACE + (255,))
    d.ellipse([430, 700, 650, 1050], fill=(14, 10, 26, 255))
    for ex in (-70, 70):
        d.ellipse([540 + ex - 18, 850, 540 + ex + 18, 886],
                  fill=(140, 240, 255, 255))
    d.arc([210, 430, 870, 1290], 200, 330, fill=(255, 196, 110, 235), width=8)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(2)))
    glow(img, lambda dd: dd.ellipse([430, 820, 650, 900],
                                    fill=(120, 220, 255, 90)), blur=26)
    # chest emblem, below the face, on the cloak
    lay, dest = sigil(540, 1520, 110)
    img.alpha_composite(lay, dest)
    return img, lambda fr, t01, t: None


def shot4():
    img = sky((40, 30, 90), (110, 70, 150), (210, 130, 140))
    img = stars(img, 180, ymax=0.6)
    glow(img, lambda d: d.ellipse([180, 900, 900, 1500],
                                  fill=(255, 200, 140, 70)), blur=60)
    # floating chrome rings, thin, with a shaded lower arc
    for r, yy in ((330, 700), (250, 700), (170, 700)):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.ellipse([540 - r, yy - r * 0.42, 540 + r, yy + r * 0.42],
                  outline=(235, 240, 250, 235), width=6)
        d.arc([540 - r, yy - r * 0.42, 540 + r, yy + r * 0.42], 180, 360,
              fill=(255, 255, 255, 255), width=8)
        d.arc([540 - r, yy - r * 0.42, 540 + r, yy + r * 0.42], 0, 180,
              fill=(140, 145, 170, 235), width=6)
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1)))
    # distant monoliths for depth, then the main chrome monolith
    for x, hh, tone in ((300, 300, (120, 122, 150)), (790, 260, (110, 112, 140))):
        d = ImageDraw.Draw(img)
        d.polygon([(x - 22, 1520), (x - 12, 1520 - hh), (x, 1520 - hh - 40),
                   (x + 12, 1520 - hh), (x + 22, 1520)], fill=tone + (255,))
    # chrome monolith
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(470, 1520), (490, 980), (540, 900), (590, 980), (610, 1520)],
              fill=(200, 205, 225, 255))
    d.polygon([(490, 980), (540, 900), (540, 1520), (470, 1520)],
              fill=(150, 155, 185, 255))
    d.line([(540, 900), (540, 1520)], fill=(255, 255, 255, 220), width=4)
    for yy in (1080, 1240, 1400):
        d.line([(478, yy), (602, yy)], fill=(170, 175, 200, 160), width=3)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1)))
    ground(img, 1520, (40, 30, 70), ROSE)
    traveller(img, 540, 1560, 340)
    def anim(fr, t01, t):
        d2 = ImageDraw.Draw(fr)
        for k in range(5):
            y = 500 + t01 * 500 + k * 26
            d2.ellipse([520 + k * 4, y, 560 - k * 4, y + 8],
                       fill=(255, 230, 170, int(160 * (1 - k / 5))))
    return img, anim


def shot5():
    img = sky((6, 20, 30), (16, 60, 70), (30, 90, 80))
    img = stars(img, 220)
    crystal(img, 220, 1920, 900, 170, (30, 200, 190), (150, 250, 240))
    crystal(img, 850, 1920, 760, 150, (190, 80, 220), (240, 150, 255))
    crystal(img, 540, 1920, 620, 120, (40, 180, 200), (140, 245, 250))
    crystal(img, 60, 1920, 420, 90, (190, 80, 220), (240, 150, 255))
    crystal(img, 1030, 1920, 460, 90, (30, 200, 190), (150, 250, 240))
    ground(img, 1620, (10, 40, 40), TEAL)
    traveller(img, 540, 1700, 380)
    flies = [(rng.uniform(0, W), rng.uniform(500, 1600),
              rng.uniform(20, 60), rng.uniform(0, 6.28)) for _ in range(26)]
    def anim(fr, t01, t):
        d2 = ImageDraw.Draw(fr)
        for x, y, sp, ph in flies:
            yy = y - t * sp
            if yy < 420:
                yy += 1180
            a = int(140 + 100 * math.sin(t * 3 + ph))
            d2.ellipse([x - 4, yy - 4, x + 4, yy + 4],
                       fill=(190, 255, 200, a))
    return img, anim


def shot6():
    img = sky(INK, (30, 18, 80), (90, 40, 130))
    img = stars(img, 260)
    ground(img, 1560, (30, 20, 70), MAGENTA)
    crystal(img, 180, 1920, 420, 100, (170, 80, 220), (230, 140, 255))
    crystal(img, 920, 1920, 460, 100, (40, 190, 200), (140, 245, 250))
    traveller(img, 540, 1680, 760, staff=True)
    lay, dest = sigil(540, 760, 300)
    img.alpha_composite(lay, dest)
    def anim(fr, t01, t):
        fr.alpha_composite(lay.rotate(t * 14, resample=Image.BICUBIC), dest)
        pulse = 0.75 + 0.25 * math.sin(t * 2.4)
        ov = Image.new("RGBA", (340, 340), (0, 0, 0, 0))
        d2 = ImageDraw.Draw(ov)
        r = int(130 * pulse)
        d2.ellipse([170 - r, 170 - r, 170 + r, 170 + r],
                   fill=(160, 230, 255, 60))
        fr.alpha_composite(ov, (540 - 170, 760 - 170))
    return img, anim


def shot7():
    img = sky(INK, INDIGO, VIOLET)
    img = stars(img, 300)
    # the gate: nested glowing rings + swirling core
    glow(img, lambda d: d.ellipse([140, 330, 940, 1130],
                                  fill=(150, 120, 255, 80)), blur=70)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for r, a in ((400, 255), (330, 200), (250, 170)):
        d.ellipse([540 - r, 730 - r, 540 + r, 730 + r],
                  outline=(200, 180, 255, a), width=12)
    for i in range(24):
        a0 = i * math.pi / 12
        a1 = a0 + 0.5
        d.arc([540 - 290, 730 - 290, 540 + 290, 730 + 290],
              math.degrees(a0), math.degrees(a1),
              fill=(120, 230, 255, 200), width=8)
    d.ellipse([440, 630, 640, 830], fill=(255, 245, 220, 255))
    d.ellipse([465, 655, 615, 805], fill=(255, 250, 232, 255))
    d.ellipse([495, 685, 585, 775], fill=(255, 255, 255, 255))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1)))
    glow(img, lambda dd: dd.ellipse([440, 630, 640, 830],
                                    fill=(255, 240, 200, 130)), blur=40)
    # side monoliths, lit inner edge
    for x, hh in ((120, 700), (960, 700)):
        d2 = ImageDraw.Draw(img)
        d2.polygon([(x - 40, 1560), (x, 1560 - hh), (x + 40, 1560)],
                   fill=(22, 18, 55, 255))
        ex = x + 40 if x < 540 else x - 40
        d2.line([(x, 1560 - hh), (ex, 1560)], fill=(150, 130, 220, 160),
                width=3)
    ground(img, 1560, (30, 20, 70), VIOLET)
    traveller(img, 540, 1640, 320)
    swirl = Image.new("RGBA", (640, 640), (0, 0, 0, 0))
    dd = ImageDraw.Draw(swirl)
    for i in range(24):
        a0 = i * math.pi / 12
        a1 = a0 + 0.5
        dd.arc([320 - 290, 320 - 290, 320 + 290, 320 + 290],
               math.degrees(a0), math.degrees(a1),
               fill=(120, 230, 255, 200), width=8)
    def anim(fr, t01, t):
        fr.alpha_composite(swirl.rotate(t * 30, resample=Image.BICUBIC),
                           (220, 410))
    return img, anim


def shot8():
    img = sky((24, 16, 70), (90, 50, 130), (220, 120, 110))
    img = stars(img, 240)
    planet(img, 800, 430, 250, (196, 120, 220), (120, 80, 200))
    glow(img, lambda d: d.ellipse([240, 380, 840, 980],
                                  fill=(255, 210, 130, 60)), blur=40)
    ground(img, 1560, (30, 20, 70), ROSE)
    traveller(img, 540, 1780, 720, staff=True, orb=True)
    title(img, "ASTRAL AGE", 170)
    subtitle(img, "THE JOURNEY BEGINS", 290)
    return img, lambda fr, t01, t: None


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]


def synth_audio(path):
    sr = 44100
    t = np.arange(int(sr * DUR)) / sr
    out = np.zeros_like(t)
    chords = [
        [110.00, 164.81, 261.63, 392.00, 493.88],   # Am9
        [87.31, 130.81, 220.00, 329.63, 415.30],   # Fmaj7
        [130.81, 196.00, 246.94, 329.63, 493.88],  # Cmaj7
        [98.00, 146.83, 220.00, 246.94, 369.99],   # Gadd9
    ]
    for ci, freqs in enumerate(chords):
        seg = np.zeros_like(t)
        for f in freqs:
            seg += np.sin(2 * np.pi * f * t)
            seg += 0.3 * np.sin(2 * np.pi * f * 2 * t)
            seg += 0.12 * np.sin(2 * np.pi * f * 3 * t)
        seg /= len(freqs)
        start, end = ci * 15.0, (ci + 1) * 15.0
        env = np.clip(np.minimum(t - start, end - t) / 2.0, 0, 1)
        env = np.where((t >= start) & (t <= end), env, 0.0)
        out += seg * env * 0.5
    # slow pentatonic arpeggio, one note every 0.75 s
    penta = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0]
    for i in range(int(DUR / 0.75)):
        f = penta[(i * 2 + (i // 6)) % len(penta)]
        n0 = int(i * 0.75 * sr)
        n1 = min(len(t), n0 + int(1.6 * sr))
        tt = t[n0:n1] - t[n0]
        out[n0:n1] += (np.sin(2 * np.pi * f * tt)
                       * np.exp(-tt * 2.2) * 0.16)
    # sub drone + shimmer
    out += 0.10 * np.sin(2 * np.pi * 55 * t)
    out += 0.03 * np.sin(2 * np.pi * 1760 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * t))
    # simple echo taps for space
    echo = out.copy()
    for delay, gain in ((0.32, 0.28), (0.64, 0.14)):
        echo[int(delay * sr):] += out[:-int(delay * sr)] * gain
    out = echo
    out /= np.max(np.abs(out)) / 0.85
    pcm = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def main():
    wav = os.path.join(OUT, "audio.wav")
    mp4 = os.path.join(OUT, "video.mp4")
    synth_audio(wav)
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "pipe:0",
           "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-movflags", "+faststart",
           "-c:a", "aac", "-b:a", "128k", "-t", str(DUR), mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for si, build in enumerate(SHOTS):
        base, anim = build()
        print(f"shot {si + 1}/8", flush=True)
        for f in range(FRAMES_PER_SHOT):
            t01 = f / (FRAMES_PER_SHOT - 1)
            scale = 1.0 + 0.06 * t01
            cw, ch = int(W / scale), int(H / scale)
            cx, cy = W // 2, H // 2
            box = (cx - cw // 2, cy - ch // 2, cx + cw // 2, cy + ch // 2)
            frame = base.crop(box).resize((W, H), Image.BILINEAR)
            anim(frame, t01, f / FPS)
            proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed rc={proc.returncode}")
    os.remove(wav)
    h = hashlib.sha256(open(mp4, "rb").read()).hexdigest()
    print(f"wrote {mp4}  {os.path.getsize(mp4)} bytes  sha256={h}")


if __name__ == "__main__":
    main()
