"""Story bonuslarini sinash (Telegram'siz).

Ishga tushirish:  python tests/test_story.py
"""
import asyncio
import io
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Chat, Message, PhotoSize, Update, User
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

import bot as app
import game
import webapi
from tests.simulate import BOT_USER, FakeTelegram, cb_update, fresh_db, msg_update, nxt
from tests.test_miniapp import FakeTG, TOKEN, sign

passed = failed = 0


def check(cond, title):
    global passed, failed
    if cond:
        passed += 1
        print(f"  ✅ {title}")
    else:
        failed += 1
        print(f"  ❌ {title}")


def photo_update(user: User):
    return Update(update_id=nxt(), message=Message(
        message_id=nxt(), date=datetime.now(), chat=Chat(id=user.id, type="private"), from_user=user,
        photo=[PhotoSize(file_id=f"shot_{user.id}", file_unique_id="u", width=720, height=1280)]))


async def kg(chat_id):
    return (await app.db.snowman(chat_id))["kg"]


async def main():
    print("\n1) Story rasmi (9:16)")
    from render import render_story
    im = Image.open(io.BytesIO(render_story("QorOdamTestBot")))
    check(im.size == (1080, 1920), f"O'lchami {im.size[0]}×{im.size[1]} (9:16)")

    session = FakeTelegram()
    bot = Bot("123456:TEST", session=session, default=DefaultBotProperties(parse_mode="HTML"))
    app.db = await fresh_db()
    app.BOT_USERNAME = "QorOdamTestBot"
    app.WEBAPP_URL = ""
    os.environ["ADMIN_IDS"] = "7001"
    dp = Dispatcher()
    dp.include_router(app.router)
    admin = User(id=7001, is_bot=False, first_name="Admin")
    ali = User(id=7002, is_bot=False, first_name="Ali")
    p1, p2, p3 = (User(id=7100 + i, is_bot=False, first_name=f"Mehmon{i}") for i in (1, 2, 3))
    vali = User(id=7003, is_bot=False, first_name="Vali")
    helper = User(id=7004, is_bot=False, first_name="Yordamchi")
    pchat = lambda u: Chat(id=u.id, type="private")

    async def do(update):
        await dp.feed_update(bot, update)
        return session.take()

    for u in (admin, ali, vali, helper):
        await do(msg_update(pchat(u), u, "/start"))

    print("\n2) Kartada «Storyga qo'yish» tugmasi va yo'riqnoma")
    check("📲" in str(app.keyboard(False, ali.id).inline_keyboard), "Shaxsiy kartada story tugmasi bor")
    check("📲" not in str(app.keyboard(True, -100).inline_keyboard), "Guruh kartasida yo'q")
    c = await do(cb_update(pchat(ali), ali, "story"))
    check(any(x[0] == "photo" and x[1] == ali.id for x in c), "Bot 9:16 rasmni yubordi")
    txt = next((x[2] for x in c if x[0] == "text"), "")
    check(f"start=s_{ali.id}" in txt and "+30 kg" in txt, "Shaxsiy story havolasi va bonuslar yozilgan")

    print("\n3) Storydagi havoladan odamlar kiradi")
    base = await kg(ali.id)
    c = await do(msg_update(pchat(p1), p1, f"/start s_{ali.id}"))
    check(await kg(p1.id) == game.STORY_FIRST_BONUS, f"Birinchi kirganga +{game.STORY_FIRST_BONUS} kg")
    check(any(x[0] == "text" and x[1] == p1.id and "birinchi" in x[2] for x in c), "Unga «birinchi» deb yozildi")
    check(await kg(ali.id) == base + game.REFERRAL_BONUS + game.STORY_BONUS,
          f"Story egasiga +{game.STORY_BONUS} kg story bonusi va +{game.REFERRAL_BONUS} kg taklif bonusi")
    check(any(x[0] == "text" and x[1] == ali.id and "Storyingiz ishladi" in x[2] for x in c), "Story egasiga xabar ketdi")
    c = await do(msg_update(pchat(p2), p2, f"/start s_{ali.id}"))
    check(await kg(p2.id) == game.STORY_JOIN_BONUS, f"Ikkinchi kirganga +{game.STORY_JOIN_BONUS} kg")
    check(await kg(ali.id) == base + 2 * game.REFERRAL_BONUS + game.STORY_BONUS, "Story bonusi haftada faqat 1 marta")
    check((await app.db.get_user(p2.id))["referred_by"] == ali.id, "Taklif hisobiga ham qo'shildi")
    before = await kg(vali.id)
    await do(msg_update(pchat(vali), vali, f"/start s_{ali.id}"))
    check(await kg(vali.id) == before, "Eski foydalanuvchi storydan kirsa bonus olmaydi")
    await do(msg_update(pchat(p3), p3, f"/start s_{p3.id}"))
    check(await kg(p3.id) == 0, "O'z havolasi bilan kirgan odam bonus olmaydi")

    print("\n4) Skrinshot orqali tekshiruv (admin)")
    c = await do(photo_update(vali))
    check(not c, "Tugmasiz yuborilgan oddiy rasmga e'tibor berilmaydi")
    await app.db.add_staff(helper.id, admin.id, game.today())
    c = await do(cb_update(pchat(vali), vali, "story:proof"))
    check(any(x[0] == "text" and "skrinshot" in x[2] for x in c), "Skrinshot so'raldi")
    c = await do(photo_update(vali))
    check(any(x[0] == "text" and x[1] == vali.id and "qabul qilindi" in x[2] for x in c), "Foydalanuvchiga «qabul qilindi»")
    to_rev = {x[1] for x in c if x[0] == "photo"}
    check(to_rev == {admin.id, helper.id}, "Skrinshot admin va ruxsatli odamga ketdi")
    sub = int(next(x for x in c if x[0] == "photo")[2].split("#")[1].split("<")[0])
    c = await do(cb_update(pchat(ali), ali, f"story:ok:{sub}"))
    check(any(x[0] == "toast" and "admin" in (x[1] or "") for x in c), "Oddiy foydalanuvchi tasdiqlay olmaydi")
    before = await kg(vali.id)
    c = await do(cb_update(pchat(admin), admin, f"story:ok:{sub}"))
    check(await kg(vali.id) == before + game.STORY_BONUS, f"Admin tasdiqladi: +{game.STORY_BONUS} kg")
    check(any(x[0] == "text" and x[1] == vali.id and "tasdiqlandi" in x[2] for x in c), "Foydalanuvchiga xabar ketdi")
    check(any(x[0] == "edit_text" and "tasdiqladi" in x[2] for x in c), "Admin xabarida natija yozildi")
    c = await do(cb_update(pchat(helper), helper, f"story:ok:{sub}"))
    check(await kg(vali.id) == before + game.STORY_BONUS, "Ikkinchi marta bosilsa bonus qayta berilmaydi")
    c = await do(cb_update(pchat(vali), vali, "story:proof"))
    check(any(x[0] == "text" and "Keyingisini" in x[2] for x in c), "Shu hafta qayta so'rasa — keyingi sana aytiladi")

    print("\n5) Rad etish")
    c = await do(cb_update(pchat(helper), helper, "story:proof"))
    await do(photo_update(helper))
    sub2 = (await app.db._one("SELECT id FROM story_subs WHERE user_id=? AND status='pending'", helper.id))["id"]
    before = await kg(helper.id)
    c = await do(cb_update(pchat(helper), helper, f"story:no:{sub2}"))
    check(await kg(helper.id) == before and any(x[0] == "text" and x[1] == helper.id and "tasdiqlanmadi" in x[2] for x in c),
          "Rad etilganda bonus yo'q, foydalanuvchiga sababi aytildi")

    print("\n6) Bir haftadan keyin yana mumkin")
    later = game.today() + timedelta(days=game.STORY_PERIOD_DAYS)
    check(await app.db.story_next(vali.id, later) is None, f"{game.STORY_PERIOD_DAYS} kundan keyin yana olish mumkin")
    check(await app.db.story_next(vali.id, later - timedelta(days=1)) is not None, "Undan oldin — yo'q")

    print("\n7) Statistika")
    st = await app.db.stats(game.today())
    check(st["story_rewards_7"] == 2 and st["story_link_7"] == 1 and st["story_joins_7"] == 2,
          "Story bonuslari va storydan kelganlar hisoblandi")
    c = await do(msg_update(pchat(admin), admin, "/stat"))
    check(any(x[0] == "text" and "📲 <b>Story</b>" in x[2] for x in c), "/stat da story bo'limi bor")

    print("\n7b) /post story — yo'riqnoma posti")
    c = await do(msg_update(pchat(admin), admin, "/post story"))
    ph = next((x for x in c if x[0] == "photo"), None)
    check(ph is not None and "Qanday qoʻyiladi" in (ph[2] or "") and len(ph[2]) <= 1024,
          "Adminga story posti namunasi keldi (izoh 1024 belgidan oshmaydi)")
    check(any(x[0] == "text" and "bc_go:story" in x[3] for x in c), "Tasdiqlash tugmasi story postini yuboradi")
    c = await do(msg_update(pchat(admin), admin, "/post"))
    check(any(x[0] == "text" and "bc_v:story" in x[3] and "bc_v:10tonna" in x[3] for x in c), "Nomsiz /post barcha postlar ro'yxatini ko'rsatadi")
    c = await do(msg_update(pchat(admin), admin, "/post yoq"))
    check(any(x[0] == "text" and "bc_v:story" in x[3] for x in c), "Noma'lum post nomida ro'yxat ko'rsatiladi")
    c = await do(msg_update(pchat(ali), ali, "/post story"))
    check(not c, "Oddiy foydalanuvchi /post story ishlata olmaydi")
    await app.db.close()

    print("\n8) Mini App")
    db = await fresh_db()
    tg = FakeTG()
    tbot = Bot(TOKEN, session=tg, default=DefaultBotProperties(parse_mode="HTML"))
    api = webapi.Api(tbot, db, TOKEN, lambda: "QorOdamTestBot")
    client = TestClient(TestServer(webapi.make_app(api)))
    await client.start_server()
    owner = {"id": 8001, "first_name": "Egasi"}
    guest = {"id": 8002, "first_name": "Mehmon"}

    async def call(path, user, param=""):
        r = await client.post(f"/api/{path}", json={"initData": sign(user, param), "startParam": param})
        return r.status, await r.json()

    _, st = await call("state", owner)
    check(st["story"]["link"].endswith("start=s_8001") and st["story"]["next"] is None, "state da story havolasi bor")
    check(len(st["story"]["caption"]) <= 200, f"Story matni {len(st['story']['caption'])} belgi (Premium'siz ham sig'adi)")
    r = await client.get("/story.png")
    body = await r.read()
    check(r.status == 200 and r.content_type == "image/png" and Image.open(io.BytesIO(body)).size == (1080, 1920),
          "/story.png 9:16 rasm beradi")
    _, st = await call("state", guest, "s_8001")
    check(st["kg"] == game.STORY_FIRST_BONUS, "Mini App orqali storydan kirgan birinchi odamga +50 kg")
    _, st = await call("state", owner)
    check(st["story"]["next"] is not None and st["story"]["joined"] == 1 and
          st["kg"] == game.STORY_BONUS + game.REFERRAL_BONUS, "Story egasi bonus oldi, keyingi sana ko'rsatildi")
    await client.close()
    await db.close()

    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    return failed


if __name__ == "__main__":
    sys.exit(1 if asyncio.run(main()) else 0)
