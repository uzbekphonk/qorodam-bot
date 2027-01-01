"""Oʻzbekcha matnlar (asosiy til). Ruscha/inglizchada yoʻq narsa shu yerdan olinadi."""
import html

import game


def esc(s: str) -> str:
    return html.escape(s or "", quote=False)


LANG_NAME = "🇺🇿 Oʻzbekcha"
STAGE_NAMES = [name for _, name in game.STAGES]


def stage_name(kg: int) -> str:
    return STAGE_NAMES[game.stage_index(kg)]


def next_stage(kg: int):
    i = game.stage_index(kg) + 1
    if i >= len(game.STAGES):
        return None
    return STAGE_NAMES[i], game.STAGES[i][0] - kg


PRIVATE_SUFFIX = "ning qor odami"


def private_title(name: str) -> str:
    return f"{name}{PRIVATE_SUFFIX}"


def card_caption(title: str, kg: int, today_count: int, is_group: bool, miniapp: bool = False) -> str:
    nxt = next_stage(kg)
    lines = [f"⛄ <b>{esc(title)}</b>", f"❄️ <b>{kg} kg</b> · {stage_name(kg)}"]
    if nxt:
        lines.append(f"🎯 Keyingi bosqich — <b>{nxt[0]}</b>: yana {nxt[1]} kg")
    else:
        lines.append("👑 Eng yuqori bosqichga yetdingiz!")
    lines.append("")
    if miniapp:
        if is_group:
            lines.append(f"👥 Bugun qor qo'shganlar: <b>{today_count}</b> kishi")
        lines.append("👇 «⛄ Oʻynash» tugmasini bosing va har 2 soatda qor qoʻshing!")
        return "\n".join(lines)
    if is_group:
        lines.append(f"👥 Bugun qor qo'shganlar: <b>{today_count}</b> kishi")
        lines.append("Har bir a'zo har 2 soatda qor qo'sha oladi. Birga yasang!")
    else:
        lines.append("Har 2 soatda qor qo'shing. Bir kun o'tkazib yuborsangiz, qor odam eriydi ☀️")
    return "\n".join(lines)


RULES = (
    "❓ <b>Qanday o'ynaladi?</b>\n\n"
    "❄️ Har <b>2 soatda</b> «Qor qo'shish» tugmasini bosing — 3 dan 10 kg gacha qor tushadi.\n"
    "✨ 10% ehtimol bilan <b>oltin qor</b> tushadi — ikki baravar ko'p!\n"
    "🎁 3% ehtimol bilan <b>Qorbobo sovg'asi</b>: +25 kg.\n"
    "🔥 Har kuni ketma-ket o'ynasangiz, kunning birinchi qoriga +1 kg bonus (5 kg gacha).\n"
    "☀️ Bir kun davomida hech kim qor qo'shmasa, qor odam 10% eriydi.\n\n"
    "🏔 <b>Bosqichlar:</b>\n"
    + "\n".join(f"• {name} — {limit} kg" for (limit, _), name in zip(game.STAGES, STAGE_NAMES)) +
    "\n\n👥 <b>Guruhda</b> hamma bitta qor odamni birga yasaydi.\n"
    "👤 <b>Shaxsiy chatda</b> o'z qor odamingiz bo'ladi.\n"
    f"🤝 Do'st taklif qilsangiz, +{game.REFERRAL_BONUS} kg va 1 ta qo'shimcha qor qo'shish imkoniyati olasiz.\n"
    "🧠 O'zingiz haqingizda 5, 10 yoki 15 savollik viktorina tuzing. Do'stingiz 80% ini topsa (4/5, 8/10, 12/15), "
    "unga 1 ta qo'shimcha imkoniyat beriladi.\n"
    "🛷 <b>Chana poygasi</b>: Mini App'da chanada tepalikdan tushing, qor yigʻing. Kuniga 10 ta poyga, birinchi 3 tasi qor odamingizga kg beradi."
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
    return f"🎉 <b>{esc(name)}</b> yangi bosqichga chiqdi: <b>{stage_name(kg)}</b>!"


def already_added(wait: str) -> str:
    return f"Qor qo'shdingiz ✅\nKeyingisi {wait}dan keyin."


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
        from texts import snow_title
        lines.append(f"{mark} {icon} {esc(snow_title(r['title'], bool(r['is_group'])))} — <b>{r['kg']} kg</b>")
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
    return f"{kind} <b>+{r.total} kg</b>\nQor odamingiz: <b>{res['after']} kg</b> · {stage_name(res['after'])}{left}"


NO_CHANCES = "Qo'shimcha imkoniyat qolmagan. Do'st taklif qiling yoki do'stingiz viktorinasida 4/5 toping! 🧠"


def quiz_result_notice(name: str, score: int, total: int) -> str:
    if score == total:
        mood = "Sizni juda yaxshi biladi! 🏆"
    elif score >= game.quiz_reward_needed(total):
        mood = "Yaxshi biladi! 👏"
    elif score * 5 >= total * 2:
        mood = "Unchalik emas 🤔"
    else:
        mood = "Umuman bilmas ekan 😅"
    return f"🧠 <b>{esc(name)}</b> viktorinangizga javob berdi: <b>{score}/{total}</b>\n{mood}"


def welcome_group() -> str:
    return ("Salom! ⛄ Endi bu guruhda hamma birga <b>qor odam</b> yasaydi.\n"
            "Har bir a'zo kuniga 1 marta «Qor qo'shish» tugmasini bossin. Kim eng ko'p qo'shsa — reytingda birinchi!")


SHARE_TEXT = "Men Telegramda qor odam yasayapman ⛄ Qo'shil, birga kattalashtiramiz!"


def quiz_invite(owner: str, size: int = 5) -> str:
    return (f"🧠 <b>{esc(owner)}</b> sizga viktorina yubordi: <b>«Meni qanchalik bilasan?»</b>\n\n"
            f"{size} ta savol. Kamida {game.quiz_reward_needed(size)} tasini topsangiz, sovg'a: 🎁 +1 qor qo'shish imkoniyati!\n\n"
            "👇 Boshlash uchun tugmani bosing")


def reminder(items: list) -> str:
    """items: [(sarlavha, guruhmi)] — vaqti kelgan qor odamlar."""
    if len(items) == 1:
        title, grp = items[0]
        where = f"«{esc(title)}» guruhida" if grp else "Qor odamingizga"
        return f"⏰ Qor qo'shish vaqti keldi!\n❄️ {where} yana qor qo'shing — qor odam o'ssin! ⛄"
    lines = "\n".join(f"• {'👥 ' + esc(t) if g else '👤 Shaxsiy qor odam'}" for t, g in items)
    return f"⏰ Qor qo'shish vaqti keldi!\n\n{lines}"


NOTIFY_OFF = "🔕 Eslatmalar o'chirildi. Qayta yoqish uchun /eslatma yozing."
NOTIFY_PAUSED = "🔕 Oʻyin tugadi, qor qoʻshish eslatmalari endi yuborilmaydi."
NOTIFY_ON = "🔔 Eslatmalar yoqildi. Qor qo'shish vaqti kelganda xabar beraman!"


# ---------- admin statistikasi ----------
def _pct(a: int, b: int) -> str:
    return f"{round(a * 100 / b)}%" if b else "0%"


def _bar(n: int, mx: int, width: int = 10) -> str:
    if mx <= 0:
        return "▫️"
    k = round(n * width / mx)
    return "▇" * k if k else "▏"


def admin_stats(st: dict, now: str) -> str:
    ev = st["events"]

    def e(kind):
        return ev.get(kind, (0, 0))

    u = st["users"]
    lines = [
        "📊 <b>Statistika</b>",
        f"🕒 {now}",
        "",
        "👤 <b>Foydalanuvchilar</b>",
        f"• Jami: <b>{u}</b>",
        f"• Botni ishlatayotganlar: <b>{st['alive']}</b> ({_pct(st['alive'], u)})",
        f"• Botni bloklaganlar: <b>{st['blocked']}</b> ({_pct(st['blocked'], u)})",
        "",
        "🟢 <b>Faollik</b>",
        f"• Bugun kirganlar: <b>{st['seen_today']}</b>",
        f"• 7 kunda kirganlar: <b>{st['seen_7']}</b>",
        f"• 30 kunda kirganlar: <b>{st['seen_30']}</b>",
        f"• Bugun qor qo'shganlar: <b>{st['players_today']}</b>",
        f"• 7 kunda qor qo'shganlar: <b>{st['players_7']}</b>",
        f"• Eslatmani o'chirganlar: <b>{st['notify_off']}</b>",
        "",
        "📥 <b>Kirdi / chiqdi</b> (bugun · 7 kun)",
        f"• Yangi foydalanuvchi: <b>+{st['new_today']}</b> · <b>+{st['new_7']}</b>  (30 kun: +{st['new_30']})",
        f"• Botni bloklagan: <b>−{e('user_block')[0]}</b> · <b>−{e('user_block')[1]}</b>",
        f"• Qaytib kelgan: <b>+{e('user_return')[0]}</b> · <b>+{e('user_return')[1]}</b>",
        f"• Guruhga qo'shildi: <b>+{e('group_add')[0]}</b> · <b>+{e('group_add')[1]}</b>",
        f"• Guruhdan chiqarildi: <b>−{e('group_remove')[0]}</b> · <b>−{e('group_remove')[1]}</b>",
        "",
        "👥 <b>Guruhlar</b>",
        f"• Jami: <b>{st['groups']}</b>, faol: <b>{st['groups_active']}</b>, chiqarilgan: <b>{st['groups'] - st['groups_active']}</b>",
        "",
        "❄️ <b>Qor</b>",
        f"• Bugun: <b>{st['adds_today']}</b> marta, <b>{st['kg_today']} kg</b>",
        f"• Jami qo'shilgan: <b>{st['adds_total']}</b> marta, <b>{st['kg_added_all']} kg</b>",
        f"• Hozir barcha qor odamlarda: <b>{st['kg_now']} kg</b>",
    ]
    if st["biggest"]:
        b = st["biggest"]
        lines.append(f"• Eng kattasi: {'👥' if b['is_group'] else '👤'} {esc(b['title'])} — <b>{b['kg']} kg</b>")
    lines += ["", "🤝 <b>Takliflar</b>", f"• Taklif orqali kelganlar: <b>{st['referrals']}</b>"]
    if st["top_referrer"]:
        r = st["top_referrer"]
        lines.append(f"• Eng ko'p taklif qilgan: {esc(r['first_name'] or 'Oʻyinchi')} — <b>{r['c']}</b> kishi")
    lines += ["", "📲 <b>Story</b>",
              f"• 7 kunda bonus olganlar: <b>{st['story_rewards_7']}</b> (havola orqali avtomatik: {st['story_link_7']})",
              f"• Tekshiruv kutayotgan skrinshotlar: <b>{st['story_pending']}</b>",
              f"• Storydan kelganlar: 7 kunda <b>{st['story_joins_7']}</b>, jami <b>{st['story_joins_all']}</b>"]
    lines += ["", "⭐ <b>Donatlar</b>",
              f"• Jami: <b>{st['don_stars']} ⭐</b> ({st['don_count']} ta, {st['don_users']} kishi)",
              f"• 7 kunda: <b>{st['don_stars_7']} ⭐</b>",
              f"📸 Instagram bonusini olganlar: <b>{st['ig_bonus']}</b>"]
    lines += ["", f"🎁 Bugun sovgʻa qutisini ochganlar: <b>{st.get('gifts_today', 0)}</b>"]
    lines += ["", "🛷 <b>Chana poygasi</b>",
              f"• Bugun: <b>{st['sled_today']}</b> poyga · 7 kunda oʻynaganlar: <b>{st['sled_players_7']}</b>",
              "", "🌐 <b>Tillar</b>",
              f"• 🇺🇿 {st['lang_uz']} · 🇷🇺 {st['lang_ru']} · 🇬🇧 {st['lang_en']} · tanlamagan: {st['users'] - st['lang_uz'] - st['lang_ru'] - st['lang_en']}"]
    lines += ["", "🧠 <b>Viktorina</b>", f"• Tuzilgan: <b>{st['quizzes']}</b> · yechilgan: <b>{st['attempts']}</b>",
              "", f"👮 Reytingdan yozish ruxsati berilganlar: <b>{st['staff']}</b>"]
    lines += ["", "🏔 <b>Bosqichlar</b> (faol qor odamlar)"]
    for (limit, name), n in zip(game.STAGES, st["stages"]):
        lines.append(f"• {name}: <b>{n}</b>")
    mx = max([d["new"] for d in st["days"]] + [d["players"] for d in st["days"]] + [0])
    lines += ["", "📅 <b>Oxirgi 7 kun</b> (yangi / qor qo'shgan)"]
    for d in st["days"]:
        lines.append(f"<code>{d['day'][5:]}</code> {_bar(d['players'], mx)} +{d['new']} / {d['players']}")
    return "\n".join(lines)


# ---------- ruxsatlar (reytingdan o'yinchilarga yozish) ----------
def _who(r) -> str:
    name = esc(r["first_name"] or "Oʻyinchi")
    tag = f" @{esc(r['username'])}" if r["username"] else ""
    return f'<a href="tg://user?id={r["user_id"]}">{name}</a>{tag} · <code>{r["user_id"]}</code>'


def staff_list(rows) -> str:
    lines = ["👥 <b>Ruxsat berilganlar</b>",
             "Ular Mini App reytingida o'yinchini bosib, uning lichkasiga o'ta oladi.", ""]
    if rows:
        lines += [f"{i}. {_who(r)}" for i, r in enumerate(rows, 1)]
    else:
        lines.append("Hozircha hech kim yo'q.")
    lines += ["", "➕ Qo'shish: <code>/ruxsat @username</code> yoki <code>/ruxsat 123456789</code>",
              "➖ Olib tashlash: pastdagi tugma yoki <code>/ruxsat_ol @username</code>",
              "", "<i>Admin (.env dagi ADMIN_IDS) ga ruxsat doim bor.</i>"]
    return "\n".join(lines)


STAFF_NOT_FOUND = ("Bunday foydalanuvchi topilmadi 🤷\n"
                   "U avval botga /start bosgan bo'lishi kerak. @username yoki Telegram ID ni yozing.")


def staff_added(r) -> str:
    return f"✅ {_who(r)} ga ruxsat berildi."


def staff_removed(r) -> str:
    return f"➖ {_who(r)} dan ruxsat olib tashlandi."


STAFF_GRANTED_NOTICE = ("🔑 Sizga ruxsat berildi: endi Mini App reytingida o'yinchi ustiga bossangiz, "
                        "uning lichkasiga o'tasiz.")


def contact_card(r) -> str:
    name = esc(r["first_name"] or "Oʻyinchi")
    lines = [f"✉️ <b>{name}</b> bilan bog'lanish", "",
             f'👉 <a href="tg://user?id={r["user_id"]}">Profilni ochish</a>']
    if r["username"]:
        lines.append(f"👉 @{esc(r['username'])}")
    lines += [f"🆔 <code>{r['user_id']}</code>", "",
              "<i>Username'i yo'q va profilini yashirgan odamning havolasi ochilmasligi mumkin.</i>"]
    return "\n".join(lines)


# ---------- story bonuslari ----------
def _ddmm(d) -> str:
    return d.strftime("%d.%m")


def story_caption(link: str) -> str:
    """Storyga yoziladigan matn (Premium bo'lmaganlarda 200 belgigacha)."""
    return (f"⛄ Qor odam yasaymiz! Havola orqali kir: +{game.STORY_JOIN_BONUS} kg, "
            f"birinchi kirganga +{game.STORY_FIRST_BONUS} kg 🎁\n{link}")


def story_intro(link: str, next_day, joined: int, pending: bool) -> str:
    lines = [f"📲 <b>Storyga qo'ying va +{game.STORY_BONUS} kg oling!</b>", "",
             "1️⃣ Shu rasmni saqlab, Telegram storyingizga qo'ying.",
             "2️⃣ Storyga o'z havolangizni qo'shing (matn yoki «havola» stikeri orqali):",
             f"<code>{esc(link)}</code>", "",
             "🎁 <b>Bonuslar:</b>",
             f"• Havolangizdan birinchi odam kirishi bilan sizga <b>+{game.STORY_BONUS} kg</b> (avtomatik)",
             f"• Storydan kirgan har bir yangi odamga <b>+{game.STORY_JOIN_BONUS} kg</b>, "
             f"birinchisiga <b>+{game.STORY_FIRST_BONUS} kg</b>",
             f"• Har bir kirgan odam uchun sizga odatdagi taklif bonusi (+{game.REFERRAL_BONUS} kg)",
             "",
             "Hech kim kirmadimi? Storyingiz skrinshotini yuboring, admin tekshirib bonusni beradi.",
             f"<i>Story bonusi {game.STORY_PERIOD_DAYS} kunda bir marta beriladi.</i>"]
    if joined:
        lines.append(f"\n👥 Storyingizdan kirganlar: <b>{joined}</b> kishi")
    if next_day:
        lines.append(f"\n✅ Bu haftalik bonusni oldingiz. Keyingisi: <b>{_ddmm(next_day)}</b> dan.")
    elif pending:
        lines.append("\n⏳ Skrinshotingiz admin tekshiruvida.")
    return "\n".join(lines)


STORY_SEND_PROOF = ("📸 Storyingiz <b>skrinshotini</b> shu chatga rasm qilib yuboring.\n"
                    "Skrinshotda story va undagi havola ko'rinib tursin. 1 soat ichida kutaman.")
STORY_PROOF_RECEIVED = "✅ Skrinshot qabul qilindi! Admin tekshirgach, bonus haqida xabar beraman."
STORY_ALREADY_PENDING = "⏳ Oldingi skrinshotingiz hali tekshirilmoqda. Biroz kuting."


def story_wait(next_day) -> str:
    return (f"✅ Bu haftalik story bonusini oldingiz.\n"
            f"Keyingisini <b>{_ddmm(next_day)}</b> dan olishingiz mumkin. Storyni qo'yishda davom eting — "
            f"storydan kirganlar baribir bonus oladi!")


def story_review_caption(r, sub_id: int) -> str:
    name = esc(r["first_name"] or "Oʻyinchi") if r else "Oʻyinchi"
    tag = f" @{esc(r['username'])}" if r and r["username"] else ""
    uid = r["user_id"] if r else "?"
    return (f"📲 <b>Story tekshiruvi #{sub_id}</b>\n"
            f'👤 <a href="tg://user?id={uid}">{name}</a>{tag} · <code>{uid}</code>\n\n'
            f"Storyda bot havolasi ko'rinyaptimi? ✅ bosilsa, unga +{game.STORY_BONUS} kg beriladi.")


def story_approved(kg: int) -> str:
    return (f"🎉 Storyingiz tasdiqlandi! Sizga <b>+{game.STORY_BONUS} kg</b> qor.\n"
            f"Qor odamingiz: <b>{kg} kg</b>. Rahmat! ⛄")


STORY_REJECTED = ("😕 Skrinshot tasdiqlanmadi: storyda bot havolasi ko'rinmadi.\n"
                  "Havolani qo'shib, yangi skrinshot yuboring — «📲 Storyga qo'yish» tugmasi orqali.")


def story_join_welcome(bonus: int, first: bool, owner: str) -> str:
    if first:
        return (f"🥇 Siz <b>{esc(owner)}</b> storysidan kirgan <b>birinchi</b> odamsiz! "
                f"Sizga <b>+{bonus} kg</b> sovg'a qor 🎁")
    return f"🎁 <b>{esc(owner)}</b> storysidan kirganingiz uchun sizga <b>+{bonus} kg</b> sovg'a qor!"


def story_owner_reward(kg: int) -> str:
    return (f"📲 Storyingiz ishladi — havolangizdan odam kirdi! Sizga story bonusi "
            f"<b>+{game.STORY_BONUS} kg</b>. Hozir: <b>{kg} kg</b>")


# ---------- Telegram Stars donat ----------
DONATE = ("⭐ <b>Qor odamni qoʻllab-quvvatlang!</b>\n\n"
          "Oʻyin bepul va shunday qoladi. Donatlaringiz serverlar va yangi oʻyinlar uchun sarflanadi.\n\n"
          "🎁 Rahmat sovgʻasi: har <b>1 ⭐ = +1 kg</b> qor odamingizga.\n\n"
          f"Summani tanlang yoki «✍️ Boshqa summa» ni bosib oʻzingiz yozing (kamida {game.DONATE_MIN} ⭐).")
DONATE_TITLE = "Qor odamga donat"
PAYSUPPORT = ("💬 <b>Toʻlovlar boʻyicha yordam</b>\n\n"
              "Donat Telegram Stars orqali qabul qilinadi. Muammo boʻlsa yoki pulni qaytarish kerak boʻlsa, "
              "shu yerga yozing — admin javob beradi. Toʻlov chekidagi ID ni ham qoʻshib yuboring.")


def donate_desc(stars: int) -> str:
    return f"{stars} ⭐ donat — rahmat! Sovgʻa: qor odamingizga +{stars} kg ❄️"


def donate_thanks(name: str, stars: int, kg) -> str:
    tail = f" Endi u <b>{kg} kg</b> ⛄" if kg else ""
    return (f"💛 <b>Katta rahmat, {esc(name)}!</b>\n\n"
            f"Siz <b>{stars} ⭐</b> donat qildingiz. Rahmat sovgʻasi: qor odamingizga <b>+{stars} kg</b> qoʻshildi.{tail}")


def donate_admin(user, stars: int, charge_id: str) -> str:
    tag = f" @{esc(user.username)}" if user.username else ""
    return (f"⭐ <b>Yangi donat: {stars} ⭐</b>\n"
            f'<a href="tg://user?id={user.id}">{esc(user.first_name or "Oʻyinchi")}</a>{tag} · <code>{user.id}</code>\n'
            f"Chek: <code>{charge_id}</code>\nQaytarish: <code>/refund {user.id} {charge_id}</code>")


def donate_label(stars: int) -> str:
    return f"{stars} ⭐ donat"


DONATE_ASK = (f"✍️ Necha ⭐ donat qilmoqchisiz? Raqamni yozing ({game.DONATE_MIN} dan {game.DONATE_MAX} gacha).\n"
              "Masalan: <code>77</code>")


def donate_bad_amount() -> str:
    return f"Summani {game.DONATE_MIN} dan {game.DONATE_MAX} gacha ⭐ qilib yozing. Masalan: <code>77</code>"


DONATE_GROUP = "⭐ Donat qilish uchun botga shaxsiyda yozing: /donat"
PRECHECKOUT_ERR = "Bu toʻlov eskirgan. /donat ni qayta bosing."

# ---------- tugmalar ----------
BTN_PLAY = "⛄ Oʻynash"
BTN_STORY = f"📲 Storyga qoʻyish · +{game.STORY_BONUS} kg"
BTN_STORY_SHORT = "📲 Storyga qoʻyish"
BTN_PROOF = "📸 Skrinshot yuborish"
BTN_ADD_GROUP = "➕ Guruhga qoʻshish"
BTN_DONATE = "⭐ Donat qilish"
BTN_DONATE_CUSTOM = "✍️ Boshqa summa"
BTN_ADD = "❄️ Qor qoʻshish"
BTN_TOP = "🏆 Reyting"
BTN_RULES = "❓ Qoidalar"
BTN_PERSONAL = "👤 Shaxsiy qor odam"
BTN_INVITE = "🤝 Doʻst taklif qilish"
BTN_BACK = "⬅️ Orqaga"
BTN_SHARE = "📤 Doʻstlarga yuborish"
BTN_SHOW_SNOWMAN = "⛄ Qor odamni koʻrsatish"
BTN_SEE_SNOWMAN = "⛄ Qor odamni koʻrish"
BTN_SEE_MINE = "⛄ Qor odamimni koʻrish"
BTN_QUIZ_RESULTS = "🧠 Natijalarni koʻrish"
BTN_QUIZ_START = "🧠 Viktorinani boshlash"
BTN_NOTIFY_OFF = "🔕 Eslatmani oʻchirish"
BTN_IG_FOLLOW = "📸 Instagram'ga obuna boʻlish"
BTN_IG_CLAIM = f"🎁 Obuna boʻldim · +{game.IG_BONUS} kg olish"
BTN_SLED = "🛷 Chana poygasi"
BTN_LANG = "🌐 Til / Язык / Language"

# ---------- turli xabarlar ----------
GROUP_DEFAULT = "Guruh"
PLAYER = "Oʻyinchi"
FRIEND = "doʻstim"
OWNER_FALLBACK = "Doʻstingiz"
WELCOME_GIFT = f"🎁 Doʻstingiz taklifi uchun sizga +{game.WELCOME_BONUS} kg sovgʻa qor!"
QUIZ_NOT_FOUND = "😕 Bu viktorina topilmadi."
QUIZ_ONLY_APP = "Viktorina faqat Mini App'da ishlaydi."
QUIZ_OWN = "🧠 Bu sizning viktorinangiz. Kim sizni qanchalik bilishini Mini App'da koʻring!"
IG_TEXT = (f"📸 Instagram sahifamizga obuna boʻling va <b>+{game.IG_BONUS} kg</b> bonus oling!\n\n"
           "1️⃣ Pastdagi tugma orqali sahifani oching va obuna boʻling\n"
           "2️⃣ Qaytib «Obuna boʻldim» tugmasini bosing")
IG_ALREADY = "Bu bonusni allaqachon olgansiz 🙂"
NEED_START = "Avval botda /start bosing."
IG_TOAST = f"🎉 +{game.IG_BONUS} kg qoʻshildi!"


def ig_thanks(kg: int) -> str:
    return (f"🎉 Instagram'ga obuna boʻlganingiz uchun rahmat!\n"
            f"Qor odamingizga <b>+{game.IG_BONUS} kg</b> qoʻshildi. Endi u <b>{kg} kg</b> ⛄")


def added_by(name: str) -> str:
    return f"\n👏 {esc(name)} qoʻshgan qor bilan!"


def my_id(uid: int) -> str:
    return f"🆔 Sizning Telegram ID: <code>{uid}</code>"


LANG_PICK = "🌐 Tilni tanlang\nВыберите язык\nChoose your language"
LANG_SET = "✅ Til: Oʻzbekcha. Oʻyinni boshlaymiz! ⛄"

# ---------- karta rasmi ----------
def card_next(name: str, need: int) -> str:
    return f"{name}: yana {need} kg"


CARD_MAX = "Eng yuqori bosqich!"


def card_today(n: int) -> str:
    return f"Bugun: {n} kishi"


CARD_MELTING = "Erimoqda!"
# story rasmi: sarlavha 1, 2, izoh, birinchi, storydan, chaqiriq, havola
STORY_IMG = ("Qor odam", "yasaymiz!", "Telegram'dagi qishki oʻyin", "birinchi kirganga!",
             "storydan kirganlarga", "Doʻstlar bilan birga qor odamni kattalashtir", "Havolani bos va oʻyna")

# ---------- chana poygasi ----------
def sled_reward(kg: int, left: int, total: int) -> str:
    tail = f" Bugun yana {left} ta mukofotli poyga qoldi." if left else " Bugungi mukofotli poygalar tugadi — ertaga yana!"
    return f"🛷 Chana poygasi: qor odamingizga <b>+{kg} kg</b>! Hozir: <b>{total} kg</b>.{tail}"


# buyruqlar menyusi
COMMANDS_PRIVATE = [("start", "Oʻyinni boshlash"), ("qor", "Qor qoʻshish"), ("reyting", "Reyting"),
                    ("yordam", "Qoidalar"),
                    ("story", f"Storyga qoʻyib +{game.STORY_BONUS} kg olish"),
                    ("donat", "⭐ Stars bilan qoʻllab-quvvatlash"), ("til", "🌐 Tilni oʻzgartirish"),
                    ("paysupport", "Toʻlovlar boʻyicha yordam")]
COMMANDS_GROUP = [("qorodam", "Guruh qor odamini koʻrsatish"), ("qor", "Qor qoʻshish"),
                  ("reyting", "Eng faol qorchilar"), ("yordam", "Qoidalar")]


def human_wait(seconds: int) -> str:
    return game.human_wait(seconds)


# bot haqida: /start dan oldin ko'rinadigan "Bu bot nima qila oladi?" (512 belgigacha) va profildagi qisqa tavsif (120)
BOT_DESCRIPTION = """❄️ Qor odam oʻyiniga xush kelibsiz!

Doʻstlaringiz bilan bitta qor odam yasang.

🧤 Qanday oʻynaladi:
• Har 2 soatda «Qor qoʻshish» tugmasini bosing
• Qor odam oʻsib, yangi bosqichga oʻtadi
• Hech kim qoʻshmasa, qor odam biroz eriydi
• Eng koʻp qor qoʻshgan doʻst «Eng faol qorchi» boʻladi

🎁 Yangi aksessuarlar (shlyapa, sharf, tugma) ochiladi.
🛷 Chana poygasi va 🧠 «Meni qanchalik bilasan?» viktorinasi.

👥 Doʻstlaringizni taklif qiling va bayramgacha eng katta qor odamni yasang!"""
BOT_SHORT = "⛄ Doʻstlar bilan qor odam yasang, chana poygasida uching! Shaxsiy chatda va guruhda oʻynaladi."


# ---------- konkurs: shaxsiy o'rin (postdagi {ME}) ----------
def contest_me(place: int, kg: int, need: int) -> str:
    if place == 1:
        return "🥇 <b>Hozir siz 1-oʻrindasiz!</b> Raqiblar ortingizda — oʻrningizni boy bermang!"
    if place <= 10:
        return f"🔥 <b>Siz hozir {place}-oʻrindasiz.</b> 1-oʻringacha atigi <b>{need} kg</b> qoldi!"
    return f"📍 <b>Siz hozir {place}-oʻrindasiz</b> ({kg} kg). 1-oʻringacha <b>{need} kg</b> — bir kunda koʻp narsa oʻzgaradi!"


CONTEST_NONE = "⛄ <b>Sizda hali qor yoʻq.</b> Hoziroq boshlang — sovgʻa qutisi va chana poygasi tez kg beradi!"


# o'yin yopiq paytdagi xabar
GAME_CLOSED = "⛄ <b>Biz bilan boʻlganingiz uchun rahmat!</b> ❤️\n\nYana 2027-dekabrda koʻrishamiz! ❄️"
GAME_CLOSED_SHORT = "Biz bilan boʻlganingiz uchun rahmat! ❤️\nYana 2027-dekabrda koʻrishamiz! ❄️"
