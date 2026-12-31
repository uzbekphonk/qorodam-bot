"""23:59 dagi avtomatik post.  python tests/test_auto_post.py  (TEST_DATABASE_URL bo'lsa Postgres'da)"""
import asyncio, os, sys
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["ADMIN_IDS"] = "9001"
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
import bot as app
from tests.simulate import FakeTelegram, fresh_db
failed = 0
def check(c, t):
    global failed
    failed += not c; print(f"  {'✅' if c else '❌'} {t}")
async def main():
    s = FakeTelegram(); bot = Bot("1:a", session=s, default=DefaultBotProperties(parse_mode="HTML"))
    app.db = await fresh_db(); app.WEBAPP_URL = "https://x.example"
    for uid, lg in ((9001, "uz"), (9002, "uz"), (9003, "ru"), (9004, "en")):
        await app.db.upsert_user(uid, "A", None, app.game.today()); await app.db.set_lang(uid, lg)
    s.take()
    def fw(v): return mock.patch.object(app.game, "fireworks_info", lambda now=None: v)
    with fw({"startsIn": 5, "endsIn": 3605}):
        check(not await app.fireworks_once(bot) and not s.take(), "Vaqtidan oldin ketmaydi")
    with fw(None):
        check(not await app.fireworks_once(bot) and not s.take(), "Tugagandan keyin ketmaydi")
    with fw({"startsIn": 0, "endsIn": 3600}):
        await app.db.claim_auto(f"mushak-{(d := app.game.today()).year + (d.month != 1)}", 9002)
        check(await app.fireworks_once(bot), "Vaqti kelganda o'zi yuboradi")
        x = s.take(); sent = {i[1]: i[2] for i in x if i[0] == "photo"}
        check(set(sent) == {9001, 9003, 9004}, f"Uzilib qolgan bo'lsa, faqat olmaganlarga ketadi {sorted(sent)}")
        check("Bayramingiz" in sent[9001] and "С праздником" in sent[9003] and "Happy New Year" in sent[9004], "Har kimga o'z tilida")
        check(len(x) == 4, "Adminga hisobot keldi")
        await app.fireworks_once(bot)
        check(not s.take(), "Bot qayta ishga tushsa ham ikkinchi marta ketmaydi")
    check(not app.BROADCAST["running"], "Yuborish holati bo'shadi")
    print("NATIJA:", "xato" if failed else "hammasi o'tdi"); await app.db.close(); os._exit(bool(failed))
try:
    asyncio.run(main())
except BaseException:
    import traceback; traceback.print_exc(); os._exit(2)
