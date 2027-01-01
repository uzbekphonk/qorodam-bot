"""Mini App uchun veb-server: sahifani beradi va o'yin API'si.

Har bir so'rovda Telegram yuborgan initData imzosi tekshiriladi, shuning uchun
foydalanuvchi o'zini boshqa odam qilib ko'rsata olmaydi.
"""
import asyncio
import json
import logging
import os
import time
from datetime import date, timedelta

from aiohttp import web
from aiogram import Bot
from aiogram.utils.web_app import safe_parse_webapp_init_data

import game
import render
import rewards
import texts

log = logging.getLogger("qorodam.web")
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "webapp")
INIT_DATA_MAX_AGE = 24 * 3600
MEMBER_CACHE_SEC = 120
MEMBER_CACHE_MAX = 5000
TOP_PAGE = 50          # reytingda bir martada nechta qator yuboriladi
TOP_PAGE_MAX = 100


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
    def __init__(self, bot: Bot, db, token: str, bot_username_getter, webapp_url_getter=lambda: "",
                 admin_ids_getter=lambda: set()):
        self.bot = bot
        self.admins = admin_ids_getter
        self.db = db
        self.token = token
        self.username = bot_username_getter
        self.webapp_url = webapp_url_getter
        self._member_cache = {}
        self._story_png = {}
        self.on_lang = None   # bot o'z til xotirasini yangilashi uchun (bot.py o'rnatadi)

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

    async def can_contact(self, user_id: int) -> bool:
        """Reytingdagi o'yinchilarning lichkasiga o'tish: faqat admin va admin ruxsat berganlar."""
        return user_id in self.admins() or await self.db.is_staff(user_id)

    async def is_member(self, chat_id: int, user_id: int, fresh: bool = False) -> bool:
        """fresh=True bo'lsa, xotiraga qaramasdan Telegram'dan qayta so'raydi (qor qo'shishda)."""
        key = (chat_id, user_id)
        hit = self._member_cache.get(key)
        if not fresh and hit and time.time() - hit[1] < MEMBER_CACHE_SEC:
            return hit[0]
        try:
            m = await self.bot.get_chat_member(chat_id, user_id)
            ok = m.status not in ("left", "kicked")
        except Exception as e:  # bot guruhda emas yoki guruh yo'q
            log.info("a'zolikni tekshirib bo'lmadi %s %s: %s", chat_id, user_id, e)
            ok = False
        if len(self._member_cache) >= MEMBER_CACHE_MAX:
            now = time.time()
            self._member_cache = {k: v for k, v in self._member_cache.items() if now - v[1] < MEMBER_CACHE_SEC}
            if len(self._member_cache) >= MEMBER_CACHE_MAX:
                self._member_cache.clear()
        self._member_cache[key] = (ok, time.time())
        return ok

    async def context(self, request, fresh: bool = False):
        """So'rovdan foydalanuvchi va qaysi qor odam ekanini aniqlaydi."""
        body = await request.json()
        data = self.parse(body.get("initData", ""))
        user = data.user
        day = game.today()
        is_new = await self.db.upsert_user(user.id, user.first_name, user.username, day)
        await self.use_lang(user)
        param = body.get("startParam") or data.start_param or ""
        group_id = decode_group(param)
        if group_id is not None:
            sm = await self.db.snowman(group_id)
            if sm is None or not await self.is_member(group_id, user.id, fresh):
                raise web.HTTPForbidden(text=json.dumps({"error": "not_member"}), content_type="application/json")
            chat_id, is_group = group_id, True
        else:
            chat_id, is_group = user.id, False
            await self.db.get_snowman(user.id, texts.texts_uz.private_title(user.first_name or "Mening"), False, day)
            if is_new:
                ref_id = 0
                if param.startswith("ref_") and param[4:].isdigit():
                    ref_id = int(param[4:])
                elif param.startswith("s_") and param[2:].isdigit():  # storydagi havoladan keldi
                    await rewards.give_story_join(self.bot, self.db, user.id, user.first_name, int(param[2:]),
                                                  self.webapp_url())
                elif param.startswith("q_"):  # viktorina havolasi orqali kelgan yangi o'yinchi ham taklif hisoblanadi
                    quiz = await self.db.get_quiz(param[2:])
                    ref_id = quiz["owner_id"] if quiz else 0
                if ref_id:
                    await rewards.give_referral(self.bot, self.db, user.id, user.first_name, ref_id, self.webapp_url())
        return {"user": user, "chat_id": chat_id, "is_group": is_group, "day": day, "body": body}

    async def user_only(self, request):
        """Viktorina so'rovlari uchun: faqat foydalanuvchini tekshiradi."""
        body = await request.json()
        data = self.parse(body.get("initData", ""))
        await self.db.upsert_user(data.user.id, data.user.first_name, data.user.username, game.today())
        await self.use_lang(data.user)
        return data.user, body

    async def use_lang(self, user):
        """So'rov davomida foydalanuvchi tilini o'rnatadi (bot bilan bir xil)."""
        lang = await self.db.get_lang(user.id)
        texts.set_lang(lang or texts.guess(getattr(user, "language_code", None)))

    # ---------- holat ----------
    async def state(self, ctx):
        chat_id, user, day = ctx["chat_id"], ctx["user"], ctx["day"]
        sm = await self.db.snowman(chat_id)
        kg = sm["kg"]
        mine = await self.db.member(chat_id, user.id)
        wait = await self.db.wait_left(chat_id, user.id)
        today_mine = await self.db.my_today(chat_id, user.id, day)
        chances = await self.db.chances(user.id)
        quiz = await self.db.latest_quiz(user.id)
        quiz_done = len(await self.db.quiz_results(quiz["id"])) if quiz else 0
        streak = 0
        if mine and mine["last_day"] in (day.isoformat(), (day - timedelta(days=1)).isoformat()):
            streak = mine["streak"]
        names = await self.db.today_names(chat_id, day)
        count = await self.db.today_contributors(chat_id, day)
        nxt = texts.next_stage(kg)
        username = self.username()
        if ctx["is_group"]:
            share = f"https://t.me/{username}?startapp={encode_group(chat_id)}"
        else:
            share = f"https://t.me/{username}?start=ref_{user.id}"   # ?start= doim ishlaydi (Mini App sozlanmagan bo'lsa ham)
        return {
            "lang": texts.get_lang(),
            "title": texts.snow_title(sm["title"], ctx["is_group"]), "isGroup": ctx["is_group"], "kg": kg,
            "bestKg": sm["best_kg"], "stage": game.stage_index(kg), "stageName": texts.stage_name(kg),
            "next": {"name": nxt[0], "need": nxt[1]} if nxt else None,
            "progress": round(game.stage_progress(kg), 4),
            "stages": [{"kg": k, "name": n} for (k, _), n in zip(game.STAGES, texts.STAGE_NAMES)],
            "todayCount": count,
            "todayNames": [{"name": r["first_name"] or texts.PLAYER, "kg": r["amount"]} for r in names],
            "me": {"name": user.first_name, "addedToday": today_mine, "canAdd": wait == 0 or chances > 0,
                   "dailyDone": wait > 0, "bonusChances": chances, "cooldown": game.COOLDOWN,
                   "waitSec": wait, "streak": streak,
                   "total": mine["total"] if mine else 0},
            "meltRisk": count == 0 and kg > 0,
            "meltAmount": game.melt_amount(kg),
            "shareLink": share,
            "botUsername": username,
            "groupLink": f"https://t.me/{username}?startgroup=play",
            "invited": await self.db.referral_count(user.id),
            "canContact": await self.can_contact(user.id),
            "story": await self.story_state(user.id, day),
            "rules": {"referral": game.REFERRAL_BONUS, "welcome": game.WELCOME_BONUS,
                      "quizSizes": list(game.QUIZ_SIZES)},
            "quiz": {"id": quiz["id"], "link": self.quiz_link(quiz["id"]), "answered": quiz_done} if quiz else None,
            "sled": {**await self.db.sled_info(user.id, day), "daily": game.SLED_DAILY_REWARDS,
                     "dailyPlays": game.SLED_DAILY_PLAYS, "maxKg": game.SLED_MAX_KG},
            "donate": {"amounts": list(game.DONATE_AMOUNTS), "min": game.DONATE_MIN, "max": game.DONATE_MAX},
            "newYear": game.newyear_info(day),
            "fireworks": game.fireworks_info(),
            "gift": await self.gift_state(user.id, day) if not ctx["is_group"] else None,
        }

    async def gift_state(self, user_id: int, day):
        if not game.gift_season(day):
            return None
        g = await self.db.gift_opened(user_id, day)
        return {"opened": {"kind": g["kind"], "amount": g["amount"]} if g else None,
                "daysLeft": (date(day.year, 12, 31) - day).days}

    async def story_state(self, user_id: int, day):
        nxt = await self.db.story_next(user_id, day)
        link = f"https://t.me/{self.username()}?start=s_{user_id}"
        return {"link": link, "caption": texts.story_caption(link), "next": nxt.isoformat() if nxt else None,
                "bonus": game.STORY_BONUS, "joinBonus": game.STORY_JOIN_BONUS, "firstBonus": game.STORY_FIRST_BONUS,
                "joined": await self.db.story_joined_count(user_id),
                "pending": await self.db.story_has_pending(user_id)}

    async def h_story_png(self, request):
        """Storyga qo'yiladigan 9:16 rasm (Telegram shareToStory shu manzildan oladi)."""
        name = self.username() or "QorOdam_ai_Bot"
        lang = texts.norm(request.query.get("lang"))
        key = f"{name}:{lang}"
        if key not in self._story_png:
            with texts.use(lang):
                self._story_png[key] = await asyncio.to_thread(render.render_story, name)
        return web.Response(body=self._story_png[key], content_type="image/png",
                            headers={"Cache-Control": "public, max-age=3600"})

    def quiz_link(self, quiz_id: str) -> str:
        # ?start= bot orqali ochiladi — BotFather'da Mini App sozlanmagan bo'lsa ham ishlaydi
        return f"https://t.me/{self.username()}?start=q_{quiz_id}"

    # ---------- marshrutlar ----------
    async def h_state(self, request):
        ctx = await self.context(request)
        return web.json_response(await self.state(ctx))

    async def h_add(self, request):
        ctx = await self.context(request, fresh=True)
        res = await self.db.add_snow(ctx["chat_id"], ctx["user"].id, ctx["day"])
        if res is None:  # bugungi qor qo'shilgan — qo'shimcha imkoniyat bo'lsa, o'shani ishlatamiz
            res = await self.db.use_bonus(ctx["chat_id"], ctx["user"].id)
        st = await self.state(ctx)
        if res is None:
            return web.json_response({"ok": False, "reason": "already", "state": st})
        roll = res["roll"]
        if res["stage_up"] and ctx["is_group"]:
            try:
                await self.bot.send_message(ctx["chat_id"], texts.stage_up(st["title"], res["after"]) +
                                            texts.added_by(ctx["user"].first_name))
            except Exception as e:
                log.info("guruhga e'lon yuborilmadi: %s", e)
        return web.json_response({
            "ok": True, "state": st,
            "roll": {"base": roll.base, "streakBonus": roll.streak_bonus, "kind": roll.kind, "total": roll.total},
            "streak": res["streak"], "stageUp": res["stage_up"], "before": res["before"], "after": res["after"],
            "usedBonus": bool(res.get("bonus")),
        })

    # ---------- viktorina ----------
    @staticmethod
    def clean_quiz(raw) -> list | None:
        if not isinstance(raw, list) or len(raw) not in game.QUIZ_SIZES:
            return None
        out = []
        for q in raw:
            if not isinstance(q, dict):
                return None
            text = " ".join(str(q.get("q", "")).split())
            opts = [" ".join(str(o).split()) for o in (q.get("options") or [])]
            correct = q.get("correct")
            if not (3 <= len(text) <= 120) or len(opts) != 4 or not all(1 <= len(o) <= 60 for o in opts):
                return None
            if len({o.lower() for o in opts}) != 4 or correct not in (0, 1, 2, 3):
                return None
            out.append({"q": text, "options": opts, "correct": correct})
        return out

    async def h_quiz_create(self, request):
        user, body = await self.user_only(request)
        questions = self.clean_quiz(body.get("questions"))
        if questions is None:
            return web.json_response({"error": "bad_quiz"}, status=400)
        qid = await self.db.create_quiz(user.id, questions)
        return web.json_response({"id": qid, "link": self.quiz_link(qid)})

    async def h_quiz_mine(self, request):
        """Foydalanuvchining barcha viktorinalari (yangisi birinchi) va har birining natijalari."""
        user, _ = await self.user_only(request)
        out = []
        for q in await self.db.all_quizzes(user.id):
            rows = await self.db.quiz_results(q["id"])
            qs = q["questions"]
            out.append({
                "id": q["id"], "link": self.quiz_link(q["id"]), "size": len(qs), "created": q["created_ts"],
                "need": game.quiz_reward_needed(len(qs)),
                "questions": [{"q": x["q"], "options": x["options"], "correct": x["correct"]} for x in qs],
                "results": [{"name": r["first_name"] or texts.PLAYER, "score": r["score"],
                             "answers": json.loads(r["answers"])} for r in rows],
            })
        return web.json_response({"quizzes": out, "quiz": out[0] if out else None})

    async def h_quiz_get(self, request):
        user, body = await self.user_only(request)
        quiz = await self.db.get_quiz(str(body.get("quizId", ""))[:16])
        if not quiz:
            return web.json_response({"error": "not_found"}, status=404)
        own = quiz["owner_id"] == user.id
        attempt = None if own else await self.db.get_attempt(quiz["id"], user.id)
        qs = quiz["questions"]
        revealed = []  # allaqachon javob berilgan savollarning to'g'ri javoblari
        if attempt:
            revealed = [qs[i]["correct"] for i in range(len(attempt["answers"]))]
        return web.json_response({
            "id": quiz["id"], "ownerName": quiz["owner_name"], "isOwner": own,
            "questions": [{"q": q["q"], "options": q["options"]} for q in qs],
            "attempt": attempt, "revealed": revealed,
            "rewardScore": game.quiz_reward_needed(len(qs)), "chances": await self.db.chances(user.id),
        })

    async def h_quiz_answer(self, request):
        user, body = await self.user_only(request)
        try:
            idx, choice = int(body.get("idx")), int(body.get("choice"))
        except (TypeError, ValueError):
            return web.json_response({"error": "bad_request"}, status=400)
        res = await self.db.answer_quiz(str(body.get("quizId", ""))[:16], user.id, idx, choice)
        if isinstance(res, str):
            return web.json_response({"error": res}, status=409 if res != "not_found" else 404)
        if res["done"]:
            await rewards.notify_quiz_owner(self.bot, res["owner_id"], user.first_name, res["score"], res["total"],
                                            self.webapp_url(), self.db)
        res.pop("owner_id", None)
        res["chances"] = await self.db.chances(user.id)
        return web.json_response(res)

    @staticmethod
    def _page_args(body: dict):
        """Sahifalash: offset (nechanchidan) va limit (nechta, ko'pi bilan TOP_PAGE_MAX)."""
        def num(key, default):
            try:
                return int(body.get(key, default))
            except (TypeError, ValueError):
                return default
        offset = max(num("offset", 0), 0)
        limit = min(max(num("limit", TOP_PAGE), 1), TOP_PAGE_MAX)
        return offset, limit

    async def h_top(self, request):
        ctx = await self.context(request)
        chat_id, me = ctx["chat_id"], ctx["user"].id
        offset, limit = self._page_args(ctx["body"])
        which = ctx["body"].get("list")  # "local" / "global" — faqat bittasining davomi; bo'sh — ikkalasining boshi
        # ID va username faqat ruxsati borlarga yuboriladi, boshqalar ularni umuman ko'rmaydi
        contact = await self.can_contact(me)

        def who(uid, username):
            return {"uid": uid, "username": username} if contact else {}

        def local_rows(rows):
            return [{"name": r["first_name"] or texts.PLAYER, "total": r["total"], "streak": r["streak"],
                     "me": r["user_id"] == me, **who(r["user_id"], r["username"])} for r in rows]

        def global_rows(rows):
            return [{"title": texts.snow_title(r["title"], bool(r["is_group"])), "kg": r["kg"], "isGroup": bool(r["is_group"]),
                     "me": r["chat_id"] == chat_id,
                     **(who(r["chat_id"], r["username"]) if not r["is_group"] else {})} for r in rows]

        if which == "local":
            return web.json_response({"list": "local", "offset": offset, "total": await self.db.count_members(chat_id),
                                      "items": local_rows(await self.db.top_members(chat_id, limit, offset))})
        if which == "global":
            return web.json_response({"list": "global", "offset": offset, "total": await self.db.count_snowmen(),
                                      "items": global_rows(await self.db.top_snowmen(limit, offset))})
        sm = await self.db.snowman(chat_id)
        return web.json_response({
            "local": local_rows(await self.db.top_members(chat_id, limit)),
            "localTotal": await self.db.count_members(chat_id),
            "global": global_rows(await self.db.top_snowmen(limit)),
            "globalTotal": await self.db.count_snowmen(),
            "place": await self.db.place_of(chat_id), "kg": sm["kg"], "isGroup": ctx["is_group"],
            "canContact": contact,
        })

    async def h_contact(self, request):
        """Username'i yo'q o'yinchi: bot so'ragan odamga profil havolasini yuboradi."""
        ctx = await self.context(request)
        me = ctx["user"].id
        if not await self.can_contact(me):
            raise web.HTTPForbidden(text=json.dumps({"error": "no_access"}), content_type="application/json")
        try:
            uid = int(ctx["body"].get("uid"))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text=json.dumps({"error": "bad_uid"}), content_type="application/json")
        target = await self.db.get_user(uid)
        if target is None:
            raise web.HTTPNotFound(text=json.dumps({"error": "not_found"}), content_type="application/json")
        try:
            await self.bot.send_message(me, texts.contact_card(target), disable_web_page_preview=True)
        except Exception as e:
            log.info("bog'lanish havolasi yuborilmadi: %s", e)
            return web.json_response({"ok": False, "reason": "cant_send", "username": target["username"]})
        return web.json_response({"ok": True, "username": target["username"]})

    async def h_donate(self, request):
        """Mini App ichida Stars to'lov oynasi uchun invoice havolasi."""
        ctx = await self.context(request)
        try:
            stars = int(ctx["body"].get("stars"))
        except (TypeError, ValueError):
            stars = 0
        if not game.DONATE_MIN <= stars <= game.DONATE_MAX:
            raise web.HTTPBadRequest(text=json.dumps({"error": "bad_amount"}), content_type="application/json")
        from aiogram.types import LabeledPrice
        link = await self.bot.create_invoice_link(
            title=texts.DONATE_TITLE, description=texts.donate_desc(stars), payload=f"donate:{stars}",
            currency="XTR", provider_token="", prices=[LabeledPrice(label=texts.donate_label(stars), amount=stars)])
        return web.json_response({"ok": True, "link": link})

    # ---------- yangi yil sovg'a qutisi ----------
    async def h_gift(self, request):
        ctx = await self.context(request)
        if ctx["is_group"] or not game.gift_season(ctx["day"]):
            raise web.HTTPBadRequest(text=json.dumps({"error": "no_gift"}), content_type="application/json")
        res = await self.db.open_gift(ctx["user"].id, ctx["day"])
        st = await self.state(ctx)
        if res is None:
            return web.json_response({"ok": False, "reason": "already", "state": st})
        return web.json_response({"ok": True, "gift": {"kind": res["kind"], "amount": res["amount"]}, "state": st})

    # ---------- til ----------
    async def h_lang(self, request):
        user, body = await self.user_only(request)
        lang = body.get("lang")
        if lang not in texts.LANGS:
            raise web.HTTPBadRequest(text=json.dumps({"error": "bad_lang"}), content_type="application/json")
        await self.db.set_lang(user.id, lang)
        if self.on_lang:
            self.on_lang(user.id, lang)
        return web.json_response({"ok": True, "lang": lang})

    # ---------- chana poygasi ----------
    async def h_sled_start(self, request):
        user, body = await self.user_only(request)
        await self.db.get_snowman(user.id, texts.texts_uz.private_title(user.first_name or "Mening"), False, game.today())
        run = await self.db.sled_start(user.id, game.today(), time.time())
        info = await self.db.sled_info(user.id, game.today())
        if run is None:   # bugungi 10 ta poyga tugadi
            return web.json_response({"ok": False, "error": "limit", **info}, status=429)
        return web.json_response({"ok": True, "run": run, **info})

    async def h_sled_finish(self, request):
        user, body = await self.user_only(request)
        try:
            run, score, snow = int(body.get("run")), int(body.get("score")), int(body.get("snow"))
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text=json.dumps({"error": "bad_request"}), content_type="application/json")
        res = await self.db.sled_finish(run, user.id, score, snow, game.today(), time.time())
        if res is None:
            raise web.HTTPConflict(text=json.dumps({"error": "no_run"}), content_type="application/json")
        return web.json_response({"ok": True, **res})

    async def h_sled_top(self, request):
        user, body = await self.user_only(request)
        rows = await self.db.sled_top(10)
        return web.json_response({"items": [{"name": r["first_name"] or texts.PLAYER, "best": r["best"],
                                             "me": r["user_id"] == user.id} for r in rows],
                                  **await self.db.sled_info(user.id, game.today())})

    async def h_index(self, request):
        return web.FileResponse(os.path.join(WEB_DIR, "index.html"),
                                headers={"Cache-Control": "no-cache"})

    async def h_health(self, request):
        return web.json_response({"ok": True})


@web.middleware
async def closed_mw(request, handler):
    """O'yin yopiq bo'lsa: /api/state faqat xayrlashuv ekrani uchun ma'lumot beradi, qolgan /api/* rad etiladi."""
    if not game.CLOSED or not request.path.startswith("/api/"):
        return await handler(request)
    if request.path != "/api/state":
        return web.json_response({"error": "closed"}, status=410)
    out = {"closed": True}
    try:
        resp = await handler(request)
        if resp.status == 200:
            st = json.loads(resp.text)
            out.update(lang=st.get("lang"), stage=st.get("stage"))
    except Exception:          # nima bo'lsa ham xayrlashuv yozuvi chiqsin
        pass
    return web.json_response(out)


def make_app(api: Api) -> web.Application:
    app = web.Application(client_max_size=64 * 1024, middlewares=[closed_mw])
    app.router.add_get("/", api.h_index)
    app.router.add_get("/health", api.h_health)
    app.router.add_get("/story.png", api.h_story_png)
    app.router.add_post("/api/state", api.h_state)
    app.router.add_post("/api/add", api.h_add)
    app.router.add_post("/api/top", api.h_top)
    app.router.add_post("/api/contact", api.h_contact)
    app.router.add_post("/api/donate", api.h_donate)
    app.router.add_post("/api/lang", api.h_lang)
    app.router.add_post("/api/gift", api.h_gift)
    app.router.add_post("/api/sled/start", api.h_sled_start)
    app.router.add_post("/api/sled/finish", api.h_sled_finish)
    app.router.add_post("/api/sled/top", api.h_sled_top)
    app.router.add_post("/api/quiz/create", api.h_quiz_create)
    app.router.add_post("/api/quiz/mine", api.h_quiz_mine)
    app.router.add_post("/api/quiz/get", api.h_quiz_get)
    app.router.add_post("/api/quiz/answer", api.h_quiz_answer)
    app.router.add_static("/static", WEB_DIR)
    return app
