"""Qor odam o'yinining qoidalari: bosqichlar, qor miqdori, erish.

Bu faylda Telegram ham, ma'lumotlar bazasi ham yo'q, shuning uchun uni alohida sinash oson.
"""
import os
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, date

# O'zbekistonda yozgi vaqt yo'q, shuning uchun doimiy UTC+5
TZ = timezone(timedelta(hours=5))

# (kg chegarasi, nomi)
STAGES = [
    (0, "Qor boʻlagi"),
    (30, "Kichkina qor odam"),
    (100, "Qor odam"),
    (250, "Katta qor odam"),
    (500, "Qor qalʼasi"),
    (1000, "Qor saroyi"),
]

REFERRAL_BONUS = 20      # do'st taklif qilgan odamga
WELCOME_BONUS = 10       # taklif orqali kelgan yangi o'yinchiga
MELT_PERCENT = 0.10      # bir kun hech kim qo'shmasa, 10% eriydi
MELT_MIN = 5             # lekin kamida 5 kg
MAX_STREAK_BONUS = 5
QUIZ_SIZES = (5, 10, 15)
QUIZ_SIZE = 5            # standart
QUIZ_REWARD_SCORE = 4    # 5 talikda kamida 4 ta (har qanday o'lchamda 80%)
DONATE_AMOUNTS = (5, 10, 25, 50, 100, 250, 500)   # ⭐ tugmalari
DONATE_MIN, DONATE_MAX = 5, 10000

# yangi yil: kunlik sovg'a qutisi (butun dekabr, 31-dekabr ham kiradi) va bezaklar (14-yanvargacha)
NEWYEAR_DECOR_LAST_JAN_DAY = 14


def gift_season(day: date) -> bool:
    return day.month == 12


FIREWORKS_SECONDS = 3600        # 31-dekabr 23:59 dan 1-yanvar 00:59 gacha


def fireworks_info(now: datetime | None = None):
    """Bayram mushakbozligi: {"startsIn", "endsIn"} soniyalarda yoki None (bir sutkadan ko'p qolgan / tugagan)."""
    now = (now or datetime.now(TZ)).astimezone(TZ)
    year = now.year - 1 if now.month == 1 else now.year
    s = (datetime(year, 12, 31, 23, 59, tzinfo=TZ) - now).total_seconds()
    if s > 86400 or s + FIREWORKS_SECONDS <= 0:
        return None
    return {"startsIn": max(0, round(s)), "endsIn": round(s + FIREWORKS_SECONDS)}


def newyear_info(day: date):
    """Mini App bezaklari uchun: None — mavsum emas; aks holda Yangi yilgacha qolgan kunlar (0 — bayram kunlari)."""
    if day.month == 12:
        return (date(day.year + 1, 1, 1) - day).days
    if day.month == 1 and day.day <= NEWYEAR_DECOR_LAST_JAN_DAY:
        return 0
    return None


def roll_gift(rng=random):
    """Sovg'a: ko'pincha 5–15 kg, ba'zan 20–30 kg, ba'zan +1 qo'shimcha qor imkoniyati."""
    r = rng.random()
    if r < .15:
        return "chance", 1
    if r < .40:
        return "big", rng.randint(20, 30)
    return "kg", rng.randint(5, 15)


# chana poygasi
SLED_DAILY_PLAYS = 10       # kuniga nechta poyga o'ynash mumkin
SLED_DAILY_REWARDS = 3      # ulardan nechtasi kg beradi (birinchi 3 tasi)
SLED_MAX_KG = 10            # bitta poygadan eng ko'pi
SLED_MAX_SPEED = 30         # m/s — undan tez yurib bo'lmaydi (yolg'on natijaga qarshi)
SLED_MIN_GAP = 3            # qor parchalari orasidagi eng kam masofa (m)


def sled_kg(score: int, snow: int) -> int:
    """Poyga mukofoti: har 4 qor parchasi = 1 kg, har 400 m = +1 kg; kamida 1, ko'pi bilan SLED_MAX_KG (50 m dan kam — 0)."""
    if score < 50:
        return 0
    return max(1, min(SLED_MAX_KG, snow // 4 + score // 400))
IG_BONUS = 50             # Instagram sahifasiga obuna bo'lganlarga (bir marta)
IG_URL = "https://www.instagram.com/qorodam_ai"
STORY_BONUS = 30          # storyga qo'ygan odamga (haftada 1 marta)
STORY_JOIN_BONUS = 20     # storydagi havoladan kirgan yangi odamga
STORY_FIRST_BONUS = 50    # storydan birinchi bo'lib kirgan odamga
STORY_PERIOD_DAYS = 7     # story bonusi necha kunda bir marta
STORY_PROOF_WAIT = 3600   # «skrinshot yuboring» deganidan keyin necha soniya kutiladi
# O'yin yopiq: bot va Mini App faqat «rahmat, 2027-dekabrda ko'rishamiz» deydi, kg va reyting muzlatilgan.
# Qayta ochish: Render'da GAME_CLOSED=0
CLOSED = os.environ.get("GAME_CLOSED", "1") != "0"
# O'yin 2027-yil 1-yanvarda tugadi: «qor qo'shing» eslatmasi va «qor eridi» xabari yuborilmaydi. Qaytarish: True
SNOW_MESSAGES = False
COOLDOWN = 2 * 3600      # qor qo'shish orasidagi vaqt (soniya)
QUIET_START, QUIET_END = 23, 8   # bu soatlarda eslatma yuborilmaydi (Toshkent vaqti)


def quiz_reward_needed(size: int) -> int:
    """Sovg'a uchun kerakli to'g'ri javoblar: 5→4, 10→8, 15→12."""
    return -(-size * 4 // 5)


def cooldown_left(last_ts, now: float) -> int:
    if not last_ts:
        return 0
    return max(0, int(last_ts + COOLDOWN - now))


def is_quiet(now: datetime | None = None) -> bool:
    h = (now or datetime.now(TZ)).astimezone(TZ).hour
    return h >= QUIET_START or h < QUIET_END


def today(now: datetime | None = None) -> date:
    return (now or datetime.now(TZ)).astimezone(TZ).date()


def seconds_to_midnight(now: datetime | None = None) -> int:
    now = (now or datetime.now(TZ)).astimezone(TZ)
    tomorrow = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), TZ)
    return int((tomorrow - now).total_seconds())


def human_wait(seconds: int) -> str:
    h, m = seconds // 3600, (seconds % 3600) // 60
    if h:
        return f"{h} soat {m} daqiqa"
    return f"{max(m, 1)} daqiqa"


def stage_index(kg: int) -> int:
    idx = 0
    for i, (limit, _) in enumerate(STAGES):
        if kg >= limit:
            idx = i
    return idx


def stage_name(kg: int) -> str:
    return STAGES[stage_index(kg)][1]


def next_stage(kg: int):
    """(keyingi bosqich nomi, yana necha kg kerak) yoki oxirgi bosqichda None."""
    i = stage_index(kg)
    if i + 1 >= len(STAGES):
        return None
    limit, name = STAGES[i + 1]
    return name, limit - kg


def stage_progress(kg: int) -> float:
    i = stage_index(kg)
    if i + 1 >= len(STAGES):
        return 1.0
    lo, hi = STAGES[i][0], STAGES[i + 1][0]
    return (kg - lo) / (hi - lo)


@dataclass
class Roll:
    base: int
    streak_bonus: int
    kind: str          # "oddiy", "oltin", "sovga"
    total: int


def roll_snow(streak: int, rng: random.Random | None = None) -> Roll:
    """Bir marta qor qo'shganda qancha qor tushishini aniqlaydi.

    streak — ketma-ket necha kun qo'shgani (bugungisi bilan birga).
    """
    rng = rng or random
    base = rng.randint(3, 10)
    r = rng.random()
    kind = "oddiy"
    if r < 0.03:
        kind = "sovga"     # Qorbobo sovg'asi
        base += 25
    elif r < 0.13:
        kind = "oltin"     # oltin qor — ikki baravar
        base *= 2
    streak_bonus = min(max(streak - 1, 0), MAX_STREAK_BONUS)
    return Roll(base, streak_bonus, kind, base + streak_bonus)


def melt_amount(kg: int) -> int:
    if kg <= 0:
        return 0
    return min(kg, max(MELT_MIN, round(kg * MELT_PERCENT)))
