"""«Storyga qo'y — +30 kg» posti (1080x1350): python tools/make_story_post.py

Natija: announcements/story_post.png (bot /post buyrug'i shu rasmni yuboradi).
"""
import io
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game
import render
from render import C, font
from make_post import background, text, v, W, H, K

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "announcements", "story_post.png")


def pill(d, x, y, label, bg, fg, f, h=52):
    """Mini App tugmasiga o'xshash yorliq."""
    w = d.textlength(label, font=f) / K + 44
    d.rounded_rectangle([v(x), v(y), v(x + w), v(y + h)], radius=v(h / 2), fill=bg)
    text(d, (x + w / 2, y + h / 2 + 1), label, f, fg, anchor="mm")
    return w


def step(d, n, y, title, btn=None, btn_bg=None, btn_fg=None):
    f_n = font("InterDisplay-ExtraBold.otf", 40)
    f_t = font("Inter-Bold.otf", 34)
    f_b = font("Inter-Bold.otf", 28)
    d.ellipse([v(70), v(y), v(70 + 64), v(y + 64)], fill=C("#ffcf3f"))
    text(d, (102, y + 33), str(n), f_n, C("#3a2500"), anchor="mm")
    text(d, (158, y + 32), title, f_t, C("#ffffff"), anchor="lm")
    if btn:
        pill(d, 158, y + 70, btn, btn_bg, btn_fg, f_b)


def main():
    img = background()
    d = ImageDraw.Draw(img, "RGBA")

    # yorliq va sarlavha
    f_tag = font("Inter-Bold.otf", 30)
    tag = "YANGI BONUS"
    tw = d.textlength(tag, font=f_tag) / K + 56
    d.rounded_rectangle([v(70), v(70), v(70 + tw), v(124)], radius=v(27), fill=C("#ffcf3f"))
    text(d, (70 + tw / 2, 98), tag, f_tag, C("#3a2500"), anchor="mm")
    f_h = font("InterDisplay-ExtraBold.otf", 84)
    text(d, (70, 160), "Storyga qo'y —", f_h, C("#ffffff"))
    text(d, (70, 255), f"+{game.STORY_BONUS} kg ol!", f_h, C("#ffcf3f"))

    # o'ngda: story rasmining kichik nusxasi (telefon ekranidek)
    story = Image.open(io.BytesIO(render.render_story("QorOdam_ai_Bot"))).convert("RGB")
    tw_, th_ = 300, 533
    thumb = story.resize((v(tw_), v(th_)), Image.LANCZOS)
    x0, y0 = 720, 380
    d.rounded_rectangle([v(x0 - 14), v(y0 - 14), v(x0 + tw_ + 14), v(y0 + th_ + 14)], radius=v(40), fill=C("#0b1730"))
    mask = Image.new("L", thumb.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, thumb.size[0], thumb.size[1]], radius=v(28), fill=255)
    img.paste(thumb, (v(x0), v(y0)), mask)
    d = ImageDraw.Draw(img, "RGBA")

    # qadamlar
    step(d, 1, 390, "Botni oching", "O'ynash", C("#2ea6f2"), C("#ffffff"))
    step(d, 2, 540, "Pastdagi bo'lim:", "Taklif", C("#ffffff"), C("#1b2236"))
    step(d, 3, 690, "Tugmani bosing:", "Storyga qo'yish", C("#ff5f6d"), C("#ffffff"))
    step(d, 4, 840, "Storyni joylang", "Joylash", C("#22b37b"), C("#ffffff"))

    # bonuslar paneli
    d.rounded_rectangle([v(60), v(1010), v(1020), v(1160)], radius=v(34), fill=C("#0e1f45", 230))
    f_k = font("InterDisplay-ExtraBold.otf", 44)
    f_s = font("Inter-Bold.otf", 26)
    cols = [(f"+{game.STORY_BONUS} kg", "sizga", C("#ffcf3f")),
            (f"+{game.STORY_JOIN_BONUS} kg", "storydan kirganga", C("#7cc8ff")),
            (f"+{game.STORY_FIRST_BONUS} kg", "birinchi kirganga", C("#ff8f9a"))]
    for i, (big, small, col) in enumerate(cols):
        cx = 220 + i * 320
        text(d, (cx, 1065), big, f_k, col, anchor="mm")
        text(d, (cx, 1118), small, f_s, C("#cfe0ff"), anchor="mm")

    text(d, (540, 1235), "Haftada 1 marta · @QorOdam_ai_Bot", font("Inter-Bold.otf", 30), C("#2b4f8f"), anchor="mm")

    out = img.resize((W, H), Image.LANCZOS)
    out.save(OUT, "PNG", optimize=True)
    print("saqlandi:", OUT)


if __name__ == "__main__":
    main()
