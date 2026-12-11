"""Taklif (referal) va viktorina sovg'alari — bot ham, Mini App ham shu yerdan foydalanadi."""
import logging

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

import game
import texts

log = logging.getLogger("qorodam.rewards")


async def lang_of(db, user_id: int) -> str:
    try:
        return texts.norm(await db.get_lang(user_id)) if db else texts.DEFAULT
    except Exception:
        return texts.DEFAULT


def bonus_keyboard(webapp_url: str = "") -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=texts.BTN_ADD, callback_data="bonus")]]
    if webapp_url:
        rows.append([InlineKeyboardButton(text=texts.BTN_SEE_SNOWMAN, web_app=WebAppInfo(url=webapp_url))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def give_referral(bot: Bot, db, new_user_id: int, new_user_name: str, ref_id: int, webapp_url: str = "",
                        welcome: bool = True) -> bool:
    """Yangi o'yinchi ref_id havolasi orqali keldi: taklif qilganga +20 kg va +1 imkoniyat, yangi o'yinchiga +10 kg."""
    if not ref_id or ref_id == new_user_id:
        return False
    if not await db.get_user(ref_id) or not await db.snowman(ref_id):
        return False
    await db.set_referrer(new_user_id, ref_id)
    kg = await db.add_bonus(ref_id, game.REFERRAL_BONUS)
    chances = await db.add_chances(ref_id, 1)
    if welcome and await db.snowman(new_user_id):
        await db.add_bonus(new_user_id, game.WELCOME_BONUS)
    try:
        with texts.use(await lang_of(db, ref_id)):
            await bot.send_message(ref_id, texts.referral_reward(new_user_name, kg, chances),
                                   reply_markup=bonus_keyboard(webapp_url))
    except Exception as e:  # taklif qilgan odam botni bloklagan bo'lishi mumkin
        log.info("taklif xabari yuborilmadi %s: %s", ref_id, e)
    return True


async def notify_quiz_owner(bot: Bot, owner_id: int, name: str, score: int, total: int, webapp_url: str = "", db=None):
    with texts.use(await lang_of(db, owner_id)):
        kb = None
        if webapp_url:
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                text=texts.BTN_QUIZ_RESULTS, web_app=WebAppInfo(url=f"{webapp_url}/?open=quiz"))]])
        text = texts.quiz_result_notice(name, score, total)
    try:
        await bot.send_message(owner_id, text, reply_markup=kb)
    except Exception as e:
        log.info("viktorina natijasi yuborilmadi %s: %s", owner_id, e)


async def give_story_join(bot: Bot, db, new_user_id: int, new_user_name: str, owner_id: int,
                          webapp_url: str = "") -> dict | None:
    """Yangi o'yinchi kimningdir storysidagi havola orqali keldi.

    Story egasi odatdagi taklif bonusini oladi, kirgan odam +20 kg (birinchisi +50 kg),
    story egasi esa haftalik +30 kg story bonusini (agar hali olmagan bo'lsa).
    """
    owner = await db.get_user(owner_id)
    if not owner or owner_id == new_user_id or not await db.snowman(owner_id):
        return None
    await give_referral(bot, db, new_user_id, new_user_name, owner_id, webapp_url, welcome=False)
    res = await db.story_join(owner_id, new_user_id, game.today())
    if res is None:
        return None
    res["owner_name"] = owner["first_name"] or texts.OWNER_FALLBACK
    if res["owner_reward"]:
        try:
            with texts.use(await lang_of(db, owner_id)):
                await bot.send_message(owner_id, texts.story_owner_reward(res["owner_kg"]))
        except Exception as e:
            log.info("story bonusi xabari yuborilmadi %s: %s", owner_id, e)
    return res
