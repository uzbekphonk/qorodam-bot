"""Bot matnlari. Matnni o'zgartirmoqchi bo'lsangiz, faqat shu faylni tahrirlang."""
import html

import game


def esc(s: str) -> str:
    return html.escape(s or "", quote=False)


def card_caption(title: str, kg: int, today_count: int, is_group: bool, miniapp: bool = False) -> str:
    nxt = game.next_stage(kg)
    lines = [f"⛄ <b>{esc(title)}</b>", f"❄️ <b>{kg} kg</b> · {game.stage_name(kg)}"]
    if nxt:
        lines.append(f"🎯 Keyingi bosqich — <b>{nxt[0]}</b>: yana {nxt[1]} kg")
    else:
        lines.append("👑 Eng yuqori bosqichga yetdingiz!")
    lines.append("")
    if miniapp:
        if is_group:
            lines.append(f"👥 Bugun qor qo'shganlar: <b>{today_count}</b> kishi")
        lines.append("👇 «⛄ Oʻynash» tugmasini bosing va kuniga 1 marta qor qoʻshing!")
        return "\n".join(lines)
    if is_group:
        lines.append(f"👥 Bugun qor qo'shganlar: <b>{today_count}</b> kishi")
        lines.append("Har bir a'zo kuniga 1 marta qor qo'sha oladi. Birga yasang!")
    else:
        lines.append("Kuniga 1 marta qor qo'shing. Bir kun o'tkazib yuborsangiz, qor odam eriydi ☀️")
    return "\n".join(lines)


RULES = (
    "❓ <b>Qanday o'ynaladi?</b>\n\n"
    "❄️ Kuniga 1 marta <b>«Qor qo'shish»</b> tugmasini bosing — 3 dan 10 kg gacha qor tushadi.\n"
    "✨ 10% ehtimol bilan <b>oltin qor</b> tushadi — ikki baravar ko'p!\n"
    "🎁 3% ehtimol bilan <b>Qorbobo sovg'asi</b>: +25 kg.\n"
    "🔥 Har kuni ketma-ket qo'shsangiz, har kunga +1 kg bonus (5 kg gacha).\n"
    "☀️ Bir kun davomida hech kim qor qo'shmasa, qor odam 10% eriydi.\n\n"
    "🏔 <b>Bosqichlar:</b>\n"
    + "\n".join(f"• {name} — {limit} kg" for limit, name in game.STAGES) +
    "\n\n👥 <b>Guruhda</b> hamma bitta qor odamni birga yasaydi.\n"
    "👤 <b>Shaxsiy chatda</b> o'z qor odamingiz bo'ladi.\n"
    f"🤝 Do'st taklif qilsangiz, +{game.REFERRAL_BONUS} kg va 1 ta qo'shimcha qor qo'shish imkoniyati olasiz.\n"
    f"🧠 O'zingiz haqingizda 5 savollik viktorina tuzing. Do'stingiz {game.QUIZ_REWARD_SCORE} yoki 5 tasini topsa, "
    "unga 1 ta qo'shimcha imkoniyat beriladi."
)


def roll_toast(res: dict) -> str:
    roll = res["roll"]
    if roll.kind == "sovga":
        head = f"🎁 Qorbobo sovg'asi! +{roll.total} kg"
    elif roll.kind == "oltin":
        head = f"✨ Oltin qor! +{roll.total} kg"
    else:
        head = f"❄️ +{roll.total} kg qor qo'shildi!"
    if roll.streak_bonus:
        head += f"\n🔥 {res['streak']} kun ketma-ket (+{roll.streak_bonus} kg bonus)"
    return head


def stage_up(name: str, kg: int) -> str:
    return f"🎉 <b>{esc(name)}</b> yangi bosqichga chiqdi: <b>{game.stage_name(kg)}</b>!"


def already_added(wait: str) -> str:
    return f"Bugun qor qo'shdingiz ✅\nKeyingisi {wait}dan keyin. Ertaga qaytib keling!"


def melt_notice(lost: int, kg: int, is_group: bool) -> str:
    who = "Kecha hech kim qor qo'shmadi" if is_group else "Kecha qor qo'shmadingiz"
    return (f"☀️ {who} — qor odam <b>{lost} kg</b> eridi!\n"
            f"Hozir: <b>{kg} kg</b>. Tezroq qor qo'shing ❄️")


def group_top(rows, place: int) -> str:
    if not rows:
        return "🏆 <b>Reyting</b>\n\nHali hech kim qor qo'shmadi. Birinchi bo'ling! ❄️"
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>Eng faol qorchilar</b>\n"]
    for i, r in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        streak = f" 🔥{r['streak']}" if r["streak"] >= 2 else ""
        lines.append(f"{mark} {esc(r['first_name'] or 'Oʻyinchi')} — <b>{r['total']} kg</b>{streak}")
    lines.append(f"\n🌍 Guruhingiz qor odami umumiy reytingda <b>{place}-o'rinda</b>")
    return "\n".join(lines)


def global_top(rows, place: int, my_kg: int) -> str:
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🌍 <b>Eng katta qor odamlar</b>\n"]
    for i, r in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        icon = "👥" if r["is_group"] else "👤"
        lines.append(f"{mark} {icon} {esc(r['title'])} — <b>{r['kg']} kg</b>")
    if not rows:
        lines.append("Hali bo'sh. Birinchi bo'ling!")
    lines.append(f"\n📍 Sizning qor odamingiz: <b>{place}-o'rin</b> ({my_kg} kg)")
    return "\n".join(lines)


def invite(link: str, count: int) -> str:
    return (f"🤝 <b>Do'stlaringizni taklif qiling!</b>\n\n"
            f"Har bir yangi do'st uchun sizga <b>+{game.REFERRAL_BONUS} kg</b> va 1 ta qo'shimcha qor qo'shish, do'stingizga esa "
            f"<b>+{game.WELCOME_BONUS} kg</b> sovg'a qor beriladi.\n\n"
            f"Sizning havolangiz:\n{link}\n\n"
            f"👥 Taklif qilganlaringiz: <b>{count}</b> kishi")


def referral_reward(name: str, kg: int, chances: int) -> str:
    return (f"🎉 <b>{esc(name)}</b> sizning havolangiz orqali o'yinga qo'shildi!\n\n"
            f"🎁 Sovg'angiz: <b>+{game.REFERRAL_BONUS} kg</b> qor va <b>1 ta qo'shimcha qor qo'shish</b> imkoniyati.\n"
            f"❄️ Qor odamingiz: {kg} kg · Imkoniyatlar: {chances} ta\n\n"
            "👇 Tugmani bosing va qorni hoziroq qo'shing!")


def bonus_used(res: dict) -> str:
    r = res["roll"]
    kind = {"sovga": "🎁 Qorbobo sovg'asi!", "oltin": "✨ Oltin qor!"}.get(r.kind, "❄️ Qor qo'shildi!")
    left = f"\nYana {res['left']} ta imkoniyatingiz bor." if res["left"] else ""
    return f"{kind} <b>+{r.total} kg</b>\nQor odamingiz: <b>{res['after']} kg</b> · {game.stage_name(res['after'])}{left}"


NO_CHANCES = "Qo'shimcha imkoniyat qolmagan. Do'st taklif qiling yoki do'stingiz viktorinasida 4/5 toping! 🧠"


def quiz_result_notice(name: str, score: int, total: int) -> str:
    if score == total:
        mood = "Sizni juda yaxshi biladi! 🏆"
    elif score >= game.QUIZ_REWARD_SCORE:
        mood = "Yaxshi biladi! 👏"
    elif score >= 2:
        mood = "Unchalik emas 🤔"
    else:
        mood = "Umuman bilmas ekan 😅"
    return f"🧠 <b>{esc(name)}</b> viktorinangizga javob berdi: <b>{score}/{total}</b>\n{mood}"


def welcome_group() -> str:
    return ("Salom! ⛄ Endi bu guruhda hamma birga <b>qor odam</b> yasaydi.\n"
            "Har bir a'zo kuniga 1 marta «Qor qo'shish» tugmasini bossin. Kim eng ko'p qo'shsa — reytingda birinchi!")


SHARE_TEXT = "Men Telegramda qor odam yasayapman ⛄ Qo'shil, birga kattalashtiramiz!"


def quiz_invite(owner: str) -> str:
    return (f"🧠 <b>{esc(owner)}</b> sizga viktorina yubordi: <b>«Meni qanchalik bilasan?»</b>\n\n"
            f"5 ta savol. Kamida {game.QUIZ_REWARD_SCORE} tasini topsangiz, sovg'a: 🎁 +1 qor qo'shish imkoniyati!\n\n"
            "👇 Boshlash uchun tugmani bosing")
