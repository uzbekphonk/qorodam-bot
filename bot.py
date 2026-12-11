"""Qor odam o'yini — Telegram bot. Ishga tushirish: python bot.py"""
import asyncio
import hashlib
import logging
import os
import time
from urllib.parse import quote

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject, CommandStart, ChatMemberUpdatedFilter, JOIN_TRANSITION, LEAVE_TRANSITION
from aiogram.types import (BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats, BotCommandScopeChat,
                           BufferedInputFile, CallbackQuery, ChatMemberUpdated, InlineKeyboardButton,
                           InlineKeyboardMarkup, InputMediaPhoto, LabeledPrice, Message, PreCheckoutQuery, Chat, User, MenuButtonWebApp, WebAppInfo)
from aiohttp import web

import webapi

import game
import render
import rewards
import texts
from db import DB

log = logging.getLogger("qorodam")
BASE = os.path.dirname(os.path.abspath(__file__))


def load_env(path=os.path.join(BASE, ".env")):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


router = Router()
db: DB = None  # main() da o'rnatiladi
BOT_USERNAME = ""
WEBAPP_URL = ""


# ---------- yordamchi ----------
def is_group(chat: Chat) -> bool:
    return chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)


def chat_title(chat: Chat, user: User | None) -> str:
    if is_group(chat):
        return chat.title or "Guruh"
    name = (user.first_name if user else None) or "Mening"
    return f"{name}ning qor odami"


def play_button(chat_id: int, group: bool) -> InlineKeyboardButton:
    if group:
        return InlineKeyboardButton(text="⛄ Oʻynash", url=f"https://t.me/{BOT_USERNAME}?startapp={webapi.encode_group(chat_id)}")
    return InlineKeyboardButton(text="⛄ Oʻynash", web_app=WebAppInfo(url=WEBAPP_URL))


STATS_BTN = InlineKeyboardButton(text="📊 Statistika", callback_data="stats")
STORY_BTN = InlineKeyboardButton(text=f"📲 Storyga qoʻyish · +{game.STORY_BONUS} kg", callback_data="story")


def keyboard(group: bool, chat_id: int = 0) -> InlineKeyboardMarkup:
    admin = not group and is_admin(chat_id)
    if WEBAPP_URL:
        rows = [[play_button(chat_id, group)]]
        if not group:
            rows.append([STORY_BTN])
            rows.append([InlineKeyboardButton(text="➕ Guruhga qoʻshish", url=f"https://t.me/{BOT_USERNAME}?startgroup=play")])
            rows.append([DONATE_BTN])
        if admin:
            rows.append([STATS_BTN])
        return InlineKeyboardMarkup(inline_keyboard=rows)
    rows = [
        [InlineKeyboardButton(text="❄️ Qor qo'shish", callback_data="add")],
        [InlineKeyboardButton(text="🏆 Reyting", callback_data="top"),
         InlineKeyboardButton(text="❓ Qoidalar", callback_data="help")],
    ]
    if group:
        rows.append([InlineKeyboardButton(text="👤 Shaxsiy qor odam", url=f"https://t.me/{BOT_USERNAME}?start=play")])
    else:
        rows.append([InlineKeyboardButton(text="🤝 Do'st taklif qilish", callback_data="invite")])
        rows.append([STORY_BTN])
        rows.append([InlineKeyboardButton(text="➕ Guruhga qo'shish", url=f"https://t.me/{BOT_USERNAME}?startgroup=play")])
        rows.append([DONATE_BTN])
        if admin:
            rows.append([STATS_BTN])
    return InlineKeyboardMarkup(inline_keyboard=rows)


DONATE_BTN = InlineKeyboardButton(text="⭐ Donat qilish", callback_data="donate")
BACK = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data="back")]])


async def ensure(chat: Chat, user: User | None):
    """Foydalanuvchi va qor odamni bazada yaratadi/yangilaydi."""
    day = game.today()
    if user and not user.is_bot:
        await db.upsert_user(user.id, user.first_name, user.username, day)
    return await db.get_snowman(chat.id, chat_title(chat, user), is_group(chat), day)


async def card_parts(chat_id: int, melted=False):
    sm = await db.snowman(chat_id)
    cnt = await db.today_contributors(chat_id, game.today())
    png = await asyncio.to_thread(render.render_card, sm["title"], sm["kg"], cnt, melted, chat_id % 1000)
    cap = texts.card_caption(sm["title"], sm["kg"], cnt, bool(sm["is_group"]), bool(WEBAPP_URL))
    return png, cap, bool(sm["is_group"])


async def send_card(bot: Bot, chat_id: int, melted=False):
    png, cap, grp = await card_parts(chat_id, melted)
    return await bot.send_photo(chat_id, BufferedInputFile(png, "qorodam.png"), caption=cap, reply_markup=keyboard(grp, chat_id))


def usable(cb: CallbackQuery) -> Message | None:
    """Tugma turgan xabar. Xabar juda eski yoki o'chirilgan bo'lsa None."""
    return cb.message if isinstance(cb.message, Message) else None


async def refresh_card(cb: CallbackQuery):
    """Tugma bosilgan kartani yangilaydi (rasm o'zgaradi)."""
    msg = usable(cb)
    if msg is None or not msg.photo:
        await send_card(cb.bot, cb.message.chat.id if cb.message else cb.from_user.id)
        return
    png, cap, grp = await card_parts(msg.chat.id)
    try:
        await msg.edit_media(InputMediaPhoto(media=BufferedInputFile(png, "qorodam.png"), caption=cap),
                             reply_markup=keyboard(grp, msg.chat.id))
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            log.warning("kartani yangilab bo'lmadi: %s", e)
            await send_card(cb.bot, msg.chat.id)
    except TelegramRetryAfter as e:
        log.info("Telegram kutishni so'radi: %s s", e.retry_after)


# ---------- buyruqlar ----------
@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    user = message.from_user
    if is_group(message.chat):
        await ensure(message.chat, user)
        await send_card(message.bot, message.chat.id)
        return
    is_new = await db.upsert_user(user.id, user.first_name, user.username, game.today())
    await ensure(message.chat, user)
    await db.set_notify(user.id, True)  # /start bosgan foydalanuvchiga eslatma yuborish mumkin
    arg = command.args or ""
    if arg.startswith("q_"):  # do'stdan kelgan viktorina havolasi
        await start_quiz_link(message, arg[2:], is_new)
        return
    if arg == "story":  # Mini App'dan: storyga qo'yish yo'riqnomasi
        await send_story_menu(message.bot, user)
        return
    if arg == "story_proof":  # Mini App'dan: skrinshot yuborish
        await ask_story_proof(message.bot, user)
        return
    if is_new and arg.startswith("s_") and arg[2:].isdigit():  # kimningdir storysidan keldi
        res = await rewards.give_story_join(message.bot, db, user.id, user.first_name, int(arg[2:]), WEBAPP_URL)
        if res:
            await message.answer(texts.story_join_welcome(res["bonus"], res["first"], res["owner_name"]))
    if is_new and arg.startswith("ref_") and arg[4:].isdigit():
        if await rewards.give_referral(message.bot, db, user.id, user.first_name, int(arg[4:]), WEBAPP_URL):
            await message.answer(f"🎁 Do'stingiz taklifi uchun sizga +{game.WELCOME_BONUS} kg sovg'a qor!")
    await send_card(message.bot, message.chat.id)


async def start_quiz_link(message: Message, quiz_id: str, is_new: bool):
    user = message.from_user
    quiz = await db.get_quiz(quiz_id[:16])
    if quiz is None:
        await message.answer("😕 Bu viktorina topilmadi.")
        await send_card(message.bot, message.chat.id)
        return
    if is_new:
        await rewards.give_referral(message.bot, db, user.id, user.first_name, quiz["owner_id"], WEBAPP_URL)
    own = quiz["owner_id"] == user.id
    if not WEBAPP_URL:
        await message.answer("Viktorina faqat Mini App'da ishlaydi.")
        return
    if own:
        text = "🧠 Bu sizning viktorinangiz. Kim sizni qanchalik bilishini Mini App'da ko'ring!"
        btn = InlineKeyboardButton(text="🧠 Natijalarni koʻrish", web_app=WebAppInfo(url=f"{WEBAPP_URL}/?open=quiz"))
    else:
        text = texts.quiz_invite(quiz["owner_name"], len(quiz["questions"]))
        btn = InlineKeyboardButton(text="🧠 Viktorinani boshlash", web_app=WebAppInfo(url=f"{WEBAPP_URL}/?quiz={quiz['id']}"))
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn]]))


@router.message(Command("qorodam"))
async def cmd_card(message: Message):
    await ensure(message.chat, message.from_user)
    await send_card(message.bot, message.chat.id)


@router.message(Command("qor"))
async def cmd_add(message: Message):
    await ensure(message.chat, message.from_user)
    res = await db.add_snow(message.chat.id, message.from_user.id, game.today())
    if res is None:
        await message.reply(texts.already_added(game.human_wait(await db.wait_left(message.chat.id, message.from_user.id))))
        return
    await message.reply(texts.roll_toast(res))
    if res["stage_up"]:
        sm = await db.snowman(message.chat.id)
        await message.answer(texts.stage_up(sm["title"], res["after"]))
    await send_card(message.bot, message.chat.id)


@router.message(Command("reyting"))
async def cmd_top(message: Message):
    await ensure(message.chat, message.from_user)
    await message.answer(await top_text(message.chat.id, is_group(message.chat)))


@router.message(Command("yordam", "help"))
async def cmd_help(message: Message):
    await message.answer(texts.RULES)


# ---------- story: storyga qo'ygan odamga bonus ----------
STORY_PNG = {}


def story_png() -> bytes:
    if BOT_USERNAME not in STORY_PNG:
        STORY_PNG[BOT_USERNAME] = render.render_story(BOT_USERNAME)
    return STORY_PNG[BOT_USERNAME]


def story_link(user_id: int) -> str:
    return f"https://t.me/{BOT_USERNAME}?start=s_{user_id}"


async def send_story_menu(bot: Bot, user: User):
    await db.upsert_user(user.id, user.first_name, user.username, game.today())
    await db.get_snowman(user.id, f"{user.first_name}ning qor odami", False, game.today())
    link = story_link(user.id)
    nxt = await db.story_next(user.id, game.today())
    text = texts.story_intro(link, nxt, await db.story_joined_count(user.id), await db.story_has_pending(user.id))
    rows = []
    if WEBAPP_URL:
        rows.append([InlineKeyboardButton(text="📲 Storyga qoʻyish", web_app=WebAppInfo(url=f"{WEBAPP_URL}/?open=story"))])
    rows.append([InlineKeyboardButton(text="📸 Skrinshot yuborish", callback_data="story:proof")])
    png = await asyncio.to_thread(story_png)
    await bot.send_photo(user.id, BufferedInputFile(png, "story.png"))
    await bot.send_message(user.id, text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
                           disable_web_page_preview=True)


async def ask_story_proof(bot: Bot, user: User):
    nxt = await db.story_next(user.id, game.today())
    if nxt:
        await bot.send_message(user.id, texts.story_wait(nxt))
        return
    if await db.story_has_pending(user.id):
        await bot.send_message(user.id, texts.STORY_ALREADY_PENDING)
        return
    await db.story_await(user.id)
    await bot.send_message(user.id, texts.STORY_SEND_PROOF)


@router.message(Command("story"))
async def cmd_story(message: Message):
    if is_group(message.chat):
        return
    await send_story_menu(message.bot, message.from_user)


@router.callback_query(F.data == "story")
async def cb_story(cb: CallbackQuery):
    await cb.answer()
    try:
        await send_story_menu(cb.bot, cb.from_user)
    except TelegramForbiddenError:
        pass


@router.callback_query(F.data == "story:proof")
async def cb_story_proof(cb: CallbackQuery):
    await cb.answer()
    await ask_story_proof(cb.bot, cb.from_user)


async def story_reviewers() -> set:
    return admin_ids() | {r["user_id"] for r in await db.staff_list()}


@router.message(F.photo, F.chat.type == ChatType.PRIVATE)
async def on_photo(message: Message):
    """Story skrinshoti: «Skrinshot yuborish» bosilgandan keyin kelgan rasm."""
    user = message.from_user
    file_id = message.photo[-1].file_id
    sub_id = await db.story_submit(user.id, file_id)
    if sub_id is None:
        return  # boshqa rasm — e'tibor bermaymiz
    await message.answer(texts.STORY_PROOF_RECEIVED)
    caption = texts.story_review_caption(await db.get_user(user.id), sub_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"story:ok:{sub_id}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"story:no:{sub_id}")]])
    for rid in await story_reviewers():
        try:
            await message.bot.send_photo(rid, file_id, caption=caption, reply_markup=kb)
        except (TelegramForbiddenError, TelegramBadRequest) as e:
            log.info("story skrinshoti %s ga yuborilmadi: %s", rid, e)


@router.callback_query(F.data.startswith("story:ok:") | F.data.startswith("story:no:"))
async def cb_story_review(cb: CallbackQuery):
    if not (is_admin(cb.from_user.id) or await db.is_staff(cb.from_user.id)):
        await cb.answer("Bu boʻlim faqat admin uchun.", show_alert=True)
        return
    try:
        sub_id = int(cb.data.rsplit(":", 1)[1])
    except ValueError:
        await cb.answer()
        return
    res = await db.story_review(sub_id, cb.data.startswith("story:ok:"), cb.from_user.id, game.today())
    if res is None:
        await cb.answer("Ariza topilmadi", show_alert=True)
        return
    who = texts.esc(cb.from_user.first_name or "admin")
    if res["status"] == "already":
        note, toast = f"ℹ️ Avval koʻrib chiqilgan ({res['was']})", "Bu ariza allaqachon koʻrib chiqilgan"
    elif res["status"] == "approved":
        note, toast = f"✅ {who} tasdiqladi: +{game.STORY_BONUS} kg berildi", "Tasdiqlandi"
        try:
            await cb.bot.send_message(res["user_id"], texts.story_approved(res["kg"]))
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
    elif res["status"] == "dup":
        nxt = await db.story_next(res["user_id"], game.today())
        note, toast = "ℹ️ Bu hafta bonus allaqachon berilgan", "Bu hafta allaqachon olgan"
        try:
            await cb.bot.send_message(res["user_id"], texts.story_wait(nxt) if nxt else texts.STORY_PROOF_RECEIVED)
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
    else:
        note, toast = f"❌ {who} rad etdi", "Rad etildi"
        try:
            await cb.bot.send_message(res["user_id"], texts.STORY_REJECTED)
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
    msg = usable(cb)
    if msg is not None:
        try:
            await msg.edit_caption(caption=(msg.html_text or "") + f"\n\n{note}", reply_markup=None)
        except TelegramBadRequest:
            pass
    await cb.answer(toast)


# ---------- e'lon (faqat admin) ----------
ANN_DIR = os.path.join(BASE, "announcements")
BROADCAST = {"running": False}


def admin_ids() -> set:
    return {int(x) for x in os.environ.get("ADMIN_IDS", "").replace(" ", "").split(",") if x.lstrip("-").isdigit()}


def is_admin(user_id: int) -> bool:
    return user_id in admin_ids()


# /post -> barcha postlar ro'yxati (tanlab yuboriladi); /post <nomi> -> to'g'ridan-to'g'ri o'sha post.
# Har bir post: announcements/<fayl>.html + .png. Yangi post qo'shish: shu ro'yxatning boshiga yozing.
POSTS = {
    "instagram": "instagram",
    "10tonna": "10tonna",
    "story": "story_post",
    "rahmat200": "rahmat200",
    "yangiliklar": "yangiliklar",
}
POST_TITLES = {
    "instagram": "📸 Instagram'ga obuna · +50 kg",
    "10tonna": "❄️ 10 tonna qor",
    "story": "📲 Storyga qoʻyish yoʻriqnomasi",
    "rahmat200": "🎉 Bir kunda 200+ oʻyinchi",
    "yangiliklar": "🆕 Yangiliklar (2 soat, viktorina)",
}
DEFAULT_POST = "story"


def post_parts(name: str = DEFAULT_POST):
    base = POSTS.get(name, POSTS[DEFAULT_POST])
    with open(os.path.join(ANN_DIR, base + ".html"), encoding="utf-8") as f:
        caption = f.read().strip()
    with open(os.path.join(ANN_DIR, base + ".png"), "rb") as f:
        photo = f.read()
    if name == "story":
        btn = InlineKeyboardButton(text="📲 Storyga qoʻyish", web_app=WebAppInfo(url=f"{WEBAPP_URL}/?open=story")) \
            if WEBAPP_URL else InlineKeyboardButton(text="📲 Storyga qoʻyish", callback_data="story")
        return photo, caption, InlineKeyboardMarkup(inline_keyboard=[[btn]])
    if name == "instagram":
        return photo, caption, ig_keyboard()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⛄ Oʻynash", web_app=WebAppInfo(url=WEBAPP_URL))]]) \
        if WEBAPP_URL else None
    return photo, caption, kb


# ---------- Instagram'ga obuna bonusi ----------
def ig_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📸 Instagram'ga obuna boʻlish", url=game.IG_URL)],
        [InlineKeyboardButton(text=f"🎁 Obuna boʻldim · +{game.IG_BONUS} kg olish", callback_data="ig")]])


@router.message(Command("instagram"))
async def cmd_instagram(message: Message):
    if is_group(message.chat):
        return
    await message.answer(f"📸 Instagram sahifamizga obuna boʻling va <b>+{game.IG_BONUS} kg</b> bonus oling!\n\n"
                         "1️⃣ Pastdagi tugma orqali sahifani oching va obuna boʻling\n"
                         "2️⃣ Qaytib «Obuna boʻldim» tugmasini bosing", reply_markup=ig_keyboard())


@router.callback_query(F.data == "ig")
async def cb_ig(cb: CallbackQuery):
    user = cb.from_user
    await db.upsert_user(user.id, user.first_name, user.username, game.today())
    await db.get_snowman(user.id, f"{user.first_name}ning qor odami", False, game.today())
    res = await db.ig_claim(user.id, game.today())
    if res == "already":
        await cb.answer("Bu bonusni allaqachon olgansiz 🙂", show_alert=True)
        return
    if res == "nosnow":
        await cb.answer("Avval botda /start bosing.", show_alert=True)
        return
    await cb.answer(f"🎉 +{game.IG_BONUS} kg qoʻshildi!", show_alert=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⛄ Qor odamimni koʻrish", web_app=WebAppInfo(url=WEBAPP_URL))]]) \
        if WEBAPP_URL else None
    try:
        await cb.bot.send_message(user.id, f"🎉 Instagram'ga obuna boʻlganingiz uchun rahmat!\n"
                                           f"Qor odamingizga <b>+{game.IG_BONUS} kg</b> qoʻshildi. Endi u <b>{res} kg</b> ⛄",
                                  reply_markup=kb)
    except (TelegramForbiddenError, TelegramBadRequest):
        pass


# ---------- Telegram Stars donat ----------
def donate_keyboard():
    a = game.DONATE_AMOUNTS
    rows = [[InlineKeyboardButton(text=f"{x} ⭐", callback_data=f"don:{x}") for x in a[i:i + 3]] for i in range(0, len(a), 3)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_donate_invoice(bot: Bot, chat_id: int, stars: int):
    await bot.send_invoice(chat_id, title=texts.DONATE_TITLE, description=texts.donate_desc(stars),
                           payload=f"donate:{stars}", currency="XTR", provider_token="",
                           prices=[LabeledPrice(label=f"{stars} ⭐ donat", amount=stars)])


@router.message(Command("donat", "donate"))
async def cmd_donate(message: Message, command: CommandObject):
    if is_group(message.chat):
        await message.reply("⭐ Donat qilish uchun botga shaxsiyda yozing: /donat")
        return
    arg = (command.args or "").strip()
    if arg:
        if not arg.isdigit() or not game.DONATE_MIN <= int(arg) <= game.DONATE_MAX:
            await message.answer(f"Summani {game.DONATE_MIN} dan {game.DONATE_MAX} gacha ⭐ qilib yozing. Masalan: <code>/donat 77</code>")
            return
        await send_donate_invoice(message.bot, message.chat.id, int(arg))
        return
    await message.answer(texts.DONATE, reply_markup=donate_keyboard())


@router.callback_query(F.data == "donate")
async def cb_donate_menu(cb: CallbackQuery):
    await cb.answer()
    await cb.bot.send_message(cb.from_user.id, texts.DONATE, reply_markup=donate_keyboard())


@router.callback_query(F.data.startswith("don:"))
async def cb_donate(cb: CallbackQuery):
    try:
        stars = int(cb.data.split(":", 1)[1])
    except ValueError:
        await cb.answer()
        return
    if stars not in game.DONATE_AMOUNTS:
        await cb.answer()
        return
    await cb.answer()
    await send_donate_invoice(cb.bot, cb.from_user.id, stars)


@router.pre_checkout_query()
async def on_pre_checkout(q: PreCheckoutQuery):
    ok = q.currency == "XTR" and (q.invoice_payload or "").startswith("donate:")
    await q.answer(ok=ok, error_message=None if ok else "Bu toʻlov eskirgan. /donat ni qayta bosing.")


@router.message(F.successful_payment)
async def on_paid(message: Message):
    p = message.successful_payment
    user = message.from_user
    stars = p.total_amount
    await db.upsert_user(user.id, user.first_name, user.username, game.today())
    await db.get_snowman(user.id, f"{user.first_name}ning qor odami", False, game.today())
    kg = await db.add_donation(p.telegram_payment_charge_id, user.id, stars, game.today(), time.time())
    if kg is None:
        return  # bu to'lov allaqachon hisoblangan
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⛄ Qor odamimni koʻrish", web_app=WebAppInfo(url=WEBAPP_URL))]]) \
        if WEBAPP_URL else None
    await message.answer(texts.donate_thanks(user.first_name or "doʻstim", stars, kg), reply_markup=kb)
    for aid in admin_ids():
        try:
            await message.bot.send_message(aid, texts.donate_admin(user, stars, p.telegram_payment_charge_id))
        except (TelegramForbiddenError, TelegramBadRequest):
            pass


@router.message(Command("paysupport"))
async def cmd_paysupport(message: Message):
    if is_group(message.chat):
        return
    await message.answer(texts.PAYSUPPORT)


@router.message(Command("refund"))
async def cmd_refund(message: Message, command: CommandObject):
    if is_group(message.chat) or not is_admin(message.from_user.id):
        return
    parts = (command.args or "").split()
    if len(parts) != 2 or not parts[0].isdigit():
        await message.answer("Ishlatish: <code>/refund USER_ID CHEK_ID</code> (donat xabarida tayyor turadi)")
        return
    uid, charge = int(parts[0]), parts[1]
    don = await db.get_donation(charge)
    if don is None or don["user_id"] != uid:
        await message.answer("Bunday donat topilmadi.")
        return
    if don["refunded"]:
        await message.answer("Bu donat allaqachon qaytarilgan.")
        return
    try:
        await message.bot.refund_star_payment(user_id=uid, telegram_payment_charge_id=charge)
    except TelegramBadRequest as e:
        await message.answer(f"Qaytarib boʻlmadi: <code>{e.message}</code>")
        return
    await db.mark_refunded(charge)
    await message.answer(f"✅ {don['stars']} ⭐ qaytarildi, sovgʻa qilingan {don['kg']} kg olib tashlandi.")


@router.message(Command("id"))
async def cmd_id(message: Message):
    await message.answer(f"🆔 Sizning Telegram ID: <code>{message.from_user.id}</code>")


# ---------- admin statistikasi (📊 tugma va /stat) ----------
STATS_KB = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🔄 Yangilash", callback_data="stats:refresh")],
    [InlineKeyboardButton(text="👥 Ruxsatlar", callback_data="staff")]])


async def stats_text() -> str:
    from datetime import datetime
    now = datetime.now(game.TZ).strftime("%d.%m.%Y %H:%M")
    return texts.admin_stats(await db.stats(game.today()), now)


@router.message(Command("stat", "statistika"))
async def cmd_stat(message: Message):
    if is_group(message.chat) or not is_admin(message.from_user.id):
        return  # oddiy foydalanuvchilar uchun bu buyruq yo'q
    await message.answer(await stats_text(), reply_markup=STATS_KB)


@router.callback_query(F.data.in_({"stats", "stats:refresh"}))
async def cb_stats(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Bu boʻlim faqat admin uchun.", show_alert=True)
        return
    text = await stats_text()
    msg = usable(cb)
    if cb.data == "stats:refresh" and msg is not None:
        try:
            await msg.edit_text(text, reply_markup=STATS_KB)
        except TelegramBadRequest as e:
            if "not modified" not in str(e):
                raise
        await cb.answer("Yangilandi")
        return
    await cb.bot.send_message(cb.from_user.id, text, reply_markup=STATS_KB)
    await cb.answer()


# ---------- ruxsatlar: reytingdan o'yinchilarga yozish ----------
async def staff_view():
    rows = await db.staff_list()
    kb = [[InlineKeyboardButton(text=f"❌ {(r['first_name'] or r['user_id'])}"[:40], callback_data=f"staff:del:{r['user_id']}")]
          for r in rows[:30]]
    return texts.staff_list(rows), InlineKeyboardMarkup(inline_keyboard=kb) if kb else None


@router.message(Command("ruxsat"))
async def cmd_staff(message: Message, command: CommandObject):
    if is_group(message.chat) or not is_admin(message.from_user.id):
        return
    if not command.args:
        text, kb = await staff_view()
        await message.answer(text, reply_markup=kb, disable_web_page_preview=True)
        return
    u = await db.find_user(command.args)
    if u is None:
        await message.answer(texts.STAFF_NOT_FOUND)
        return
    if await db.add_staff(u["user_id"], message.from_user.id, game.today()):
        try:
            await message.bot.send_message(u["user_id"], texts.STAFF_GRANTED_NOTICE)
        except (TelegramForbiddenError, TelegramBadRequest):
            pass
    await message.answer(texts.staff_added(u))


@router.message(Command("ruxsat_ol"))
async def cmd_staff_remove(message: Message, command: CommandObject):
    if is_group(message.chat) or not is_admin(message.from_user.id):
        return
    u = await db.find_user(command.args or "")
    if u is None or not await db.remove_staff(u["user_id"]):
        await message.answer("Bu odamda ruxsat yo'q edi.")
        return
    await message.answer(texts.staff_removed(u))


@router.callback_query(F.data == "staff")
async def cb_staff(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Bu boʻlim faqat admin uchun.", show_alert=True)
        return
    text, kb = await staff_view()
    await cb.bot.send_message(cb.from_user.id, text, reply_markup=kb, disable_web_page_preview=True)
    await cb.answer()


@router.callback_query(F.data.startswith("staff:del:"))
async def cb_staff_del(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Bu boʻlim faqat admin uchun.", show_alert=True)
        return
    try:
        uid = int(cb.data.rsplit(":", 1)[1])
    except ValueError:
        await cb.answer()
        return
    await db.remove_staff(uid)
    text, kb = await staff_view()
    msg = usable(cb)
    try:
        if msg is not None:
            await msg.edit_text(text, reply_markup=kb, disable_web_page_preview=True)
        else:
            await cb.bot.send_message(cb.from_user.id, text, reply_markup=kb, disable_web_page_preview=True)
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            raise
    await cb.answer("Olib tashlandi")


def posts_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=POST_TITLES.get(k, k), callback_data=f"bc_v:{k}")] for k in POSTS])


async def show_post(message: Message, name: str):
    photo, caption, kb = post_parts(name)
    await message.answer_photo(BufferedInputFile(photo, "post.png"), caption=caption, reply_markup=kb)
    n = len(await db.all_user_ids())
    confirm = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"✅ Hammaga yuborish ({n})", callback_data=f"bc_go:{name}"),
        InlineKeyboardButton(text="❌ Bekor", callback_data="bc_no")]])
    await message.answer(f"👆 Post shunday ko'rinadi.\nBotdagi <b>{n} ta</b> foydalanuvchiga yuborilsinmi?", reply_markup=confirm)


@router.message(Command("post"))
async def cmd_post(message: Message):
    if is_group(message.chat) or not is_admin(message.from_user.id):
        return
    arg = (message.text or "").split(maxsplit=1)
    name = arg[1].strip().lower() if len(arg) > 1 else None
    if name in POSTS:
        await show_post(message, name)
        return
    head = "Bunday post yoʻq. " if name else ""
    await message.answer(head + "📢 <b>Qaysi postni yuboramiz?</b>\nTanlang — avval koʻrinishini koʻrsataman.",
                         reply_markup=posts_keyboard())


@router.callback_query(F.data.startswith("bc_v:"))
async def cb_bc_view(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer()
        return
    name = cb.data.split(":", 1)[1]
    if name not in POSTS:
        await cb.answer("Post topilmadi", show_alert=True)
        return
    await cb.answer()
    await show_post(cb.message, name)


@router.callback_query(F.data == "bc_no")
async def cb_bc_no(cb: CallbackQuery):
    await cb.answer("Bekor qilindi")
    if usable(cb):
        await cb.message.edit_text("❌ Post yuborilmadi.")


@router.callback_query(F.data.startswith("bc_go"))
async def cb_bc_go(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer()
        return
    if BROADCAST["running"]:
        await cb.answer("Post hozir yuborilmoqda…", show_alert=True)
        return
    BROADCAST["running"] = True
    await cb.answer("Yuborish boshlandi")
    if usable(cb):
        await cb.message.edit_text("⏳ Post yuborilmoqda… Tugagach natijani yozaman.")
    name = cb.data.split(":", 1)[1] if ":" in cb.data else DEFAULT_POST
    asyncio.create_task(broadcast(cb.bot, cb.from_user.id, name))


async def broadcast(bot: Bot, admin_id: int, name: str = DEFAULT_POST) -> dict:
    """Postni barcha foydalanuvchilarga yuboradi (sekundiga ~20 ta, Telegram cheklovi ichida)."""
    stats = {"ok": 0, "blocked": 0, "failed": 0}
    try:
        photo, caption, kb = post_parts(name)
        file_id = None
        for uid in await db.all_user_ids():
            for _ in range(3):
                try:
                    media = file_id or BufferedInputFile(photo, "post.png")
                    msg = await bot.send_photo(uid, media, caption=caption, reply_markup=kb)
                    if file_id is None and msg.photo:
                        file_id = msg.photo[-1].file_id   # rasmni qayta yuklamaslik uchun
                    stats["ok"] += 1
                    break
                except TelegramRetryAfter as e:
                    await asyncio.sleep(e.retry_after + 1)
                except TelegramForbiddenError:
                    stats["blocked"] += 1
                    break
                except Exception as e:
                    log.info("post yuborilmadi %s: %s", uid, e)
                    stats["failed"] += 1
                    break
            await asyncio.sleep(0.05)
        await bot.send_message(admin_id, f"✅ Post yuborildi: <b>{stats['ok']}</b> ta\n"
                                         f"🚫 Botni bloklagan: {stats['blocked']} ta\n⚠️ Boshqa xato: {stats['failed']} ta")
    finally:
        BROADCAST["running"] = False
    return stats


@router.message(Command("eslatma"))
async def cmd_notify(message: Message):
    await db.upsert_user(message.from_user.id, message.from_user.first_name, message.from_user.username, game.today())
    await db.set_notify(message.from_user.id, True)
    await message.answer(texts.NOTIFY_ON)


@router.callback_query(F.data == "notify_off")
async def cb_notify_off(cb: CallbackQuery):
    await db.set_notify(cb.from_user.id, False)
    await cb.answer(texts.NOTIFY_OFF, show_alert=True)
    try:
        await cb.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass


@router.message(F.migrate_to_chat_id)
async def on_migrate(message: Message):
    await db.migrate_chat(message.chat.id, message.migrate_to_chat_id)


@router.my_chat_member(ChatMemberUpdatedFilter(JOIN_TRANSITION))
async def on_added(event: ChatMemberUpdated):
    if not is_group(event.chat):
        await db.set_active(event.chat.id, True)  # botni blokdan chiqardi
        return
    await db.get_snowman(event.chat.id, event.chat.title or "Guruh", True, game.today())
    await db.set_active(event.chat.id, True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⛄ Qor odamni ko'rsatish", callback_data="back")]])
    try:
        await event.bot.send_message(event.chat.id, texts.welcome_group(), reply_markup=kb)
    except (TelegramForbiddenError, TelegramBadRequest) as e:
        log.warning("guruhga yozib bo'lmadi: %s", e)


@router.my_chat_member(ChatMemberUpdatedFilter(LEAVE_TRANSITION))
async def on_removed(event: ChatMemberUpdated):
    await db.set_active(event.chat.id, False)


# ---------- tugmalar ----------
@router.callback_query(F.data == "add")
async def cb_add(cb: CallbackQuery):
    chat = cb.message.chat if cb.message else None
    if chat is None:
        await cb.answer()
        return
    await ensure(chat, cb.from_user)
    res = await db.add_snow(chat.id, cb.from_user.id, game.today())
    if res is None:
        await cb.answer(texts.already_added(game.human_wait(await db.wait_left(chat.id, cb.from_user.id))), show_alert=True)
        return
    await cb.answer(texts.roll_toast(res), show_alert=res["roll"].kind != "oddiy")
    await refresh_card(cb)
    if res["stage_up"]:
        sm = await db.snowman(chat.id)
        await cb.bot.send_message(chat.id, texts.stage_up(sm["title"], res["after"]))


@router.callback_query(F.data == "bonus")
async def cb_bonus(cb: CallbackQuery):
    """Taklif xabaridagi «Qor qo'shish»: qo'shimcha imkoniyat bilan shaxsiy qor odamga qor qo'shadi."""
    user = cb.from_user
    await db.upsert_user(user.id, user.first_name, user.username, game.today())
    await db.get_snowman(user.id, f"{user.first_name}ning qor odami", False, game.today())
    res = await db.use_bonus(user.id, user.id)
    if res is None:
        await cb.answer(texts.NO_CHANCES, show_alert=True)
        return
    await cb.answer(texts.roll_toast(res), show_alert=res["roll"].kind != "oddiy")
    if usable(cb):
        kb = rewards.bonus_keyboard(WEBAPP_URL) if res["left"] else (
            InlineKeyboardMarkup(inline_keyboard=[[play_button(user.id, False)]]) if WEBAPP_URL else None)
        try:
            await cb.message.edit_text((cb.message.html_text or "").split("\n\n👇")[0] + "\n\n" + texts.bonus_used(res),
                                       reply_markup=kb)
        except TelegramBadRequest:
            await cb.message.answer(texts.bonus_used(res), reply_markup=kb)
    if res["stage_up"]:
        await cb.bot.send_message(user.id, texts.stage_up(f"{user.first_name}ning qor odami", res["after"]))


async def top_text(chat_id: int, group: bool) -> str:
    place = await db.place_of(chat_id)
    if group:
        return texts.group_top(await db.top_members(chat_id), place)
    sm = await db.snowman(chat_id)
    return texts.global_top(await db.top_snowmen(), place, sm["kg"])


async def show_text_on_card(cb: CallbackQuery, text: str):
    if usable(cb) is None:
        await cb.bot.send_message(cb.message.chat.id if cb.message else cb.from_user.id, text)
        await cb.answer()
        return
    try:
        if cb.message.photo:
            await cb.message.edit_caption(caption=text, reply_markup=BACK)
        else:
            await cb.message.answer(text)
    except TelegramBadRequest:
        await cb.message.answer(text)
    await cb.answer()


@router.callback_query(F.data == "top")
async def cb_top(cb: CallbackQuery):
    if cb.message is None:
        await cb.answer()
        return
    await ensure(cb.message.chat, cb.from_user)
    await show_text_on_card(cb, await top_text(cb.message.chat.id, is_group(cb.message.chat)))


@router.callback_query(F.data == "help")
async def cb_help(cb: CallbackQuery):
    await show_text_on_card(cb, texts.RULES)


@router.callback_query(F.data == "back")
async def cb_back(cb: CallbackQuery):
    await cb.answer()
    await refresh_card(cb)


@router.callback_query(F.data == "invite")
async def cb_invite(cb: CallbackQuery):
    link = f"https://t.me/{BOT_USERNAME}?start=ref_{cb.from_user.id}"
    share = f"https://t.me/share/url?url={quote(link)}&text={quote(texts.SHARE_TEXT)}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📤 Do'stlarga yuborish", url=share)]])
    await cb.bot.send_message(cb.message.chat.id if cb.message else cb.from_user.id,
                              texts.invite(link, await db.referral_count(cb.from_user.id)), reply_markup=kb,
                              disable_web_page_preview=True)
    await cb.answer()


# ---------- erish (fon vazifasi) ----------
async def melt_once(bot: Bot, day=None):
    sent = 0
    for m in await db.run_melt(day or game.today()):
        if not m["active"]:
            continue
        try:
            btn = play_button(m["chat_id"], m["is_group"]) if WEBAPP_URL else \
                InlineKeyboardButton(text="❄️ Qor qo'shish", callback_data="add")
            await bot.send_message(m["chat_id"], texts.melt_notice(m["lost"], m["kg"], m["is_group"]),
                                   reply_markup=InlineKeyboardMarkup(inline_keyboard=[[btn]]))
            sent += 1
        except (TelegramForbiddenError, TelegramBadRequest):
            await db.set_active(m["chat_id"], False)
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
        await asyncio.sleep(0.05)
    return sent


async def melt_loop(bot: Bot, every: int = 300):
    while True:
        try:
            await melt_once(bot)
        except Exception:
            log.exception("erish vazifasida xato")
        await asyncio.sleep(every)


async def remind_once(bot: Bot, now=None) -> int:
    """Qor qo'shish vaqti kelganlarga shaxsiy xabar yuboradi (tunda emas). Yuborilganlar sonini qaytaradi."""
    if game.is_quiet():
        return 0
    rows = await db.due_reminders(now)
    if not rows:
        return 0
    by_user = {}
    for r in rows:
        by_user.setdefault(r["user_id"], []).append(r)
    sent = 0
    for user_id, items in by_user.items():
        kb_rows = []
        if WEBAPP_URL:
            kb_rows.append([InlineKeyboardButton(text="❄️ Qor qoʻshish", web_app=WebAppInfo(url=WEBAPP_URL))])
            for r in items:
                if r["is_group"]:
                    kb_rows.append([InlineKeyboardButton(text=f"👥 {r['title'][:28]}",
                                                         url=f"https://t.me/{BOT_USERNAME}?startapp={webapi.encode_group(r['chat_id'])}")])
        kb_rows.append([InlineKeyboardButton(text="🔕 Eslatmani oʻchirish", callback_data="notify_off")])
        try:
            await bot.send_message(user_id, texts.reminder([(r["title"], bool(r["is_group"])) for r in items]),
                                   reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))
            sent += 1
        except TelegramForbiddenError:
            await db.set_notify(user_id, False)   # botni bloklagan yoki hech qachon ochmagan
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
            continue                               # keyingi aylanishda qayta urinadi
        except TelegramBadRequest as e:
            log.info("eslatma yuborilmadi %s: %s", user_id, e)
        await db.mark_notified([(r["chat_id"], user_id) for r in items])
        await asyncio.sleep(0.05)
    return sent


async def remind_loop(bot: Bot, every: int = 60):
    while True:
        try:
            await remind_once(bot)
        except Exception:
            log.exception("eslatma vazifasida xato")
        await asyncio.sleep(every)


async def setup_commands(bot: Bot):
    private = [BotCommand(command="start", description="O'yinni boshlash"),
               BotCommand(command="qor", description="Qor qo'shish"),
               BotCommand(command="reyting", description="Reyting"),
               BotCommand(command="yordam", description="Qoidalar"),
               BotCommand(command="eslatma", description="Eslatmalarni yoqish"),
               BotCommand(command="story", description="Storyga qo'yib +30 kg olish"),
               BotCommand(command="donat", description="⭐ Stars bilan qo'llab-quvvatlash"),
               BotCommand(command="paysupport", description="To'lovlar bo'yicha yordam")]
    group = [BotCommand(command="qorodam", description="Guruh qor odamini ko'rsatish"),
             BotCommand(command="qor", description="Qor qo'shish"),
             BotCommand(command="reyting", description="Eng faol qorchilar"),
             BotCommand(command="yordam", description="Qoidalar")]
    await bot.set_my_commands(private, BotCommandScopeAllPrivateChats())
    await bot.set_my_commands(group, BotCommandScopeAllGroupChats())
    admin = private + [BotCommand(command="stat", description="📊 Statistika (admin)"),
                       BotCommand(command="ruxsat", description="👥 Reytingdan yozish ruxsati (admin)"),
                       BotCommand(command="post", description="📣 Hammaga post (admin)")]
    for admin_id in admin_ids():
        try:
            await bot.set_my_commands(admin, BotCommandScopeChat(chat_id=admin_id))
        except (TelegramBadRequest, TelegramForbiddenError) as e:
            log.warning("admin %s uchun buyruqlar o'rnatilmadi: %s", admin_id, e)


def start_tunnel(port: int, url: str) -> str:
    """NGROK_AUTHTOKEN berilgan bo'lsa, kompyuterni internetga HTTPS orqali ochadi."""
    from urllib.parse import urlparse
    from pyngrok import conf, ngrok
    conf.get_default().auth_token = os.environ["NGROK_AUTHTOKEN"].strip()
    conf.get_default().log_event_callback = None
    domain = urlparse(url).hostname if url else None
    if domain and not domain.endswith((".ngrok-free.app", ".ngrok.app", ".ngrok.dev", ".ngrok.io")):
        domain = None  # o'z domeningiz ngrok'ga tegishli emas, ngrok o'zi manzil beradi
    opts = {"domain": domain} if domain else {}
    tunnel = ngrok.connect(port, "http", **opts)
    public = tunnel.public_url.replace("http://", "https://")
    log.info("Tunnel ochildi: %s", public)
    return public


def start_cloudflare(port: int) -> str:
    """Ro'yxatdan o'tmasdan vaqtinchalik HTTPS manzil ochadi (har ishga tushganda manzil yangi bo'ladi)."""
    from pycloudflared import try_cloudflare
    urls = try_cloudflare(port=port, verbose=False)
    return urls.tunnel.rstrip("/")


async def main():
    global db, BOT_USERNAME, WEBAPP_URL
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    load_env()
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token or token.startswith("BU_YERGA"):
        raise SystemExit("BOT_TOKEN topilmadi. .env fayliga (yoki Render > Environment ga) BOT_TOKEN=... ni yozing.")
    port = int(os.environ.get("PORT", "8080"))
    # Render o'zi tashqi manzilni beradi — u holda webhook rejimi (bot uxlasa ham Telegram uyg'otadi)
    render_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    webhook_mode = bool(render_url) or os.environ.get("WEBHOOK", "") == "1"
    WEBAPP_URL = (os.environ.get("WEBAPP_URL", "").strip() or render_url).rstrip("/")
    tunnel = os.environ.get("TUNNEL", "cloudflare").strip().lower()
    if not webhook_mode:
        try:
            if os.environ.get("NGROK_AUTHTOKEN", "").strip():
                WEBAPP_URL = await asyncio.to_thread(start_tunnel, port, WEBAPP_URL)
            elif not WEBAPP_URL and tunnel == "cloudflare":
                WEBAPP_URL = await asyncio.to_thread(start_cloudflare, port)
        except Exception as e:
            log.warning("Tunnel ochilmadi (%s). Bot Mini App'siz, faqat chatda ishlaydi.", e)
            WEBAPP_URL = ""
    if WEBAPP_URL and not WEBAPP_URL.startswith("https://"):
        raise SystemExit("WEBAPP_URL https:// bilan boshlanishi kerak.")

    db_url = os.environ.get("DATABASE_URL", "").strip() or None
    db = DB(os.environ.get("DB_PATH", os.path.join(BASE, "qorodam.db")), url=db_url)
    await db.open()
    log.info("Baza: %s", "PostgreSQL" if db_url else "SQLite")
    bot = Bot(token, default=DefaultBotProperties(parse_mode="HTML"))
    me = await bot.get_me()
    BOT_USERNAME = me.username
    log.info("Bot: @%s", me.username)
    await setup_commands(bot)

    dp = Dispatcher()
    dp.include_router(router)
    api = webapi.Api(bot, db, token, lambda: BOT_USERNAME, lambda: WEBAPP_URL, admin_ids)
    app = webapi.make_app(api)
    if WEBAPP_URL:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="⛄ Oʻynash", web_app=WebAppInfo(url=WEBAPP_URL)))
        print("\n" + "=" * 64 + f"\n  MINI APP MANZILI:  {WEBAPP_URL}\n"
              "  Guruhda ishlashi uchun shu manzilni BotFather'ga qo'ying:\n"
              "  /mybots -> bot -> Bot Settings -> Configure Mini App -> URL\n" + "=" * 64 + "\n", flush=True)
    else:
        log.warning("Mini App manzili yo'q: bot faqat chatda ishlaydi.")

    task = asyncio.create_task(melt_loop(bot))
    task2 = asyncio.create_task(remind_loop(bot))
    runner = None
    try:
        if webhook_mode:
            from aiogram.webhook.aiohttp_server import SimpleRequestHandler
            secret = hashlib.sha256(token.encode()).hexdigest()[:48]
            SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=secret).register(app, path="/tg/webhook")
            runner = web.AppRunner(app)
            await runner.setup()
            await web.TCPSite(runner, "0.0.0.0", port).start()
            await bot.set_webhook(f"{WEBAPP_URL}/tg/webhook", secret_token=secret,
                                  allowed_updates=dp.resolve_used_update_types())
            log.info("Webhook rejimi: %s/tg/webhook (port %s)", WEBAPP_URL, port)
            await asyncio.Event().wait()
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            if WEBAPP_URL:
                runner = web.AppRunner(app)
                await runner.setup()
                await web.TCPSite(runner, "0.0.0.0", port).start()
            await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        task.cancel()
        task2.cancel()
        if runner:
            await runner.cleanup()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
