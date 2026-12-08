"""Admin statistikasi va yangi tuzatishlarni sinash (Telegram'siz).

Ishga tushirish:  python tests/test_admin.py
"""
import asyncio
import os
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import aiosqlite
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.methods import DeleteWebhook, SetChatMenuButton
from aiogram.types import (CallbackQuery, Chat, ChatMemberBanned, ChatMemberLeft, ChatMemberMember,
                           ChatMemberUpdated, InaccessibleMessage, Message, Update, User)

import bot as app
import game
import render
from db import DB
from tests.simulate import BOT_USER, FakeTelegram, cb_update, fresh_db, msg_update, nxt

passed = failed = 0


def check(cond, title):
    global passed, failed
    if cond:
        passed += 1
        print(f"  ✅ {title}")
    else:
        failed += 1
        print(f"  ❌ {title}")


class Fake(FakeTelegram):
    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, (SetChatMenuButton, DeleteWebhook)):
            return True
        return await super().make_request(bot, method, timeout)


def member_update(chat: Chat, by: User, joined: bool):
    old, new = (ChatMemberLeft(user=BOT_USER), ChatMemberMember(user=BOT_USER)) if joined else \
        (ChatMemberMember(user=BOT_USER), ChatMemberBanned(user=BOT_USER, until_date=0))
    return Update(update_id=nxt(), my_chat_member=ChatMemberUpdated(
        chat=chat, from_user=by, date=datetime.now(), old_chat_member=old, new_chat_member=new))


def markup_has_stats(call_kwargs) -> bool:
    return "📊" in str(call_kwargs)


async def main():
    print("\n1) Bezakli ism rasmda yo'qolmaydi (T2)")
    check(render.clean("𝐒𝐡𝐨𝐱𝐫𝐮𝐱𝐛𝐞𝐤ning qor odami") == "Shoxruxbekning qor odami", "𝐒𝐡𝐨𝐱𝐫𝐮𝐱𝐛𝐞𝐤 → Shoxruxbek")
    check(render.clean("Ali 🎄") == "Ali", "Emoji olib tashlanadi")
    check(len(render.render_card("𝐒𝐡𝐨𝐱𝐫𝐮𝐱𝐛𝐞𝐤ning qor odami", 5)) > 1000, "Rasm chiziladi")

    session = Fake()
    bot = Bot("123456:TEST", session=session, default=DefaultBotProperties(parse_mode="HTML"))
    app.db = await fresh_db()
    app.BOT_USERNAME = "QorOdamTestBot"
    app.WEBAPP_URL = ""
    admin = User(id=5001, is_bot=False, first_name="Admin")
    ali = User(id=5002, is_bot=False, first_name="Ali")
    vali = User(id=5003, is_bot=False, first_name="Vali")
    os.environ["ADMIN_IDS"] = f" {admin.id} , abc"
    check(app.admin_ids() == {admin.id}, "ADMIN_IDS to'g'ri o'qiladi")
    dp = Dispatcher()
    dp.include_router(app.router)
    pchat = lambda u: Chat(id=u.id, type="private")
    group = Chat(id=-100555, type="supergroup", title="Sinf")

    async def do(update):
        await dp.feed_update(bot, update)
        return session.take()

    print("\n2) Statistika tugmasi faqat adminga ko'rinadi")
    kb_admin = app.keyboard(False, admin.id)
    kb_user = app.keyboard(False, ali.id)
    kb_group = app.keyboard(True, group.id)
    check(markup_has_stats(kb_admin.inline_keyboard), "Admin kartasida 📊 Statistika bor")
    check(not markup_has_stats(kb_user.inline_keyboard), "Oddiy foydalanuvchida yo'q")
    check(not markup_has_stats(kb_group.inline_keyboard), "Guruhda yo'q")
    app.WEBAPP_URL = "https://test.example"
    check(markup_has_stats(app.keyboard(False, admin.id).inline_keyboard), "Mini App rejimida ham adminda bor")
    app.WEBAPP_URL = ""

    print("\n3) Foydalanuvchilar keladi, qor qo'shadi, biri chiqib ketadi")
    for u in (admin, ali, vali):
        await do(msg_update(pchat(u), u, "/start"))
    await do(cb_update(pchat(ali), ali, "add"))
    await do(msg_update(group, ali, "/qorodam"))
    await do(member_update(group, ali, joined=True))
    await do(msg_update(group, vali, "/qor"))
    await do(member_update(pchat(vali), vali, joined=False))   # Vali botni blokladi
    st = await app.db.stats(game.today())
    check(st["users"] == 3, "Jami 3 foydalanuvchi")
    check(st["new_today"] == 3 and st["seen_today"] == 3, "Bugun 3 ta yangi va 3 ta kirgan")
    check(st["blocked"] == 1 and st["alive"] == 2, "1 kishi bloklagan, 2 kishi faol")
    check(st["players_today"] == 2 and st["adds_today"] == 2, "Bugun 2 kishi qor qo'shgan")
    check(st["groups"] == 1 and st["groups_active"] == 1, "1 ta guruh, faol")
    check(st["events"].get("user_block") == (1, 1), "Bloklash hodisasi yozildi")
    check(st["events"].get("group_add") == (1, 1), "Guruhga qo'shilish bir marta yozildi")
    check(st["kg_today"] == st["kg_added_all"] > 0, "Qor miqdori hisoblandi")

    print("\n4) Qaytib kelish va guruhdan chiqarish")
    await do(member_update(pchat(vali), vali, joined=True))
    await do(member_update(group, ali, joined=False))
    await do(member_update(group, ali, joined=False))  # ikkinchi marta — hisobga olinmasligi kerak
    st = await app.db.stats(game.today())
    check(st["blocked"] == 0 and st["events"].get("user_return") == (1, 1), "Vali qaytdi")
    check(st["groups_active"] == 0 and st["events"].get("group_remove") == (1, 1), "Guruhdan chiqarish 1 marta yozildi")
    await do(msg_update(group, ali, "/qorodam"))  # guruhga qayta qo'shilib ishlatildi
    st = await app.db.stats(game.today())
    check(st["groups_active"] == 1 and st["events"].get("group_add") == (2, 2), "Guruhga qaytish yozildi")

    print("\n5) Admin buyrug'i va tugmasi")
    c = await do(msg_update(pchat(admin), admin, "/stat"))
    txt = next((x[2] for x in c if x[0] == "text"), "")
    check("📊 <b>Statistika</b>" in txt and "Jami: <b>3</b>" in txt, "/stat statistikani yubordi")
    check("Oxirgi 7 kun" in txt and len(txt) < 4096, "7 kunlik jadval bor, xabar uzunligi me'yorda")
    c = await do(msg_update(pchat(ali), ali, "/stat"))
    check(not c, "Oddiy foydalanuvchiga /stat javob bermaydi")
    c = await do(cb_update(pchat(ali), ali, "stats"))
    check(any(x[0] == "toast" and "admin" in (x[1] or "") for x in c) and not any(x[0] == "text" for x in c),
          "Oddiy foydalanuvchi tugmani bossa rad etiladi")
    c = await do(cb_update(pchat(admin), admin, "stats"))
    check(any(x[0] == "text" and "Statistika" in x[2] for x in c), "Admin tugmani bosdi → statistika")
    c = await do(cb_update(pchat(admin), admin, "stats:refresh", photo=False))
    check(any(x[0] == "edit_msg" and "Statistika" in x[2] for x in c), "🔄 Yangilash xabarni yangiladi")
    print("     " + "\n     ".join(txt.splitlines()[:12]))

    print("\n6) Mavjud bo'lmagan xabardagi tugma (T3)")
    for data in ("top", "help", "back", "invite", "add"):
        upd = Update(update_id=nxt(), callback_query=CallbackQuery(
            id=str(nxt()), from_user=ali, chat_instance="ci", data=data,
            message=InaccessibleMessage(chat=pchat(ali), message_id=1, date=0)))
        try:
            await dp.feed_update(bot, upd)
            ok = True
        except Exception as e:
            print("     xato:", repr(e))
            ok = False
        session.take()
        check(ok, f"«{data}» tugmasi xatosiz ishladi")
    print("\n6b) Ruxsat berish: /ruxsat")
    ali_named = User(id=ali.id, is_bot=False, first_name="Ali", username="ali_uz")
    await do(msg_update(pchat(ali_named), ali_named, "/start"))
    c = await do(msg_update(pchat(ali), ali, "/ruxsat 5003"))
    check(not c and not await app.db.is_staff(5003), "Oddiy foydalanuvchi ruxsat bera olmaydi")
    c = await do(msg_update(pchat(admin), admin, "/ruxsat @ALI_uz"))
    check(await app.db.is_staff(ali.id), "@username bo'yicha ruxsat berildi (katta-kichik harf farqsiz)")
    check(any(x[0] == "text" and x[1] == ali.id and "ruxsat berildi" in x[2] for x in c), "Ruxsat olgan odamga xabar ketdi")
    c = await do(msg_update(pchat(admin), admin, "/ruxsat 5003"))
    check(await app.db.is_staff(5003), "ID bo'yicha ruxsat berildi")
    c = await do(msg_update(pchat(admin), admin, "/ruxsat @yoq_odam"))
    check(any(x[0] == "text" and "topilmadi" in x[2] for x in c), "Topilmagan odam haqida aytildi")
    c = await do(msg_update(pchat(admin), admin, "/ruxsat"))
    txt = next((x[2] for x in c if x[0] == "text"), "")
    check("@ali_uz" in txt and "5003" in txt, "/ruxsat ro'yxatni ko'rsatdi")
    c = await do(cb_update(pchat(admin), admin, "staff:del:5003", photo=False))
    check(not await app.db.is_staff(5003) and any(x[0] == "edit_msg" for x in c), "❌ tugmasi ruxsatni olib tashladi")
    c = await do(msg_update(pchat(admin), admin, "/ruxsat_ol @ali_uz"))
    check(not await app.db.is_staff(ali.id), "/ruxsat_ol ishladi")
    c = await do(cb_update(pchat(ali), ali, "staff:del:5001", photo=False))
    check(any(x[0] == "toast" and "admin" in (x[1] or "") for x in c), "Oddiy foydalanuvchi ❌ tugmasidan foydalana olmaydi")
    c = await do(cb_update(pchat(admin), admin, "staff"))
    check(any(x[0] == "text" and "Ruxsat berilganlar" in x[2] for x in c), "Statistikadagi 👥 Ruxsatlar tugmasi ishladi")
    await app.db.close()

    if os.environ.get("TEST_DATABASE_URL"):
        print("\n7) (PostgreSQL rejimida eski SQLite bazasi sinovi o'tkazib yuboriladi)")
    print("\n7) Eski bazaga yangi ustun qo'shiladi")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "old.db")
    if os.path.exists(path):
        os.remove(path)
    async with aiosqlite.connect(path) as c:
        await c.execute("CREATE TABLE users (user_id INTEGER PRIMARY KEY, first_name TEXT, username TEXT, "
                        "referred_by INTEGER, created_day TEXT)")
        await c.execute("INSERT INTO users VALUES (1, 'Eski', NULL, NULL, ?)", ((date.today() - timedelta(days=3)).isoformat(),))
        await c.commit()
    old = DB(path)
    await old.open()
    u = await old.get_user(1)
    check(u["last_seen"] == u["created_day"], "last_seen ustuni qo'shildi va to'ldirildi")
    await old.close()
    os.remove(path)

    print("\n8) Tunnel ochilmasa bot to'xtamaydi (T1)")
    import aiogram
    os.environ.update(BOT_TOKEN="123456:TEST", DB_PATH=":memory:", WEBAPP_URL="", TUNNEL="cloudflare",
                      NGROK_AUTHTOKEN="", ADMIN_IDS="5001", RENDER_EXTERNAL_URL="", WEBHOOK="", DATABASE_URL="")

    def broken(port):
        raise OSError("SSL: CERTIFICATE_VERIFY_FAILED")

    started = {}

    async def fake_polling(self, *bots, **kw):
        started["yes"] = True

    orig = (app.start_cloudflare, app.Bot, aiogram.Dispatcher.start_polling)
    app.start_cloudflare = broken
    app.Bot = lambda token, default=None: Bot(token, session=Fake(), default=default)
    app.Dispatcher.start_polling = fake_polling
    app.router._parent_router = None  # yuqoridagi sinov Dispatcher'idan ajratamiz
    try:
        await app.main()
        ok = True
    except BaseException as e:
        print("     xato:", repr(e))
        ok = False
    finally:
        app.start_cloudflare, app.Bot, aiogram.Dispatcher.start_polling = orig
    check(ok and started.get("yes") and app.WEBAPP_URL == "", "Bot Mini App'siz ishga tushdi")

    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    return failed


if __name__ == "__main__":
    sys.exit(1 if asyncio.run(main()) else 0)
