"""Admin reytingda ko'rinmaydi, lekin qori saqlanadi: python tests/test_hidden.py"""
import asyncio
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot as app
from tests.simulate import fresh_db

passed = failed = 0


def check(cond, title):
    global passed, failed
    passed += bool(cond); failed += not cond
    print(f"  {'✅' if cond else '❌'} {title}")


async def main():
    d = date(2026, 12, 15)
    db = await fresh_db()
    ADMIN, ALI, VALI, GROUP = 5619608155, 11, 12, -100500
    for uid, name, kg in ((ADMIN, "Shoxrux", 900), (ALI, "Ali", 300), (VALI, "Vali", 100)):
        await db.upsert_user(uid, name, None, d)
        await db.get_snowman(uid, f"{name}ning qor odami", False, d)
        await db.add_bonus(uid, kg)
    await db.get_snowman(GROUP, "Guruh", True, d)
    for uid in (ADMIN, ALI, VALI):
        await db.add_snow(GROUP, uid, d)
    await db.add_bonus(GROUP, 500)
    r = await db.sled_start(ADMIN, d, 0); await db.sled_finish(r, ADMIN, 900, 10, d, 100)
    r = await db.sled_start(ALI, d, 0); await db.sled_finish(r, ALI, 400, 10, d, 100)

    print("\n1) Yashirmasdan (oldingidek)")
    check((await db.top_snowmen())[0]["chat_id"] == ADMIN and await db.place_of(ALI) == 3, "Admin birinchi, Ali 3-o'rinda")

    os.environ["ADMIN_IDS"] = str(ADMIN)
    os.environ.pop("HIDE_FROM_TOP", None)
    db.hidden = tuple(app.hidden_ids())
    print("\n2) Admin yashirildi")
    ids = [r["chat_id"] for r in await db.top_snowmen()]
    check(ADMIN not in ids and ids[0] == GROUP, "Dunyo reytingida admin yo'q, guruh qor odami qoldi")
    check(await db.place_of(ALI) == 2 and await db.place_of(GROUP) == 1, "Boshqalarning o'rni admin hisobga olinmay chiqadi")
    check(await db.count_snowmen() == 3, "Jami qor odamlar sonida ham yo'q")
    members = [m["user_id"] for m in await db.top_members(GROUP)]
    check(ADMIN not in members and set(members) == {ALI, VALI}, "Guruh reytingida admin yo'q")
    check(await db.count_members(GROUP) == 2, "Guruh a'zolari sonida ham yo'q")
    check([x["user_id"] for x in await db.sled_top()] == [ALI], "Chana rekordlarida admin yo'q")
    check((await db.snowman(ADMIN))["kg"] >= 900, "Adminning qori joyida (900 kg + chana mukofoti)")
    g = await db.snowman(GROUP)
    check(g["kg"] >= 500 + 9, "Admin guruhga qo'shgan qor ham guruh qor odamida qoldi")
    print("\n3) Sozlama")
    os.environ["HIDE_FROM_TOP"] = ""
    check(app.hidden_ids() == set(), "HIDE_FROM_TOP= bo'sh — hech kim yashirilmaydi")
    os.environ["HIDE_FROM_TOP"] = "11, 12"
    check(app.hidden_ids() == {11, 12}, "HIDE_FROM_TOP bilan boshqalarni ham yashirish mumkin")
    await db.close()
    print(f"\nNATIJA: {passed} ta tekshiruv o'tdi, {failed} ta xato")
    os._exit(1 if failed else 0)


asyncio.run(main())
