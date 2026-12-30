"""Konkurs posti: har bir odamga o'z o'rni yoziladi ({ME}). python tests/test_contest_post.py"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["ADMIN_IDS"] = "9001"
os.environ.pop("HIDE_FROM_TOP", None)

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Chat, User

import bot as app
from tests.simulate import FakeTelegram, cb_update, feed, fresh_db, msg_update

passed = failed = 0


def check(cond, title):
    global passed, failed
    passed += bool(cond); failed += not cond
    print(f"  {'✅' if cond else '❌'} {title}")


async def main():
    s = FakeTelegram()
    bot = Bot("1:a", session=s, default=DefaultBotProperties(parse_mode="HTML"))
    app.db = await fresh_db()
    app.db.hidden = tuple(app.hidden_ids())
    app.LANG_CACHE.clear()
    app.BOT_USERNAME, app.WEBAPP_URL = "B", "https://x.example"
    dp = Dispatcher(); dp.include_router(app.router)
    people = {9001: ("Admin", "uz", 5000), 9002: ("Ali", "uz", 300), 9003: ("Olya", "ru", 250),
              9004: ("Jack", "en", 40), 9005: ("Bek", "uz", 0)}
    for uid, (name, lang, kg) in people.items():
        u = User(id=uid, is_bot=False, first_name=name)
        await feed(dp, bot, s, msg_update(Chat(id=uid, type="private"), u, "/start"), lang=lang)
        sm = await app.db.snowman(uid)
        await app.db.add_bonus(uid, kg - sm["kg"])
    for i in range(12):   # 9004 ni 10-o'rindan pastga tushirish uchun
        uid = 9100 + i
        await app.db.upsert_user(uid, f"U{i}", None, app.game.today())
        await app.db.get_snowman(uid, f"U{i}ning qor odami", False, app.game.today())
        await app.db.add_bonus(uid, 100 + i)
    s.take()
    rk = await app.contest_ranking()
    check(rk.line(9002, "uz").startswith("🥇"), "Ali (300 kg) — 1-o'rin (admin hisobga olinmaydi)")
    check("2-м месте" in rk.line(9003, "ru") and "51 кг" in rk.line(9003, "ru"), "Olya — 2-o'rin, 1-o'ringacha 51 kg (ruscha)")
    check("#15" in rk.line(9004, "en") and "261 kg" in rk.line(9004, "en"), "Jack — 15-o'rin, 261 kg qoldi (inglizcha)")
    check("qor yoʻq" in rk.line(9005, "uz"), "Qori yo'q odamga boshqa qator")
    stats = await app.broadcast(bot, 9001, "oxirgi_kun")
    sent = {x[1]: x[2] for x in s.take() if x[0] == "photo"}
    check(all(uid in sent for uid in people), f"Post hammaga ketdi ({len(sent)} ta)")
    check("{ME}" not in "".join(sent.values()), "Hech kimda {ME} qolib ketmadi")
    check("1-oʻrindasiz" in sent[9002] and "1 kun qoldi" in sent[9002], "Aliga: o'zbekcha, 1-o'rin")
    check("2-м месте" in sent[9003] and "1 день" in sent[9003], "Olyaga: ruscha, 2-o'rin")
    check("#15" in sent[9004] and "1 day" in sent[9004], "Jackga: inglizcha, 15-o'rin")
    check(len(sent[9002]) <= 1024 and len(sent[9003]) <= 1024 and len(sent[9004]) <= 1024, "Izoh Telegram chegarasida (1024)")
    c = await feed(dp, bot, s, cb_update(Chat(id=9001, type="private"), User(id=9001, is_bot=False, first_name="Admin"),
                                         "bc_v:oxirgi_kun", photo=False))
    prev = next((x[2] for x in c if x[0] == "photo"), "")
    check(prev and "{ME}" not in prev, "Adminga ko'rinish namunasi to'ldirilgan holda")
    await app.db.close()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    os._exit(1 if failed else 0)


asyncio.run(main())
