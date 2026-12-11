"""Telegram Stars donatini sinash (Telegram'siz): python tests/test_donate.py"""
import asyncio
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Chat, Message, PreCheckoutQuery, SuccessfulPayment, Update, User
from aiohttp.test_utils import TestClient, TestServer

import bot as app
import game
import webapi
from tests.simulate import FakeTelegram, cb_update, fresh_db, msg_update, nxt
from tests.test_miniapp import TOKEN, sign

passed = failed = 0


def check(cond, title):
    global passed, failed
    passed += bool(cond); failed += not cond
    print(f"  {'✅' if cond else '❌'} {title}")


def paid_update(user, stars, charge):
    return Update(update_id=nxt(), message=Message(
        message_id=nxt(), date=datetime.now(), chat=Chat(id=user.id, type="private"), from_user=user,
        successful_payment=SuccessfulPayment(currency="XTR", total_amount=stars, invoice_payload=f"donate:{stars}",
                                             telegram_payment_charge_id=charge, provider_payment_charge_id="")))


def pre_update(user, stars, currency="XTR", payload=None):
    return Update(update_id=nxt(), pre_checkout_query=PreCheckoutQuery(
        id=str(nxt()), from_user=user, currency=currency, total_amount=stars,
        invoice_payload=payload or f"donate:{stars}"))


async def main():
    session = FakeTelegram()
    bot = Bot(TOKEN, session=session, default=DefaultBotProperties(parse_mode="HTML"))
    app.db = await fresh_db()
    app.BOT_USERNAME = "QorOdamTestBot"
    app.WEBAPP_URL = ""
    os.environ["ADMIN_IDS"] = "8001"
    dp = Dispatcher(); dp.include_router(app.router)
    admin = User(id=8001, is_bot=False, first_name="Admin")
    ali = User(id=8002, is_bot=False, first_name="Ali", username="ali")
    pc = lambda u: Chat(id=u.id, type="private")

    async def do(u):
        await dp.feed_update(bot, u)
        return session.take()

    for u in (admin, ali):
        await do(msg_update(pc(u), u, "/start"))
    kg = lambda: app.db.snowman(ali.id)

    print("\n1) /donat menyusi va invoice")
    check("donate" in str(app.keyboard(False, ali.id).inline_keyboard), "Shaxsiy kartada «Donat» tugmasi bor")
    check("donate" not in str(app.keyboard(True, -100).inline_keyboard), "Guruh kartasida yo'q")
    c = await do(msg_update(pc(ali), ali, "/donat"))
    t = next((x for x in c if x[0] == "text"), None)
    check(t and all(f"don:{n}" in t[3] for n in game.DONATE_AMOUNTS), "Summa tugmalari chiqdi")
    c = await do(cb_update(pc(ali), ali, "don:50"))
    check(("invoice", ali.id, "donate:50", "XTR", 50) in c, "50 ⭐ invoice yuborildi (XTR)")
    c = await do(msg_update(pc(ali), ali, "/donat 77"))
    check(("invoice", ali.id, "donate:77", "XTR", 77) in c, "/donat 77 — o'z summasi")
    c = await do(msg_update(pc(ali), ali, "/donat abc"))
    check(not any(x[0] == "invoice" for x in c), "Noto'g'ri summa rad etildi")
    c = await do(cb_update(pc(ali), ali, "don:7"))
    check(not any(x[0] == "invoice" for x in c), "Ro'yxatda yo'q tugma summasi rad etildi")
    g = Chat(id=-1001, type="supergroup", title="G")
    c = await do(msg_update(g, ali, "/donat"))
    check(not any(x[0] == "invoice" for x in c), "Guruhda invoice chiqmaydi, shaxsiyga yo'naltiradi")

    print("\n2) To'lov")
    c = await do(pre_update(ali, 50))
    check(("precheckout", True, None) in c, "Pre-checkout tasdiqlandi")
    c = await do(pre_update(ali, 50, payload="boshqa"))
    check(any(x[0] == "precheckout" and x[1] is False for x in c), "Notanish payload rad etildi")
    before = (await kg())["kg"]
    c = await do(paid_update(ali, 50, "ch_1"))
    check((await kg())["kg"] == before + 50, "1 ⭐ = 1 kg: +50 kg qo'shildi")
    check(any(x[0] == "text" and x[1] == ali.id and "rahmat" in x[2].lower() for x in c), "Foydalanuvchiga rahmat xabari")
    adm = next((x for x in c if x[0] == "text" and x[1] == admin.id), None)
    check(adm and "50 ⭐" in adm[2] and "/refund 8002 ch_1" in adm[2], "Adminga xabar va /refund buyrug'i")
    c = await do(paid_update(ali, 50, "ch_1"))
    check((await kg())["kg"] == before + 50 and not c, "Bir xil to'lov ikki marta hisoblanmaydi")

    print("\n3) Statistika va qaytarish")
    st = await app.db.stats(game.today())
    check(st["don_stars"] == 50 and st["don_count"] == 1 and st["don_users"] == 1, "Statistikada 50 ⭐")
    c = await do(msg_update(pc(admin), admin, "/stat"))
    check(any(x[0] == "text" and "Donatlar" in x[2] for x in c), "/stat da donat bo'limi")
    c = await do(msg_update(pc(ali), ali, "/refund 8002 ch_1"))
    check(not any(x[0] == "refund" for x in c), "Oddiy foydalanuvchi qaytara olmaydi")
    c = await do(msg_update(pc(admin), admin, "/refund 8002 ch_1"))
    check(("refund", ali.id, "ch_1") in c and (await kg())["kg"] == before, "Admin qaytardi, 50 kg olib tashlandi")
    c = await do(msg_update(pc(admin), admin, "/refund 8002 ch_1"))
    check(not any(x[0] == "refund" for x in c), "Ikkinchi marta qaytarilmaydi")
    st = await app.db.stats(game.today())
    check(st["don_stars"] == 0, "Qaytarilgan donat statistikadan chiqdi")
    c = await do(msg_update(pc(ali), ali, "/paysupport"))
    check(any(x[0] == "text" and "yordam" in x[2] for x in c), "/paysupport javob beradi")

    print("\n4) Mini App")
    api = webapi.Api(bot, app.db, TOKEN, lambda: "QorOdamTestBot", lambda: "")
    client = TestClient(TestServer(webapi.make_app(api)))
    await client.start_server()
    try:
        r = await client.post("/api/donate", json={"initData": sign({"id": ali.id, "first_name": "Ali"}), "stars": 100})
        j = await r.json()
        check(r.status == 200 and j["link"].endswith("_100"), "Mini App invoice havolasini oldi")
        r = await client.post("/api/donate", json={"initData": sign({"id": ali.id, "first_name": "Ali"}), "stars": 3})
        check(r.status == 400, "Noto'g'ri summa — 400")
    finally:
        await client.close()
    html = open(os.path.join(webapi.WEB_DIR, "index.html"), encoding="utf-8").read()
    check('data-open="donate"' in html and "openInvoice" in html, "Mini App'da ⭐ tugmasi va to'lov oynasi")
    await app.db.close()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    os._exit(1 if failed else 0)


asyncio.run(main())
