"""Ma'lumotlar bazasi.

DATABASE_URL berilsa — PostgreSQL (Render), aks holda — SQLite fayl (kompyuterda).
"""
import asyncio
import random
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
"""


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
        try:  # eski bazalar uchun yangi ustun
            await self.conn.execute("ALTER TABLE contributions ADD COLUMN ts REAL")
        except Exception:
            pass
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
            for table in ("snowmen", "members", "contributions"):
                await s.run(f"UPDATE OR IGNORE {table} SET chat_id=? WHERE chat_id=?", new_id, old_id)

    # ---------- qor qo'shish ----------
    async def add_snow(self, chat_id: int, user_id: int, day: date, rng: random.Random | None = None):
        """Bugun qo'shmagan bo'lsa qor qo'shadi. Qo'shgan bo'lsa None qaytaradi."""
        async with self.w() as s:
            if await s.one("SELECT amount FROM contributions WHERE chat_id=? AND user_id=? AND day=?",
                           chat_id, user_id, day.isoformat()):
                return None
            m = await s.one("SELECT streak, last_day FROM members WHERE chat_id=? AND user_id=?", chat_id, user_id)
            yesterday = (day - timedelta(days=1)).isoformat()
            streak = (m["streak"] + 1) if (m and m["last_day"] == yesterday) else 1
            roll = game.roll_snow(streak, rng)
            before = (await s.one("SELECT kg FROM snowmen WHERE chat_id=?", chat_id))["kg"]
            after = before + roll.total
            await s.run("INSERT INTO contributions(chat_id, user_id, day, amount, ts) VALUES(?,?,?,?,?)",
                        chat_id, user_id, day.isoformat(), roll.total, time.time())
            await s.run(
                """INSERT INTO members(chat_id, user_id, total, streak, last_day) VALUES(?,?,?,?,?)
                   ON CONFLICT(chat_id, user_id) DO UPDATE SET total=members.total+excluded.total,
                   streak=excluded.streak, last_day=excluded.last_day""",
                chat_id, user_id, roll.total, streak, day.isoformat())
            await s.run("UPDATE snowmen SET kg=?, best_kg=MAX(best_kg, ?) WHERE chat_id=?", after, after, chat_id)
            return {"roll": roll, "streak": streak, "before": before, "after": after,
                    "stage_up": game.stage_index(after) > game.stage_index(before)}

    async def member(self, chat_id: int, user_id: int):
        return await self._one("SELECT total, streak, last_day FROM members WHERE chat_id=? AND user_id=?",
                               chat_id, user_id)

    async def added_today(self, chat_id: int, user_id: int, day: date):
        row = await self._one("SELECT amount FROM contributions WHERE chat_id=? AND user_id=? AND day=?",
                              chat_id, user_id, day.isoformat())
        return row["amount"] if row else None

    async def today_names(self, chat_id: int, day: date, limit: int = 8):
        return await self._all(
            """SELECT u.first_name, c.amount FROM contributions c LEFT JOIN users u ON u.user_id=c.user_id
               WHERE c.chat_id=? AND c.day=? ORDER BY c.ts DESC LIMIT ?""", chat_id, day.isoformat(), limit)

    async def today_contributors(self, chat_id: int, day: date) -> int:
        return (await self._one("SELECT COUNT(*) AS c FROM contributions WHERE chat_id=? AND day=?",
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

    # ---------- erish ----------
    async def run_melt(self, day: date):
        """Yangi kun boshlanganda: kecha hech kim qo'shmagan qor odamlar eriydi.

        Har qor odam uchun kuniga faqat bir marta ishlaydi (bot uxlab qolgan kunlar ham hisoblanadi).
        """
        melted = []
        async with self.w() as s:
            rows = await s.all("SELECT chat_id, kg, is_group, active, last_melt_day FROM snowmen WHERE last_melt_day < ?",
                               day.isoformat())
            for r in rows:
                kg, lost = r["kg"], 0
                d = date.fromisoformat(r["last_melt_day"])
                while d < day:
                    c = await s.one("SELECT COUNT(*) AS c FROM contributions WHERE chat_id=? AND day=?",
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
