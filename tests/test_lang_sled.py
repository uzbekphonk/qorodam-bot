"""Uch til, til tanlash, chana poygasi va donatning o'z summasi (Telegram'siz).

Ishga tushirish:  python tests/test_lang_sled.py
Skrinshotlar (playwright bo'lsa): tests/output/til_*.png, chana_*.png
"""
import asyncio
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Chat, User
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

import bot as app
import game

game.SNOW_MESSAGES = True
import texts
import webapi
from tests.simulate import FakeTelegram, cb_update, feed, fresh_db, msg_update
from tests.test_miniapp import OUT, TOKEN, FakeTG, sign

passed = failed = 0


def check(cond, title):
    global passed, failed
    passed += bool(cond)
    failed += not cond
    print(f"  {'✅' if cond else '❌'} {title}")


async def bot_part():
    session = FakeTelegram()
    bot = Bot(TOKEN, session=session, default=DefaultBotProperties(parse_mode="HTML"))
    app.db = await fresh_db()
    app.LANG_CACHE.clear()
    app.BOT_USERNAME = "QorOdamTestBot"
    app.WEBAPP_URL = ""
    os.environ["ADMIN_IDS"] = "9001"
    dp = Dispatcher()
    dp.include_router(app.router)
    ali = User(id=9002, is_bot=False, first_name="Ali", language_code="ru")
    ivan = User(id=9003, is_bot=False, first_name="Ivan", language_code="en")
    pc = lambda u: Chat(id=u.id, type="private")

    async def raw(u):
        await dp.feed_update(bot, u)
        return session.take()

    print("\n1) Birinchi /start — til tanlash")
    c = await raw(msg_update(pc(ali), ali, "/start"))
    pick = next((x for x in c if x[0] == "text"), None)
    check(pick and "Выберите язык" in pick[2] and "Choose" in pick[2] and "Tilni" in pick[2], "Uch tilda «tilni tanlang» chiqdi")
    check(pick and len(pick[3]) == 3 and all(x.startswith("lang0:") for x in pick[3]), "3 ta til tugmasi")
    check(not any(x[0] == "photo" for x in c), "Til tanlanmaguncha karta yuborilmaydi")
    c = await raw(cb_update(pc(ali), ali, next(x for x in pick[3] if x.endswith(":ru")), photo=False))
    check(any(x[0] == "edit_msg" and "русский" in x[2] for x in c), "«Язык: русский» deb javob berdi")
    ph = next((x for x in c if x[0] == "photo"), None)
    check(ph and "Снеговик Ali" in ph[2] and "кг" in ph[2], "Karta ruscha: «Снеговик Ali … кг»")
    check(await app.db.get_lang(ali.id) == "ru", "Til bazaga yozildi")
    c = await raw(msg_update(pc(ali), ali, "/yordam"))
    check(any(x[0] == "text" and "Как играть" in x[2] for x in c), "/yordam ruscha")
    c = await raw(msg_update(pc(ali), ali, "/qor"))
    check(any("снега добавлено" in (x[2] or "") or "Золотой" in (x[2] or "") or "Подарок" in (x[2] or "") for x in c),
          "Qor qo'shish xabari ruscha")

    print("\n2) Taklif havolasi til tanlashdan keyin ham ishlaydi")
    before = (await app.db.snowman(ali.id))["kg"]
    c = await raw(msg_update(pc(ivan), ivan, f"/start ref_{ali.id}"))
    pick = next(x for x in c if x[0] == "text")
    check(all(f":1:ref_{ali.id}:" in x for x in pick[3]), "Havola tugma ichida saqlandi (bot qayta ishga tushsa ham yo'qolmaydi)")
    c = await raw(cb_update(pc(ivan), ivan, next(x for x in pick[3] if x.endswith(":en")), photo=False))
    check((await app.db.snowman(ali.id))["kg"] == before + game.REFERRAL_BONUS, "Taklif qilgan Aliga +20 kg")
    note = next((x for x in c if x[0] == "text" and x[1] == ali.id), None)
    check(note and "присоединился" in note[2], "Aliga xabar o'z tilida (ruscha) bordi")
    check(any(x[0] == "text" and x[1] == ivan.id and "invite" in x[2] for x in c), "Ivanga sovg'a xabari inglizcha")
    check(any(x[0] == "photo" and x[1] == ivan.id and "Ivan's snowman" in x[2] for x in c), "Ivan kartasi inglizcha")
    kg_after = (await app.db.snowman(ali.id))["kg"]
    await raw(cb_update(pc(ivan), ivan, next(x for x in pick[3] if x.endswith(":en")), photo=False))
    check((await app.db.snowman(ali.id))["kg"] == kg_after, "Til tugmasi qayta bosilsa bonus takrorlanmaydi")

    print("\n3) /til — tilni almashtirish")
    c = await raw(msg_update(pc(ivan), ivan, "/til"))
    t3 = next(x for x in c if x[0] == "text")
    check([x.split(":")[0] for x in t3[3]] == ["lang"] * 3, "/til tugmalari chiqdi")
    c = await raw(cb_update(pc(ivan), ivan, "lang:uz", photo=False))
    check(any(x[0] == "photo" and "Ivanning qor odami" in x[2] for x in c), "O'zbekchaga o'tdi")
    check(app.LANG_CACHE.get(ivan.id) == "uz", "Til xotirada yangilandi")

    print("\n4) Eslatma va post o'z tilida")
    sent = await app.remind_once(bot, now=time.time() + game.COOLDOWN + 60)   # /qor dan 2 soat o'tdi
    rem = [x for x in session.take() if x[0] == "text" and x[1] == ali.id]
    check(sent >= 1 and rem and "Пора добавить снег" in rem[0][2], "Eslatma ruscha")
    p_uz = app.post_parts("10tonna", "uz")
    p_ru = app.post_parts("10tonna", "ru")
    check(p_uz[1] == p_ru[1], "Ruscha matni yo'q post o'zbekcha ketadi")
    check(p_ru[2] is None or "Играть" in str(p_ru[2]), "Post tugmasi foydalanuvchi tilida")

    print("\n5) Donat: kamida 5 ⭐ va o'z summasi")
    c = await raw(msg_update(pc(ali), ali, "/donat"))
    kb = next(x for x in c if x[0] == "text")[3]
    check("don:5" in kb and "don:custom" in kb, "5 ⭐ va «Другая сумма» tugmalari")
    c = await raw(cb_update(pc(ali), ali, "don:custom", photo=False))
    check(any(x[0] == "text" and "Сколько" in x[2] for x in c), "Summa so'raldi (ruscha)")
    c = await raw(msg_update(pc(ali), ali, "3"))
    check(not any(x[0] == "invoice" for x in c) and any("от 5" in (x[2] or "") for x in c), "3 ⭐ rad etildi (kamida 5)")
    c = await raw(msg_update(pc(ali), ali, "77"))
    check(("invoice", ali.id, "donate:77", "XTR", 77) in c, "77 ⭐ invoice yuborildi")
    c = await raw(msg_update(pc(ali), ali, "88"))
    check(not any(x[0] == "invoice" for x in c), "Invoice'dan keyin oddiy xabarlar donat deb olinmaydi")
    c = await raw(msg_update(pc(ali), ali, "/donat 4"))
    check(not any(x[0] == "invoice" for x in c), "/donat 4 rad etildi")
    c = await raw(msg_update(pc(ali), ali, "/donat 5"))
    check(("invoice", ali.id, "donate:5", "XTR", 5) in c, "/donat 5 qabul qilindi")
    await app.db.close()


async def api_part():
    print("\n6) Mini App API: til va chana poygasi")
    bot = Bot(TOKEN, session=FakeTG())
    db = await fresh_db()
    api = webapi.Api(bot, db, TOKEN, lambda: "QorOdamTestBot")
    client = TestClient(TestServer(webapi.make_app(api)))
    await client.start_server()
    u = {"id": 5001, "first_name": "Olya", "language_code": "ru"}
    init = sign(u)
    try:
        st = await (await client.post("/api/state", json={"initData": init})).json()
        check(st["lang"] == "ru" and st["stageName"] == "Снежный комок", "Telegram tili ruscha — Mini App ruscha")
        check(st["title"] == "Снеговик Olya", "Sarlavha ruscha")
        check(st["sled"]["left"] == game.SLED_DAILY_REWARDS and st["sled"]["best"] == 0, "Chana: 3 ta mukofotli poyga")
        r = await client.post("/api/lang", json={"initData": init, "lang": "en"})
        check(r.status == 200 and await db.get_lang(5001) == "en", "/api/lang tilni saqladi")
        st = await (await client.post("/api/state", json={"initData": init})).json()
        check(st["lang"] == "en" and st["title"] == "Olya's snowman", "Endi inglizcha")
        r = await client.post("/api/lang", json={"initData": init, "lang": "de"})
        check(r.status == 400, "Noma'lum til rad etildi")
        r = await (await client.post("/api/sled/start", json={"initData": init})).json()
        check(r["run"] > 0, "Poyga boshlandi")
        res = await (await client.post("/api/sled/finish", json={"initData": init, "run": r["run"], "score": 9999, "snow": 999})).json()
        check(res["score"] <= 10 and res["kg"] == 0, "Bir zumda 9999 m — qabul qilinmadi (yolg'on natija)")
        again = await client.post("/api/sled/finish", json={"initData": init, "run": r["run"], "score": 10, "snow": 0})
        check(again.status == 409, "Bitta poygani ikki marta yakunlab bo'lmaydi")
    finally:
        await client.close()
    # vaqtni boshqarib, to'g'ridan-to'g'ri baza orqali
    day, t0 = game.today(), time.time()
    base = (await db.snowman(5001))["kg"]
    got = []
    for i in range(4):
        run = await db.sled_start(5001, day, t0)
        got.append(await db.sled_finish(run, 5001, 600, 40, day, t0 + 40))
    check(got[0]["kg"] == game.sled_kg(600, 40) and 0 < got[0]["kg"] <= game.SLED_MAX_KG, f"600 m, 40 qor → +{got[0]['kg']} kg")
    check([g["kg"] > 0 for g in got] == [True, True, True, False], "Kuniga faqat 3 ta poyga kg beradi")
    check(got[3]["left"] == 0, "4-poygadan keyin 0 ta qoldi")
    check((await db.snowman(5001))["kg"] == base + 3 * got[0]["kg"], "Kg qor odamga qo'shildi")
    run = await db.sled_start(5001, day, t0)
    r = await db.sled_finish(run, 5001, 30, 2, day, t0 + 5)
    check(r["kg"] == 0, "50 m dan qisqa poyga kg bermaydi")
    run = await db.sled_start(5001, day, t0)
    r = await db.sled_finish(run, 5001, 2000, 1000, day, t0 + 20)
    check(r["score"] <= 20 * game.SLED_MAX_SPEED + 5 and r["snow"] <= r["score"] // game.SLED_MIN_GAP + 1,
          "Masofa vaqtga, qor masofaga qarab cheklanadi")
    info = await db.sled_info(5001, day)
    for _ in range(info["plays"]):
        run = await db.sled_start(5001, day, t0)
        await db.sled_finish(run, 5001, 100, 3, day, t0 + 30)
    check(await db.sled_start(5001, day, t0) is None and (await db.sled_info(5001, day))["plays"] == 0,
          f"Kuniga {game.SLED_DAILY_PLAYS} ta poygadan ortiq o'ynab bo'lmaydi")
    top = await db.sled_top()
    check(top and top[0]["user_id"] == 5001 and top[0]["best"] >= 600, "Rekordlar ro'yxati")
    st = await db.stats(day)
    check(st["sled_today"] >= 6 and st["lang_en"] == 1, "Statistikada chana va tillar")
    await db.close()


async def screenshots():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("\n(playwright yo'q — skrinshotlar o'tkazib yuborildi)")
        return
    print("\n7) Ekran: 3 til va chana poygasi")
    bot = Bot(TOKEN, session=FakeTG())
    db = await fresh_db()
    api = webapi.Api(bot, db, TOKEN, lambda: "QorOdamTestBot")
    runner = web.AppRunner(webapi.make_app(api))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 8766).start()
    users = {"uz": {"id": 6001, "first_name": "Aziza"}, "ru": {"id": 6002, "first_name": "Olya", "language_code": "ru"},
             "en": {"id": 6003, "first_name": "Jack", "language_code": "en"}}
    for i, u in enumerate(users.values()):
        await db.upsert_user(u["id"], u["first_name"], None, game.today())
        await db.get_snowman(u["id"], texts.texts_uz.private_title(u["first_name"]), False, game.today())
        await db.add_bonus(u["id"], 40 + 120 * i)
    async with async_playwright() as pw:
        br = await pw.chromium.launch()

        async def page_for(user, path="/"):
            ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            await ctx.add_init_script(f"""window.Telegram = {{ WebApp: {{
                initData: {json.dumps(sign(user))}, initDataUnsafe: {{ user: {json.dumps(user)} }},
                ready(){{}}, expand(){{}}, setHeaderColor(){{}}, setBackgroundColor(){{}}, disableVerticalSwipes(){{}},
                HapticFeedback: {{ impactOccurred(){{}}, notificationOccurred(){{}}, selectionChanged(){{}} }},
                openTelegramLink(u){{ window.__opened = u; }}, showAlert(t){{ window.__alert = t; }} }} }};""")
            await ctx.route("**/telegram.org/**", lambda r: r.abort())
            await ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8766" + path)
            await pg.wait_for_selector("#loading", state="hidden", timeout=8000)
            await pg.wait_for_timeout(500)
            return pg, errs

        expect = {"uz": ("Qor qoʻshish", "Chana"), "ru": ("Добавить снег", "Санки"), "en": ("Add snow", "Sled")}
        for lang, u in users.items():
            pg, errs = await page_for(u)
            add, sled = expect[lang]
            check(add in await pg.text_content("#add") and sled in await pg.text_content("#sledBtn"), f"Bosh ekran: {lang}")
            await pg.screenshot(path=os.path.join(OUT, f"til_{lang}.png"))
            check(not errs, f"JS xatosi yo'q ({lang}) {errs[:1]}")
        # rus tilida qoidalar: til tugmalari, keyin inglizchaga o'tkazish
        pg, errs = await page_for(users["ru"])
        await pg.click("[data-open=rules]")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=os.path.join(OUT, "til_qoidalar_ru.png"))
        await pg.click("[data-lang=en]")
        await pg.wait_for_timeout(900)
        check("How to play" in await pg.text_content("#d-rules") and await db.get_lang(6002) == "en", "Mini App'da til almashtirildi")
        await pg.click("#d-rules [data-close]")
        await pg.wait_for_timeout(400)
        await pg.click("[data-open=donate]")
        await pg.wait_for_timeout(400)
        await pg.fill("#donIn", "3")
        await pg.click("#donGo")
        check("5" in await pg.text_content("#donNote"), "Mini App: 3 ⭐ — «kamida 5» deb ogohlantirdi")
        await pg.screenshot(path=os.path.join(OUT, "donat_en.png"))
        # chana poygasi (o'zbekcha)
        pg, errs = await page_for(users["uz"], "/?open=sled")
        await pg.wait_for_timeout(500)
        check(await pg.is_visible("#sled.on") and "Chana poygasi" in await pg.text_content("#sPanel"), "?open=sled — chana oynasi ochildi")
        await pg.screenshot(path=os.path.join(OUT, "chana_1_boshlash.png"))
        await pg.click("#sGo")
        await pg.wait_for_timeout(1200)
        await pg.screenshot(path=os.path.join(OUT, "chana_2_sanoq.png"))
        # o'yin: to'siqlardan qochadigan "avtopilot" — eng yaqin to'siqdan uzoqlashadi
        await pg.wait_for_timeout(2200)
        await pg.evaluate("""() => { window.__auto = setInterval(() => {
            const cv = document.getElementById('sledCv'); const r = cv.getBoundingClientRect();
            const x = r.width * (0.3 + 0.4 * (0.5 + 0.5 * Math.sin(Date.now() / 700)));
            cv.dispatchEvent(new MouseEvent('mousemove', { clientX: x, clientY: 600, buttons: 1, bubbles: true })); }, 50); }""")
        await pg.wait_for_timeout(3500)
        await pg.screenshot(path=os.path.join(OUT, "chana_3_poyga.png"))
        dist = int((await pg.text_content("#sDist")).split()[0])
        check(dist > 20, f"Chana yuryapti: {dist} m")
        # oxirigacha (to'qnashguncha) kutamiz
        for _ in range(90):
            if await pg.is_visible("#sPanel"):
                break
            await pg.wait_for_timeout(1000)
        await pg.wait_for_timeout(800)
        panel = await pg.text_content("#sPanel")
        check("Yana poyga" in panel and " m" in panel, "Poyga tugadi — natija oynasi")
        await pg.screenshot(path=os.path.join(OUT, "chana_4_natija.png"))
        info = await db.sled_info(6001, game.today())
        check(info["best"] > 0, f"Natija serverga yozildi: rekord {info['best']} m")
        await pg.click("#sTopB")
        await pg.wait_for_timeout(700)
        check("Aziza" in await pg.text_content("#sPanel"), "Rekordlar ro'yxatida o'yinchi bor")
        await pg.screenshot(path=os.path.join(OUT, "chana_5_rekordlar.png"))
        check(not errs, f"Chana: JS xatosi yo'q {errs[:1]}")
        await br.close()
    await runner.cleanup()
    await db.close()


async def main():
    await bot_part()
    await api_part()
    await screenshots()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    os._exit(1 if failed else 0)


asyncio.run(main())
