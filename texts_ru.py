"""Русские тексты. Чего здесь нет — берётся из texts_uz.py."""
import game
from texts_uz import esc, _ddmm  # noqa: F401

LANG_NAME = "🇷🇺 Русский"
STAGE_NAMES = ["Снежный комок", "Маленький снеговик", "Снеговик", "Большой снеговик", "Снежная крепость", "Снежный дворец"]


def stage_name(kg: int) -> str:
    return STAGE_NAMES[game.stage_index(kg)]


def next_stage(kg: int):
    i = game.stage_index(kg) + 1
    if i >= len(game.STAGES):
        return None
    return STAGE_NAMES[i], game.STAGES[i][0] - kg


def private_title(name: str) -> str:
    return f"Снеговик {name}"


def _title(r) -> str:
    from texts import snow_title
    return snow_title(r["title"], bool(r["is_group"]))


def card_caption(title: str, kg: int, today_count: int, is_group: bool, miniapp: bool = False) -> str:
    nxt = next_stage(kg)
    lines = [f"⛄ <b>{esc(title)}</b>", f"❄️ <b>{kg} кг</b> · {stage_name(kg)}"]
    lines.append(f"🎯 Следующий этап — <b>{nxt[0]}</b>: ещё {nxt[1]} кг" if nxt else "👑 Вы достигли высшего этапа!")
    lines.append("")
    if is_group:
        lines.append(f"👥 Сегодня добавили снег: <b>{today_count}</b> чел.")
    if miniapp:
        lines.append("👇 Нажмите «⛄ Играть» и добавляйте снег каждые 2 часа!")
    elif is_group:
        lines.append("Каждый участник может добавлять снег раз в 2 часа. Лепите вместе!")
    else:
        lines.append("Добавляйте снег каждые 2 часа. Пропустите день — снеговик растает ☀️")
    return "\n".join(lines)


RULES = (
    "❓ <b>Как играть?</b>\n\n"
    "❄️ Каждые <b>2 часа</b> нажимайте «Добавить снег» — выпадет от 3 до 10 кг.\n"
    "✨ С шансом 10% выпадает <b>золотой снег</b> — вдвое больше!\n"
    "🎁 С шансом 3% — <b>подарок Деда Мороза</b>: +25 кг.\n"
    "🔥 Играете каждый день подряд — к первому снегу дня +1 кг бонуса (до 5 кг).\n"
    "☀️ Если за день никто не добавит снег, снеговик тает на 10%.\n\n"
    "🏔 <b>Этапы:</b>\n"
    + "\n".join(f"• {name} — {limit} кг" for (limit, _), name in zip(game.STAGES, STAGE_NAMES)) +
    "\n\n👥 <b>В группе</b> все вместе лепят одного снеговика.\n"
    "👤 <b>В личном чате</b> — ваш собственный снеговик.\n"
    f"🤝 За каждого приглашённого друга: +{game.REFERRAL_BONUS} кг и 1 дополнительное добавление снега.\n"
    "🧠 Составьте викторину о себе на 5, 10 или 15 вопросов. Если друг угадает 80% (4/5, 8/10, 12/15), "
    "он получит 1 дополнительное добавление.\n"
    "🛷 <b>Гонка на санках</b>: в Mini App спускайтесь с горы и собирайте снег. 10 заездов в день, первые 3 приносят кг снеговику."
)


def roll_toast(res: dict) -> str:
    roll = res["roll"]
    if roll.kind == "sovga":
        head = f"🎁 Подарок Деда Мороза! +{roll.total} кг"
    elif roll.kind == "oltin":
        head = f"✨ Золотой снег! +{roll.total} кг"
    else:
        head = f"❄️ +{roll.total} кг снега добавлено!"
    if roll.streak_bonus:
        head += f"\n🔥 {res['streak']} дн. подряд (+{roll.streak_bonus} кг бонус)"
    return head


def stage_up(name: str, kg: int) -> str:
    return f"🎉 <b>{esc(name)}</b> перешёл на новый этап: <b>{stage_name(kg)}</b>!"


def already_added(wait: str) -> str:
    return f"Снег добавлен ✅\nСледующий через {wait}."


def melt_notice(lost: int, kg: int, is_group: bool) -> str:
    who = "Вчера никто не добавил снег" if is_group else "Вчера вы не добавили снег"
    return f"☀️ {who} — снеговик растаял на <b>{lost} кг</b>!\nСейчас: <b>{kg} кг</b>. Скорее добавьте снег ❄️"


def group_top(rows, place: int) -> str:
    if not rows:
        return "🏆 <b>Рейтинг</b>\n\nЕщё никто не добавил снег. Будьте первым! ❄️"
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>Самые активные</b>\n"]
    for i, r in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        streak = f" 🔥{r['streak']}" if r["streak"] >= 2 else ""
        lines.append(f"{mark} {esc(r['first_name'] or PLAYER)} — <b>{r['total']} кг</b>{streak}")
    lines.append(f"\n🌍 Снеговик вашей группы в общем рейтинге: <b>{place}-е место</b>")
    return "\n".join(lines)


def global_top(rows, place: int, my_kg: int) -> str:
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🌍 <b>Самые большие снеговики</b>\n"]
    for i, r in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        lines.append(f"{mark} {'👥' if r['is_group'] else '👤'} {esc(_title(r))} — <b>{r['kg']} кг</b>")
    if not rows:
        lines.append("Пока пусто. Будьте первым!")
    lines.append(f"\n📍 Ваш снеговик: <b>{place}-е место</b> ({my_kg} кг)")
    return "\n".join(lines)


def invite(link: str, count: int) -> str:
    return (f"🤝 <b>Приглашайте друзей!</b>\n\n"
            f"За каждого нового друга вы получите <b>+{game.REFERRAL_BONUS} кг</b> и 1 дополнительное добавление снега, "
            f"а друг — <b>+{game.WELCOME_BONUS} кг</b> в подарок.\n\n"
            f"Ваша ссылка:\n{link}\n\n👥 Приглашено: <b>{count}</b> чел.")


def referral_reward(name: str, kg: int, chances: int) -> str:
    return (f"🎉 <b>{esc(name)}</b> присоединился к игре по вашей ссылке!\n\n"
            f"🎁 Ваш подарок: <b>+{game.REFERRAL_BONUS} кг</b> снега и <b>1 дополнительное добавление</b>.\n"
            f"❄️ Снеговик: {kg} кг · Попыток: {chances}\n\n👇 Нажмите кнопку и добавьте снег прямо сейчас!")


def bonus_used(res: dict) -> str:
    r = res["roll"]
    kind = {"sovga": "🎁 Подарок Деда Мороза!", "oltin": "✨ Золотой снег!"}.get(r.kind, "❄️ Снег добавлен!")
    left = f"\nОсталось попыток: {res['left']}." if res["left"] else ""
    return f"{kind} <b>+{r.total} кг</b>\nСнеговик: <b>{res['after']} кг</b> · {stage_name(res['after'])}{left}"


NO_CHANCES = "Дополнительных попыток нет. Пригласите друга или угадайте 80% в викторине друга! 🧠"


def quiz_result_notice(name: str, score: int, total: int) -> str:
    if score == total:
        mood = "Знает вас отлично! 🏆"
    elif score >= game.quiz_reward_needed(total):
        mood = "Хорошо знает! 👏"
    elif score * 5 >= total * 2:
        mood = "Не очень 🤔"
    else:
        mood = "Совсем не знает 😅"
    return f"🧠 <b>{esc(name)}</b> прошёл вашу викторину: <b>{score}/{total}</b>\n{mood}"


def welcome_group() -> str:
    return ("Привет! ⛄ Теперь в этой группе все вместе лепят <b>снеговика</b>.\n"
            "Каждый участник может добавлять снег раз в 2 часа. Кто добавит больше всех — первый в рейтинге!")


SHARE_TEXT = "Я леплю снеговика в Telegram ⛄ Присоединяйся, вырастим вместе!"


def quiz_invite(owner: str, size: int = 5) -> str:
    return (f"🧠 <b>{esc(owner)}</b> прислал вам викторину: <b>«Насколько хорошо ты меня знаешь?»</b>\n\n"
            f"{size} вопросов. Угадаете хотя бы {game.quiz_reward_needed(size)} — подарок: 🎁 +1 добавление снега!\n\n"
            "👇 Нажмите кнопку, чтобы начать")


def reminder(items: list) -> str:
    if len(items) == 1:
        title, grp = items[0]
        where = f"в группе «{esc(title)}»" if grp else "своему снеговику"
        return f"⏰ Пора добавить снег!\n❄️ Добавьте снег {where} — пусть растёт! ⛄"
    lines = "\n".join(f"• {'👥 ' + esc(t) if g else '👤 Личный снеговик'}" for t, g in items)
    return f"⏰ Пора добавить снег!\n\n{lines}"


NOTIFY_OFF = "🔕 Напоминания выключены. Чтобы включить, напишите /eslatma."
NOTIFY_PAUSED = "🔕 Игра завершена, напоминания о снеге больше не приходят."
NOTIFY_ON = "🔔 Напоминания включены. Сообщу, когда пора добавлять снег!"
STAFF_GRANTED_NOTICE = "🔑 Вам выдан доступ: нажав на игрока в рейтинге Mini App, вы перейдёте в его личку."


def contact_card(r) -> str:
    name = esc(r["first_name"] or PLAYER)
    lines = [f"✉️ Связаться с <b>{name}</b>", "", f'👉 <a href="tg://user?id={r["user_id"]}">Открыть профиль</a>']
    if r["username"]:
        lines.append(f"👉 @{esc(r['username'])}")
    lines += [f"🆔 <code>{r['user_id']}</code>", "",
              "<i>Если у человека нет username и профиль скрыт, ссылка может не открыться.</i>"]
    return "\n".join(lines)


# ---------- story ----------
def story_caption(link: str) -> str:
    return (f"⛄ Лепим снеговика! Заходи по ссылке: +{game.STORY_JOIN_BONUS} кг, "
            f"первому — +{game.STORY_FIRST_BONUS} кг 🎁\n{link}")


def story_intro(link: str, next_day, joined: int, pending: bool) -> str:
    lines = [f"📲 <b>Выложите в сторис и получите +{game.STORY_BONUS} кг!</b>", "",
             "1️⃣ Сохраните эту картинку и выложите в сторис Telegram.",
             "2️⃣ Добавьте в сторис свою ссылку (текстом или стикером «ссылка»):",
             f"<code>{esc(link)}</code>", "",
             "🎁 <b>Бонусы:</b>",
             f"• Как только по ссылке зайдёт первый человек — вам <b>+{game.STORY_BONUS} кг</b> (автоматически)",
             f"• Каждому новичку из сторис <b>+{game.STORY_JOIN_BONUS} кг</b>, первому — <b>+{game.STORY_FIRST_BONUS} кг</b>",
             f"• За каждого — обычный бонус за приглашение (+{game.REFERRAL_BONUS} кг)", "",
             "Никто не зашёл? Пришлите скриншот сторис — админ проверит и начислит бонус.",
             f"<i>Бонус за сторис — раз в {game.STORY_PERIOD_DAYS} дней.</i>"]
    if joined:
        lines.append(f"\n👥 Пришли из вашей сторис: <b>{joined}</b> чел.")
    if next_day:
        lines.append(f"\n✅ Бонус на этой неделе получен. Следующий: с <b>{_ddmm(next_day)}</b>.")
    elif pending:
        lines.append("\n⏳ Ваш скриншот на проверке у админа.")
    return "\n".join(lines)


STORY_SEND_PROOF = ("📸 Пришлите в этот чат <b>скриншот</b> вашей сторис.\n"
                    "На скриншоте должны быть видны сторис и ссылка. Жду 1 час.")
STORY_PROOF_RECEIVED = "✅ Скриншот получен! Сообщу о бонусе после проверки."
STORY_ALREADY_PENDING = "⏳ Предыдущий скриншот ещё проверяется. Подождите немного."


def story_wait(next_day) -> str:
    return (f"✅ Бонус за сторис на этой неделе получен.\nСледующий — с <b>{_ddmm(next_day)}</b>. "
            "Продолжайте выкладывать — пришедшие из сторис всё равно получают бонус!")


def story_approved(kg: int) -> str:
    return f"🎉 Сторис подтверждена! Вам <b>+{game.STORY_BONUS} кг</b> снега.\nСнеговик: <b>{kg} кг</b>. Спасибо! ⛄"


STORY_REJECTED = ("😕 Скриншот не подтверждён: на сторис не видно ссылки на бота.\n"
                  "Добавьте ссылку и пришлите новый скриншот через кнопку «📲 Выложить в сторис».")


def story_join_welcome(bonus: int, first: bool, owner: str) -> str:
    if first:
        return f"🥇 Вы <b>первый</b>, кто пришёл из сторис <b>{esc(owner)}</b>! Вам <b>+{bonus} кг</b> снега в подарок 🎁"
    return f"🎁 Вы пришли из сторис <b>{esc(owner)}</b> — вам <b>+{bonus} кг</b> снега в подарок!"


def story_owner_reward(kg: int) -> str:
    return f"📲 Ваша сторис сработала — по ссылке пришёл человек! Бонус <b>+{game.STORY_BONUS} кг</b>. Сейчас: <b>{kg} кг</b>"


# ---------- донат ----------
DONATE = ("⭐ <b>Поддержите Снеговика!</b>\n\n"
          "Игра бесплатная и такой останется. Донаты идут на серверы и новые игры.\n\n"
          "🎁 Подарок в благодарность: каждая <b>1 ⭐ = +1 кг</b> вашему снеговику.\n\n"
          f"Выберите сумму или нажмите «✍️ Другая сумма» и введите свою (от {game.DONATE_MIN} ⭐).")
DONATE_TITLE = "Донат Снеговику"
PAYSUPPORT = ("💬 <b>Помощь по платежам</b>\n\nДонаты принимаются в Telegram Stars. Если возникла проблема или нужен возврат, "
              "напишите сюда — админ ответит. Приложите ID из чека.")


def donate_desc(stars: int) -> str:
    return f"Донат {stars} ⭐ — спасибо! Подарок: +{stars} кг вашему снеговику ❄️"


def donate_thanks(name: str, stars: int, kg) -> str:
    tail = f" Теперь он <b>{kg} кг</b> ⛄" if kg else ""
    return (f"💛 <b>Огромное спасибо, {esc(name)}!</b>\n\n"
            f"Вы задонатили <b>{stars} ⭐</b>. Подарок: снеговику добавлено <b>+{stars} кг</b>.{tail}")


def donate_label(stars: int) -> str:
    return f"Донат {stars} ⭐"


DONATE_ASK = (f"✍️ Сколько ⭐ хотите задонатить? Напишите число (от {game.DONATE_MIN} до {game.DONATE_MAX}).\n"
              "Например: <code>77</code>")


def donate_bad_amount() -> str:
    return f"Введите сумму от {game.DONATE_MIN} до {game.DONATE_MAX} ⭐. Например: <code>77</code>"


DONATE_GROUP = "⭐ Чтобы задонатить, напишите боту в личку: /donat"
PRECHECKOUT_ERR = "Этот платёж устарел. Нажмите /donat ещё раз."

# ---------- кнопки ----------
BTN_PLAY = "⛄ Играть"
BTN_STORY = f"📲 Выложить в сторис · +{game.STORY_BONUS} кг"
BTN_STORY_SHORT = "📲 Выложить в сторис"
BTN_PROOF = "📸 Отправить скриншот"
BTN_ADD_GROUP = "➕ Добавить в группу"
BTN_DONATE = "⭐ Донат"
BTN_DONATE_CUSTOM = "✍️ Другая сумма"
BTN_ADD = "❄️ Добавить снег"
BTN_TOP = "🏆 Рейтинг"
BTN_RULES = "❓ Правила"
BTN_PERSONAL = "👤 Личный снеговик"
BTN_INVITE = "🤝 Пригласить друга"
BTN_BACK = "⬅️ Назад"
BTN_SHARE = "📤 Отправить друзьям"
BTN_SHOW_SNOWMAN = "⛄ Показать снеговика"
BTN_SEE_SNOWMAN = "⛄ Посмотреть снеговика"
BTN_SEE_MINE = "⛄ Мой снеговик"
BTN_QUIZ_RESULTS = "🧠 Посмотреть результаты"
BTN_QUIZ_START = "🧠 Начать викторину"
BTN_NOTIFY_OFF = "🔕 Выключить напоминания"
BTN_IG_FOLLOW = "📸 Подписаться в Instagram"
BTN_IG_CLAIM = f"🎁 Я подписался · +{game.IG_BONUS} кг"
BTN_SLED = "🛷 Гонка на санках"

# ---------- разное ----------
GROUP_DEFAULT = "Группа"
PLAYER = "Игрок"
FRIEND = "друг"
OWNER_FALLBACK = "Ваш друг"
WELCOME_GIFT = f"🎁 За приглашение друга вам +{game.WELCOME_BONUS} кг снега в подарок!"
QUIZ_NOT_FOUND = "😕 Викторина не найдена."
QUIZ_ONLY_APP = "Викторина работает только в Mini App."
QUIZ_OWN = "🧠 Это ваша викторина. Смотрите в Mini App, кто знает вас лучше всех!"
IG_TEXT = (f"📸 Подпишитесь на наш Instagram и получите <b>+{game.IG_BONUS} кг</b>!\n\n"
           "1️⃣ Откройте страницу кнопкой ниже и подпишитесь\n"
           "2️⃣ Вернитесь и нажмите «Я подписался»")
IG_ALREADY = "Вы уже получили этот бонус 🙂"
NEED_START = "Сначала нажмите /start в боте."
IG_TOAST = f"🎉 +{game.IG_BONUS} кг добавлено!"


def ig_thanks(kg: int) -> str:
    return f"🎉 Спасибо за подписку в Instagram!\nСнеговику добавлено <b>+{game.IG_BONUS} кг</b>. Теперь он <b>{kg} кг</b> ⛄"


def added_by(name: str) -> str:
    return f"\n👏 Благодаря снегу от {esc(name)}!"


def my_id(uid: int) -> str:
    return f"🆔 Ваш Telegram ID: <code>{uid}</code>"


LANG_SET = "✅ Язык: русский. Начинаем игру! ⛄"


# ---------- картинка карточки ----------
def card_next(name: str, need: int) -> str:
    return f"{name}: ещё {need} кг"


CARD_MAX = "Высший этап!"


def card_today(n: int) -> str:
    return f"Сегодня: {n} чел."


CARD_MELTING = "Тает!"
STORY_IMG = ("Лепим", "снеговика!", "Зимняя игра в Telegram", "первому!", "пришедшим из сторис",
             "Растите снеговика вместе с друзьями", "Жми на ссылку и играй")


def sled_reward(kg: int, left: int, total: int) -> str:
    tail = f" Сегодня осталось призовых заездов: {left}." if left else " Призовые заезды на сегодня закончились — завтра снова!"
    return f"🛷 Гонка на санках: снеговику <b>+{kg} кг</b>! Сейчас: <b>{total} кг</b>.{tail}"


COMMANDS_PRIVATE = [("start", "Начать игру"), ("qor", "Добавить снег"), ("reyting", "Рейтинг"),
                    ("yordam", "Правила"),
                    ("story", f"Сторис и +{game.STORY_BONUS} кг"), ("donat", "⭐ Поддержать звёздами"),
                    ("til", "🌐 Сменить язык"), ("paysupport", "Помощь по платежам")]
COMMANDS_GROUP = [("qorodam", "Показать снеговика группы"), ("qor", "Добавить снег"),
                  ("reyting", "Самые активные"), ("yordam", "Правила")]


def human_wait(seconds: int) -> str:
    h, m = seconds // 3600, (seconds % 3600) // 60
    return f"{h} ч {m} мин" if h else f"{max(m, 1)} мин"


# bot haqida: /start dan oldin ko'rinadigan "Bu bot nima qila oladi?" (512 belgigacha) va profildagi qisqa tavsif (120)
BOT_DESCRIPTION = """❄️ Добро пожаловать в игру «Снеговик»!

Лепите одного снеговика вместе с друзьями.

🧤 Как играть:
• Каждые 2 часа нажимайте «Добавить снег»
• Снеговик растёт и переходит на новый этап
• Если никто не добавит снег, снеговик немного тает
• Кто добавит больше всех — станет «Самым активным»

🎁 Открываются новые аксессуары (шляпа, шарф, пуговицы).
🛷 Гонка на санках и 🧠 викторина «Насколько ты меня знаешь?».

👥 Приглашайте друзей и слепите самого большого снеговика к празднику!"""
BOT_SHORT = "⛄ Лепите снеговика с друзьями и гоняйте на санках! Играйте в личке и в группах."


def contest_me(place: int, kg: int, need: int) -> str:
    if place == 1:
        return "🥇 <b>Сейчас вы на 1-м месте!</b> Соперники рядом — не уступайте!"
    if place <= 10:
        return f"🔥 <b>Сейчас вы на {place}-м месте.</b> До 1-го места всего <b>{need} кг</b>!"
    return f"📍 <b>Сейчас вы на {place}-м месте</b> ({kg} кг). До 1-го места <b>{need} кг</b> — за день многое может измениться!"


CONTEST_NONE = "⛄ <b>У вас пока нет снега.</b> Начните прямо сейчас — подарок дня и санки быстро дают кг!"


# o'yin yopiq paytdagi xabar
GAME_CLOSED = "⛄ <b>Спасибо, что были с нами!</b> ❤️\n\nУвидимся снова в декабре 2027 года! ❄️"
GAME_CLOSED_SHORT = "Спасибо, что были с нами! ❤️\nУвидимся снова в декабре 2027 года! ❄️"
