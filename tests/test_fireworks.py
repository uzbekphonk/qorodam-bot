"""Bayram mushakbozligi: vaqt oralig'i va ekran.  python tests/test_fireworks.py"""
import asyncio, json, os, sys
from datetime import datetime
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from aiogram import Bot
from aiohttp import web
import game, texts, webapi
from tests.simulate import fresh_db
from tests.test_miniapp import OUT, TOKEN, FakeTG, sign

passed = failed = 0
def check(c, title):
    global passed, failed
    passed += bool(c); failed += not c
    print(f"  {'✅' if c else '❌'} {title}")

def at(*a): return game.fireworks_info(datetime(*a, tzinfo=game.TZ))

async def screen():
    from playwright.async_api import async_playwright
    db = await fresh_db(); a = webapi.Api(Bot(TOKEN, session=FakeTG()), db, TOKEN, lambda: "B")
    rn = web.AppRunner(webapi.make_app(a)); await rn.setup(); await web.TCPSite(rn, "127.0.0.1", 8771).start()
    day = game.today()
    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        for i, (lang, word) in enumerate([("uz", "Bayramingiz bilan"), ("ru", "С праздником"), ("en", "Happy New Year")]):
            u = {"id": 7300 + i, "first_name": "Ali"}
            await db.upsert_user(u["id"], "Ali", None, day); await db.set_lang(u["id"], lang)
            await db.get_snowman(u["id"], texts.texts_uz.private_title("Ali"), False, day); await db.add_bonus(u["id"], 947)
            ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            await ctx.add_init_script(f"window.Telegram={{WebApp:{{initData:{json.dumps(sign(u))},initDataUnsafe:{{user:{json.dumps(u)}}},ready(){{}},expand(){{}},HapticFeedback:{{impactOccurred(){{}},notificationOccurred(){{}},selectionChanged(){{}}}}}}}};")
            await ctx.route("**/telegram.org/**", lambda r: r.abort()); await ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
            pg = await ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            # uz: ilova ochiq turganda boshlanadi va tugaydi; ru/en: bayram paytida ochiladi
            info = {"startsIn": 6, "endsIn": 16} if lang == "uz" else {"startsIn": 0, "endsIn": 900}
            with mock.patch.object(game, "fireworks_info", lambda now=None: info):
                await pg.goto("http://127.0.0.1:8771/"); await pg.wait_for_selector("#loading", state="hidden", timeout=9000)
            on = "document.getElementById('greet').classList.contains('on')"
            if lang == "uz": check(not await pg.evaluate(on), "Vaqtidan oldin chiqmaydi")
            await pg.wait_for_function(on, timeout=9000)
            await pg.wait_for_timeout(3200)
            check(word in await pg.inner_text("#greetH"), f"Tabrik yozuvi ({lang})")
            await pg.screenshot(path=os.path.join(OUT, f"fw_tabrik_{lang}.png"))
            await pg.tap("#greetX"); await pg.wait_for_timeout(900)
            check(not await pg.evaluate(on) and await pg.is_visible("#fw"), "Yopilgach mushaklar osmonda davom etadi")
            await pg.screenshot(path=os.path.join(OUT, f"fw_bosh_{lang}.png"))
            if lang == "uz":
                with mock.patch.object(game, "fireworks_info", lambda now=None: None):
                    await pg.wait_for_function("getComputedStyle(document.getElementById('fw')).display==='none'", timeout=12000)
                    check(True, "Vaqti tugagach o'zi to'xtaydi"); await pg.wait_for_timeout(8500)
            else:
                await pg.tap("#ny"); await pg.wait_for_timeout(300); check(await pg.evaluate(on), "Chip bosilsa tabrik qayta ochiladi")
            check(not errs, f"JS xatosi yo'q {errs}"); await ctx.close()
        await br.close()
    await rn.cleanup(); await db.close()

async def main():
    check(at(2026, 12, 30, 12) is None, "Bir sutkadan oldin yo'q")
    check(at(2026, 12, 31, 23, 58) == {"startsIn": 60, "endsIn": 3660}, "23:58 — bir daqiqa qoldi")
    check(at(2026, 12, 31, 23, 59) == {"startsIn": 0, "endsIn": 3600}, "23:59 — boshlandi")
    check(at(2027, 1, 1, 0, 30) == {"startsIn": 0, "endsIn": 1740}, "00:30 — davom etyapti")
    check(at(2027, 1, 1, 0, 59) is None and at(2027, 6, 1) is None, "00:59 — tugadi")
    await screen()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato"); os._exit(bool(failed))
asyncio.run(main())
