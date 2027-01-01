"""Ma'lumotlar bazasi.

DATABASE_URL berilsa — PostgreSQL (Render), aks holda — SQLite fayl (kompyuterda).
"""
import asyncio
import json
import random
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date, timedelta

import game

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, first_name TEXT, username TEXT, referred_by INTEGER, created_day TEXT);
CREATE TABLE IF NOT EXISTS snowmen (
    chat_id INTEGER PRIMARY KEY, title TEXT, is_group INTEGER NOT NULL DEFAULT 0,
    kg INTEGER NOT NULL DEFAULT 0, best_kg INTEGER NOT NULL DEFAULT 0,
    created_day TEXT, last_melt_day TEXT, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS members (
    chat_id INTEGER, user_id INTEGER, total INTEGER NOT NULL DEFAULT 0,
    streak INTEGER NOT NULL DEFAULT 0, last_day TEXT, PRIMARY KEY (chat_id, user_id));
CREATE TABLE IF NOT EXISTS contributions (
    chat_id INTEGER, user_id INTEGER, day TEXT, amount INTEGER, ts REAL,
    PRIMARY KEY (chat_id, user_id, day));
CREATE TABLE IF NOT EXISTS quizzes (
    id TEXT PRIMARY KEY, owner_id INTEGER, questions TEXT, created_ts REAL);
CREATE TABLE IF NOT EXISTS adds (
    id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, user_id INTEGER, day TEXT, amount INTEGER, ts REAL);
CREATE INDEX IF NOT EXISTS adds_day ON adds (chat_id, day);
CREATE TABLE IF NOT EXISTS quiz_attempts (
    quiz_id TEXT, user_id INTEGER, answers TEXT, score INTEGER NOT NULL DEFAULT 0,
    done INTEGER NOT NULL DEFAULT 0, ts REAL, PRIMARY KEY (quiz_id, user_id));
CREATE TABLE IF NOT EXISTS staff (user_id INTEGER PRIMARY KEY, added_by INTEGER, day TEXT);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, kind TEXT NOT NULL, chat_id INTEGER);
CREATE INDEX IF NOT EXISTS events_day ON events (day, kind);
CREATE TABLE IF NOT EXISTS story_rewards (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, day TEXT, method TEXT);
CREATE TABLE IF NOT EXISTS story_subs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, file_id TEXT, status TEXT, ts REAL, reviewer INTEGER);
CREATE TABLE IF NOT EXISTS story_joins (joiner_id INTEGER PRIMARY KEY, owner_id INTEGER, day TEXT, bonus INTEGER);
CREATE INDEX IF NOT EXISTS story_joins_owner ON story_joins (owner_id, day);
CREATE TABLE IF NOT EXISTS ig_bonus (user_id INTEGER PRIMARY KEY, day TEXT);
CREATE TABLE IF NOT EXISTS gifts (user_id INTEGER, day TEXT, kind TEXT, amount INTEGER, PRIMARY KEY (user_id, day));
CREATE TABLE IF NOT EXISTS auto_sent (key TEXT, user_id INTEGER, PRIMARY KEY (key, user_id));
CREATE TABLE IF NOT EXISTS sled_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, day TEXT, started REAL,
    done INTEGER NOT NULL DEFAULT 0, score INTEGER NOT NULL DEFAULT 0, snow INTEGER NOT NULL DEFAULT 0,
    kg INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS sled_user ON sled_runs (user_id, day);
CREATE TABLE IF NOT EXISTS donations (
    charge_id TEXT PRIMARY KEY, user_id INTEGER, stars INTEGER, kg INTEGER, day TEXT, ts REAL, refunded INTEGER NOT NULL DEFAULT 0);
"""

PG_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY, first_name TEXT, username TEXT, referred_by BIGINT, created_day TEXT);
CREATE TABLE IF NOT EXISTS snowmen (
    chat_id BIGINT PRIMARY KEY, title TEXT, is_group INTEGER NOT NULL DEFAULT 0,
    kg INTEGER NOT NULL DEFAULT 0, best_kg INTEGER NOT NULL DEFAULT 0,
    created_day TEXT, last_melt_day TEXT, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS members (
    chat_id BIGINT, user_id BIGINT, total INTEGER NOT NULL DEFAULT 0,
    streak INTEGER NOT NULL DEFAULT 0, last_day TEXT, PRIMARY KEY (chat_id, user_id));
CREATE TABLE IF NOT EXISTS contributions (
    chat_id BIGINT, user_id BIGINT, day TEXT, amount INTEGER, ts DOUBLE PRECISION,
    PRIMARY KEY (chat_id, user_id, day));
CREATE INDEX IF NOT EXISTS contributions_day ON contributions (chat_id, day);
ALTER TABLE users ADD COLUMN IF NOT EXISTS bonus_chances INTEGER NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS quizzes (
    id TEXT PRIMARY KEY, owner_id BIGINT, questions TEXT, created_ts DOUBLE PRECISION);
CREATE INDEX IF NOT EXISTS quizzes_owner ON quizzes (owner_id, created_ts);
CREATE TABLE IF NOT EXISTS quiz_attempts (
    quiz_id TEXT, user_id BIGINT, answers TEXT, score INTEGER NOT NULL DEFAULT 0,
    done INTEGER NOT NULL DEFAULT 0, ts DOUBLE PRECISION, PRIMARY KEY (quiz_id, user_id));
CREATE TABLE IF NOT EXISTS adds (
    id BIGSERIAL PRIMARY KEY, chat_id BIGINT, user_id BIGINT, day TEXT, amount INTEGER, ts DOUBLE PRECISION);
CREATE INDEX IF NOT EXISTS adds_day ON adds (chat_id, day);
ALTER TABLE members ADD COLUMN IF NOT EXISTS last_ts DOUBLE PRECISION;
ALTER TABLE members ADD COLUMN IF NOT EXISTS notified INTEGER NOT NULL DEFAULT 1;
ALTER TABLE users ADD COLUMN IF NOT EXISTS notify INTEGER NOT NULL DEFAULT 1;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_seen TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS lang TEXT;
UPDATE users SET last_seen=created_day WHERE last_seen IS NULL;
-- admin ruxsat bergan odamlar (reytingdan o'yinchilarga yozish)
CREATE TABLE IF NOT EXISTS staff (user_id BIGINT PRIMARY KEY, added_by BIGINT, day TEXT);
-- statistika uchun: kim keldi, kim botni blokladi, qaysi guruh qo'shdi/chiqardi
CREATE TABLE IF NOT EXISTS events (
    id BIGSERIAL PRIMARY KEY, day TEXT NOT NULL, kind TEXT NOT NULL, chat_id BIGINT);
CREATE INDEX IF NOT EXISTS events_day ON events (day, kind);
-- story bonuslari
CREATE TABLE IF NOT EXISTS story_rewards (
    id BIGSERIAL PRIMARY KEY, user_id BIGINT, day TEXT, method TEXT);
CREATE TABLE IF NOT EXISTS story_subs (
    id BIGSERIAL PRIMARY KEY, user_id BIGINT, file_id TEXT, status TEXT, ts DOUBLE PRECISION, reviewer BIGINT);
CREATE TABLE IF NOT EXISTS story_joins (joiner_id BIGINT PRIMARY KEY, owner_id BIGINT, day TEXT, bonus INTEGER);
CREATE INDEX IF NOT EXISTS story_joins_owner ON story_joins (owner_id, day);
-- Instagram'ga obuna bonusi (bir marta)
CREATE TABLE IF NOT EXISTS ig_bonus (user_id BIGINT PRIMARY KEY, day TEXT);
-- yangi yil sovg'a qutisi (kuniga bitta)
CREATE TABLE IF NOT EXISTS gifts (user_id BIGINT, day TEXT, kind TEXT, amount INTEGER, PRIMARY KEY (user_id, day));
-- chana poygasi
CREATE TABLE IF NOT EXISTS auto_sent (key TEXT, user_id BIGINT, PRIMARY KEY (key, user_id));
CREATE TABLE IF NOT EXISTS sled_runs (
    id BIGSERIAL PRIMARY KEY, user_id BIGINT, day TEXT, started DOUBLE PRECISION,
    done INTEGER NOT NULL DEFAULT 0, score INTEGER NOT NULL DEFAULT 0, snow INTEGER NOT NULL DEFAULT 0,
    kg INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS sled_user ON sled_runs (user_id, day);
-- Telegram Stars donatlari
CREATE TABLE IF NOT EXISTS donations (
    charge_id TEXT PRIMARY KEY, user_id BIGINT, stars INTEGER, kg INTEGER, day TEXT, ts DOUBLE PRECISION,
    refunded INTEGER NOT NULL DEFAULT 0);
"""

# eski kunlik jadvaldan (contributions) yangi jadvalga (adds) bir martalik ko'chirish
MIGRATE_ADDS = """INSERT INTO adds(chat_id, user_id, day, amount, ts)
    SELECT chat_id, user_id, day, amount, COALESCE(ts, 0) FROM contributions"""


# ---------- ikki xil baza uchun bir xil interfeys ----------
class _SqliteSession:
    def __init__(self, conn):
        self.conn = conn

    async def one(self, sql, *a):
        cur = await self.conn.execute(sql, a)
        return await cur.fetchone()

    async def all(self, sql, *a):
        cur = await self.conn.execute(sql, a)
        return await cur.fetchall()

    async def run(self, sql, *a):
        await self.conn.execute(sql, a)


class _Sqlite:
    async def open(self, path):
        import aiosqlite
        self.conn = await aiosqlite.connect(path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.executescript(SQLITE_SCHEMA)
        for alter in ("ALTER TABLE contributions ADD COLUMN ts REAL",
                      "ALTER TABLE users ADD COLUMN bonus_chances INTEGER NOT NULL DEFAULT 0",
                      "ALTER TABLE members ADD COLUMN last_ts REAL",
                      "ALTER TABLE members ADD COLUMN notified INTEGER NOT NULL DEFAULT 1",
                      "ALTER TABLE users ADD COLUMN notify INTEGER NOT NULL DEFAULT 1",
                      "ALTER TABLE users ADD COLUMN last_seen TEXT",
                      "ALTER TABLE users ADD COLUMN lang TEXT"):
            try:  # eski bazalar uchun yangi ustunlar
                await self.conn.execute(alter)
            except Exception:
                pass
        await self.conn.execute("UPDATE users SET last_seen=created_day WHERE last_seen IS NULL")
        cur = await self.conn.execute("SELECT (SELECT COUNT(*) FROM adds), (SELECT COUNT(*) FROM contributions)")
        n_adds, n_old = await cur.fetchone()
        if n_adds == 0 and n_old > 0:
            await self.conn.execute(MIGRATE_ADDS)
        await self.conn.commit()

    @asynccontextmanager
    async def session(self, write=False):
        s = _SqliteSession(self.conn)
        try:
            yield s
            if write:
                await self.conn.commit()
        except Exception:
            if write:
                await self.conn.rollback()
            raise

    async def close(self):
        await self.conn.close()


def _pg_sql(sql: str) -> str:
    sql = sql.replace("MAX(best_kg,", "GREATEST(best_kg,").replace("UPDATE OR IGNORE", "UPDATE")
    out, n = [], 0
    for ch in sql:
        if ch == "?":
            n += 1
            out.append(f"${n}")
        else:
            out.append(ch)
    return "".join(out)


class _PgSession:
    def __init__(self, conn):
        self.conn = conn

    async def one(self, sql, *a):
        return await self.conn.fetchrow(_pg_sql(sql), *a)

    async def all(self, sql, *a):
        return await self.conn.fetch(_pg_sql(sql), *a)

    async def run(self, sql, *a):
        await self.conn.execute(_pg_sql(sql), *a)


class _Pg:
    async def open(self, url):
        import asyncpg
        self.pool = await asyncpg.create_pool(url, min_size=1, max_size=4, command_timeout=30)
        async with self.pool.acquire() as c:
            await c.execute(PG_SCHEMA)
            n_adds = await c.fetchval("SELECT COUNT(*) FROM adds")
            n_old = await c.fetchval("SELECT COUNT(*) FROM contributions")
            if n_adds == 0 and n_old > 0:
                await c.execute(MIGRATE_ADDS)

    @asynccontextmanager
    async def session(self, write=False):
        async with self.pool.acquire() as c:
            if write:
                async with c.transaction():
                    yield _PgSession(c)
            else:
                yield _PgSession(c)

    async def close(self):
        await self.pool.close()


class DB:
    def __init__(self, path: str = "qorodam.db", url: str | None = None):
        self.path = path
        self.url = url
        self.b = _Pg() if url else _Sqlite()
        self.lock = asyncio.Lock()
        # reytinglarda ko'rsatilmaydigan foydalanuvchilar (masalan, admin). Qori va kg'i saqlanadi,
        # faqat ro'yxatlarda va o'rin hisobida yo'q.
        self.hidden: tuple = ()

    def _hide(self, col: str) -> str:
        """Yashirin foydalanuvchilarni chiqarib tashlovchi SQL bo'lagi (raqamlar — SQL in'ektsiyasi yo'q)."""
        ids = [int(x) for x in self.hidden]
        return f" AND {col} NOT IN ({','.join(str(i) for i in ids)})" if ids else ""

    def _hide_snow(self, alias: str = "") -> str:
        p = f"{alias}." if alias else ""
        ids = [int(x) for x in self.hidden]
        return f" AND NOT ({p}is_group=0 AND {p}chat_id IN ({','.join(str(i) for i in ids)}))" if ids else ""

    async def open(self):
        await self.b.open(self.url or self.path)

    async def close(self):
        await self.b.close()

    @asynccontextmanager
    async def w(self):
        """Yozish: navbat bilan va bitta tranzaksiyada."""
        async with self.lock:
            async with self.b.session(write=True) as s:
                yield s

    async def _one(self, sql, *a):
        async with self.b.session() as s:
            return await s.one(sql, *a)

    async def _all(self, sql, *a):
        async with self.b.session() as s:
            return await s.all(sql, *a)

    # ---------- foydalanuvchilar ----------
    async def upsert_user(self, user_id: int, first_name: str, username: str | None, day: date) -> bool:
        """Foydalanuvchini saqlaydi. Yangi bo'lsa True qaytaradi."""
        async with self.w() as s:
            if await s.one("SELECT 1 FROM users WHERE user_id=?", user_id):
                await s.run("UPDATE users SET first_name=?, username=?, last_seen=? WHERE user_id=?",
                            first_name, username, day.isoformat(), user_id)
                return False
            await s.run("INSERT INTO users(user_id, first_name, username, created_day, last_seen) VALUES(?,?,?,?,?)",
                        user_id, first_name, username, day.isoformat(), day.isoformat())
            await self._event(s, day, "user_new", user_id)
            return True

    async def all_user_ids(self) -> list:
        return [r["user_id"] for r in await self._all("SELECT user_id FROM users ORDER BY user_id")]

    async def stats(self, day: date) -> dict:
        """Admin statistikasi (📊). Hamma so'rovlar SQLite va PostgreSQL'da bir xil ishlaydi."""
        d = day.isoformat()
        d7 = (day - timedelta(days=6)).isoformat()    # bugun bilan birga 7 kun
        d30 = (day - timedelta(days=29)).isoformat()

        async def val(sql, *a):
            row = await self._one(sql, *a)
            return (row["c"] if row else 0) or 0

        seen = "COALESCE(last_seen, created_day)"
        r = {
            "users": await val("SELECT COUNT(*) AS c FROM users"),
            "new_today": await val("SELECT COUNT(*) AS c FROM users WHERE created_day=?", d),
            "new_7": await val("SELECT COUNT(*) AS c FROM users WHERE created_day>=?", d7),
            "new_30": await val("SELECT COUNT(*) AS c FROM users WHERE created_day>=?", d30),
            "seen_today": await val(f"SELECT COUNT(*) AS c FROM users WHERE {seen}=?", d),
            "seen_7": await val(f"SELECT COUNT(*) AS c FROM users WHERE {seen}>=?", d7),
            "seen_30": await val(f"SELECT COUNT(*) AS c FROM users WHERE {seen}>=?", d30),
            "players_today": await val("SELECT COUNT(DISTINCT user_id) AS c FROM adds WHERE day=?", d),
            "players_7": await val("SELECT COUNT(DISTINCT user_id) AS c FROM adds WHERE day>=?", d7),
            "blocked": await val("SELECT COUNT(*) AS c FROM snowmen WHERE is_group=0 AND active=0"),
            "groups": await val("SELECT COUNT(*) AS c FROM snowmen WHERE is_group=1"),
            "groups_active": await val("SELECT COUNT(*) AS c FROM snowmen WHERE is_group=1 AND active=1"),
            "adds_today": await val("SELECT COUNT(*) AS c FROM adds WHERE day=?", d),
            "kg_today": await val("SELECT COALESCE(SUM(amount),0) AS c FROM adds WHERE day=?", d),
            "adds_total": await val("SELECT COUNT(*) AS c FROM adds"),
            "kg_added_all": await val("SELECT COALESCE(SUM(amount),0) AS c FROM adds"),
            "kg_now": await val("SELECT COALESCE(SUM(kg),0) AS c FROM snowmen"),
            "referrals": await val("SELECT COUNT(*) AS c FROM users WHERE referred_by IS NOT NULL"),
            "notify_off": await val("SELECT COUNT(*) AS c FROM users WHERE notify=0"),
            "quizzes": await val("SELECT COUNT(*) AS c FROM quizzes"),
            "attempts": await val("SELECT COUNT(*) AS c FROM quiz_attempts WHERE done=1"),
            "staff": await val("SELECT COUNT(*) AS c FROM staff"),
            "story_rewards_7": await val("SELECT COUNT(*) AS c FROM story_rewards WHERE day>=?", d7),
            "story_link_7": await val("SELECT COUNT(*) AS c FROM story_rewards WHERE day>=? AND method='link'", d7),
            "story_pending": await val("SELECT COUNT(*) AS c FROM story_subs WHERE status='pending'"),
            "story_joins_7": await val("SELECT COUNT(*) AS c FROM story_joins WHERE day>=?", d7),
            "story_joins_all": await val("SELECT COUNT(*) AS c FROM story_joins"),
            "ig_bonus": await val("SELECT COUNT(*) AS c FROM ig_bonus"),
            "gifts_today": await val("SELECT COUNT(*) AS c FROM gifts WHERE day=?", d),
            "sled_today": await val("SELECT COUNT(*) AS c FROM sled_runs WHERE day=? AND done=1", d),
            "sled_players_7": await val("SELECT COUNT(DISTINCT user_id) AS c FROM sled_runs WHERE day>=? AND done=1", d7),
            "lang_ru": await val("SELECT COUNT(*) AS c FROM users WHERE lang='ru'"),
            "lang_en": await val("SELECT COUNT(*) AS c FROM users WHERE lang='en'"),
            "lang_uz": await val("SELECT COUNT(*) AS c FROM users WHERE lang='uz'"),
            "don_count": await val("SELECT COUNT(*) AS c FROM donations WHERE refunded=0"),
            "don_users": await val("SELECT COUNT(DISTINCT user_id) AS c FROM donations WHERE refunded=0"),
            "don_stars": await val("SELECT COALESCE(SUM(stars),0) AS c FROM donations WHERE refunded=0"),
            "don_stars_7": await val("SELECT COALESCE(SUM(stars),0) AS c FROM donations WHERE refunded=0 AND day>=?", d7),
        }
        r["alive"] = r["users"] - r["blocked"]
        ev = {}
        for row in await self._all(
                """SELECT kind, SUM(CASE WHEN day=? THEN 1 ELSE 0 END) AS t, COUNT(*) AS w
                   FROM events WHERE day>=? GROUP BY kind""", d, d7):
            ev[row["kind"]] = (int(row["t"] or 0), int(row["w"] or 0))
        r["events"] = ev
        big = await self._one("SELECT title, kg, is_group FROM snowmen ORDER BY kg DESC LIMIT 1")
        r["biggest"] = dict(big) if big else None
        top_ref = await self._one(
            """SELECT u.first_name, COUNT(*) AS c FROM users r JOIN users u ON u.user_id=r.referred_by
               GROUP BY r.referred_by, u.first_name ORDER BY c DESC LIMIT 1""")
        r["top_referrer"] = dict(top_ref) if top_ref else None
        stages = [0] * len(game.STAGES)
        for row in await self._all("SELECT kg FROM snowmen WHERE active=1"):
            stages[game.stage_index(row["kg"])] += 1
        r["stages"] = stages
        new_by_day = {row["day"]: row["c"] for row in await self._all(
            "SELECT created_day AS day, COUNT(*) AS c FROM users WHERE created_day>=? GROUP BY created_day", d7)}
        players_by_day = {row["day"]: row["c"] for row in await self._all(
            "SELECT day, COUNT(DISTINCT user_id) AS c FROM adds WHERE day>=? GROUP BY day", d7)}
        r["days"] = []
        for i in range(6, -1, -1):
            dd = (day - timedelta(days=i)).isoformat()
            r["days"].append({"day": dd, "new": new_by_day.get(dd, 0), "players": players_by_day.get(dd, 0)})
        return r

    # ---------- til ----------
    async def get_lang(self, user_id: int):
        row = await self._one("SELECT lang FROM users WHERE user_id=?", user_id)
        return row["lang"] if row else None

    async def user_langs(self) -> dict:
        return {r["user_id"]: r["lang"] for r in await self._all("SELECT user_id, lang FROM users WHERE lang IS NOT NULL")}

    async def set_lang(self, user_id: int, lang: str):
        async with self.w() as s:
            await s.run("UPDATE users SET lang=? WHERE user_id=?", lang, user_id)

    # ---------- avtomatik postlar ----------
    async def claim_auto(self, key: str, user_id: int) -> bool:
        """Avtomatik post shu odamga birinchi marta ketyaptimi? (qayta ishga tushish yoki ikki nusxada ham takrorlanmaydi)"""
        async with self.w() as s:
            return bool(await s.one("INSERT INTO auto_sent(key, user_id) VALUES(?,?) ON CONFLICT DO NOTHING RETURNING user_id",
                                    key, user_id))

    # ---------- yangi yil sovg'a qutisi ----------
    async def gift_opened(self, user_id: int, day: date):
        return await self._one("SELECT kind, amount FROM gifts WHERE user_id=? AND day=?", user_id, day.isoformat())

    async def open_gift(self, user_id: int, day: date, rng=None):
        """Bugungi sovg'a qutisini ochadi. Natija: dict yoki None (bugun ochilgan)."""
        kind, amount = game.roll_gift(rng or random)
        async with self.w() as s:
            if await s.one("SELECT 1 FROM gifts WHERE user_id=? AND day=?", user_id, day.isoformat()):
                return None
            await s.run("INSERT INTO gifts(user_id, day, kind, amount) VALUES(?,?,?,?)", user_id, day.isoformat(), kind, amount)
            if kind == "chance":
                await s.run("UPDATE users SET bonus_chances=bonus_chances+? WHERE user_id=?", amount, user_id)
            else:
                await s.run("UPDATE snowmen SET kg=kg+?, best_kg=MAX(best_kg, kg+?) WHERE chat_id=?", amount, amount, user_id)
            sm = await s.one("SELECT kg FROM snowmen WHERE chat_id=?", user_id)
            return {"kind": kind, "amount": amount, "kg": sm["kg"] if sm else 0}

    # ---------- chana poygasi ----------
    async def sled_start(self, user_id: int, day: date, now: float):
        """Yangi poyga. Bugungi poygalar (SLED_DAILY_PLAYS) tugagan bo'lsa None."""
        async with self.w() as s:
            played = (await s.one("SELECT COUNT(*) AS c FROM sled_runs WHERE user_id=? AND day=? AND done=1",
                                  user_id, day.isoformat()))["c"]
            if played >= game.SLED_DAILY_PLAYS:
                return None
            # tugallanmagan eski poygalar keraksiz — o'chiramiz (bazani to'ldirmasin)
            await s.run("DELETE FROM sled_runs WHERE user_id=? AND done=0", user_id)
            await s.run("INSERT INTO sled_runs(user_id, day, started) VALUES(?,?,?)", user_id, day.isoformat(), now)
            return (await s.one("SELECT MAX(id) AS id FROM sled_runs WHERE user_id=?", user_id))["id"]

    async def sled_finish(self, run_id: int, user_id: int, score: int, snow: int, day: date, now: float):
        """Poyga natijasini saqlaydi. Natija: dict yoki None (poyga topilmadi / allaqachon yakunlangan)."""
        async with self.w() as s:
            run = await s.one("SELECT * FROM sled_runs WHERE id=? AND user_id=? AND done=0", run_id, user_id)
            if run is None:
                return None
            elapsed = max(0.0, now - run["started"])
            # yolg'on natijaga qarshi: masofa vaqtga, qor masofaga mos bo'lishi kerak
            score = max(0, min(int(score), int(elapsed * game.SLED_MAX_SPEED) + 5))
            snow = max(0, min(int(snow), score // game.SLED_MIN_GAP + 1))
            rewarded = (await s.one("SELECT COUNT(*) AS c FROM sled_runs WHERE user_id=? AND day=? AND done=1 AND kg>0",
                                    user_id, day.isoformat()))["c"]
            prev = (await s.one("SELECT COALESCE(MAX(score),0) AS b FROM sled_runs WHERE user_id=? AND done=1", user_id))["b"]
            kg = game.sled_kg(score, snow) if rewarded < game.SLED_DAILY_REWARDS else 0
            await s.run("UPDATE sled_runs SET done=1, score=?, snow=?, kg=?, day=? WHERE id=?",
                        score, snow, kg, day.isoformat(), run_id)
            if kg:
                await s.run("UPDATE snowmen SET kg=kg+?, best_kg=MAX(best_kg, kg+?) WHERE chat_id=?", kg, kg, user_id)
            sm = await s.one("SELECT kg FROM snowmen WHERE chat_id=?", user_id)
            left = max(0, game.SLED_DAILY_REWARDS - rewarded - (1 if kg else 0))
            played = (await s.one("SELECT COUNT(*) AS c FROM sled_runs WHERE user_id=? AND day=? AND done=1",
                                  user_id, day.isoformat()))["c"]
            return {"score": score, "snow": snow, "kg": kg, "left": left, "best": max(prev, score),
                    "plays": max(0, game.SLED_DAILY_PLAYS - played),
                    "newBest": score > prev, "total": sm["kg"] if sm else 0}

    async def sled_info(self, user_id: int, day: date) -> dict:
        best = await self._one("SELECT COALESCE(MAX(score),0) AS b FROM sled_runs WHERE user_id=? AND done=1", user_id)
        used = await self._one("SELECT COUNT(*) AS c FROM sled_runs WHERE user_id=? AND day=? AND done=1 AND kg>0",
                               user_id, day.isoformat())
        played = await self._one("SELECT COUNT(*) AS c FROM sled_runs WHERE user_id=? AND day=? AND done=1",
                                 user_id, day.isoformat())
        return {"best": best["b"], "left": max(0, game.SLED_DAILY_REWARDS - used["c"]),
                "plays": max(0, game.SLED_DAILY_PLAYS - played["c"])}

    async def sled_top(self, limit: int = 10):
        return await self._all(
            """SELECT r.user_id, u.first_name, MAX(r.score) AS best FROM sled_runs r
               JOIN users u ON u.user_id = r.user_id WHERE r.done=1 AND r.score>0""" + self._hide("r.user_id") + """
               GROUP BY r.user_id, u.first_name ORDER BY best DESC LIMIT ?""", limit)

    async def get_user(self, user_id: int):
        return await self._one("SELECT * FROM users WHERE user_id=?", user_id)

    async def set_referrer(self, user_id: int, referrer_id: int):
        async with self.w() as s:
            await s.run("UPDATE users SET referred_by=? WHERE user_id=? AND referred_by IS NULL", referrer_id, user_id)

    async def referral_count(self, user_id: int) -> int:
        return (await self._one("SELECT COUNT(*) AS c FROM users WHERE referred_by=?", user_id))["c"]

    # ---------- qor odamlar ----------
    async def get_snowman(self, chat_id: int, title: str, is_group: bool, day: date):
        async with self.w() as s:
            row = await s.one("SELECT is_group, active FROM snowmen WHERE chat_id=?", chat_id)
            if row is None:
                await s.run("INSERT INTO snowmen(chat_id, title, is_group, created_day, last_melt_day) VALUES(?,?,?,?,?)",
                            chat_id, title, int(is_group), day.isoformat(), day.isoformat())
                if is_group:
                    await self._event(s, day, "group_add", chat_id)
            else:
                if not row["active"]:  # botni bloklagan / guruhdan chiqarilgan edi, qaytib keldi
                    await self._event(s, day, "group_add" if row["is_group"] else "user_return", chat_id)
                await s.run("UPDATE snowmen SET title=?, active=1 WHERE chat_id=?", title, chat_id)
            return await s.one("SELECT * FROM snowmen WHERE chat_id=?", chat_id)

    async def snowman(self, chat_id: int):
        return await self._one("SELECT * FROM snowmen WHERE chat_id=?", chat_id)

    async def set_active(self, chat_id: int, active: bool) -> bool:
        """Holat o'zgarsa, statistikaga hodisa yozadi va True qaytaradi."""
        async with self.w() as s:
            row = await s.one("SELECT is_group, active FROM snowmen WHERE chat_id=?", chat_id)
            if row is None or bool(row["active"]) == active:
                return False
            await s.run("UPDATE snowmen SET active=? WHERE chat_id=?", int(active), chat_id)
            if row["is_group"]:
                kind = "group_add" if active else "group_remove"
            else:
                kind = "user_return" if active else "user_block"
            await self._event(s, game.today(), kind, chat_id)
            return True

    @staticmethod
    async def _event(s, day: date, kind: str, chat_id: int):
        await s.run("INSERT INTO events(day, kind, chat_id) VALUES(?,?,?)", day.isoformat(), kind, chat_id)

    async def add_bonus(self, chat_id: int, amount: int) -> int:
        async with self.w() as s:
            await s.run("UPDATE snowmen SET kg=kg+?, best_kg=MAX(best_kg, kg+?) WHERE chat_id=?", amount, amount, chat_id)
            row = await s.one("SELECT kg FROM snowmen WHERE chat_id=?", chat_id)
            return row["kg"] if row else 0

    async def set_kg(self, chat_id: int, kg: int):
        async with self.w() as s:
            await s.run("UPDATE snowmen SET kg=? WHERE chat_id=?", kg, chat_id)

    async def migrate_chat(self, old_id: int, new_id: int):
        async with self.w() as s:
            for table in ("snowmen", "members", "adds"):
                await s.run(f"UPDATE OR IGNORE {table} SET chat_id=? WHERE chat_id=?", new_id, old_id)

    # ---------- qor qo'shish ----------
    async def add_snow(self, chat_id: int, user_id: int, day: date, rng: random.Random | None = None,
                       now: float | None = None):
        """Qor qo'shadi, agar oxirgi qo'shishdan beri 2 soat o'tgan bo'lsa. Aks holda None."""
        now = time.time() if now is None else now
        async with self.w() as s:
            m = await s.one("SELECT streak, last_day, last_ts FROM members WHERE chat_id=? AND user_id=?", chat_id, user_id)
            if m and game.cooldown_left(m["last_ts"], now) > 0:
                return None
            yesterday = (day - timedelta(days=1)).isoformat()
            first_today = not m or m["last_day"] != day.isoformat()
            if first_today:  # ketma-ket kunlar faqat kunning birinchi qorida hisoblanadi
                streak = (m["streak"] + 1) if (m and m["last_day"] == yesterday) else 1
            else:
                streak = m["streak"]
            roll = game.roll_snow(streak if first_today else 1, rng)
            before = (await s.one("SELECT kg FROM snowmen WHERE chat_id=?", chat_id))["kg"]
            after = before + roll.total
            await s.run("INSERT INTO adds(chat_id, user_id, day, amount, ts) VALUES(?,?,?,?,?)",
                        chat_id, user_id, day.isoformat(), roll.total, now)
            await s.run(
                """INSERT INTO members(chat_id, user_id, total, streak, last_day, last_ts, notified) VALUES(?,?,?,?,?,?,0)
                   ON CONFLICT(chat_id, user_id) DO UPDATE SET total=members.total+excluded.total,
                   streak=excluded.streak, last_day=excluded.last_day, last_ts=excluded.last_ts, notified=0""",
                chat_id, user_id, roll.total, streak, day.isoformat(), now)
            await s.run("UPDATE snowmen SET kg=?, best_kg=MAX(best_kg, ?) WHERE chat_id=?", after, after, chat_id)
            return {"roll": roll, "streak": streak, "before": before, "after": after,
                    "stage_up": game.stage_index(after) > game.stage_index(before)}

    async def wait_left(self, chat_id: int, user_id: int, now: float | None = None) -> int:
        row = await self._one("SELECT last_ts FROM members WHERE chat_id=? AND user_id=?", chat_id, user_id)
        return game.cooldown_left(row["last_ts"] if row else None, time.time() if now is None else now)

    async def my_today(self, chat_id: int, user_id: int, day: date) -> int:
        row = await self._one("SELECT COALESCE(SUM(amount), 0) AS s FROM adds WHERE chat_id=? AND user_id=? AND day=?",
                              chat_id, user_id, day.isoformat())
        return row["s"]

    # ---------- eslatmalar ----------
    async def due_reminders(self, now: float | None = None, limit: int = 200):
        """Qor qo'shish vaqti kelgan, hali eslatilmagan o'yinchilar."""
        now = time.time() if now is None else now
        return await self._all(
            """SELECT m.chat_id, m.user_id, s.title, s.is_group, u.first_name FROM members m
               JOIN users u ON u.user_id=m.user_id JOIN snowmen s ON s.chat_id=m.chat_id
               WHERE m.notified=0 AND m.last_ts IS NOT NULL AND m.last_ts <= ? AND u.notify=1 AND s.active=1
               ORDER BY m.last_ts LIMIT ?""", now - game.COOLDOWN, limit)

    async def mark_notified(self, pairs):
        async with self.w() as s:
            for chat_id, user_id in pairs:
                await s.run("UPDATE members SET notified=1 WHERE chat_id=? AND user_id=?", chat_id, user_id)

    async def set_notify(self, user_id: int, on: bool):
        async with self.w() as s:
            await s.run("UPDATE users SET notify=? WHERE user_id=?", int(on), user_id)

    async def member(self, chat_id: int, user_id: int):
        return await self._one("SELECT total, streak, last_day FROM members WHERE chat_id=? AND user_id=?",
                               chat_id, user_id)

    async def today_names(self, chat_id: int, day: date, limit: int = 8):
        return await self._all(
            """SELECT u.first_name, SUM(c.amount) AS amount, MAX(c.ts) AS t FROM adds c
               LEFT JOIN users u ON u.user_id=c.user_id WHERE c.chat_id=? AND c.day=?
               GROUP BY c.user_id, u.first_name ORDER BY t DESC LIMIT ?""", chat_id, day.isoformat(), limit)

    async def today_contributors(self, chat_id: int, day: date) -> int:
        return (await self._one("SELECT COUNT(DISTINCT user_id) AS c FROM adds WHERE chat_id=? AND day=?",
                                chat_id, day.isoformat()))["c"]

    async def top_members(self, chat_id: int, limit: int = 10, offset: int = 0):
        return await self._all(
            """SELECT m.user_id, m.total, m.streak, u.first_name, u.username FROM members m
               LEFT JOIN users u ON u.user_id=m.user_id
               WHERE m.chat_id=?""" + self._hide("m.user_id") + """ ORDER BY m.total DESC, m.user_id LIMIT ? OFFSET ?""",
            chat_id, limit, offset)

    async def count_members(self, chat_id: int) -> int:
        return (await self._one("SELECT COUNT(*) AS c FROM members WHERE chat_id=?" + self._hide("user_id"), chat_id))["c"]

    async def top_snowmen(self, limit: int = 10, offset: int = 0):
        return await self._all(
            """SELECT s.chat_id, s.title, s.is_group, s.kg, u.username FROM snowmen s
               LEFT JOIN users u ON u.user_id=s.chat_id AND s.is_group=0
               WHERE s.kg>0""" + self._hide_snow("s") + """ ORDER BY s.kg DESC, s.chat_id LIMIT ? OFFSET ?""", limit, offset)

    async def personal_kgs(self) -> dict:
        """Hamma shaxsiy qor odamlar: {user_id: kg} (konkurs posti uchun)."""
        return {r["chat_id"]: r["kg"] for r in await self._all("SELECT chat_id, kg FROM snowmen WHERE is_group=0")}

    async def top_personal(self, limit: int = 10):
        """Faqat shaxsiy qor odamlar (konkurs uchun), yashirinlarsiz."""
        return await self._all(
            """SELECT s.chat_id AS user_id, s.kg, u.first_name, u.username FROM snowmen s
               LEFT JOIN users u ON u.user_id=s.chat_id
               WHERE s.is_group=0 AND s.kg>0""" + self._hide("s.chat_id") + """ ORDER BY s.kg DESC, s.chat_id LIMIT ?""", limit)

    async def count_snowmen(self) -> int:
        return (await self._one("SELECT COUNT(*) AS c FROM snowmen WHERE kg>0" + self._hide_snow()))["c"]

    async def place_of(self, chat_id: int) -> int:
        return (await self._one(
            "SELECT 1 + COUNT(*) AS p FROM snowmen WHERE kg > (SELECT kg FROM snowmen WHERE chat_id=?)" + self._hide_snow(),
            chat_id))["p"]

    # ---------- ruxsatlar: reytingdan o'yinchilarga yozish ----------
    async def find_user(self, ref: str):
        """ID (123456) yoki @username bo'yicha botdan foydalangan odamni topadi."""
        ref = (ref or "").strip()
        if ref.lstrip("-").isdigit():
            return await self.get_user(int(ref))
        name = ref.lstrip("@")
        if not name:
            return None
        return await self._one("SELECT * FROM users WHERE LOWER(username)=LOWER(?) ORDER BY user_id LIMIT 1", name)

    async def add_staff(self, user_id: int, added_by: int, day: date) -> bool:
        async with self.w() as s:
            if await s.one("SELECT 1 FROM staff WHERE user_id=?", user_id):
                return False
            await s.run("INSERT INTO staff(user_id, added_by, day) VALUES(?,?,?)", user_id, added_by, day.isoformat())
            return True

    async def remove_staff(self, user_id: int) -> bool:
        async with self.w() as s:
            if not await s.one("SELECT 1 FROM staff WHERE user_id=?", user_id):
                return False
            await s.run("DELETE FROM staff WHERE user_id=?", user_id)
            return True

    async def is_staff(self, user_id: int) -> bool:
        return await self._one("SELECT 1 FROM staff WHERE user_id=?", user_id) is not None

    async def staff_list(self):
        return await self._all(
            """SELECT s.user_id, s.day, u.first_name, u.username FROM staff s
               LEFT JOIN users u ON u.user_id=s.user_id ORDER BY s.day, s.user_id""")

    # ---------- qo'shimcha imkoniyatlar ----------
    async def add_chances(self, user_id: int, n: int = 1) -> int:
        async with self.w() as s:
            await s.run("UPDATE users SET bonus_chances=bonus_chances+? WHERE user_id=?", n, user_id)
            row = await s.one("SELECT bonus_chances FROM users WHERE user_id=?", user_id)
            return row["bonus_chances"] if row else 0

    async def chances(self, user_id: int) -> int:
        row = await self._one("SELECT bonus_chances FROM users WHERE user_id=?", user_id)
        return row["bonus_chances"] if row else 0

    async def use_bonus(self, chat_id: int, user_id: int, rng: random.Random | None = None):
        """Qo'shimcha imkoniyat bilan qor qo'shadi (kunlik limitdan tashqari). Imkoniyat yo'q bo'lsa None."""
        async with self.w() as s:
            u = await s.one("SELECT bonus_chances FROM users WHERE user_id=?", user_id)
            if not u or u["bonus_chances"] <= 0:
                return None
            sm = await s.one("SELECT kg FROM snowmen WHERE chat_id=?", chat_id)
            if sm is None:
                return None
            roll = game.roll_snow(1, rng)
            before, after = sm["kg"], sm["kg"] + roll.total
            await s.run("UPDATE users SET bonus_chances=bonus_chances-1 WHERE user_id=?", user_id)
            await s.run(
                """INSERT INTO members(chat_id, user_id, total, streak, last_day) VALUES(?,?,?,0,NULL)
                   ON CONFLICT(chat_id, user_id) DO UPDATE SET total=members.total+excluded.total""",
                chat_id, user_id, roll.total)
            await s.run("UPDATE snowmen SET kg=?, best_kg=MAX(best_kg, ?) WHERE chat_id=?", after, after, chat_id)
            return {"roll": roll, "streak": 0, "before": before, "after": after, "bonus": True,
                    "left": u["bonus_chances"] - 1,
                    "stage_up": game.stage_index(after) > game.stage_index(before)}

    # ---------- viktorina ----------
    async def create_quiz(self, owner_id: int, questions: list) -> str:
        qid = secrets.token_hex(4)
        async with self.w() as s:
            await s.run("INSERT INTO quizzes(id, owner_id, questions, created_ts) VALUES(?,?,?,?)",
                        qid, owner_id, json.dumps(questions, ensure_ascii=False), time.time())
        return qid

    async def get_quiz(self, quiz_id: str):
        row = await self._one(
            """SELECT q.id, q.owner_id, q.questions, u.first_name AS owner_name FROM quizzes q
               LEFT JOIN users u ON u.user_id=q.owner_id WHERE q.id=?""", quiz_id)
        if not row:
            return None
        return {"id": row["id"], "owner_id": row["owner_id"], "owner_name": row["owner_name"] or "Do'stingiz",
                "questions": json.loads(row["questions"])}

    async def all_quizzes(self, owner_id: int, limit: int = 30):
        rows = await self._all("SELECT id, questions, created_ts FROM quizzes WHERE owner_id=? ORDER BY created_ts DESC LIMIT ?",
                               owner_id, limit)
        return [{"id": r["id"], "questions": json.loads(r["questions"]), "created_ts": r["created_ts"]} for r in rows]

    async def latest_quiz(self, owner_id: int):
        row = await self._one("SELECT id FROM quizzes WHERE owner_id=? ORDER BY created_ts DESC LIMIT 1", owner_id)
        return await self.get_quiz(row["id"]) if row else None

    async def quiz_results(self, quiz_id: str):
        return await self._all(
            """SELECT a.user_id, a.score, a.done, a.answers, u.first_name FROM quiz_attempts a
               LEFT JOIN users u ON u.user_id=a.user_id WHERE a.quiz_id=? AND a.done=1
               ORDER BY a.score DESC, a.ts""", quiz_id)

    async def get_attempt(self, quiz_id: str, user_id: int):
        row = await self._one("SELECT answers, score, done FROM quiz_attempts WHERE quiz_id=? AND user_id=?",
                              quiz_id, user_id)
        if not row:
            return None
        return {"answers": json.loads(row["answers"]), "score": row["score"], "done": bool(row["done"])}

    async def answer_quiz(self, quiz_id: str, user_id: int, idx: int, choice: int):
        """Bitta javobni saqlaydi. Natija: dict yoki xato satri."""
        async with self.w() as s:
            q = await s.one("SELECT owner_id, questions FROM quizzes WHERE id=?", quiz_id)
            if not q:
                return "not_found"
            if q["owner_id"] == user_id:
                return "own_quiz"
            questions = json.loads(q["questions"])
            a = await s.one("SELECT answers, score, done FROM quiz_attempts WHERE quiz_id=? AND user_id=?",
                            quiz_id, user_id)
            answers = json.loads(a["answers"]) if a else []
            if a and a["done"]:
                return "already_done"
            if idx != len(answers) or not (0 <= idx < len(questions)) or choice not in (0, 1, 2, 3):
                return "bad_order"
            correct_idx = questions[idx]["correct"]
            ok = choice == correct_idx
            answers.append(choice)
            score = (a["score"] if a else 0) + int(ok)
            done = len(answers) == len(questions)
            if a:
                await s.run("UPDATE quiz_attempts SET answers=?, score=?, done=?, ts=? WHERE quiz_id=? AND user_id=?",
                            json.dumps(answers), score, int(done), time.time(), quiz_id, user_id)
            else:
                await s.run("INSERT INTO quiz_attempts(quiz_id, user_id, answers, score, done, ts) VALUES(?,?,?,?,?,?)",
                            quiz_id, user_id, json.dumps(answers), score, int(done), time.time())
            reward = done and score >= game.quiz_reward_needed(len(questions))
            if reward:
                await s.run("UPDATE users SET bonus_chances=bonus_chances+1 WHERE user_id=?", user_id)
            return {"correct": ok, "correctIdx": correct_idx, "score": score, "done": done,
                    "reward": reward, "total": len(questions), "owner_id": q["owner_id"]}

    # ---------- erish ----------
    async def freeze_melt(self, day: date):
        """O'yin yopiq: erish hisobini bugunga suradi — qayta ochilganda yopiq kunlar uchun qor erimaydi."""
        async with self.w() as s:
            await s.run("UPDATE snowmen SET last_melt_day=? WHERE last_melt_day < ?", day.isoformat(), day.isoformat())

    async def run_melt(self, day: date):
        """Yangi kun boshlanganda: kecha hech kim qo'shmagan qor odamlar eriydi.

        Har qor odam uchun kuniga faqat bir marta tekshiriladi (bot uxlab qolgan kunlar ham hisoblanadi).
        """
        melted = []
        async with self.w() as s:
            rows = await s.all("SELECT chat_id, kg, is_group, active, last_melt_day FROM snowmen WHERE last_melt_day < ?",
                               day.isoformat())
            for r in rows:
                kg, lost = r["kg"], 0
                d = date.fromisoformat(r["last_melt_day"])
                while d < day:
                    c = await s.one("SELECT COUNT(*) AS c FROM adds WHERE chat_id=? AND day=?",
                                    r["chat_id"], d.isoformat())
                    if c["c"] == 0:
                        m = game.melt_amount(kg)
                        kg -= m
                        lost += m
                    d += timedelta(days=1)
                await s.run("UPDATE snowmen SET kg=?, last_melt_day=? WHERE chat_id=?", kg, day.isoformat(), r["chat_id"])
                if lost > 0:
                    melted.append({"chat_id": r["chat_id"], "lost": lost, "kg": kg,
                                   "is_group": bool(r["is_group"]), "active": bool(r["active"])})
        return melted


    # ---------- story bonuslari ----------
    @staticmethod
    async def _story_next(s, user_id: int, day: date):
        """Story bonusini qachon yana olish mumkin: None — hozir mumkin, aks holda sana."""
        row = await s.one("SELECT MAX(day) AS d FROM story_rewards WHERE user_id=?", user_id)
        if not row or not row["d"]:
            return None
        nxt = date.fromisoformat(row["d"]) + timedelta(days=game.STORY_PERIOD_DAYS)
        return nxt if day < nxt else None

    async def story_next(self, user_id: int, day: date):
        async with self.b.session() as s:
            return await self._story_next(s, user_id, day)

    async def _story_reward(self, s, user_id: int, day: date, method: str):
        """Story egasiga +30 kg (haftada bir marta). Berilsa yangi kg, aks holda None."""
        if await self._story_next(s, user_id, day) is not None:
            return None
        sm = await s.one("SELECT kg FROM snowmen WHERE chat_id=?", user_id)
        if sm is None:
            return None
        await s.run("INSERT INTO story_rewards(user_id, day, method) VALUES(?,?,?)", user_id, day.isoformat(), method)
        await s.run("UPDATE snowmen SET kg=kg+?, best_kg=MAX(best_kg, kg+?) WHERE chat_id=?",
                    game.STORY_BONUS, game.STORY_BONUS, user_id)
        return (await s.one("SELECT kg FROM snowmen WHERE chat_id=?", user_id))["kg"]

    async def ig_claim(self, user_id: int, day: date):
        """Instagram obuna bonusi — har kimga bir marta. Natija: yangi kg, 'already' yoki 'nosnow'."""
        async with self.w() as s:
            if await s.one("SELECT 1 FROM ig_bonus WHERE user_id=?", user_id):
                return "already"
            if await s.one("SELECT 1 FROM snowmen WHERE chat_id=?", user_id) is None:
                return "nosnow"
            await s.run("INSERT INTO ig_bonus(user_id, day) VALUES(?,?)", user_id, day.isoformat())
            await s.run("UPDATE snowmen SET kg=kg+?, best_kg=MAX(best_kg, kg+?) WHERE chat_id=?",
                        game.IG_BONUS, game.IG_BONUS, user_id)
            return (await s.one("SELECT kg FROM snowmen WHERE chat_id=?", user_id))["kg"]

    async def add_donation(self, charge_id: str, user_id: int, stars: int, day: date, ts: float):
        """Donatni yozadi va rahmat sovg'asi (1 ⭐ = 1 kg) beradi. Natija: yangi kg yoki None (takror)."""
        async with self.w() as s:
            if await s.one("SELECT 1 FROM donations WHERE charge_id=?", charge_id):
                return None
            await s.run("INSERT INTO donations(charge_id, user_id, stars, kg, day, ts) VALUES(?,?,?,?,?,?)",
                        charge_id, user_id, stars, stars, day.isoformat(), ts)
            await s.run("UPDATE snowmen SET kg=kg+?, best_kg=MAX(best_kg, kg+?) WHERE chat_id=?", stars, stars, user_id)
            row = await s.one("SELECT kg FROM snowmen WHERE chat_id=?", user_id)
            return row["kg"] if row else 0

    async def get_donation(self, charge_id: str):
        return await self._one("SELECT * FROM donations WHERE charge_id=?", charge_id)

    async def mark_refunded(self, charge_id: str):
        async with self.w() as s:
            row = await s.one("SELECT user_id, kg, refunded FROM donations WHERE charge_id=?", charge_id)
            if row is None or row["refunded"]:
                return False
            await s.run("UPDATE donations SET refunded=1 WHERE charge_id=?", charge_id)
            await s.run("UPDATE snowmen SET kg=CASE WHEN kg>? THEN kg-? ELSE 0 END WHERE chat_id=?",
                        row["kg"], row["kg"], row["user_id"])
            return True

    async def ig_count(self) -> int:
        return (await self._one("SELECT COUNT(*) AS c FROM ig_bonus"))["c"]

    async def story_join(self, owner_id: int, joiner_id: int, day: date):
        """Storydagi havola orqali yangi odam keldi.

        Kirgan odamga +20 kg (shu storydan birinchi bo'lsa +50 kg). Story egasiga, agar bu hafta
        hali olmagan bo'lsa, +30 kg avtomatik beriladi (havoladan odam kelgani — story turgani isboti).
        """
        week_ago = (day - timedelta(days=game.STORY_PERIOD_DAYS - 1)).isoformat()
        async with self.w() as s:
            if await s.one("SELECT 1 FROM story_joins WHERE joiner_id=?", joiner_id):
                return None
            first = await s.one("SELECT 1 FROM story_joins WHERE owner_id=? AND day>=?", owner_id, week_ago) is None
            bonus = game.STORY_FIRST_BONUS if first else game.STORY_JOIN_BONUS
            await s.run("INSERT INTO story_joins(joiner_id, owner_id, day, bonus) VALUES(?,?,?,?)",
                        joiner_id, owner_id, day.isoformat(), bonus)
            await s.run("UPDATE snowmen SET kg=kg+?, best_kg=MAX(best_kg, kg+?) WHERE chat_id=?", bonus, bonus, joiner_id)
            owner_kg = await self._story_reward(s, owner_id, day, "link")
            return {"bonus": bonus, "first": first, "owner_reward": owner_kg is not None, "owner_kg": owner_kg}

    async def story_joined_count(self, owner_id: int) -> int:
        return (await self._one("SELECT COUNT(*) AS c FROM story_joins WHERE owner_id=?", owner_id))["c"]

    async def story_await(self, user_id: int, now: float | None = None):
        """Foydalanuvchi «skrinshot yuboraman» dedi: keyingi rasmini kutamiz."""
        now = time.time() if now is None else now
        async with self.w() as s:
            await s.run("DELETE FROM story_subs WHERE user_id=? AND status='awaiting'", user_id)
            await s.run("INSERT INTO story_subs(user_id, file_id, status, ts) VALUES(?,?,?,?)",
                        user_id, None, "awaiting", now)

    async def story_submit(self, user_id: int, file_id: str, now: float | None = None):
        """Skrinshot keldi. Kutilayotgan bo'lsa ariza raqamini, aks holda None qaytaradi."""
        now = time.time() if now is None else now
        async with self.w() as s:
            row = await s.one("SELECT id FROM story_subs WHERE user_id=? AND status='awaiting' AND ts>=? "
                              "ORDER BY id DESC LIMIT 1", user_id, now - game.STORY_PROOF_WAIT)
            if row is None:
                return None
            await s.run("UPDATE story_subs SET status='pending', file_id=?, ts=? WHERE id=?", file_id, now, row["id"])
            return row["id"]

    async def story_has_pending(self, user_id: int) -> bool:
        return await self._one("SELECT 1 FROM story_subs WHERE user_id=? AND status='pending'", user_id) is not None

    async def story_review(self, sub_id: int, approve: bool, reviewer: int, day: date):
        """Admin skrinshotni ko'rdi. Natija: dict(status, user_id, kg) yoki None (ariza yo'q)."""
        async with self.w() as s:
            row = await s.one("SELECT user_id, status FROM story_subs WHERE id=?", sub_id)
            if row is None:
                return None
            uid = row["user_id"]
            if row["status"] != "pending":
                return {"status": "already", "was": row["status"], "user_id": uid, "kg": None}
            if not approve:
                await s.run("UPDATE story_subs SET status='rejected', reviewer=? WHERE id=?", reviewer, sub_id)
                return {"status": "rejected", "user_id": uid, "kg": None}
            kg = await self._story_reward(s, uid, day, "admin")
            status = "approved" if kg is not None else "dup"   # dup — bu hafta allaqachon olgan
            await s.run("UPDATE story_subs SET status=?, reviewer=? WHERE id=?", status, reviewer, sub_id)
            return {"status": status, "user_id": uid, "kg": kg}
