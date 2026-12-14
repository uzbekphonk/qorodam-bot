"""Yangi yil: kunlik sovg'a qutisi, bezaklar va Mini App ko'rinishi (Telegram'siz).

Ishga tushirish:  python tests/test_newyear.py
Skrinshotlar (playwright bo'lsa): tests/output/ny_*.png
"""
import asyncio
import json
import os
import random
import sys
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiogram import Bot
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

import game
import texts
import webapi
from tests.simulate import fresh_db
from tests.test_miniapp import OUT, TOKEN, FakeTG, sign

passed = failed = 0
DEC = date(2026, 12, 14)


def check(cond, title):
    global passed, failed
    passed += bool(cond)
    failed += not cond
    print(f"  {'✅' if cond else '❌'} {title}")


async def logic():
    print("\n1) Mavsum va sovg'a")
    check(game.gift_season(date(2026, 12, 1)) and game.gift_season(date(2026, 12, 31)), "Sovg'a 1–31 dekabr")
    check(not game.gift_season(date(2027, 1, 1)) and not game.gift_season(date(2026, 11, 30)), "Yanvar va noyabrda yo'q")
    check(game.newyear_info(DEC) == 18 and game.newyear_info(date(2026, 12, 31)) == 1, "Yangi yilgacha kunlar to'g'ri")
    check(game.newyear_info(date(2027, 1, 5)) == 0 and game.newyear_info(date(2027, 1, 20)) is None, "Bezaklar 14-yanvargacha")
    rng = random.Random(1)
    kinds = [game.roll_gift(rng) for _ in range(2000)]
    check(all((k == "chance" and a == 1) or (k in ("kg", "big") and 5 <= a <= 30) for k, a in kinds), "Sovg'a qiymatlari chegarada")
    share = sum(k == "chance" for k, _ in kinds) / len(kinds)
    check(.10 < share < .20, f"Qo'shimcha imkoniyat ~15% ({share:.0%})")

    db = await fresh_db()
    await db.upsert_user(7001, "Laylo", None, DEC)
    await db.get_snowman(7001, texts.texts_uz.private_title("Laylo"), False, DEC)
    before = (await db.snowman(7001))["kg"]
    r = await db.open_gift(7001, DEC, random.Random(5))
    check(r is not None and r["kind"] in ("kg", "big", "chance"), f"Sovg'a ochildi: {r}")
    if r["kind"] == "chance":
        check(await db.chances(7001) == 1, "+1 imkoniyat qo'shildi")
    else:
        check((await db.snowman(7001))["kg"] == before + r["amount"], f"+{r['amount']} kg qo'shildi")
    check(await db.open_gift(7001, DEC) is None, "Bir kunda ikkinchi marta ochilmaydi")
    g = await db.gift_opened(7001, DEC)
    check(g and g["amount"] == r["amount"], "Ochilgan sovg'a eslab qolinadi")
    r2 = await db.open_gift(7001, date(2026, 12, 15), random.Random(9))
    check(r2 is not None, "Ertasiga yangi quti")
    # majburan "chance" chiqaramiz
    with mock.patch.object(game, "roll_gift", lambda rng=None: ("chance", 1)):
        c0 = await db.chances(7001)
        await db.open_gift(7001, date(2026, 12, 16))
        check(await db.chances(7001) == c0 + 1, "«Qo'shimcha imkoniyat» sovg'asi ishlaydi")
    st = await db.stats(date(2026, 12, 16))
    check(st["gifts_today"] == 1, "Statistikada bugungi sovg'alar")
    await db.close()


async def api():
    print("\n2) Mini App API")
    bot = Bot(TOKEN, session=FakeTG())
    db = await fresh_db()
    a = webapi.Api(bot, db, TOKEN, lambda: "QorOdamTestBot")
    client = TestClient(TestServer(webapi.make_app(a)))
    await client.start_server()
    init = sign({"id": 7101, "first_name": "Bobur"})
    try:
        with mock.patch.object(game, "today", lambda: DEC):
            st = await (await client.post("/api/state", json={"initData": init})).json()
            check(st["newYear"] == 18 and st["gift"] == {"opened": None, "daysLeft": 17}, "Holatda sanoq va sovg'a qutisi")
            r = await (await client.post("/api/gift", json={"initData": init})).json()
            check(r["ok"] and r["gift"]["amount"] >= 1 and r["state"]["gift"]["opened"]["amount"] == r["gift"]["amount"],
                  f"Quti ochildi: {r['gift']}")
            r = await (await client.post("/api/gift", json={"initData": init})).json()
            check(not r["ok"] and r["reason"] == "already", "Ikkinchi marta: «allaqachon»")
        with mock.patch.object(game, "today", lambda: date(2027, 2, 2)):
            st = await (await client.post("/api/state", json={"initData": init})).json()
            check(st["newYear"] is None and st["gift"] is None, "Fevralda bezak ham, sovg'a ham yo'q")
            r = await client.post("/api/gift", json={"initData": init})
            check(r.status == 400, "Mavsumdan tashqari quti ochilmaydi")
    finally:
        await client.close()
        await db.close()


async def screenshots():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("\n(playwright yo'q — skrinshotlar o'tkazib yuborildi)")
        return
    print("\n3) Ekran")
    bot = Bot(TOKEN, session=FakeTG())
    db = await fresh_db()
    a = webapi.Api(bot, db, TOKEN, lambda: "QorOdamTestBot")
    runner = web.AppRunner(webapi.make_app(a))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 8767).start()
    users = [({"id": 7201, "first_name": "Aziza"}, 60), ({"id": 7202, "first_name": "Olya", "language_code": "ru"}, 160)]
    for u, kg in users:
        await db.upsert_user(u["id"], u["first_name"], None, DEC)
        await db.get_snowman(u["id"], texts.texts_uz.private_title(u["first_name"]), False, DEC)
        await db.add_bonus(u["id"], kg)
    with mock.patch.object(game, "today", lambda: DEC):
        async with async_playwright() as pw:
            br = await pw.chromium.launch()
            for (u, _), name in zip(users, ("uz", "ru")):
                ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
                await ctx.add_init_script(f"""window.Telegram = {{ WebApp: {{
                    initData: {json.dumps(sign(u))}, initDataUnsafe: {{ user: {json.dumps(u)} }},
                    ready(){{}}, expand(){{}}, setHeaderColor(){{}}, setBackgroundColor(){{}}, disableVerticalSwipes(){{}},
                    HapticFeedback: {{ impactOccurred(){{}}, notificationOccurred(){{}}, selectionChanged(){{}} }},
                    openTelegramLink(u){{}}, showAlert(t){{}} }} }};""")
                await ctx.route("**/telegram.org/**", lambda r: r.abort())
                await ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
                pg = await ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                await pg.goto("http://127.0.0.1:8767/")
                await pg.wait_for_selector("#loading", state="hidden", timeout=8000)
                await pg.wait_for_timeout(700)
                check(await pg.is_visible("#gift") and await pg.is_visible("#ny") and await pg.is_visible("#garland"),
                      f"Sovg'a kartasi, sanoq va gulchambar ko'rinadi ({name})")
                await pg.screenshot(path=os.path.join(OUT, f"ny_bosh_{name}.png"))
                await pg.click("#gift")
                await pg.wait_for_timeout(1600)
                check(await pg.is_visible("#pop.on"), f"Sovg'a ochildi — tabrik oynasi ({name})")
                await pg.screenshot(path=os.path.join(OUT, f"ny_sovga_{name}.png"))
                await pg.click("#popOk")
                await pg.wait_for_timeout(400)
                check("done" in (await pg.get_attribute("#gift", "class")), f"Karta «olindi» holatiga o'tdi ({name})")
                await pg.screenshot(path=os.path.join(OUT, f"ny_olindi_{name}.png"))
                if name == "uz":
                    await pg.click("#sledBtn")
                    await pg.wait_for_timeout(300)
                    await pg.click("#sGo")
                    await pg.wait_for_timeout(5200)
                    await pg.screenshot(path=os.path.join(OUT, "ny_chana.png"))
                    # qor parchalari to'siqlardan keyin chiziladi (eng ustida)
                    src = open(os.path.join(webapi.WEB_DIR, "index.html"), encoding="utf-8").read()
                    body = src[src.index("function sledDraw"):src.index("function sledStep")]
                    check(0 < body.index("for (const o of solid)") < body.rindex("flake(o.x"),
                          "Chana: qor parchalari archalardan keyin chiziladi")
                check(not errs, f"JS xatosi yo'q ({name}) {errs[:1]}")
                await ctx.close()
            await br.close()
    await runner.cleanup()
    await db.close()


async def main():
    await logic()
    await api()
    await screenshots()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    os._exit(1 if failed else 0)


asyncio.run(main())
