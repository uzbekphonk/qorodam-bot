"""Mini App uchun veb-server: sahifani beradi va o'yin API'si.

Har bir so'rovda Telegram yuborgan initData imzosi tekshiriladi, shuning uchun
foydalanuvchi o'zini boshqa odam qilib ko'rsata olmaydi.
"""
import json
import logging
import os
import time
from datetime import timedelta

from aiohttp import web
from aiogram import Bot
from aiogram.utils.web_app import safe_parse_webapp_init_data

import game
import texts

log = logging.getLogger("qorodam.web")
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "webapp")
INIT_DATA_MAX_AGE = 24 * 3600


def encode_group(chat_id: int) -> str:
    """Guruh ID sini start_param ga sig'adigan ko'rinishga o'tkazadi: -100123 -> gm100123"""
    return ("gm" if chat_id < 0 else "g") + str(abs(chat_id))


def decode_group(param: str):
    if not param or not param.startswith("g"):
        return None
    body = param[1:]
    neg = body.startswith("m")
    digits = body[1:] if neg else body
    if not digits.isdigit():
        return None
    return -int(digits) if neg else int(digits)


class Api:
    def __init__(self, bot: Bot, db, token: str, bot_username_getter):
        self.bot = bot
        self.db = db
        self.token = token
        self.username = bot_username_getter
        self._member_cache = {}

    # ---------- xavfsizlik ----------
    def parse(self, init_data: str):
        try:
            data = safe_parse_webapp_init_data(self.token, init_data)
        except ValueError:
            raise web.HTTPUnauthorized(text=json.dumps({"error": "bad_init_data"}), content_type="application/json")
        if data.user is None:
            raise web.HTTPUnauthorized(text=json.dumps({"error": "no_user"}), content_type="application/json")
        if time.time() - data.auth_date.timestamp() > INIT_DATA_MAX_AGE:
            raise web.HTTPUnauthorized(text=json.dumps({"error": "expired"}), content_type="application/json")
        return data

    async def is_member(self, chat_id: int, user_id: int) -> bool:
        key = (chat_id, user_id)
        hit = self._member_cache.get(key)
        if hit and time.time() - hit[1] < 600:
            return hit[0]
        try:
            m = await self.bot.get_chat_member(chat_id, user_id)
            ok = m.status not in ("left", "kicked")
        except Exception as e:  # bot guruhda emas yoki guruh yo'q
            log.info("a'zolikni tekshirib bo'lmadi %s %s: %s", chat_id, user_id, e)
            ok = False
        self._member_cache[key] = (ok, time.time())
        return ok

    async def context(self, request):
        """So'rovdan foydalanuvchi va qaysi qor odam ekanini aniqlaydi."""
        body = await request.json()
        data = self.parse(body.get("initData", ""))
        user = data.user
        day = game.today()
        is_new = await self.db.upsert_user(user.id, user.first_name, user.username, day)
        param = body.get("startParam") or data.start_param or ""
        group_id = decode_group(param)
        if group_id is not None:
            sm = await self.db.snowman(group_id)
            if sm is None or not await self.is_member(group_id, user.id):
                raise web.HTTPForbidden(text=json.dumps({"error": "not_member"}), content_type="application/json")
            chat_id, is_group = group_id, True
        else:
            chat_id, is_group = user.id, False
            await self.db.get_snowman(user.id, f"{user.first_name}ning qor odami", False, day)
            if is_new and param.startswith("ref_"):
                await self.referral(user, param)
        return {"user": user, "chat_id": chat_id, "is_group": is_group, "day": day, "body": body}

    async def referral(self, user, param):
        try:
            ref_id = int(param[4:])
        except ValueError:
            return
        if ref_id == user.id or not await self.db.get_user(ref_id) or not await self.db.snowman(ref_id):
            return
        await self.db.set_referrer(user.id, ref_id)
        kg = await self.db.add_bonus(ref_id, game.REFERRAL_BONUS)
        await self.db.add_bonus(user.id, game.WELCOME_BONUS)
        try:
            await self.bot.send_message(ref_id, texts.referral_reward(user.first_name, kg))
        except Exception:
            pass

    # ---------- holat ----------
    async def state(self, ctx):
        chat_id, user, day = ctx["chat_id"], ctx["user"], ctx["day"]
        sm = await self.db.snowman(chat_id)
        kg = sm["kg"]
        mine = await self.db.member(chat_id, user.id)
        added = await self.db.added_today(chat_id, user.id, day)
        streak = 0
        if mine and mine["last_day"] in (day.isoformat(), (day - timedelta(days=1)).isoformat()):
            streak = mine["streak"]
        names = await self.db.today_names(chat_id, day)
        count = await self.db.today_contributors(chat_id, day)
        nxt = game.next_stage(kg)
        username = self.username()
        if ctx["is_group"]:
            share = f"https://t.me/{username}?startapp={encode_group(chat_id)}"
        else:
            share = f"https://t.me/{username}?startapp=ref_{user.id}"
        return {
            "title": sm["title"], "isGroup": ctx["is_group"], "kg": kg, "bestKg": sm["best_kg"],
            "stage": game.stage_index(kg), "stageName": game.stage_name(kg),
            "next": {"name": nxt[0], "need": nxt[1]} if nxt else None,
            "progress": round(game.stage_progress(kg), 4),
            "stages": [{"kg": k, "name": n} for k, n in game.STAGES],
            "todayCount": count,
            "todayNames": [{"name": r["first_name"] or "Oʻyinchi", "kg": r["amount"]} for r in names],
            "me": {"name": user.first_name, "addedToday": added, "canAdd": added is None,
                   "waitSec": game.seconds_to_midnight(), "streak": streak,
                   "total": mine["total"] if mine else 0},
            "meltRisk": count == 0 and kg > 0,
            "meltAmount": game.melt_amount(kg),
            "shareLink": share,
            "botUsername": username,
            "groupLink": f"https://t.me/{username}?startgroup=play",
            "invited": await self.db.referral_count(user.id),
            "rules": {"referral": game.REFERRAL_BONUS, "welcome": game.WELCOME_BONUS},
        }

    # ---------- marshrutlar ----------
    async def h_state(self, request):
        ctx = await self.context(request)
        return web.json_response(await self.state(ctx))

    async def h_add(self, request):
        ctx = await self.context(request)
        res = await self.db.add_snow(ctx["chat_id"], ctx["user"].id, ctx["day"])
        st = await self.state(ctx)
        if res is None:
            return web.json_response({"ok": False, "reason": "already", "state": st})
        roll = res["roll"]
        if res["stage_up"] and ctx["is_group"]:
            try:
                await self.bot.send_message(ctx["chat_id"], texts.stage_up(st["title"], res["after"]) +
                                            f"\n👏 {texts.esc(ctx['user'].first_name)} qo'shgan qor bilan!")
            except Exception as e:
                log.info("guruhga e'lon yuborilmadi: %s", e)
        return web.json_response({
            "ok": True, "state": st,
            "roll": {"base": roll.base, "streakBonus": roll.streak_bonus, "kind": roll.kind, "total": roll.total},
            "streak": res["streak"], "stageUp": res["stage_up"], "before": res["before"], "after": res["after"],
        })

    async def h_top(self, request):
        ctx = await self.context(request)
        chat_id = ctx["chat_id"]
        local = await self.db.top_members(chat_id, 20)
        glob = await self.db.top_snowmen(20)
        sm = await self.db.snowman(chat_id)
        return web.json_response({
            "local": [{"name": r["first_name"] or "Oʻyinchi", "total": r["total"], "streak": r["streak"],
                       "me": r["user_id"] == ctx["user"].id} for r in local],
            "global": [{"title": r["title"], "kg": r["kg"], "isGroup": bool(r["is_group"]),
                        "me": r["chat_id"] == chat_id} for r in glob],
            "place": await self.db.place_of(chat_id), "kg": sm["kg"], "isGroup": ctx["is_group"],
        })

    async def h_index(self, request):
        return web.FileResponse(os.path.join(WEB_DIR, "index.html"),
                                headers={"Cache-Control": "no-cache"})

    async def h_health(self, request):
        return web.json_response({"ok": True})


def make_app(api: Api) -> web.Application:
    app = web.Application(client_max_size=64 * 1024)
    app.router.add_get("/", api.h_index)
    app.router.add_get("/health", api.h_health)
    app.router.add_post("/api/state", api.h_state)
    app.router.add_post("/api/add", api.h_add)
    app.router.add_post("/api/top", api.h_top)
    app.router.add_static("/static", WEB_DIR)
    return app
