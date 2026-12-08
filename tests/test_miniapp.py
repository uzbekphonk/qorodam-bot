"""Mini App sinovi: API (imzolangan initData bilan) va ekran skrinshotlari.

Ishga tushirish:  python tests/test_miniapp.py
Skrinshotlar uchun playwright kerak (ixtiyoriy):  pip install playwright && playwright install chromium
"""
import asyncio
import hashlib
import hmac
import json
import os
import random
import sys
import time
from urllib.parse import urlencode

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.methods import GetChatMember
from aiogram.types import ChatMemberLeft, ChatMemberMember, User

import game
import webapi
from db import DB
from tests.simulate import FakeTelegram, BOT_USER, fresh_db

TOKEN = "123456:TEST-TOKEN"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
os.makedirs(OUT, exist_ok=True)
GROUP = -100777
MEMBERS = {1001, 1002, 1003}


class FakeTG(FakeTelegram):
    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, GetChatMember):
            u = User(id=method.user_id, is_bot=False, first_name="x")
            return ChatMemberMember(user=u) if method.user_id in MEMBERS else ChatMemberLeft(user=u)
        return await super().make_request(bot, method, timeout)


def sign(user: dict, start_param: str = "", token: str = TOKEN, age: int = 0) -> str:
    fields = {"user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
              "auth_date": str(int(time.time()) - age), "query_id": "AAH"}
    if start_param:
        fields["start_param"] = start_param
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


ALI = {"id": 1001, "first_name": "Shoxruxbek", "username": "shoxrux"}
VALI = {"id": 1002, "first_name": "Vali"}
MALIKA = {"id": 1003, "first_name": "Malika"}
BEGONA = {"id": 2000, "first_name": "Begona"}

passed = failed = 0


def check(cond, title):
    global passed, failed
    passed += bool(cond)
    failed += not cond
    print(f"  {'✅' if cond else '❌'} {title}")


async def call(client, path, user, param="", extra=None, **kw):
    body = {"initData": sign(user, param, **kw), "startParam": param}
    body.update(extra or {})
    r = await client.post(f"/api/{path}", json=body)
    try:
        body = await r.json()
    except Exception:
        body = {}
    return r.status, body


async def api_tests():
    random.seed(3)
    session = FakeTG()
    bot = Bot(TOKEN, session=session, default=DefaultBotProperties(parse_mode="HTML"))
    db = await fresh_db()
    api = webapi.Api(bot, db, TOKEN, lambda: "QorOdamTestBot")
    client = TestClient(TestServer(webapi.make_app(api)))
    await client.start_server()

    print("\n1) Sahifa ochiladi")
    r = await client.get("/")
    check(r.status == 200 and "Qor odam" in await r.text(), "index.html beriladi")

    print("\n2) Shaxsiy chat: birinchi ochilish")
    s, b = await call(client, "state", ALI)
    check(s == 200 and b["title"] == "Shoxruxbekning qor odami" and b["kg"] == 0, f"Shaxsiy qor odam yaratildi ({b.get('title')})")
    check(b["me"]["canAdd"] and b["meltRisk"] is False, "Qor qo'shish mumkin")

    print("\n3) Qor qo'shish")
    s, b = await call(client, "add", ALI)
    check(s == 200 and b["ok"] and b["state"]["kg"] == b["roll"]["total"] > 0, f"+{b['roll']['total']} kg qo'shildi")
    check(not b["state"]["me"]["canAdd"] and 7100 < b["state"]["me"]["waitSec"] <= 7200, "Tugma 2 soatga yopildi (taymer bor)")
    s, b2 = await call(client, "add", ALI)
    check(b2["ok"] is False and b2["reason"] == "already" and b2["state"]["kg"] == b["state"]["kg"], "Ikkinchi marta qo'shib bo'lmaydi")

    print("\n4) Xavfsizlik")
    s, _ = await call(client, "state", ALI, token="999:BOSHQA")
    check(s == 401, "Soxta imzo rad etildi")
    s, _ = await call(client, "state", ALI, age=2 * 86400)
    check(s == 401, "Eskirgan sessiya rad etildi")
    r = await client.post("/api/add", json={"initData": "user=%7B%22id%22%3A1%7D&hash=abc"})
    check(r.status == 401, "Imzosiz so'rov rad etildi")

    print("\n5) Taklif havolasi orqali yangi o'yinchi")
    s, b = await call(client, "state", VALI, "ref_1001")
    check(b["kg"] == game.WELCOME_BONUS, f"Valiga +{game.WELCOME_BONUS} kg sovg'a")
    s, a = await call(client, "state", ALI)
    check(a["invited"] == 1 and a["kg"] >= game.REFERRAL_BONUS, "Aliga +20 kg va taklif hisoblagichi")
    check(any(c[0] == "text" and c[1] == 1001 for c in session.take()), "Aliga bot orqali xabar ketdi")

    print("\n6) Guruh")
    await db.get_snowman(GROUP, "Sinfdoshlar", True, game.today())
    p = webapi.encode_group(GROUP)
    check(webapi.decode_group(p) == GROUP and p == "gm100777", f"Guruh parametri: {p}")
    for u in (ALI, VALI, MALIKA):
        s, b = await call(client, "add", u, p)
    check(s == 200 and b["state"]["isGroup"] and b["state"]["todayCount"] == 3, "3 a'zo guruh qor odamiga qo'shdi")
    check([n["name"] for n in b["state"]["todayNames"]] == ["Malika", "Vali", "Shoxruxbek"], "Bugun qo'shganlar ro'yxati")
    s, _ = await call(client, "state", BEGONA, p)
    check(s == 403, "Guruh a'zosi bo'lmagan odam kira olmaydi")
    s, _ = await call(client, "state", ALI, "gm999")
    check(s == 403, "Mavjud bo'lmagan guruh rad etildi")

    print("\n7) Reyting")
    s, t = await call(client, "top", MALIKA, p)
    check(len(t["local"]) == 3 and t["isGroup"], "Guruh reytingi: 3 a'zo")
    check(any(r["me"] for r in t["local"]), "O'zingiz belgilangan")
    check(len(t["global"]) >= 3 and t["place"] >= 1, f"Dunyo reytingi, guruh {t['place']}-o'rinda")

    print("\n7b) Dunyo reytingida hamma chiqadi (sahifalab)")
    async with db.w() as s:
        for i in range(130):  # 130 ta qo'shimcha qor odam
            await s.run("INSERT INTO snowmen(chat_id, title, is_group, kg, created_day, last_melt_day) "
                        "VALUES(?,?,0,?,?,?)", 900000 + i, f"Oʻyinchi {i}", 1 + i % 40, "2026-01-01", "2026-12-31")
    s_, t = await call(client, "top", MALIKA, p)
    total = t["globalTotal"]
    check(total >= 133 and len(t["global"]) == webapi.TOP_PAGE, f"Birinchi sahifa {len(t['global'])} ta, jami {total} ta")
    allg, off = list(t["global"]), len(t["global"])
    while off < total:
        _, page = await call(client, "top", MALIKA, p, extra={"list": "global", "offset": off})
        if not page["items"]:
            break
        allg += page["items"]
        off += len(page["items"])
    check(len(allg) == total, f"Davomini yuklab, hammasi olindi: {len(allg)} ta")
    keys = [(x["title"], x["kg"]) for x in allg]
    check(len(set(keys)) == len(keys), "Takrorlanish yo'q")
    check(all(allg[i]["kg"] >= allg[i + 1]["kg"] for i in range(len(allg) - 1)), "Tartib kg bo'yicha kamayib boradi")
    st_, page = await call(client, "top", MALIKA, p, extra={"list": "global", "offset": "abc", "limit": 100000})
    check(st_ == 200 and len(page["items"]) <= webapi.TOP_PAGE_MAX, "Noto'g'ri offset/limit xavfsiz cheklandi")
    _, page = await call(client, "top", MALIKA, p, extra={"list": "local", "offset": 0})
    check(page["total"] == 3 and len(page["items"]) == 3, "Guruh ro'yxati ham sahifalanadi")
    async with db.w() as s:
        await s.run("DELETE FROM snowmen WHERE chat_id>=900000")

    print("\n7c) Reytingdan lichkaga o'tish: faqat admin va ruxsatlilar")
    _, t = await call(client, "top", VALI, p)
    leak = any("uid" in r or "username" in r for r in t["local"] + t["global"])
    check(not t["canContact"] and not leak, "Oddiy o'yinchiga ID va username umuman yuborilmaydi")
    st_, _ = await call(client, "contact", VALI, p, extra={"uid": 1001})
    check(st_ == 403, "Oddiy o'yinchi /api/contact dan foydalana olmaydi")
    api.admins = lambda: {1003}  # Malika — admin
    _, t = await call(client, "top", MALIKA, p)
    ali_row = next(r for r in t["local"] if r["name"] == "Shoxruxbek")
    check(t["canContact"] and ali_row.get("uid") == 1001 and ali_row.get("username") == "shoxrux",
          "Admin o'yinchining ID va username'ini oladi")
    _, gp = await call(client, "top", MALIKA, p, extra={"list": "global", "offset": 0})
    check(all("uid" not in x for x in gp["items"] if x["isGroup"]), "Guruh qatorlari bosilmaydi (ID yo'q)")
    check(any(x.get("uid") == 1001 for x in gp["items"]), "Davomi (sahifa) ham ID bilan keladi")
    session.take()
    st_, b = await call(client, "contact", MALIKA, p, extra={"uid": 1002})
    msgs = session.take()
    check(st_ == 200 and b["ok"] and any(c[0] == "text" and c[1] == 1003 and "tg://user?id=1002" in c[2] for c in msgs),
          "Username'siz o'yinchi: bot adminga profil havolasini yubordi")
    st_, _ = await call(client, "contact", MALIKA, p, extra={"uid": 424242})
    check(st_ == 404, "Mavjud bo'lmagan o'yinchi rad etildi")
    st_, _ = await call(client, "contact", MALIKA, p, extra={"uid": "abc"})
    check(st_ == 400, "Noto'g'ri ID rad etildi")
    await db.add_staff(1002, 1003, game.today())  # admin Valiga ruxsat berdi
    _, t = await call(client, "top", VALI, p)
    check(t["canContact"] and any("uid" in r for r in t["local"]), "Admin ruxsat bergan odam ham ko'radi")
    _, st = await call(client, "state", VALI, p)
    check(st["canContact"] is True, "state ham ruxsatni bildiradi")
    await db.remove_staff(1002)
    _, t = await call(client, "top", VALI, p)
    check(not t["canContact"] and not any("uid" in r for r in t["local"]), "Ruxsat olib tashlansa, yana yashirinadi")
    api.admins = lambda: set()

    print("\n8) Bosqich ko'tarilishi va guruhga e'lon")
    await db.set_kg(GROUP, 97)
    async with db.w() as s:
        await s.run("UPDATE members SET last_ts=NULL WHERE user_id=1001 AND chat_id=?", GROUP)
    session.take()
    s, b = await call(client, "add", ALI, p)
    msgs = session.take()
    check(b["stageUp"] and b["state"]["stageName"] == "Qor odam", f"Yangi bosqich: {b['state']['stageName']}")
    check(any(c[0] == "text" and c[1] == GROUP and "yangi bosqichga" in c[2] for c in msgs), "Guruhga e'lon yuborildi")


    print("\n9) Qo'shimcha imkoniyat Mini App'da")
    s_, st = await call(client, "state", ALI)
    check(st["me"]["bonusChances"] == 1 and st["me"]["canAdd"] and st["me"]["dailyDone"],
          "Bugungi qor qo'shilgan, lekin taklif bonusi bilan tugma faol")
    before = st["kg"]
    s_, b = await call(client, "add", ALI)
    check(b["ok"] and b["usedBonus"] and b["state"]["kg"] > before and b["state"]["me"]["bonusChances"] == 0,
          f"Bonus qor qo'shildi: {before} → {b['state']['kg']} kg")
    s_, b = await call(client, "add", ALI)
    check(b["ok"] is False and not b["state"]["me"]["canAdd"], "Imkoniyat tugagach tugma yana taymerga o'tdi")

    print("\n10) Viktorina tuzish")
    good = [{"q": f"Savol {i}?", "options": ["A", "B", "C", "D"], "correct": i % 4} for i in range(5)]
    s_, b = await call(client, "quiz/create", ALI, extra={"questions": good[:4]})
    check(s_ == 400, "4 ta savol bilan rad etildi (5 ta kerak)")
    bad = [dict(x) for x in good]; bad[2] = {"q": "Takror?", "options": ["A", "a", "C", "D"], "correct": 0}
    s_, b = await call(client, "quiz/create", ALI, extra={"questions": bad})
    check(s_ == 400, "Bir xil javoblar rad etildi")
    s_, b = await call(client, "quiz/create", ALI, extra={"questions": good})
    qid = b.get("id", "")
    check(s_ == 200 and b["link"].endswith(f"?start=q_{qid}"), f"Viktorina yaratildi, havola: {b.get('link')}")

    print("\n11) Do'stlar viktorinani yechadi")
    s_, g = await call(client, "quiz/get", VALI, extra={"quizId": qid})
    check(g["ownerName"] == "Shoxruxbek" and len(g["questions"]) == 5 and "correct" not in g["questions"][0],
          "Savollar beriladi, to'g'ri javoblar yashirin")
    s_, r = await call(client, "quiz/answer", VALI, extra={"quizId": qid, "idx": 1, "choice": 0})
    check(s_ == 409, "Savollarni tartibsiz javob berib bo'lmaydi")
    session.take()
    chances0 = (await call(client, "state", VALI))[1]["me"]["bonusChances"]
    for i in range(5):  # Vali: 4 ta to'g'ri, 1 ta xato
        choice = good[i]["correct"] if i != 3 else (good[i]["correct"] + 1) % 4
        s_, r = await call(client, "quiz/answer", VALI, extra={"quizId": qid, "idx": i, "choice": choice})
    check(r["done"] and r["score"] == 4 and r["reward"] and r["chances"] == chances0 + 1, "Vali 4/5 topdi → +1 imkoniyat")
    msgs = session.take()
    check(any(c[0] == "text" and c[1] == 1001 and "4/5" in c[2] for c in msgs), "Shoxruxbekka «Vali 4/5» xabari keldi")
    s_, r = await call(client, "quiz/answer", VALI, extra={"quizId": qid, "idx": 5, "choice": 0})
    check(s_ == 409, "Qayta yechib bo'lmaydi")
    for i in range(5):  # Malika: 2 ta to'g'ri
        choice = good[i]["correct"] if i < 2 else (good[i]["correct"] + 1) % 4
        s_, r = await call(client, "quiz/answer", MALIKA, extra={"quizId": qid, "idx": i, "choice": choice})
    check(r["score"] == 2 and not r["reward"], "Malika 2/5 → sovg'a yo'q")
    s_, r = await call(client, "quiz/answer", ALI, extra={"quizId": qid, "idx": 0, "choice": 0})
    check(s_ == 409, "Egasi o'z viktorinasini yecha olmaydi")
    s_, m = await call(client, "quiz/mine", ALI)
    check([x["name"] for x in m["quiz"]["results"]] == ["Vali", "Malika"], "Egasi natijalarni ko'radi: Vali 4/5, Malika 2/5")
    s_, st = await call(client, "state", ALI)
    check(st["quiz"]["answered"] == 2, "Holatda viktorina javoblari soni")

    print("\n12) Viktorina havolasi orqali kelgan yangi o'yinchi")
    YANGI = {"id": 3001, "first_name": "Yangi"}
    session.take()
    s_, st = await call(client, "state", YANGI, f"q_{qid}")
    msgs = session.take()
    check(st["kg"] == game.WELCOME_BONUS and any(c[0] == "text" and c[1] == 1001 for c in msgs),
          "Yangi o'yinchi +10 kg oldi, viktorina egasiga taklif bonusi xabari ketdi")
    print("\n12b) 10 va 15 savollik viktorinalar, natijalar tarixi")
    q10 = [{"q": f"O'n {i}?", "options": ["a", "b", "c", "d"], "correct": i % 4} for i in range(10)]
    s_, b = await call(client, "quiz/create", ALI, extra={"questions": q10[:7]})
    check(s_ == 400, "7 ta savol rad etildi (faqat 5/10/15)")
    s_, b = await call(client, "quiz/create", ALI, extra={"questions": q10})
    qid10 = b["id"]
    s_, g = await call(client, "quiz/get", MALIKA, extra={"quizId": qid10})
    check(len(g["questions"]) == 10 and g["rewardScore"] == 8, "10 savollik: sovg'a uchun 8 ta kerak")
    for i in range(10):  # Malika 8/10
        ch = q10[i]["correct"] if i < 8 else (q10[i]["correct"] + 1) % 4
        s_, r = await call(client, "quiz/answer", MALIKA, extra={"quizId": qid10, "idx": i, "choice": ch})
    check(r["done"] and r["score"] == 8 and r["reward"], "Malika 8/10 → sovg'a")
    for i in range(10):  # Vali 7/10
        ch = q10[i]["correct"] if i < 7 else (q10[i]["correct"] + 1) % 4
        s_, r = await call(client, "quiz/answer", VALI, extra={"quizId": qid10, "idx": i, "choice": ch})
    check(r["score"] == 7 and not r["reward"], "Vali 7/10 → sovg'a yo'q")
    q15 = [{"q": f"O'n besh {i}?", "options": ["a", "b", "c", "d"], "correct": 1} for i in range(15)]
    s_, b = await call(client, "quiz/create", ALI, extra={"questions": q15})
    s_, g = await call(client, "quiz/get", VALI, extra={"quizId": b["id"]})
    check(len(g["questions"]) == 15 and g["rewardScore"] == 12, "15 savollik: sovg'a uchun 12 ta kerak")
    s_, m = await call(client, "quiz/mine", ALI)
    sizes = [q["size"] for q in m["quizzes"]]
    check(sizes == [15, 10, 5], f"Barcha viktorinalar saqlangan, yangisi birinchi: {sizes}")
    old5 = m["quizzes"][2]
    check([x["name"] for x in old5["results"]] == ["Vali", "Malika"], "Eski 5 savollik viktorina natijalari yo'qolmadi")
    check(len(old5["results"][0]["answers"]) == 5 and "correct" in old5["questions"][0],
          "Egasi har bir do'stining javoblarini savolma-savol ko'ra oladi")
    s_, g = await call(client, "quiz/get", VALI, extra={"quizId": qid10})
    check("correct" not in g["questions"][0], "Do'stlarga to'g'ri javoblar hech qachon yuborilmaydi")

    await client.close()
    await db.close()
    return api


async def screenshots():
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("\n(playwright o'rnatilmagan — skrinshotlar o'tkazib yuborildi)")
        return
    print("\n13) Ekran (telefon o'lchamida, 390×844)")
    random.seed(11)
    session = FakeTG()
    bot = Bot(TOKEN, session=session)
    db = await fresh_db()
    api = webapi.Api(bot, db, TOKEN, lambda: "QorOdamTestBot")
    runner = web.AppRunner(webapi.make_app(api))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 8765).start()
    # tayyor holat: guruh 180 kg, shaxsiy 0 kg
    await db.get_snowman(GROUP, "Sinfdoshlar 🎄", True, game.today())
    for u in (VALI, MALIKA):
        await db.upsert_user(u["id"], u["first_name"], None, game.today())
        await db.add_snow(GROUP, u["id"], game.today())
    await db.add_bonus(GROUP, 160)

    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        shots = []

        async def page_for(user, param="", path="/"):
            ctx = await br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            init = sign(user, param)
            await ctx.add_init_script(f"""window.Telegram = {{ WebApp: {{
                initData: {json.dumps(init)}, initDataUnsafe: {{ start_param: {json.dumps(param)} }},
                ready(){{}}, expand(){{}}, setHeaderColor(){{}}, setBackgroundColor(){{}}, disableVerticalSwipes(){{}},
                HapticFeedback: {{ impactOccurred(){{}}, notificationOccurred(){{}}, selectionChanged(){{}} }},
                openTelegramLink(u){{ window.__opened = u; }}, showAlert(t){{ window.__alert = t; }} }} }};""")
            await ctx.route("**/telegram.org/**", lambda r: r.abort())
            await ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8765" + path)
            await pg.wait_for_selector("#loading", state="hidden", timeout=8000)
            await pg.wait_for_timeout(600)
            return pg, errs

        async def shot(pg, name):
            path = os.path.join(OUT, name)
            await pg.screenshot(path=path)
            shots.append(path)

        pg, errs = await page_for(ALI)
        await shot(pg, "ekran_1_shaxsiy.png")
        await pg.click("#add")
        await pg.wait_for_timeout(450)
        await shot(pg, "ekran_2_qor_uchmoqda.png")
        await pg.wait_for_timeout(1700)
        txt = await pg.text_content("#kg")
        check(int(txt) > 0, f"Tugma bosilganda kg ekranda oshdi: {txt} kg")
        check("Keyingi qor" in (await pg.text_content("#add")), "Tugma 2 soatlik taymerga aylandi")
        if await pg.is_visible("#pop.on"):
            await pg.click("#popOk")
        await pg.wait_for_timeout(400)
        await shot(pg, "ekran_3_qoshildi.png")
        check(not errs, "Sahifada JavaScript xatosi yo'q" + (f": {errs}" if errs else ""))

        pg, errs = await page_for(MALIKA, webapi.encode_group(GROUP))
        await shot(pg, "ekran_4_guruh.png")
        await pg.click("[data-open=top]")
        await pg.wait_for_timeout(700)
        await shot(pg, "ekran_5_reyting.png")
        await pg.click("#d-top [data-close]")
        await pg.wait_for_timeout(400)
        await pg.click("[data-open=rules]")
        await pg.wait_for_timeout(600)
        await shot(pg, "ekran_6_qoidalar.png")
        check(not errs, "Guruh sahifasida JavaScript xatosi yo'q" + (f": {errs}" if errs else ""))

        await db.add_bonus(GROUP, 400)
        pg, errs = await page_for(VALI, webapi.encode_group(GROUP))
        await shot(pg, "ekran_7_qalasi.png")

        # --- viktorina tuzish (Shoxruxbek) ---
        pg, errs = await page_for(ALI)
        await pg.click("[data-open=quiz]")
        await pg.wait_for_timeout(900)
        await shot(pg, "ekran_8_viktorina_kirish.png")
        await pg.click("#qzNew")
        await pg.wait_for_timeout(400)
        await shot(pg, "ekran_8b_savol_soni.png")
        await pg.click(".size[data-n='5']")
        await pg.wait_for_timeout(400)
        await pg.click("#bqNext")
        await pg.wait_for_timeout(300)
        check("toʻgʻri javobni belgilang" in (await pg.text_content("#bqHint")), "Belgilanmasa keyingisiga o'tmaydi")
        for step in range(5):
            await pg.click(f".mark[data-i='{step % 4}']")
            await pg.wait_for_timeout(250)
            if step == 0:
                await shot(pg, "ekran_9_savol_tuzish.png")
            await pg.click("#bqNext")
            await pg.wait_for_timeout(500)
        await pg.wait_for_timeout(900)
        await shot(pg, "ekran_10_viktorina_tayyor.png")
        quiz = await db.latest_quiz(ALI["id"])
        body = (await pg.text_content("#quizBody")) or ""
        check(quiz and len(quiz["questions"]) == 5 and "Doʻstlarga yuborish" in body,
              "UI orqali 5 savollik viktorina saqlandi, yuborish tugmasi chiqdi")
        check(not errs, "Viktorina tuzishda JavaScript xatosi yo'q" + (f": {errs}" if errs else ""))
        qid = quiz["id"]

        # --- do'st yechadi (Malika) ---
        pg, errs = await page_for(MALIKA, "", f"/?quiz={qid}")  # botdagi «Viktorinani boshlash» tugmasi shunday ochadi
        await pg.wait_for_selector(".opt", timeout=8000)
        await pg.wait_for_timeout(400)
        await shot(pg, "ekran_11_dost_savol.png")
        for i, q in enumerate(quiz["questions"]):
            choice = q["correct"] if i != 2 else (q["correct"] + 1) % 4
            await pg.click(f".opt[data-k='{choice}']")
            await pg.wait_for_timeout(500)
            if i == 2:
                await shot(pg, "ekran_12_notogri_javob.png")
            await pg.wait_for_timeout(900)
        await pg.wait_for_timeout(700)
        await shot(pg, "ekran_13_natija_sovga.png")
        check("4/5" in (await pg.text_content("#qzBody")) and await pg.is_visible(".reward"), "Natija 4/5 va sovg'a ko'rsatildi")
        await pg.click("#qzAdd")
        await pg.wait_for_timeout(2600)
        if await pg.is_visible("#pop.on"):
            await pg.click("#popOk")
        await pg.wait_for_timeout(400)
        await shot(pg, "ekran_14_bonus_tugma.png")
        check(not errs, "Viktorina yechishda JavaScript xatosi yo'q" + (f": {errs}" if errs else ""))

        # --- tarix: yana bitta viktorina tuzib, ikkalasini ko'rish ---
        await db.create_quiz(ALI["id"], [{"q": f"Qo'shimcha {i}?", "options": ["a", "b", "c", "d"], "correct": 0} for i in range(10)])
        pg, errs = await page_for(ALI)
        await pg.click("[data-open=quiz]")
        await pg.wait_for_timeout(1200)
        await pg.click("details.qhist summary")
        await pg.wait_for_timeout(400)
        await shot(pg, "ekran_15_tarix.png")
        txt = await pg.text_content("#quizBody")
        check("10 savol" in txt and "5 savol" in txt and "Malika" in txt, "Tarixda ikkala viktorina va eski natijalar ko'rinadi")
        await pg.click("details.qhist [data-ri='0']")
        await pg.wait_for_timeout(500)
        await shot(pg, "ekran_16_javoblar.png")
        check("Toʻgʻrisi" in (await pg.text_content("#quizBody")), "Do'stning javoblari savolma-savol ko'rinadi")
        check(not errs, "Tarix sahifasida JavaScript xatosi yo'q" + (f": {errs}" if errs else ""))
        await br.close()
    await runner.cleanup()
    await db.close()
    print("     Skrinshotlar: " + ", ".join(os.path.basename(s) for s in shots))


async def main():
    await api_tests()
    await screenshots()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    return failed


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
