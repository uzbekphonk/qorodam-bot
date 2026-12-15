"""Yangi yil konkursi posti: 1-o'ringa 3 oylik Telegram Premium (1080x1350, uch tilda).
python tools/make_premium.py
"""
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
    "uz": {"tag": "YANGI YIL KONKURSI", "l1": "1-oʻrin uchun", "big": "3 oylik", "l3": "Telegram Premium",
           "sub": "31-dekabr, 23:59 da reytingda 1-oʻrinda turgan shaxsiy qor odam egasiga",
           "f": ["Har 2 soatda qor qoʻshing", "Sovgʻa qutisini oching", "Chana poygasida qor yigʻing", "Doʻstlarni taklif qiling"],
           "cta": "Qatnashish  →  @QorOdam_ai_Bot"},
    "ru": {"tag": "НОВОГОДНИЙ КОНКУРС", "l1": "За 1-е место", "big": "3 месяца", "l3": "Telegram Premium",
           "sub": "Владельцу личного снеговика на 1-м месте рейтинга 31 декабря в 23:59",
           "f": ["Добавляйте снег каждые 2 часа", "Открывайте подарок дня", "Собирайте снег на санках", "Приглашайте друзей"],
           "cta": "Участвовать  →  @QorOdam_ai_Bot"},
    "en": {"tag": "NEW YEAR CONTEST", "l1": "For 1st place", "big": "3 months", "l3": "Telegram Premium",
           "sub": "To the owner of the #1 personal snowman in the leaderboard on Dec 31, 23:59",
           "f": ["Add snow every 2 hours", "Open the daily gift box", "Collect snow in the sled race", "Invite your friends"],
           "cta": "Join  →  @QorOdam_ai_Bot"},
}


def v(x):
    return int(round(x * K))


def txt(d, xy, s, f, fill, anchor="mm"):
    d.text((v(xy[0]), v(xy[1])), s, font=f, fill=fill, anchor=anchor)


def fit(d, s, name, size, maxw):
    f = font(name, size)
    while d.textlength(s, font=f) > v(maxw) and size > 20:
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


def trophy(d, cx, top, s):
    gold, dark, light = C("#ffc93c"), C("#e09a12"), C("#ffe28a")
    # dastalar (kosa ustidan chiziladi, shuning uchun faqat tashqi yarmi ko'rinadi)
    for sgn in (-1, 1):
        x0 = cx + sgn * 128 * s
        d.ellipse([v(x0 - 62 * s), v(top + 6 * s), v(x0 + 62 * s), v(top + 140 * s)], outline=dark, width=v(22 * s))
    # kosa
    d.pieslice([v(cx - 130 * s), v(top - 110 * s), v(cx + 130 * s), v(top + 230 * s)], 0, 180, fill=gold)
    d.rectangle([v(cx - 130 * s), v(top), v(cx + 130 * s), v(top + 60 * s)], fill=gold)
    d.pieslice([v(cx - 90 * s), v(top - 60 * s), v(cx - 30 * s), v(top + 170 * s)], 90, 180, fill=light)
    d.ellipse([v(cx - 130 * s), v(top - 22 * s), v(cx + 130 * s), v(top + 22 * s)], fill=light)
    # oyoq va asos
    d.rectangle([v(cx - 22 * s), v(top + 225 * s), v(cx + 22 * s), v(top + 285 * s)], fill=dark)
    d.rounded_rectangle([v(cx - 95 * s), v(top + 280 * s), v(cx + 95 * s), v(top + 330 * s)], radius=v(12 * s), fill=gold)
    d.rounded_rectangle([v(cx - 120 * s), v(top + 325 * s), v(cx + 120 * s), v(top + 370 * s)], radius=v(12 * s), fill=dark)
    star(d, cx, top + 105 * s, 52 * s, C("#ffffff"))


def make(lang: str):
    t = T[lang]
    img = Image.new("RGBA", (W * K, H * K))
    grad = Image.linear_gradient("L").resize((W * K, H * K))
    img.paste(Image.composite(Image.new("RGBA", img.size, C("#3a1d7a")), Image.new("RGBA", img.size, C("#0b1638")), grad))
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(11)
    for _ in range(130):
        x, y, r = rng.random() * W, rng.random() * H, rng.uniform(2, 5.5)
        if 640 < y < 1000:      # yozuvlar ustida qor nuqtalari bo'lmasin
            continue
        d.ellipse([v(x - r), v(y - r), v(x + r), v(y + r)], fill=(255, 255, 255, rng.randint(60, 190)))
    for x, y, r in ((120, 300, 26), (960, 260, 20), (90, 600, 16), (990, 560, 28)):
        star(d, x, y, r, (255, 207, 63, 200))
    # gulchambar
    d.line([v(0), v(20), v(W), v(20)], fill=(43, 63, 102, 255), width=v(3))
    cols = ["#ff5a5f", "#ffd166", "#3ddc97", "#5ab4ff"]
    for i in range(18):
        x = 30 + i * 60
        d.ellipse([v(x - 9), v(24), v(x + 9), v(50)], fill=C(cols[i % 4]))
    f_tag = font("Inter-Bold.otf", 30)
    tw = d.textlength(t["tag"], font=f_tag) / K + 60
    d.rounded_rectangle([v(540 - tw / 2), v(80), v(540 + tw / 2), v(136)], radius=v(28), fill=C("#ffcf3f"))
    txt(d, (540, 109), t["tag"], f_tag, C("#3a2500"))
    trophy(d, 540, 250, .95)
    txt(d, (540, 655), t["l1"], fit(d, t["l1"], "InterDisplay-ExtraBold.otf", 52, 900), C("#cfe0ff"))
    fb = fit(d, t["big"], "InterDisplay-ExtraBold.otf", 150, 960)
    txt(d, (546, 768), t["big"], fb, (0, 0, 30, 120))
    txt(d, (540, 760), t["big"], fb, C("#ffcf3f"))
    txt(d, (540, 870), t["l3"], fit(d, t["l3"], "InterDisplay-ExtraBold.otf", 74, 960), C("#ffffff"))
    # izoh — ikki qatorga
    fs = font("Inter-Bold.otf", 32)
    words, lines, cur = t["sub"].split(), [], ""
    for w_ in words:
        test = (cur + " " + w_).strip()
        if d.textlength(test, font=fs) > v(900) and cur:
            lines.append(cur); cur = w_
        else:
            cur = test
    lines.append(cur)
    for i, ln in enumerate(lines[:2]):
        txt(d, (540, 932 + i * 42), ln, fs, C("#e4dbff"))
    # qanday yutish — bir ustun, bir xil shrift
    d.rounded_rectangle([v(150), v(1018), v(930), v(1214)], radius=v(30), fill=(0, 0, 30, 70))
    d.rounded_rectangle([v(150), v(1010), v(930), v(1206)], radius=v(30), fill=C("#fff6e6"))
    fi = font("Inter-Bold.otf", 30)
    for i, s_ in enumerate(t["f"]):
        x, y = 190, 1048 + i * 40
        d.ellipse([v(x), v(y - 15), v(x + 30), v(y + 15)], fill=C(cols[i]))
        txt(d, (x + 15, y), str(i + 1), font("Inter-Bold.otf", 18), C("#ffffff"))
        txt(d, (x + 46, y), s_, fi, C("#2a1d0a"), anchor="lm")
    f_cta = fit(d, t["cta"], "InterDisplay-ExtraBold.otf", 44, 860)
    cw = d.textlength(t["cta"], font=f_cta) / K + 90
    d.rounded_rectangle([v(540 - cw / 2), v(1238), v(540 + cw / 2), v(1322)], radius=v(42), fill=C("#b51f30"))
    d.rounded_rectangle([v(540 - cw / 2), v(1228), v(540 + cw / 2), v(1312)], radius=v(42), fill=C("#e8394a"))
    txt(d, (540, 1270), t["cta"], f_cta, C("#ffffff"))
    out = os.path.join(ANN, "premium.png" if lang == "uz" else f"premium.{lang}.png")
    img.convert("RGB").resize((W, H), Image.LANCZOS).save(out)
    print(out)


if __name__ == "__main__":
    for lg in T:
        make(lg)
