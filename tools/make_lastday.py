"""Konkursning oxirgi kuni posti: "1 kun qoldi! Siz nechanchi o'rindasiz?" (1080x1350, uch tilda).
python tools/make_lastday.py
"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import render
from render import C, font

W, H, K = 1080, 1350, 2
ANN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "announcements")

T = {
    "uz": {"tag": "KONKURS TUGAYAPTI", "big": "1 KUN", "l2": "qoldi!", "q": "Siz nechanchi oʻrindasiz?",
           "sub": "1-oʻrin — 3 oylik Telegram Premium", "hurry": "Shoshiling, Premium sizniki boʻlishi mumkin!",
           "cta": "Oʻrnimni koʻrish  →  @QorOdam_ai_Bot", "you": "SIZ?"},
    "ru": {"tag": "КОНКУРС ЗАКАНЧИВАЕТСЯ", "big": "1 ДЕНЬ", "l2": "остался!", "q": "Какое у вас место?",
           "sub": "1-е место — Telegram Premium на 3 месяца", "hurry": "Спешите, Premium может стать вашим!",
           "cta": "Моё место  →  @QorOdam_ai_Bot", "you": "ВЫ?"},
    "en": {"tag": "CONTEST ENDS SOON", "big": "1 DAY", "l2": "left!", "q": "What's your place?",
           "sub": "1st place — 3 months of Telegram Premium", "hurry": "Hurry, Premium could be yours!",
           "cta": "See my place  →  @QorOdam_ai_Bot", "you": "YOU?"},
}


def v(x):
    return int(round(x * K))


def txt(d, xy, s, f, fill, anchor="mm"):
    d.text((v(xy[0]), v(xy[1])), s, font=f, fill=fill, anchor=anchor)


def fit(d, s, name, size, maxw):
    f = font(name, size)
    while d.textlength(s, font=f) > v(maxw) and size > 18:
        size -= 2
        f = font(name, size)
    return f


def star(d, cx, cy, r, fill):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * .45
        pts.append((v(cx + math.cos(a) * rr), v(cy + math.sin(a) * rr)))
    d.polygon(pts, fill=fill)


def clock(d, cx, cy, r):
    """Yarim tunga oz qolgan soat (11:55)."""
    d.ellipse([v(cx - r - 10), v(cy - r - 10), v(cx + r + 10), v(cy + r + 10)], fill=C("#e8394a"))
    d.ellipse([v(cx - r), v(cy - r), v(cx + r), v(cy + r)], fill=C("#fff8ec"))
    for i in range(12):
        a = i * math.pi / 6
        r1 = r * (.78 if i % 3 else .7)
        d.line([v(cx + math.sin(a) * r1), v(cy - math.cos(a) * r1), v(cx + math.sin(a) * r * .9), v(cy - math.cos(a) * r * .9)],
               fill=C("#2a1d0a"), width=v(5 if i % 3 == 0 else 3))
    a_m = math.radians(330)   # 55-daqiqa
    a_h = math.radians(357)   # soat 12 ga yaqin
    d.line([v(cx), v(cy), v(cx + math.sin(a_h) * r * .5), v(cy - math.cos(a_h) * r * .5)], fill=C("#2a1d0a"), width=v(10))
    d.line([v(cx), v(cy), v(cx + math.sin(a_m) * r * .74), v(cy - math.cos(a_m) * r * .74)], fill=C("#e8394a"), width=v(7))
    d.ellipse([v(cx - 10), v(cy - 10), v(cx + 10), v(cy + 10)], fill=C("#2a1d0a"))
    # qo'ng'iroqchalar
    for sgn in (-1, 1):
        d.ellipse([v(cx + sgn * r * .7 - 28), v(cy - r - 40), v(cx + sgn * r * .7 + 28), v(cy - r + 10)], fill=C("#ffcf3f"))


def podium(img, d, cx, base, you):
    cols = {1: ("#ffcf3f", "#e09a12"), 2: ("#cfd8e6", "#9fb0c8"), 3: ("#f0a868", "#c9783a")}
    blocks = [(2, cx - 230, 150), (1, cx, 220), (3, cx + 230, 110)]
    for n, x, h in blocks:
        top, side = cols[n]
        d.rounded_rectangle([v(x - 105), v(base - h), v(x + 105), v(base)], radius=v(14), fill=C(top))
        d.rectangle([v(x - 105), v(base - 22), v(x + 105), v(base)], fill=C(side))
        txt(d, (x, base - h / 2 - 6), str(n), font("InterDisplay-ExtraBold.otf", 84), C("#ffffff"))
    save = render.SS
    render.SS = K
    render._snowman(img, cx - 230, base - 150, .42, 2)
    render._snowman(img, cx + 230, base - 110, .38, 1)
    render.SS = save
    d = ImageDraw.Draw(img, "RGBA")
    # 1-o'rinda bo'sh joy: "SIZ?"
    y = base - 220
    d.ellipse([v(cx - 80), v(y - 172), v(cx + 80), v(y - 12)], fill=C("#2b5aa6"), outline=C("#ffffff"), width=v(5))
    txt(d, (cx, y - 92), "?", font("InterDisplay-ExtraBold.otf", 118), C("#ffcf3f"))
    for i, dx in enumerate((-46, 0, 46)):
        star(d, cx + dx, y - 192 - (10 if i == 1 else 0), 20 if i == 1 else 14, C("#ffcf3f"))
    f = font("Inter-Bold.otf", 30)
    tw = d.textlength(you, font=f) / K + 40
    d.rounded_rectangle([v(cx - tw / 2), v(y - 36), v(cx + tw / 2), v(y + 8)], radius=v(20), fill=C("#e8394a"))
    txt(d, (cx, y - 14), you, f, C("#ffffff"))
    return d


def make(lang: str):
    t = T[lang]
    img = Image.new("RGBA", (W * K, H * K))
    grad = Image.linear_gradient("L").resize((W * K, H * K))
    img.paste(Image.composite(Image.new("RGBA", img.size, C("#1d4c90")), Image.new("RGBA", img.size, C("#0a1736")), grad))
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(21)
    for _ in range(140):
        x, y, r = rng.random() * W, rng.random() * H, rng.uniform(2, 5)
        if 520 < y < 600 or 1090 < y < 1190:
            continue
        d.ellipse([v(x - r), v(y - r), v(x + r), v(y + r)], fill=(255, 255, 255, rng.randint(60, 180)))
    d.line([v(0), v(20), v(W), v(20)], fill=(43, 63, 102, 255), width=v(3))
    bulbs = ["#ff5a5f", "#ffd166", "#3ddc97", "#5ab4ff"]
    for i in range(18):
        x = 30 + i * 60
        d.ellipse([v(x - 9), v(24), v(x + 9), v(50)], fill=C(bulbs[i % 4]))
    f_tag = font("Inter-Bold.otf", 30)
    tw = d.textlength(t["tag"], font=f_tag) / K + 60
    d.rounded_rectangle([v(540 - tw / 2), v(78), v(540 + tw / 2), v(134)], radius=v(28), fill=C("#e8394a"))
    txt(d, (540, 106), t["tag"], f_tag, C("#ffffff"))
    clock(d, 250, 330, 120)
    fb = fit(d, t["big"], "InterDisplay-ExtraBold.otf", 170, 560)
    txt(d, (726, 300), t["big"], fb, (0, 0, 30, 120))
    txt(d, (720, 292), t["big"], fb, C("#ffcf3f"))
    txt(d, (720, 420), t["l2"], fit(d, t["l2"], "InterDisplay-ExtraBold.otf", 90, 540), C("#ffffff"))
    txt(d, (540, 548), t["q"], fit(d, t["q"], "InterDisplay-ExtraBold.otf", 66, 980), C("#ffffff"))
    # podium
    d.rounded_rectangle([v(60), v(1045), v(1020), v(1070)], radius=v(10), fill=(255, 255, 255, 60))
    d = podium(img, d, 540, 1050, t["you"])
    txt(d, (540, 1112), t["sub"], fit(d, t["sub"], "Inter-Bold.otf", 36, 960), C("#ffcf3f"))
    txt(d, (540, 1162), t["hurry"], fit(d, t["hurry"], "Inter-Bold.otf", 34, 960), C("#e4ecff"))
    f_cta = fit(d, t["cta"], "InterDisplay-ExtraBold.otf", 42, 900)
    cw = d.textlength(t["cta"], font=f_cta) / K + 90
    d.rounded_rectangle([v(540 - cw / 2), v(1238), v(540 + cw / 2), v(1322)], radius=v(42), fill=C("#13924f"))
    d.rounded_rectangle([v(540 - cw / 2), v(1228), v(540 + cw / 2), v(1312)], radius=v(42), fill=C("#22b37b"))
    txt(d, (540, 1270), t["cta"], f_cta, C("#ffffff"))
    out = os.path.join(ANN, "oxirgi_kun.png" if lang == "uz" else f"oxirgi_kun.{lang}.png")
    img.convert("RGB").resize((W, H), Image.LANCZOS).save(out)
    print(out)


if __name__ == "__main__":
    for lg in T:
        make(lg)
