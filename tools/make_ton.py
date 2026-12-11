"""10 tonna posti (1080x1350): python tools/make_thanks.py"""
import os, random, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import render
from render import C, font
from make_post import background, text, v, W, H, K, OUT


def main():
    img = background()
    d = ImageDraw.Draw(img, "RGBA")
    # konfetti
    rng = random.Random(9)
    cols = ["#ffcf3f", "#e8394a", "#2ea6f2", "#22b37b", "#8b5cf6", "#ff8fb1"]
    for _ in range(70):
        x, y = rng.uniform(30, 1050), rng.uniform(30, 1100)
        if 150 < x < 930 and 300 < y < 720:
            continue
        w, h = rng.uniform(10, 22), rng.uniform(5, 10)
        c = C(rng.choice(cols))
        if rng.random() < .5:
            d.rounded_rectangle([v(x), v(y), v(x + w), v(y + h)], radius=v(3), fill=c)
        else:
            d.ellipse([v(x), v(y), v(x + h + 3), v(y + h + 3)], fill=c)

    f_tag = font("Inter-Bold.otf", 30)
    tag = "REKORD!"
    tw = d.textlength(tag, font=f_tag) / K + 56
    d.rounded_rectangle([v(540 - tw / 2), v(80), v(540 + tw / 2), v(134)], radius=v(27), fill=C("#ffcf3f"))
    text(d, (540, 108), tag, f_tag, C("#3a2500"), anchor="mm")
    text(d, (540, 210), "Umumiy hisobda qorlarimiz", font("InterDisplay-ExtraBold.otf", 56), C("#ffffff"), anchor="mm")

    # katta 200+
    f_big = font("InterDisplay-ExtraBold.otf", 205)
    text(d, (546, 486), "10 tonna", f_big, (0, 10, 40, 110), anchor="mm")
    text(d, (540, 470), "10 tonna", f_big, C("#ffcf3f"), anchor="mm")
    text(d, (540, 680), "ga yetdi! (10 000 kg)", font("InterDisplay-ExtraBold.otf", 60), C("#ffffff"), anchor="mm")

    # qor odamlar
    save = render.SS; render.SS = K
    render._snowman(img, 215, 1010, 0.62, 4)
    render._snowman(img, 865, 1010, 0.62, 3)
    render.SS = save
    d = ImageDraw.Draw(img, "RGBA")

    # o'rta karta
    d.rounded_rectangle([v(330), v(790), v(750), v(1130)], radius=v(34), fill=(0, 10, 40, 70))
    d.rounded_rectangle([v(330), v(780), v(750), v(1120)], radius=v(34), fill=C("#fff6e6"))
    text(d, (540, 850), "Bu sizning", font("InterDisplay-ExtraBold.otf", 48), C("#2a1d0a"), anchor="mm")
    text(d, (540, 910), "hissangiz!", font("InterDisplay-ExtraBold.otf", 48), C("#e8394a"), anchor="mm")
    fb = font("Inter-Regular.otf", 31)
    for i, ln in enumerate(["Har bir qoʻshilgan qor", "bilan rekord oshib", "bormoqda. Rahmat!"]):
        text(d, (540, 985 + i * 42), ln.replace(" 🎁", ""), fb, C("#5c4a2a"), anchor="mm")

    f_cta = font("InterDisplay-ExtraBold.otf", 46)
    cta = "Oʻynash  →  @QorOdam_ai_Bot"
    cw = d.textlength(cta, font=f_cta) / K + 90
    d.rounded_rectangle([v(540 - cw / 2), v(1196), v(540 + cw / 2), v(1290)], radius=v(47), fill=C("#f29c1f"))
    d.rounded_rectangle([v(540 - cw / 2), v(1186), v(540 + cw / 2), v(1280)], radius=v(47), fill=C("#ffcf3f"))
    text(d, (540, 1234), cta, f_cta, C("#2a1d0a"), anchor="mm")
    img.resize((W, H), Image.LANCZOS).save(OUT, optimize=True)
    print(OUT)


if __name__ == "__main__":
    main()
