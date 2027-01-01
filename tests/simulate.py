"""Botni Telegram'siz sinash: soxta Telegram server bilan haqiqiy o'yin jarayonini o'ynab chiqadi.

Ishga tushirish:  python tests/simulate.py
"""
import asyncio
import os
import random
import sys
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.types import InlineKeyboardMarkup
from aiogram.methods import (AnswerCallbackQuery, EditMessageCaption, EditMessageMedia, EditMessageReplyMarkup, EditMessageText, GetMe, SendMessage,
                             SendPhoto, SetMyCommands)
from aiogram.types import (CallbackQuery, Chat, ChatMemberMember, ChatMemberLeft, ChatMemberUpdated, Message,
                           PhotoSize, Update, User)

import bot as app
import game

game.CLOSED = False
game.SNOW_MESSAGES = True     # eslatmalar mantiqi ham sinaladi (ishda o'chirilgan)
from db import DB

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
os.makedirs(OUT, exist_ok=True)
BOT_USER = User(id=999, is_bot=True, first_name="Qor odam", username="QorOdamTestBot")


class FakeTelegram(BaseSession):
    """Telegram serveri o'rniga: har bir so'rovni yozib oladi va soxta javob qaytaradi."""

    def __init__(self):
        super().__init__()
        self.calls = []
        self.msg_id = 100
        self.photos = 0
        self.blocked = set()

    def _msg(self, chat_id, photo=False, text=None, caption=None):
        self.msg_id += 1
        ctype = "private" if chat_id > 0 else "supergroup"
        return Message(message_id=self.msg_id, date=datetime.now(), chat=Chat(id=chat_id, type=ctype),
                       from_user=BOT_USER, text=text, caption=caption,
                       photo=[PhotoSize(file_id="f", file_unique_id="u", width=1080, height=1080)] if photo else None)

    def _save(self, data):
        self.photos += 1
        path = os.path.join(OUT, f"rasm_{self.photos:02d}.png")
        with open(path, "wb") as f:
            f.write(data)
        return path

    async def make_request(self, bot, method, timeout=None):
        name = type(method).__name__
        if isinstance(method, GetMe):
            return BOT_USER
        if isinstance(method, SetMyCommands):
            return True
        if isinstance(method, AnswerCallbackQuery):
            self.calls.append(("toast", method.text, method.show_alert))
            return True
        if getattr(method, "chat_id", None) in self.blocked:
            from aiogram.exceptions import TelegramForbiddenError
            raise TelegramForbiddenError(method=method, message="Forbidden: bot was blocked by the user")
        if isinstance(method, SendPhoto):
            if isinstance(method.photo, str):   # file_id orqali qayta yuborish
                self.calls.append(("photo", method.chat_id, method.caption, "file_id"))
                return self._msg(method.chat_id, photo=True, caption=method.caption)
            path = self._save(method.photo.data)
            self.calls.append(("photo", method.chat_id, method.caption, path))
            return self._msg(method.chat_id, photo=True, caption=method.caption)
        if isinstance(method, SendMessage):
            kb = method.reply_markup
            cbs = [b.callback_data or (b.web_app.url if b.web_app else b.url) for row in (kb.inline_keyboard if kb else []) for b in row]
            self.calls.append(("text", method.chat_id, method.text, cbs))
            return self._msg(method.chat_id, text=method.text)
        if isinstance(method, EditMessageMedia):
            path = self._save(method.media.media.data)
            self.calls.append(("edit_photo", method.chat_id, method.media.caption, path))
            return self._msg(method.chat_id, photo=True, caption=method.media.caption)
        if isinstance(method, EditMessageReplyMarkup):
            self.calls.append(("edit_kb", method.chat_id, "tugmalar olib tashlandi"))
            return True
        if isinstance(method, EditMessageText):
            self.calls.append(("edit_msg", method.chat_id, method.text))
            return self._msg(method.chat_id, text=method.text)
        if isinstance(method, EditMessageCaption):
            self.calls.append(("edit_text", method.chat_id, method.caption))
            return self._msg(method.chat_id, photo=True, caption=method.caption)
        if name == "SendInvoice":
            self.calls.append(("invoice", method.chat_id, method.payload, method.currency, method.prices[0].amount))
            return self._msg(method.chat_id, text=method.title)
        if name == "AnswerPreCheckoutQuery":
            self.calls.append(("precheckout", method.ok, method.error_message))
            return True
        if name == "CreateInvoiceLink":
            self.calls.append(("invoice_link", method.payload, method.prices[0].amount))
            return f"https://t.me/$inv_{method.prices[0].amount}"
        if name == "RefundStarPayment":
            self.calls.append(("refund", method.user_id, method.telegram_payment_charge_id))
            return True
        raise AssertionError(f"Kutilmagan so'rov: {name}")

    async def close(self):
        pass

    async def stream_content(self, *a, **k):
        if False:
            yield b""

    def take(self):
        c, self.calls = self.calls, []
        return c


async def fresh_db():
    """Sinov uchun toza baza: TEST_DATABASE_URL berilsa PostgreSQL, aks holda xotiradagi SQLite."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        import asyncpg
        c = await asyncpg.connect(url)
        await c.execute("DROP TABLE IF EXISTS users, snowmen, members, contributions, adds, quizzes, quiz_attempts, staff, events, story_rewards, story_subs, story_joins, ig_bonus, donations, sled_runs, gifts, auto_sent")
        await c.close()
    d = DB(":memory:", url=url)
    await d.open()
    return d


# ---------- foydalanuvchi harakatlari ----------
uid = 0


def nxt():
    global uid
    uid += 1
    return uid


def msg_update(chat: Chat, user: User, text: str):
    return Update(update_id=nxt(), message=Message(message_id=nxt(), date=datetime.now(), chat=chat,
                                                   from_user=user, text=text))


def cb_update(chat: Chat, user: User, data: str, photo=True):
    m = Message(message_id=nxt(), date=datetime.now(), chat=chat, from_user=BOT_USER,
                photo=[PhotoSize(file_id="f", file_unique_id="u", width=1, height=1)] if photo else None,
                caption="karta" if photo else None, text=None if photo else "xabar")
    return Update(update_id=nxt(), callback_query=CallbackQuery(id=str(nxt()), from_user=user, chat_instance="ci",
                                                                data=data, message=m))


async def feed(dp, bot, session, update, lang: str = "uz"):
    """Update'ni botga beradi. Yangi foydalanuvchiga til tanlash chiqsa, `lang` tugmasini o'zi bosadi."""
    await dp.feed_update(bot, update)
    calls = session.take()
    msg = update.message
    for c in calls:
        if c[0] == "text" and msg is not None and any(str(x).startswith("lang0:") for x in c[3]):
            data = next(x for x in c[3] if str(x).endswith(":" + lang))
            await dp.feed_update(bot, cb_update(msg.chat, msg.from_user, data, photo=False))
            calls += session.take()
            break
    return calls


def added_update(chat: Chat, by: User):
    return Update(update_id=nxt(), my_chat_member=ChatMemberUpdated(
        chat=chat, from_user=by, date=datetime.now(),
        old_chat_member=ChatMemberLeft(user=BOT_USER), new_chat_member=ChatMemberMember(user=BOT_USER)))


# ---------- natijalarni chiqarish ----------
passed = failed = 0


def check(cond, title):
    global passed, failed
    if cond:
        passed += 1
        print(f"  ✅ {title}")
    else:
        failed += 1
        print(f"  ❌ {title}")


def show(calls):
    for c in calls:
        kind = c[0]
        if kind == "toast":
            print(f"     💬 [bildirishnoma{' (oyna)' if c[2] else ''}] {c[1]!r}")
        elif kind in ("photo", "edit_photo"):
            first = (c[2] or "").splitlines()[:2]
            print(f"     🖼  [{'yangi rasm' if kind == 'photo' else 'rasm yangilandi'} → {os.path.basename(c[3])}] {' | '.join(first)}")
        else:
            first = (c[2] or "").splitlines()[0]
            print(f"     ✉️  [{'xabar' if kind == 'text' else 'matn yangilandi'}] {first}")


async def main():
    session = FakeTelegram()
    bot = Bot("123456:TEST", session=session, default=DefaultBotProperties(parse_mode="HTML"))
    app.db = await fresh_db()
    app.BOT_USERNAME = "QorOdamTestBot"
    dp = Dispatcher()
    dp.include_router(app.router)
    random.seed(1)

    ali = User(id=1001, is_bot=False, first_name="Ali")
    vali = User(id=1002, is_bot=False, first_name="Vali")
    malika = User(id=1003, is_bot=False, first_name="Malika")
    pchat = lambda u: Chat(id=u.id, type="private")
    group = Chat(id=-100777, type="supergroup", title="Sinfdoshlar 🎄")

    async def do(update):
        calls = await feed(dp, bot, session, update)
        show(calls)
        return calls

    print("\n1) Ali botni shaxsiy chatda ochadi (/start)")
    c = await do(msg_update(pchat(ali), ali, "/start"))
    check(any(x[0] == "photo" and "Alining qor odami" in x[2] for x in c), "Qor odam kartasi rasm bilan yuborildi")

    print("\n2) Ali «Qor qo'shish» tugmasini bosadi")
    c = await do(cb_update(pchat(ali), ali, "add"))
    check(any(x[0] == "toast" and "kg" in x[1] for x in c), "Qancha qor qo'shilgani ko'rsatildi")
    check(any(x[0] == "edit_photo" for x in c), "Karta rasmi yangilandi")
    kg1 = (await app.db.snowman(ali.id))["kg"]
    check(3 <= kg1 <= 35, f"Qor odam og'irligi oshdi: {kg1} kg")

    print("\n3) Ali shu kuni yana bosadi")
    c = await do(cb_update(pchat(ali), ali, "add"))
    check(any(x[0] == "toast" and "Qor qo'shdingiz" in x[1] and "soat" in x[1] and x[2] for x in c), "2 soatlik cheklov ishladi (qancha kutish kerakligi aytildi)")
    check((await app.db.snowman(ali.id))["kg"] == kg1, "Og'irlik o'zgarmadi")

    print("\n4) Ali do'stini taklif qiladi, Vali havola orqali keladi")
    c = await do(cb_update(pchat(ali), ali, "invite"))
    check(any(x[0] == "text" and "ref_1001" in x[2] for x in c), "Taklif havolasi berildi")
    c = await do(msg_update(pchat(vali), vali, "/start ref_1001"))
    check(any(x[0] == "text" and x[1] == ali.id and "+20 kg" in x[2] for x in c), "Aliga +20 kg bonus haqida xabar keldi")
    check(any(x[0] == "text" and x[1] == ali.id and "bonus" in x[3] for x in c), "Xabarda «❄️ Qor qo'shish» tugmasi bor")
    check((await app.db.snowman(ali.id))["kg"] == kg1 + 20, "Alining qor odami 20 kg ga oshdi")
    check((await app.db.snowman(vali.id))["kg"] == 10, "Valiga 10 kg sovg'a qor berildi")
    c = await do(msg_update(pchat(vali), vali, "/start ref_1001"))
    check((await app.db.snowman(ali.id))["kg"] == kg1 + 20, "Qayta /start bonusni takrorlamadi")
    check(await app.db.chances(ali.id) == 1, "Aliga 1 ta qo'shimcha qor qo'shish imkoniyati berildi")

    print("\n4b) Ali taklif xabaridagi «Qor qo'shish» tugmasini bosadi (bugungi qorini allaqachon qo'shgan)")
    before = (await app.db.snowman(ali.id))["kg"]
    c = await do(cb_update(pchat(ali), ali, "bonus", photo=False))
    after = (await app.db.snowman(ali.id))["kg"]
    check(after > before and await app.db.chances(ali.id) == 0, f"Bonus qor qo'shildi: {before} → {after} kg, imkoniyat ishlatildi")
    check(any(x[0] in ("edit_msg", "text") and "kg" in (x[2] or "") for x in c), "Xabar natija bilan yangilandi")
    c = await do(cb_update(pchat(ali), ali, "bonus", photo=False))
    check(any(x[0] == "toast" and "qolmagan" in (x[1] or "") for x in c), "Imkoniyat tugaganda ogohlantirish chiqdi")
    kg1 = after - 20

    print("\n5) Bot guruhga qo'shiladi")
    c = await do(added_update(group, ali))
    check(any(x[0] == "text" and x[1] == group.id for x in c), "Guruhga salom xabari yuborildi")
    c = await do(cb_update(group, ali, "back", photo=False))
    check(any(x[0] == "photo" and "Sinfdoshlar" in x[2] for x in c), "Guruh qor odami kartasi chiqdi")

    print("\n6) Guruhda uch kishi qor qo'shadi")
    for u in (ali, vali, malika):
        c = await do(cb_update(group, u, "add"))
    sm = await app.db.snowman(group.id)
    check(await app.db.today_contributors(group.id, game.today()) == 3, "Bugun 3 kishi qo'shgani hisoblandi")
    check(sm["kg"] > 0, f"Guruh qor odami: {sm['kg']} kg")
    check((await app.db.snowman(ali.id))["kg"] == kg1 + 20, "Guruhdagi qor shaxsiy qor odamga aralashmadi")

    print("\n7) Guruhda «Reyting» bosiladi")
    c = await do(cb_update(group, malika, "top"))
    txt = next((x[2] for x in c if x[0] == "edit_text"), "")
    check("Eng faol qorchilar" in txt and "Malika" in txt and "Vali" in txt, "Reytingda a'zolar ko'rindi")
    print("     " + txt.replace("\n", "\n     "))

    print("\n8) Guruhda /qor buyrug'i (tugmasiz)")
    c = await do(msg_update(group, malika, "/qor"))
    check(any(x[0] == "text" and "Qor qo'shdingiz" in x[2] for x in c), "Buyruq ham 2 soatlik cheklovga bo'ysunadi")

    print("\n9) Shaxsiy chatda dunyo reytingi")
    c = await do(cb_update(pchat(ali), ali, "top"))
    txt = next((x[2] for x in c if x[0] == "edit_text"), "")
    check("Eng katta qor odamlar" in txt and "o'rin" in txt, "Umumiy reyting va o'rningiz ko'rsatildi")
    print("     " + txt.replace("\n", "\n     "))

    print("\n10) Ertangi kun: Ali qo'shadi, guruhda hech kim qo'shmaydi → erish")
    tomorrow = game.today() + timedelta(days=1)
    before_g = (await app.db.snowman(group.id))["kg"]
    before_v = (await app.db.snowman(vali.id))["kg"]
    sent = await app.melt_once(bot, tomorrow)   # bugungi kun uchun tekshiruv: hamma qo'shgan → erimaydi
    show(session.take())
    check(sent == 1 and (await app.db.snowman(vali.id))["kg"] < before_v,
          "Bugun qo'shmagan Valining qor odami eridi, qo'shganlarniki erimadi")
    check((await app.db.snowman(group.id))["kg"] == before_g, "Guruh qor odami erimadi (bugun qo'shishgan)")
    res = await app.db.add_snow(ali.id, ali.id, tomorrow, now=time.time() + 86400)
    check(res and res["streak"] == 2 and res["roll"].streak_bonus == 1, "Ertasi kuni ketma-ketlik bonusi (+1 kg) berildi")
    day3 = tomorrow + timedelta(days=1)
    sent = await app.melt_once(bot, day3)
    calls = session.take()
    show(calls)
    after_g = (await app.db.snowman(group.id))["kg"]
    check(after_g < before_g and any(x[1] == group.id and "eridi" in x[2] for x in calls),
          f"Guruh qor odami eridi: {before_g} → {after_g} kg, guruhga xabar ketdi")
    sent = await app.melt_once(bot, day3)
    check(sent == 0, "Bir kunda ikki marta erimaydi")
    game.SNOW_MESSAGES = False
    b4 = (await app.db.snowman(group.id))["kg"]
    sent = await app.melt_once(bot, day3 + timedelta(days=1))
    check(sent == 0 and not session.take() and (await app.db.snowman(group.id))["kg"] < b4, "O'yin tugagan: qor eriydi, lekin xabar ketmaydi")
    game.SNOW_MESSAGES = True

    print("\n10b) 2 soatlik qor qo'shish va eslatmalar")
    hero = User(id=1050, is_bot=False, first_name="Bekzod")
    await do(msg_update(pchat(hero), hero, "/start"))
    t0 = time.time()
    r1 = await app.db.add_snow(hero.id, hero.id, game.today(), now=t0)
    r2 = await app.db.add_snow(hero.id, hero.id, game.today(), now=t0 + 3600)
    r3 = await app.db.add_snow(hero.id, hero.id, game.today(), now=t0 + 7201)
    check(r1 and r2 is None and r3, "1 soatdan keyin rad etildi, 2 soatdan keyin yana qo'shildi")
    check(r3["roll"].streak_bonus == 0 and r3["streak"] == 1, "Bir kunda ikkinchi qorga ketma-ketlik bonusi qo'shilmaydi")
    check(await app.db.wait_left(hero.id, hero.id, now=t0 + 7201 + 1800) == 5400, "Qolgan vaqt to'g'ri hisoblanadi (1 s 30 daq)")
    real_quiet = game.is_quiet
    game.is_quiet = lambda *a: False
    app.WEBAPP_URL = "https://qorodam.example"
    session.take()
    check(await app.remind_once(bot) == 0, "Vaqt kelmaguncha eslatma yuborilmaydi")
    await app.db.add_snow(GRP := group.id, hero.id, game.today(), now=t0)  # guruhda ham qo'shgan
    async with app.db.w() as s_:
        await s_.run("UPDATE members SET last_ts=? WHERE user_id=?", time.time() - 7300, hero.id)
    game.SNOW_MESSAGES = False
    check(await app.remind_once(bot) == 0 and not session.take(), "O'yin tugagan (SNOW_MESSAGES=False): eslatma ketmaydi")
    game.SNOW_MESSAGES = True
    n = await app.remind_once(bot)
    msgs = [x for x in session.take() if x[0] == "text" and x[1] == hero.id]
    check(n == 1 and msgs and "vaqti keldi" in msgs[0][2] and "Sinfdoshlar" in msgs[0][2],
          "Vaqt kelganda bitta xabarda shaxsiy va guruh qor odami eslatildi")
    check(msgs and "notify_off" in msgs[0][3], "Xabarda «🔕 Eslatmani o'chirish» tugmasi bor")
    check(await app.remind_once(bot) == 0, "Bir marta eslatilgandan keyin qayta yuborilmaydi")
    c = await do(cb_update(pchat(hero), hero, "notify_off", photo=False))
    async with app.db.w() as s_:
        await s_.run("UPDATE members SET last_ts=?, notified=0 WHERE user_id=?", time.time() - 7300, hero.id)
    check(await app.remind_once(bot) == 0, "Eslatma o'chirilsa yuborilmaydi")
    await do(msg_update(pchat(hero), hero, "/eslatma"))
    game.is_quiet = lambda *a: True
    check(await app.remind_once(bot) == 0, "Tunda (23:00–08:00) eslatma yuborilmaydi")
    game.is_quiet = lambda *a: False
    check(await app.remind_once(bot) == 1, "Ertalab kutib turgan eslatma yuboriladi")
    game.is_quiet = real_quiet
    app.WEBAPP_URL = ""
    session.take()

    print("\n10c) Yangiliklar postini hammaga yuborish (faqat admin)")
    os.environ["ADMIN_IDS"] = str(ali.id)
    app.WEBAPP_URL = "https://qorodam.example"
    c = await do(msg_update(pchat(vali), vali, "/post"))
    check(not c, "Oddiy foydalanuvchi /post buyrug'ini ishlata olmaydi")
    c = await do(msg_update(pchat(ali), ali, "/post"))
    check(any(x[0] == "text" and all(f"bc_v:{k}" in x[3] for k in app.POSTS) for x in c),
          "/post barcha postlar ro'yxatini ko'rsatadi")
    c = await do(cb_update(pchat(ali), ali, "bc_v:story", photo=False))
    total_users = len(await app.db.all_user_ids())
    check(any(x[0] == "photo" and x[2] == app.post_parts("story")[1] for x in c), "Tanlangan post namunasi (rasm + matn) keldi")
    check(any(x[0] == "text" and f"{total_users} ta" in x[2] and "bc_go:story" in x[3] for x in c),
          f"Tasdiqlash so'raldi: {total_users} ta foydalanuvchi, «Hammaga yuborish» tugmasi")
    session.blocked = {malika.id}
    await do(cb_update(pchat(ali), ali, "bc_go:story", photo=False))
    for _ in range(40):
        await asyncio.sleep(0.25)
        if not app.BROADCAST["running"]:
            break
    sent = session.take()
    got = {x[1] for x in sent if x[0] == "photo"}
    report = next((x[2] for x in sent if x[0] == "text" and "Post yuborildi" in x[2]), "")
    check(len(got) == total_users - 1 and malika.id not in got, f"Post {len(got)} ta foydalanuvchiga yetib bordi")
    check(f"<b>{total_users - 1}</b>" in report and "ochmagan): 1 ta" in report, "Adminga natija hisoboti keldi (1 ta yetib bormadi)")
    check(sum(1 for x in sent if x[0] == "photo" and x[3] == "file_id") == total_users - 2, "Rasm bir marta yuklanib, keyin qayta ishlatildi")
    session.blocked = set()
    del os.environ["ADMIN_IDS"]
    app.WEBAPP_URL = ""

    print("\n11) Bosqichlar va yangi bosqich e'loni")
    await app.db.add_bonus(malika.id, 0) if await app.db.snowman(malika.id) else None
    await do(msg_update(pchat(malika), malika, "/start"))
    await app.db.add_bonus(malika.id, 97)
    c = await do(cb_update(pchat(malika), malika, "add"))
    check(any(x[0] == "text" and "yangi bosqichga" in x[2] for x in c), "100 kg dan oshganda «Qor odam» bosqichi e'lon qilindi")

    print("\n11b) Viktorina havolasi bot orqali ochiladi (BotFather sozlamasiz ham ishlaydi)")
    app.WEBAPP_URL = "https://qorodam.example"
    qid = await app.db.create_quiz(ali.id, [{"q": f"S{i}?", "options": ["a", "b", "c", "d"], "correct": 0} for i in range(5)])
    yangi = User(id=1009, is_bot=False, first_name="Doston")
    c = await do(msg_update(pchat(yangi), yangi, f"/start q_{qid}"))
    inv = [x for x in c if x[0] == "text" and x[1] == yangi.id and "viktorina yubordi" in x[2]]
    check(inv and any(f"/?quiz={qid}" in (u or "") for u in inv[0][3]), "Do'stga «Viktorinani boshlash» tugmasi (Mini App) keldi")
    check(any(x[0] == "text" and x[1] == ali.id and "qo'shildi" in x[2] for x in c), "Viktorina egasiga taklif bonusi xabari ketdi")
    c = await do(msg_update(pchat(ali), ali, f"/start q_{qid}"))
    check(any(x[0] == "text" and "sizning viktorinangiz" in x[2] for x in c), "Egasi o'z havolasini ochsa natijalar tugmasi chiqadi")
    c = await do(msg_update(pchat(yangi), yangi, "/start q_yoq"))
    check(any(x[0] == "text" and "topilmadi" in x[2] for x in c), "Noto'g'ri havola uchun tushunarli xabar")
    app.WEBAPP_URL = ""

    print("\n12) O'yin qoidalari")
    random.seed(5)
    rolls = [game.roll_snow(1) for _ in range(10000)]
    gold = sum(r.kind == "oltin" for r in rolls) / 100
    gift = sum(r.kind == "sovga" for r in rolls) / 100
    check(8 < gold < 12 and 2 < gift < 4.5, f"Oltin qor {gold:.1f}%, Qorbobo sovg'asi {gift:.1f}% (kutilgan 10% va 3%)")
    check(game.stage_name(0) == "Qor boʻlagi" and game.stage_name(100) == "Qor odam" and game.stage_name(1000) == "Qor saroyi",
          "Bosqich chegaralari to'g'ri")
    check(game.melt_amount(3) == 3 and game.melt_amount(200) == 20 and game.melt_amount(0) == 0, "Erish miqdori to'g'ri")

    await app.db.close()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    return failed


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
