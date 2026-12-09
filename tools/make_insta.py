"""Instagram obuna posti (1080x1350): python tools/make_insta.py"""
import os, random, sys
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import render
from render import C, font
from make_post import background, text, v, W, H, K

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "announcements", "instagram.png")


def grad_box(img, box, r, cols):
    x0, y0, x1, y1 = [v(t) for t in box]
    g = Image.new("RGBA", (x1 - x0, y1 - y0))
    gd = ImageDraw.Draw(g)
    n = len(cols) - 1
    for x in range(g.width):
        t = x / max(1, g.width - 1) * n
        i = min(int(t), n - 1); f = t - i
        a, b = C(cols[i]), C(cols[i + 1])
        gd.line([(x, 0), (x, g.height)], fill=tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3)) + (255,))
    m = Image.new("L", g.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, g.width - 1, g.height - 1], radius=v(r), fill=255)
    img.paste(g, (x0, y0), m)


IG = ["#feda75", "#fa7e1e", "#d62976", "#962fbf", "#4f5bd5"]


def ig_logo(img, cx, cy, s):
    grad_box(img, (cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2), s * .28, IG[::-1])
    d = ImageDraw.Draw(img)
    w = max(4, s * .075)
    d.rounded_rectangle([v(cx - s * .32), v(cy - s * .32), v(cx + s * .32), v(cy + s * .32)], radius=v(s * .18), outline="white", width=v(w))
    d.ellipse([v(cx - s * .15), v(cy - s * .15), v(cx + s * .15), v(cy + s * .15)], outline="white", width=v(w))
    d.ellipse([v(cx + s * .17), v(cy - s * .25), v(cx + s * .25), v(cy - s * .17)], fill="white")


def main():
    img = background()
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(5)
    for _ in range(50):
        x, y = rng.uniform(30, 1050), rng.uniform(30, 1100)
        if 120 < x < 960 and 150 < y < 900:
            continue
        c = C(rng.choice(IG))
        w, h = rng.uniform(10, 22), rng.uniform(5, 10)
        d.rounded_rectangle([v(x), v(y), v(x + w), v(y + h)], radius=v(3), fill=c)

    f_tag = font("Inter-Bold.otf", 30)
    tag = "YANGI!"
    tw = d.textlength(tag, font=f_tag) / K + 56
    d.rounded_rectangle([v(540 - tw / 2), v(70), v(540 + tw / 2), v(124)], radius=v(27), fill=C("#ffcf3f"))
    text(d, (540, 98), tag, f_tag, C("#3a2500"), anchor="mm")

    ig_logo(img, 540, 265, 200)
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (540, 430), "Instagram sahifamizga", font("InterDisplay-ExtraBold.otf", 58), C("#ffffff"), anchor="mm")
    text(d, (540, 500), "obuna boʻling!", font("InterDisplay-ExtraBold.otf", 58), C("#ffffff"), anchor="mm")

    f_big = font("InterDisplay-ExtraBold.otf", 230)
    text(d, (546, 686), "+50 kg", f_big, (0, 10, 40, 110), anchor="mm")
    text(d, (540, 670), "+50 kg", f_big, C("#ffcf3f"), anchor="mm")
    text(d, (540, 835), "bonus qor sizniki! 🎁".replace(" 🎁", ""), font("InterDisplay-ExtraBold.otf", 52), C("#ffffff"), anchor="mm")

    save = render.SS; render.SS = K
    render._snowman(img, 140, 1090, 0.55, 3)
    render._snowman(img, 940, 1090, 0.55, 4)
    render.SS = save
    d = ImageDraw.Draw(img, "RGBA")

    d.rounded_rectangle([v(265), v(915), v(815), v(1135)], radius=v(30), fill=(0, 10, 40, 70))
    d.rounded_rectangle([v(265), v(905), v(815), v(1125)], radius=v(30), fill=C("#fff6e6"))
    fb = font("Inter-Bold.otf", 32)
    for i, ln in enumerate(["1. Obuna boʻling", "2. «Obuna boʻldim» ni bosing", "3. +50 kg qor oling!"]):
        text(d, (300, 955 + i * 62), ln, fb, C("#2a1d0a"), anchor="lm")

    f_cta = font("InterDisplay-ExtraBold.otf", 50)
    cta = "@qorodam_ai"
    cw = d.textlength(cta, font=f_cta) / K + 130
    grad_box(img, (540 - cw / 2, 1186, 540 + cw / 2, 1282), 48, IG[1:])
    d = ImageDraw.Draw(img, "RGBA")
    text(d, (540, 1234), cta, f_cta, C("#ffffff"), anchor="mm")
    img.resize((W, H), Image.LANCZOS).save(OUT, optimize=True)
    print(OUT)


if __name__ == "__main__":
    main()
