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
                      "ALTER TABLE users ADD COLUMN notify INTEGER NOT NULL DEFAULT 1"):
            try:  # eski bazalar uchun yangi ustunlar
                await self.conn.execute(alter)
            except Exception:
                pass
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
                await s.run("UPDATE users SET first_name=?, username=? WHERE user_id=?", first_name, username, user_id)
                return False
            await s.run("INSERT INTO users(user_id, first_name, username, created_day) VALUES(?,?,?,?)",
                        user_id, first_name, username, day.isoformat())
            return True

    async def all_user_ids(self) -> list:
        return [r["user_id"] for r in await self._all("SELECT user_id FROM users ORDER BY user_id")]

    async def stats(self, today: str, week_ago: str) -> dict:
        q = lambda sql, *a: self._one(sql, *a)
        r = {}
        r["users"] = (await q("SELECT COUNT(*) AS c FROM users"))["c"]
        r["new_today"] = (await q("SELECT COUNT(*) AS c FROM users WHERE created_day=?", today))["c"]
        r["new_week"] = (await q("SELECT COUNT(*) AS c FROM users WHERE created_day>=?", week_ago))["c"]
        r["referred"] = (await q("SELECT COUNT(*) AS c FROM users WHERE referred_by IS NOT NULL"))["c"]
        r["groups"] = (await q("SELECT COUNT(*) AS c FROM snowmen WHERE is_group=1"))["c"]
        r["kg_total"] = (await q("SELECT COALESCE(SUM(kg),0) AS c FROM snowmen"))["c"]
        r["adds_total"] = (await q("SELECT COUNT(*) AS c FROM adds"))["c"]
        r["adds_today"] = (await q("SELECT COUNT(*) AS c FROM adds WHERE day=?", today))["c"]
        r["active_today"] = (await q("SELECT COUNT(DISTINCT user_id) AS c FROM adds WHERE day=?", today))["c"]
        r["active_week"] = (await q("SELECT COUNT(DISTINCT user_id) AS c FROM adds WHERE day>=?", week_ago))["c"]
        r["quizzes"] = (await q("SELECT COUNT(*) AS c FROM quizzes"))["c"]
        r["attempts"] = (await q("SELECT COUNT(*) AS c FROM quiz_attempts WHERE done=1"))["c"]
        return r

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
            row = await s.one("SELECT chat_id FROM snowmen WHERE chat_id=?", chat_id)
            if row is None:
                await s.run("INSERT INTO snowmen(chat_id, title, is_group, created_day, last_melt_day) VALUES(?,?,?,?,?)",
                            chat_id, title, int(is_group), day.isoformat(), day.isoformat())
            else:
                await s.run("UPDATE snowmen SET title=?, active=1 WHERE chat_id=?", title, chat_id)
            return await s.one("SELECT * FROM snowmen WHERE chat_id=?", chat_id)

    async def snowman(self, chat_id: int):
        return await self._one("SELECT * FROM snowmen WHERE chat_id=?", chat_id)

    async def set_active(self, chat_id: int, active: bool):
        async with self.w() as s:
            await s.run("UPDATE snowmen SET active=? WHERE chat_id=?", int(active), chat_id)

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

    async def top_members(self, chat_id: int, limit: int = 10):
        return await self._all(
            """SELECT m.user_id, m.total, m.streak, u.first_name FROM members m
               LEFT JOIN users u ON u.user_id=m.user_id
               WHERE m.chat_id=? ORDER BY m.total DESC LIMIT ?""", chat_id, limit)

    async def top_snowmen(self, limit: int = 10):
        return await self._all(
            "SELECT chat_id, title, is_group, kg FROM snowmen WHERE kg>0 ORDER BY kg DESC, chat_id LIMIT ?", limit)

    async def place_of(self, chat_id: int) -> int:
        return (await self._one(
            "SELECT 1 + COUNT(*) AS p FROM snowmen WHERE kg > (SELECT kg FROM snowmen WHERE chat_id=?)", chat_id))["p"]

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
