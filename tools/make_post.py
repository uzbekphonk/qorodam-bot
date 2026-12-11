"""Yangiliklar posti uchun rasm (1080x1350). Ishga tushirish: python tools/make_post.py"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import render
from render import C, font

W, H, K = 1080, 1350, 2          # 2 baravar katta chizamiz
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "announcements", "old", "10tonna.png")


def v(x):
    return int(round(x * K))


def background():
    top, bottom = C("#081634"), C("#2b5aa6")
    grad = Image.linear_gradient("L").resize((W * K, H * K))
    img = Image.composite(Image.new("RGB", (W * K, H * K), bottom[:3]), Image.new("RGB", (W * K, H * K), top[:3]), grad)
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(4)
    for _ in range(140):
        x, y, r = rng.random() * W * K, rng.random() * H * K, rng.uniform(2, 7) * K
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(70, 200)))
    # pastda qor tepaliklari
    d.ellipse([v(-300), v(1180), v(1400), v(1700)], fill=C("#dce9f8"))
    d.ellipse([v(-200), v(1240), v(1300), v(1800)], fill=C("#f4f9ff"))
    return img


def text(d, xy, s, f, fill, anchor="la"):
    d.text((v(xy[0]), v(xy[1])), s, font=f, fill=fill, anchor=anchor)


def wrap(d, s, f, maxw):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > v(maxw) and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


def icon_clock(d, cx, cy):
    d.ellipse([v(cx - 34), v(cy - 34), v(cx + 34), v(cy + 34)], fill=C("#ffffff"))
    d.ellipse([v(cx - 34), v(cy - 34), v(cx + 34), v(cy + 34)], outline=C("#1b4f9c"), width=v(6))
    d.line([v(cx), v(cy), v(cx), v(cy - 22)], fill=C("#1b4f9c"), width=v(6))
    d.line([v(cx), v(cy), v(cx + 16), v(cy + 8)], fill=C("#e8394a"), width=v(6))
    d.ellipse([v(cx - 5), v(cy - 5), v(cx + 5), v(cy + 5)], fill=C("#1b4f9c"))


def icon_quiz(d, cx, cy):
    text(d, (cx, cy + 4), "?", font("InterDisplay-ExtraBold.otf", 62), C("#ffffff"), anchor="mm")


def icon_list(d, cx, cy):
    for i, y in enumerate((-20, 0, 20)):
        d.ellipse([v(cx - 26), v(cy + y - 6), v(cx - 14), v(cy + y + 6)], fill=C("#ffffff"))
        d.rounded_rectangle([v(cx - 6), v(cy + y - 5), v(cx + 28), v(cy + y + 5)], radius=v(5), fill=C("#ffffff"))


def main():
    img = background()
    d = ImageDraw.Draw(img, "RGBA")

    # sarlavha
    f_tag = font("Inter-Bold.otf", 30)
    tag = "YANGILIKLAR"
    tw = d.textlength(tag, font=f_tag) / K + 56
    d.rounded_rectangle([v(70), v(70), v(70 + tw), v(124)], radius=v(27), fill=C("#ffcf3f"))
    text(d, (70 + tw / 2, 98), tag, f_tag, C("#3a2500"), anchor="mm")
    f_h = font("InterDisplay-ExtraBold.otf", 92)
    text(d, (70, 160), "Qor odam", f_h, C("#ffffff"))
    text(d, (70, 262), "yangilandi!", f_h, C("#ffcf3f"))

    # qor odam (o'ng yuqorida)
    render.K_SAVE = render.SS
    render.SS = K
    render._snowman(img, 855, 440, 0.8, 3)
    render.SS = render.K_SAVE
    d = ImageDraw.Draw(img, "RGBA")

    cards = [
        ("#2ea6f2", icon_clock, "Har 2 soatda qor qoʻshing",
         "Endi kuniga 12 martagacha qor qoʻshish mumkin. Vaqt kelganda bot oʻzi eslatadi."),
        ("#8b5cf6", icon_quiz, "«Meni qanchalik bilasan?»",
         "5, 10 yoki 15 savollik viktorina tuzing va doʻstlaringizga yuboring. 80% topganga bonus qor!"),
        ("#22b37b", icon_list, "Natijalar tarixi",
         "Barcha viktorinalaringiz va doʻstlaringiz javoblari savolma-savol saqlanadi."),
    ]
    y = 470
    f_t, f_b = font("Inter-Bold.otf", 38), font("Inter-Regular.otf", 30)
    for color, icon, title, body in cards:
        lines = wrap(d, body, f_b, 740)
        h = 118 + len(lines) * 40
        # soya + karta
        d.rounded_rectangle([v(70), v(y + 10), v(1010), v(y + h + 10)], radius=v(34), fill=(0, 10, 40, 70))
        d.rounded_rectangle([v(70), v(y), v(1010), v(y + h)], radius=v(34), fill=C("#fff6e6"))
        d.ellipse([v(104), v(y + 30), v(194), v(y + 120)], fill=C(color))
        icon(d, 149, y + 75)
        text(d, (222, y + 34), title, f_t, C("#2a1d0a"))
        for i, ln in enumerate(lines):
            text(d, (222, y + 88 + i * 40), ln, f_b, C("#5c4a2a"))
        y += h + 30

    # pastki chaqiriq
    f_cta = font("InterDisplay-ExtraBold.otf", 46)
    cta = "Hoziroq oʻynang  →  @QorOdam_ai_Bot"
    cw = d.textlength(cta, font=f_cta) / K + 90
    cx = W / 2
    d.rounded_rectangle([v(cx - cw / 2), v(1196), v(cx + cw / 2), v(1290)], radius=v(47), fill=C("#f29c1f"))
    d.rounded_rectangle([v(cx - cw / 2), v(1186), v(cx + cw / 2), v(1280)], radius=v(47), fill=C("#ffcf3f"))
    text(d, (cx, 1234), cta, f_cta, C("#2a1d0a"), anchor="mm")

    out = img.resize((W, H), Image.LANCZOS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT, optimize=True)
    print(OUT)


if __name__ == "__main__":
    main()
