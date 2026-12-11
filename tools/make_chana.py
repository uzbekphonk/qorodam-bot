"""Chana poygasi yangiligi posti (1080x1350), uch tilda: python tools/make_chana.py"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from render import C, font

W, H, K = 1080, 1350, 2
ANN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "announcements")

T = {
    "uz": {"tag": "YANGI OʻYIN!", "t1": "Chana", "t2": "poygasi", "sub": "Qor odam botida endi chanada uchamiz!",
           "f": [("❄", "Qor parchalarini yigʻing"), ("🌲", "Archa va toshlardan qoching"), ("+", "10 poyga, 3 tasida kg")],
           "cta": "Oʻynash  →  @QorOdam_ai_Bot"},
    "ru": {"tag": "НОВАЯ ИГРА!", "t1": "Гонка", "t2": "на санках", "sub": "В боте Снеговик теперь можно кататься на санках!",
           "f": [("❄", "Собирайте снежинки"), ("🌲", "Объезжайте ёлки и камни"), ("+", "10 заездов, за 3 — кг")],
           "cta": "Играть  →  @QorOdam_ai_Bot"},
    "en": {"tag": "NEW GAME!", "t1": "Sled", "t2": "race", "sub": "Now you can ride a sled in the Snowman bot!",
           "f": [("❄", "Collect snowflakes"), ("🌲", "Dodge trees and rocks"), ("+", "10 runs, kg for 3 of them")],
           "cta": "Play  →  @QorOdam_ai_Bot"},
}


def v(x):
    return int(round(x * K))


def txt(d, xy, s, f, fill, anchor="mm"):
    d.text((v(xy[0]), v(xy[1])), s, font=f, fill=fill, anchor=anchor)


def tree(d, x, y, s):
    h, w = 230 * s, 130 * s
    d.ellipse([v(x - w * .5), v(y - 8), v(x + w * .5), v(y + 14)], fill=(40, 70, 120, 50))
    d.rectangle([v(x - w * .07), v(y - h * .18), v(x + w * .07), v(y)], fill=C("#6b4226"))
    for k, o in ((1, 0), (.8, .27), (.6, .52)):
        top, base = y - h * (.5 + o * .62), y - h * (.12 + o * .55)
        d.polygon([(v(x), v(top)), (v(x + w * .5 * k), v(base)), (v(x - w * .5 * k), v(base))], fill=C("#1f6b4a"))
        d.polygon([(v(x), v(top)), (v(x + w * .5 * k), v(base)), (v(x), v(base))], fill=C("#2f8a5f"))
        d.polygon([(v(x), v(top)), (v(x + w * .2 * k), v(top + (base - top) * .4)), (v(x), v(top + (base - top) * .3)),
                   (v(x - w * .2 * k), v(top + (base - top) * .42))], fill=C("#ffffff"))


def flake(d, cx, cy, r, col):
    for i in range(6):
        a = i * math.pi / 3
        ex, ey = cx + math.cos(a) * r, cy + math.sin(a) * r
        d.line([v(cx), v(cy), v(ex), v(ey)], fill=col, width=v(max(3, r * .16)))
        for sgn in (-1, 1):
            mx, my = cx + math.cos(a) * r * .6, cy + math.sin(a) * r * .6
            b = a + sgn * .6
            d.line([v(mx), v(my), v(mx + math.cos(b) * r * .32), v(my + math.sin(b) * r * .32)], fill=col, width=v(max(3, r * .14)))


def rider(img, cx, cy, s, ang):
    """Yon tomondan: chanada tepalikdan tushayotgan bola (ang — qiyalik, gradus; manfiy — o'ngga pastga)."""
    layer = Image.new("RGBA", (v(560 * s), v(520 * s)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ox, oy = 290 * s, 410 * s

    def P(x, y):
        return (v(ox + x * s), v(oy + y * s))

    def E(x0, y0, x1, y1, col):
        d.ellipse([*P(x0, y0), *P(x1, y1)], fill=col)

    def R(x0, y0, x1, y1, r, col):
        d.rounded_rectangle([*P(x0, y0), *P(x1, y1)], radius=v(r * s), fill=col)

    # chana: oyoqlar va taxta
    d.line([P(-170, 60), P(150, 60)], fill=C("#3b4a63"), width=v(12 * s))
    d.arc([*P(120, -10), *P(200, 70)], 270, 90, fill=C("#3b4a63"), width=v(12 * s))
    for x in (-120, 0, 110):
        d.line([P(x, 20), P(x, 58)], fill=C("#3b4a63"), width=v(10 * s))
    R(-175, -5, 170, 28, 12, C("#a8432a"))
    R(-170, -12, 165, 18, 10, C("#d9653f"))
    # oyoqlar (oldinga)
    R(-20, -70, 130, -20, 25, C("#2b3c6b"))
    E(100, -80, 160, -18, C("#ff6f9b"))
    # gavda
    R(-120, -190, 20, -15, 60, C("#ff8fb1"))
    # qo'l arqonni ushlab
    d.line([P(-30, -120), P(60, -95)], fill=C("#ff6f9b"), width=v(34 * s))
    E(50, -112, 84, -78, C("#ffffff"))
    d.line([P(70, -95), P(165, 5)], fill=C("#e8394a"), width=v(6 * s))
    # sharf (orqaga hilpiraydi)
    R(-110, -205, 10, -175, 15, C("#2ea6f2"))
    d.polygon([P(-100, -195), P(-230, -230), P(-250, -200), P(-215, -195), P(-240, -170), P(-100, -180)], fill=C("#2ea6f2"))
    for x in (-150, -195):
        d.line([P(x, -215), P(x - 4, -178)], fill=C("#ffffff"), width=v(8 * s))
    # bosh
    E(-110, -310, 0, -200, C("#ffd9b8"))
    E(-28, -272, -12, -256, C("#1b2236"))
    d.arc([*P(-40, -255), *P(-8, -232)], 20, 160, fill=C("#1b2236"), width=v(5 * s))
    E(-48, -250, -26, -232, (255, 123, 138, 150))
    # shapka va popuk
    d.pieslice([*P(-118, -335), *P(8, -215)], 180, 360, fill=C("#e8394a"))
    R(-122, -280, 12, -258, 11, C("#ffffff"))
    d.polygon([P(-100, -320), P(-170, -340), P(-150, -300)], fill=C("#e8394a"))
    E(-200, -365, -150, -315, C("#ffffff"))
    rot = layer.rotate(ang, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(rot, (v(cx) - rot.width // 2, v(cy) - rot.height // 2))


def make(lang: str):
    t = T[lang]
    img = Image.new("RGBA", (W * K, H * K))
    sky = Image.linear_gradient("L").resize((W * K, H * K))
    img.paste(Image.composite(Image.new("RGBA", img.size, C("#2b5aa6")), Image.new("RGBA", img.size, C("#081634")), sky))
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(7)
    for _ in range(120):
        x, y, r = rng.random() * W, rng.random() * 760, rng.uniform(2, 6)
        d.ellipse([v(x - r), v(y - r), v(x + r), v(y + r)], fill=(255, 255, 255, rng.randint(70, 200)))
    # tepalik (qiya)
    d.polygon([(v(-50), v(700)), (v(1130), v(1000)), (v(1130), v(1400)), (v(-50), v(1400))], fill=C("#dce9f8"))
    d.polygon([(v(-50), v(760)), (v(1130), v(1060)), (v(1130), v(1400)), (v(-50), v(1400))], fill=C("#f4f9ff"))
    for x, s in ((70, .9), (190, .7), (980, 1.05), (880, .8)):
        tree(d, x, 735 + x * .278 + (40 if s < .8 else 0), s)
    # chana izi va sachrayotgan qor
    for off in (0, 22):
        d.line([v(-40), v(790 + off), v(330), v(885 + off)], fill=(150, 185, 230, 140), width=v(5))
    for _ in range(40):
        x, y, r = 330 + rng.uniform(-110, 30), 885 + rng.uniform(-70, 15), rng.uniform(4, 11)
        d.ellipse([v(x - r), v(y - r), v(x + r), v(y + r)], fill=(255, 255, 255, 230))
    rider(img, 545, 745, 1.02, -14)
    d = ImageDraw.Draw(img, "RGBA")
    # qor parchalari
    flake(d, 760, 830, 34, C("#5ab4ff"))
    flake(d, 880, 885, 26, C("#5ab4ff"))
    flake(d, 965, 925, 40, C("#ffcf3f"))
    # yozuvlar
    f_tag = font("Inter-Bold.otf", 30)
    tw = d.textlength(t["tag"], font=f_tag) / K + 56
    d.rounded_rectangle([v(540 - tw / 2), v(60), v(540 + tw / 2), v(114)], radius=v(27), fill=C("#ffcf3f"))
    txt(d, (540, 88), t["tag"], f_tag, C("#3a2500"))
    f_big = font("InterDisplay-ExtraBold.otf", 118)
    for s, y, col in ((t["t1"], 195, C("#ffffff")), (t["t2"], 315, C("#ffcf3f"))):
        fb = f_big
        while d.textlength(s, font=fb) > v(980):
            fb = font("InterDisplay-ExtraBold.otf", fb.size // K - 6)
        txt(d, (546, y + 8), s, fb, (0, 10, 40, 110))
        txt(d, (540, y), s, fb, col)
    fs = font("Inter-Bold.otf", 34)
    while d.textlength(t["sub"], font=fs) > v(980):
        fs = font("Inter-Bold.otf", fs.size // K - 2)
    txt(d, (540, 412), t["sub"], fs, C("#cfe0ff"))
    # imkoniyatlar kartasi
    d.rounded_rectangle([v(150), v(1000), v(930), v(1206)], radius=v(30), fill=(0, 10, 40, 60))
    d.rounded_rectangle([v(150), v(990), v(930), v(1196)], radius=v(30), fill=C("#fff6e6"))
    fi = font("Inter-Bold.otf", 34)
    for i, (ic, s) in enumerate(t["f"]):
        y = 1030 + i * 64
        col = ("#2ea6f2", "#22b37b", "#f29c1f")[i]
        d.ellipse([v(186), v(y - 22), v(230), v(y + 22)], fill=C(col))
        if i == 0:
            flake(d, 208, y, 15, C("#ffffff"))
        elif i == 1:
            d.polygon([(v(208), v(y - 15)), (v(222), v(y + 10)), (v(194), v(y + 10))], fill=C("#ffffff"))
        else:
            txt(d, (208, y), "kg", font("Inter-Bold.otf", 18), C("#ffffff"))
        txt(d, (252, y), s, fi, C("#2a1d0a"), anchor="lm")
    f_cta = font("InterDisplay-ExtraBold.otf", 46)
    cw = d.textlength(t["cta"], font=f_cta) / K + 90
    d.rounded_rectangle([v(540 - cw / 2), v(1238), v(540 + cw / 2), v(1322)], radius=v(42), fill=C("#13924f"))
    d.rounded_rectangle([v(540 - cw / 2), v(1228), v(540 + cw / 2), v(1312)], radius=v(42), fill=C("#22b37b"))
    txt(d, (540, 1270), t["cta"], f_cta, C("#ffffff"))
    out = os.path.join(ANN, "chana.png" if lang == "uz" else f"chana.{lang}.png")
    img.convert("RGB").resize((W, H), Image.LANCZOS).save(out)
    print(out)


if __name__ == "__main__":
    for lg in ("uz", "ru", "en"):
        make(lg)
