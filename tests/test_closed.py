"""O'yin yopiq holati.  python tests/test_closed.py  (TEST_DATABASE_URL bo'lsa Postgres'da)"""
import asyncio, json, os, sys
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["ADMIN_IDS"] = "9001"
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Chat, User
from aiohttp import web, ClientSession
import bot as app, game, webapi
from tests.simulate import FakeTelegram, cb_update, feed, fresh_db, msg_update
from tests.test_miniapp import OUT, TOKEN, FakeTG, sign
failed = n = 0
def check(c, t):
    global failed, n
    n += 1; failed += not c; print(f"  {'✅' if c else '❌'} {t}")

async def main():
    s = FakeTelegram(); bot = Bot("1:a", session=s, default=DefaultBotProperties(parse_mode="HTML"))
    db = app.db = await fresh_db(); app.LANG_CACHE.clear(); app.BOT_USERNAME, app.WEBAPP_URL = "B", "https://x.example"
    dp = Dispatcher(); dp.include_router(app.router)
    day = game.today()
    for uid, lg in ((9001, "uz"), (9002, "uz"), (9003, "ru"), (9004, "en")):
        await db.upsert_user(uid, "Ali", None, day); await db.set_lang(uid, lg)
        await db.get_snowman(uid, "Alining qor odami", False, day); await db.add_bonus(uid, 947)
    game.CLOSED = True
    async def msg(uid, text, chat=None):
        s.take(); c = chat or Chat(id=uid, type="private")
        await dp.feed_update(bot, msg_update(c, User(id=uid, is_bot=False, first_name="Ali"), text)); return s.take()
    async def press(uid, data):
        s.take(); await dp.feed_update(bot, cb_update(Chat(id=uid, type="private"), User(id=uid, is_bot=False, first_name="Ali"), data)); return s.take()
    for uid, w in ((9002, "rahmat"), (9003, "Спасибо"), (9004, "Thank you")):
        r = await msg(uid, "/start"); check(len(r) == 1 and w in r[0][2] and "2027" in r[0][2], f"/start → xayrlashuv ({w})")
    for t in ("/qor", "/donat", "/reyting", "salom", "/start ref_9002"):
        r = await msg(9002, t); check(len(r) == 1 and "2027-dekabr" in r[0][2], f"{t} → xayrlashuv")
    r = await msg(9555, "/start ref_9002"); check(len(r) == 1 and 9555 in await db.all_user_ids(), "Yangi odam ham ko'radi va ro'yxatda qoladi")
    for d in ("add", "don:50", "top", "bonus"):
        r = await press(9002, d); check("2027" in str(r), f"Eski «{d}» tugmasi → ogohlantirish")
    check((await db.snowman(9002))["kg"] == 947, "Kg o'zgarmadi")
    g = Chat(id=-100, type="supergroup", title="Sinf")
    check("2027" in str(await msg(9002, "/qorodam@B", g)), "Guruhda buyruqqa javob")
    check(not await msg(9002, "salom", g) and not await msg(9002, "/start@BoshqaBot", g), "Guruhda oddiy gapga aralashmaydi")
    check("Statistika" in str(await msg(9001, "/stat")), "Admin /stat ishlaydi")
    check("2027" not in str(await msg(9001, "/post")), "Admin /post ishlaydi")
    r = await press(9003, "lang:en"); check("See you again" in str(r), "Til almashtirilsa xayrlashuv shu tilda")
    await app.melt_once(bot, day + timedelta(days=5))
    check((await db.snowman(9002))["kg"] == 947 and not s.take(), "Qor erimaydi, xabar yo'q")
    check(not await db.run_melt(day + timedelta(days=5)) and (await db.snowman(9002))["kg"] == 947, "Qayta ochilganda yopiq kunlar uchun erimaydi")
    s.take(); await app.setup_commands(bot); check(True, "Menyu va tavsif o'rnatildi")

    a = webapi.Api(Bot(TOKEN, session=FakeTG()), db, TOKEN, lambda: "B")
    rn = web.AppRunner(webapi.make_app(a)); await rn.setup(); await web.TCPSite(rn, "127.0.0.1", 8772).start()
    u = {"id": 9002, "first_name": "Ali"}
    async with ClientSession() as c:
        for p in ("add", "gift", "sled/start", "donate", "quiz/create", "top"):
            async with c.post(f"http://127.0.0.1:8772/api/{p}", json={"initData": sign(u)}) as r: check(r.status == 410, f"/api/{p} yopiq")
        async with c.post("http://127.0.0.1:8772/api/state", json={"initData": "x"}) as r: check(r.status == 200 and (await r.json())["closed"], "Brauzerdan kirsa ham yozuv chiqadi")
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        for uid, lg, w, h in ((9002, "uz", 390, 700), (9004, "en", 360, 560), (9555, "ru", 390, 844)):
            if lg == "ru": await db.set_lang(uid, "ru")
            u = {"id": uid, "first_name": "Ali"}
            ctx = await br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
            await ctx.add_init_script(f"window.Telegram={{WebApp:{{initData:{json.dumps(sign(u))},initDataUnsafe:{{user:{json.dumps(u)}}},ready(){{}},expand(){{}}}}}};")
            await ctx.route("**/telegram.org/**", lambda r: r.abort()); await ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
            pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8772/?open=sled"); await pg.wait_for_selector("#bye", timeout=9000); await pg.wait_for_timeout(1500)
            check("2027" in await pg.inner_text("#bye"), f"Mini App yozuvi ({lg})")
            await pg.mouse.click(150, 300); await pg.wait_for_timeout(300)
            check(not errs and not await pg.evaluate("document.getElementById('sled').classList.contains('on')"), f"JS xatosi yo'q, o'yin ochilmaydi {errs}")
            await pg.screenshot(path=os.path.join(OUT, f"yopiq_{lg}.png")); await ctx.close()
        await br.close()
    print(f"NATIJA: {n - failed} o'tdi, {failed} xato"); os._exit(bool(failed))
try: asyncio.run(main())
except BaseException:
    import traceback; traceback.print_exc(); os._exit(2)
