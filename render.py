"""Qor odam kartasini rasm qilib chizadi (Pillow, 1080x1080 PNG)."""
import io
import math
import os
import random
import unicodedata

from PIL import Image, ImageDraw, ImageFont, ImageFilter

import game

SIZE = 1080
SS = 2                      # silliq chiqishi uchun 2 baravar katta chizib, keyin kichraytiramiz
S = SIZE * SS
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")

_fonts = {}


def font(name: str, size: int):
    key = (name, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(os.path.join(FONT_DIR, name), size * SS)
    return _fonts[key]


def clean(text: str, limit: int = 28) -> str:
    """Shriftda yo'q belgilarni (emoji va h.k.) olib tashlaydi."""
    # 𝐒𝐡𝐨𝐱 kabi bezakli harflarni oddiy harflarga aylantiradi
    text = unicodedata.normalize("NFKC", text or "")
    ok = "".join(ch for ch in text if ord(ch) < 0x2000 or ch in "ʻʼ‘’")
    ok = " ".join(ok.split()) or "Qor odam"
    return ok if len(ok) <= limit else ok[: limit - 1] + "…"


def C(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def v(x):
    return int(round(x * SS))


# ---------- fon ----------
def _background(img, seed, warm=False):
    top, bottom = (C("#071431"), C("#2a4f93")) if not warm else (C("#3a2a4a"), C("#c77a4a"))
    grad = Image.linear_gradient("L").resize((S, S))
    base = Image.composite(Image.new("RGBA", (S, S), bottom), Image.new("RGBA", (S, S), top), grad)
    img.paste(base.convert("RGB"))
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(seed)
    for _ in range(60):
        x, y, r = rng.random() * S, rng.random() * S * 0.6, rng.uniform(1, 2.5) * SS
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(90, 200)))
    for _ in range(70):
        x, y, r = rng.random() * S, rng.random() * S, rng.uniform(3, 8) * SS
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(120, 220)))
    # oy
    sky = img.getpixel((v(985), v(330)))
    d.ellipse([v(940), v(300), v(1020), v(380)], fill=C("#f6ecc4"))
    d.ellipse([v(962), v(286), v(1038), v(362)], fill=sky)
    # qor yer
    d.ellipse([v(-300), v(830), v(1380), v(1400)], fill=C("#dce9f8"))
    d.ellipse([v(-200), v(900), v(1300), v(1500)], fill=C("#f4f9ff"))


# ---------- qor odam ----------
def _ball(img, cx, cy, r):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 18
    for i in range(steps):
        t = i / (steps - 1)
        rr = r * (1 - t * 0.85)
        ox, oy = -r * 0.3 * t, -r * 0.35 * t
        c0, c1 = (185, 205, 230), (255, 255, 255)
        col = tuple(int(c0[k] + (c1[k] - c0[k]) * min(1, t * 1.6)) for k in range(3)) + (255,)
        d.ellipse([cx + ox - rr, cy + oy - rr, cx + ox + rr, cy + oy + rr], fill=col)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    img.paste(layer, (0, 0), mask)


def _snowman(img, x, yb, s, idx):
    """idx — bosqich raqami, qaysi bezaklar chiqishini belgilaydi."""
    d = ImageDraw.Draw(img, "RGBA")
    x, yb = v(x), v(yb)
    rb, rm, rh = v(100 * s), v(72 * s), v(54 * s)
    # soya
    d.ellipse([x - rb * 1.15, yb - rb * 0.18, x + rb * 1.15, yb + rb * 0.18], fill=(20, 40, 90, 60))
    if idx == 0:
        _ball(img, x, yb - rb * 0.9, rb * 0.9)
        return
    cb = yb - rb
    cm = cb - rb * 0.8 - rm * 0.6
    ch = cm - rm * 0.78 - rh * 0.6
    lw = max(2, int(v(7 * s)))
    brown = C("#6b4226")
    if idx >= 2:  # qo'llar
        d.line([x - rm * 0.8, cm, x - rm * 1.9, cm - rm * 0.7], fill=brown, width=lw)
        d.line([x - rm * 1.6, cm - rm * 0.5, x - rm * 1.75, cm - rm * 0.95], fill=brown, width=lw)
        d.line([x + rm * 0.8, cm, x + rm * 1.9, cm - rm * 0.5], fill=brown, width=lw)
        d.line([x + rm * 1.6, cm - rm * 0.38, x + rm * 1.95, cm - rm * 0.8], fill=brown, width=lw)
    _ball(img, x, cb, rb)
    _ball(img, x, cm, rm)
    _ball(img, x, ch, rh)
    d = ImageDraw.Draw(img, "RGBA")
    dark = C("#1b2236")
    if idx >= 2:  # tugmalar
        for k in (-0.35, 0.05, 0.45):
            r = v(7 * s)
            d.ellipse([x - r, cm + rm * k - r, x + r, cm + rm * k + r], fill=C("#24304a"))
    if idx >= 3:  # sharf
        red = C("#e23b4a")
        d.ellipse([x - rm * 0.85, cm - rm * 0.78 - rm * 0.28, x + rm * 0.85, cm - rm * 0.78 + rm * 0.28], fill=red)
        d.rounded_rectangle([x + rm * 0.2, cm - rm * 0.8, x + rm * 0.2 + v(26 * s), cm + rm * 0.15], radius=v(8 * s), fill=red)
        for k in (0.25, 0.55):
            yy = cm - rm * 0.8 + rm * 0.95 * k
            d.rectangle([x + rm * 0.2, yy, x + rm * 0.2 + v(26 * s), yy + v(6 * s)], fill=(255, 255, 255, 255))
    # yuz
    r = v(6.5 * s)
    for sx in (-1, 1):
        ex, ey = x + sx * rh * 0.33, ch - rh * 0.15
        d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=dark)
    r2 = v(3.6 * s)
    for i in range(5):
        a = math.pi * (0.25 + 0.5 * i / 4)
        px, py = x + math.cos(a) * rh * 0.48, ch + v(4 * s) + math.sin(a) * rh * 0.32
        d.ellipse([px - r2, py - r2, px + r2, py + r2], fill=dark)
    if idx >= 2:  # sabzi burun
        d.polygon([(x - v(2 * s), ch - v(8 * s)), (x + v(46 * s), ch + v(2 * s)), (x - v(2 * s), ch + v(9 * s))], fill=C("#ff8a1f"))
    if idx >= 3:  # shlyapa
        hc = C("#1c2233")
        top = ch - rh * 0.95
        d.rounded_rectangle([x - rh * 0.95, top, x + rh * 0.95, top + v(13 * s)], radius=v(6 * s), fill=hc)
        d.rounded_rectangle([x - rh * 0.62, top - v(62 * s), x + rh * 0.62, top + v(4 * s)], radius=v(8 * s), fill=hc)
        d.rectangle([x - rh * 0.62, top - v(16 * s), x + rh * 0.62, top - v(4 * s)], fill=C("#e23b4a"))
    if idx >= 5:  # toj
        cy = ch - rh * 0.95 - v(70 * s)
        w = v(40 * s)
        d.polygon([(x - w, cy), (x - w, cy - v(36 * s)), (x - w / 2, cy - v(16 * s)), (x, cy - v(44 * s)),
                   (x + w / 2, cy - v(16 * s)), (x + w, cy - v(36 * s)), (x + w, cy)], fill=C("#ffc531"))


def _castle(img, x, yb, s):
    d = ImageDraw.Draw(img, "RGBA")
    x, yb = v(x), v(yb)
    col, dk = C("#eef5ff"), C("#c3d6ee")

    def tower(tx, tw, th):
        d.rectangle([tx - tw / 2, yb - th, tx + tw / 2, yb], fill=col)
        for i in range(3):
            bx = tx - tw / 2 + i * tw * 0.4
            d.rectangle([bx, yb - th - v(16 * s), bx + tw * 0.2, yb - th], fill=col)
        d.rectangle([tx + tw / 2 - v(8 * s), yb - th, tx + tw / 2, yb], fill=dk)

    tower(x - v(85 * s), v(60 * s), v(170 * s))
    tower(x + v(85 * s), v(60 * s), v(170 * s))
    d.rectangle([x - v(70 * s), yb - v(120 * s), x + v(70 * s), yb], fill=col)
    tower(x, v(80 * s), v(230 * s))
    d.line([x, yb - v(246 * s), x, yb - v(300 * s)], fill=C("#e23b4a"), width=v(4 * s))
    d.polygon([(x, yb - v(300 * s)), (x + v(34 * s), yb - v(288 * s)), (x, yb - v(276 * s))], fill=C("#e23b4a"))


# ---------- matn ----------
def _text(d, xy, s, fnt, fill, anchor="mm"):
    d.text((v(xy[0]), v(xy[1])), s, font=fnt, fill=fill, anchor=anchor)


def _pill(d, cx, cy, text_, fnt, bg, fg, padx=34, h=74):
    w = d.textlength(text_, font=fnt) / SS + padx * 2
    d.rounded_rectangle([v(cx - w / 2), v(cy - h / 2), v(cx + w / 2), v(cy + h / 2)], radius=v(h / 2), fill=bg)
    _text(d, (cx, cy + 1), text_, fnt, fg)


def render_card(title: str, kg: int, today_count: int = 0, melted: bool = False, seed: int = 0) -> bytes:
    img = Image.new("RGB", (S, S))
    _background(img, seed, warm=melted)
    idx = game.stage_index(kg)

    # qor odam (bosqichga qarab kattalashadi)
    scale = [1.3, 1.45, 1.5, 1.22, 1.15, 1.05][idx]
    if idx >= 4:
        _castle(img, 760, 900, 1.2)
        _snowman(img, 420, 950, scale, idx)
    else:
        _snowman(img, 540, 950, scale, idx)
    if idx >= 5:  # oltin uchqunlar
        d = ImageDraw.Draw(img, "RGBA")
        rng = random.Random(seed + 1)
        for _ in range(30):
            px, py, r = v(rng.uniform(80, 1000)), v(rng.uniform(250, 850)), v(rng.uniform(3, 7))
            d.ellipse([px - r, py - r, px + r, py + r], fill=C("#ffd34a", 220))

    d = ImageDraw.Draw(img, "RGBA")
    # sarlavha
    t = clean(title)
    f_title = font("InterDisplay-ExtraBold.otf", 64)
    while d.textlength(t, font=f_title) > v(980) and f_title.size > 36 * SS:
        f_title = font("InterDisplay-ExtraBold.otf", f_title.size // SS - 4)
    # sarlavha orqasida qizil lenta
    tw = d.textlength(t, font=f_title) / SS + 80
    d.rounded_rectangle([v(540 - tw / 2), v(48), v(540 + tw / 2), v(148)], radius=v(26), fill=C("#b8202f"))
    d.rounded_rectangle([v(540 - tw / 2), v(40), v(540 + tw / 2), v(138)], radius=v(26), fill=C("#e23b4a"))
    _text(d, (540, 89), t, f_title, (255, 255, 255, 255))

    # kg va bosqich
    _pill(d, 540, 205, f"{kg} kg", font("Inter-Bold.otf", 50), C("#0e1f45", 200), (255, 255, 255, 255), h=84)
    _pill(d, 540, 290, game.stage_name(kg), font("Inter-Bold.otf", 34), C("#ffc531"), C("#3a2500"), h=62)

    # pastki panel: progress
    d.rounded_rectangle([v(60), v(965), v(1020), v(1050)], radius=v(30), fill=C("#0e1f45", 225))
    nxt = game.next_stage(kg)
    f_small = font("Inter-Bold.otf", 28)
    if nxt:
        name, need = nxt
        label = f"{name}: yana {need} kg"
    else:
        label = "Eng yuqori bosqich!"
    _text(d, (100, 993), label, f_small, (255, 255, 255, 255), anchor="lm")
    _text(d, (980, 993), f"Bugun: {today_count} kishi", font("Inter-Regular.otf", 26), C("#9fb3d9"), anchor="rm")
    p = game.stage_progress(kg)
    d.rounded_rectangle([v(100), v(1015), v(980), v(1033)], radius=v(9), fill=C("#ffffff", 50))
    if p > 0:
        d.rounded_rectangle([v(100), v(1015), v(100 + 880 * max(p, 0.03)), v(1033)], radius=v(9), fill=C("#ffd34a"))

    if melted:
        _pill(d, 860, 420, "Erimoqda!", font("Inter-Bold.otf", 34), C("#e23b4a"), (255, 255, 255, 255), h=66)

    out = img.resize((SIZE, SIZE), Image.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, "PNG", optimize=True)
    return buf.getvalue()


# ---------- story uchun 9:16 post (1080x1920) ----------
STORY_W, STORY_H = 1080, 1920


def render_story(bot_username: str) -> bytes:
    """Telegram story uchun reklama rasmi: botga odam chaqiradi."""
    W, H = STORY_W * SS, STORY_H * SS
    img = Image.new("RGB", (W, H))
    grad = Image.linear_gradient("L").resize((W, H))
    base = Image.composite(Image.new("RGBA", (W, H), C("#3a78c9")), Image.new("RGBA", (W, H), C("#061230")), grad)
    img.paste(base.convert("RGB"))
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(7)
    for _ in range(140):  # qor parchalari
        x, y, r = rng.random() * W, rng.random() * H * 0.8, rng.uniform(2, 7) * SS
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(90, 220)))
    # oy
    d.ellipse([v(860), v(150), v(980), v(270)], fill=C("#f6ecc4"))
    d.ellipse([v(892), v(130), v(1002), v(240)], fill=C("#0a1a3f"))
    # qor yer
    d.ellipse([v(-300), v(1380), v(1380), v(2100)], fill=C("#dce9f8"))
    d.ellipse([v(-200), v(1450), v(1300), v(2200)], fill=C("#f4f9ff"))
    # qor odam (eng chiroyli bosqich) va qal'a
    _castle(img, 800, 1490, 1.1)
    _snowman(img, 420, 1550, 1.28, 3)
    d = ImageDraw.Draw(img, "RGBA")

    f_big = font("InterDisplay-ExtraBold.otf", 96)
    f_mid = font("Inter-Bold.otf", 46)
    f_txt = font("Inter-Bold.otf", 40)
    # sarlavha
    _text(d, (540, 300), "Qor odam", f_big, (255, 255, 255, 255))
    _text(d, (540, 410), "yasaymiz!", f_big, C("#ffd34a"))
    _text(d, (540, 510), "Telegram'dagi qishki o'yin", f_mid, C("#cfe0ff"))

    # bonuslar
    def badge(y, big, small, bg):
        d.rounded_rectangle([v(110), v(y - 62), v(970), v(y + 62)], radius=v(40), fill=bg)
        _text(d, (150, y), big, font("InterDisplay-ExtraBold.otf", 60), (255, 255, 255, 255), anchor="lm")
        _text(d, (420, y), small, f_txt, (255, 255, 255, 255), anchor="lm")

    badge(660, "+50 kg", "birinchi kirganga!", C("#e23b4a", 235))
    badge(800, "+20 kg", "storydan kirganlarga", C("#1f5fbf", 235))
    _text(d, (540, 920), "Do'stlar bilan birga qor odamni kattalashtir", f_txt, C("#e8f0ff"))

    # pastki chaqiriq: havola
    handle = "@" + clean(bot_username or "QorOdam_ai", 32)
    d.rounded_rectangle([v(90), v(1620), v(990), v(1830)], radius=v(46), fill=C("#0e1f45", 235))
    _text(d, (540, 1680), "Havolani bos va o'yna", f_txt, C("#9fb3d9"))
    _text(d, (540, 1765), handle, font("InterDisplay-ExtraBold.otf", 74), C("#ffd34a"))

    out = img.resize((STORY_W, STORY_H), Image.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, "PNG", optimize=True)
    return buf.getvalue()
