"""English texts. Anything missing here falls back to texts_uz.py."""
import game
from texts_uz import esc, _ddmm  # noqa: F401

LANG_NAME = "🇬🇧 English"
STAGE_NAMES = ["Snowball", "Little snowman", "Snowman", "Big snowman", "Snow fortress", "Snow palace"]


def stage_name(kg: int) -> str:
    return STAGE_NAMES[game.stage_index(kg)]


def next_stage(kg: int):
    i = game.stage_index(kg) + 1
    if i >= len(game.STAGES):
        return None
    return STAGE_NAMES[i], game.STAGES[i][0] - kg


def private_title(name: str) -> str:
    return f"{name}'s snowman"


def _title(r) -> str:
    from texts import snow_title
    return snow_title(r["title"], bool(r["is_group"]))


def card_caption(title: str, kg: int, today_count: int, is_group: bool, miniapp: bool = False) -> str:
    nxt = next_stage(kg)
    lines = [f"⛄ <b>{esc(title)}</b>", f"❄️ <b>{kg} kg</b> · {stage_name(kg)}"]
    lines.append(f"🎯 Next stage — <b>{nxt[0]}</b>: {nxt[1]} kg to go" if nxt else "👑 You reached the top stage!")
    lines.append("")
    if is_group:
        lines.append(f"👥 Added snow today: <b>{today_count}</b> people")
    if miniapp:
        lines.append("👇 Tap «⛄ Play» and add snow every 2 hours!")
    elif is_group:
        lines.append("Every member can add snow once every 2 hours. Build it together!")
    else:
        lines.append("Add snow every 2 hours. Skip a day and your snowman melts ☀️")
    return "\n".join(lines)


RULES = (
    "❓ <b>How to play?</b>\n\n"
    "❄️ Every <b>2 hours</b> tap «Add snow» — you get 3 to 10 kg.\n"
    "✨ 10% chance of <b>golden snow</b> — twice as much!\n"
    "🎁 3% chance of a <b>Santa's gift</b>: +25 kg.\n"
    "🔥 Play every day in a row — +1 kg bonus on the first snow of the day (up to 5 kg).\n"
    "☀️ If nobody adds snow for a whole day, the snowman melts by 10%.\n\n"
    "🏔 <b>Stages:</b>\n"
    + "\n".join(f"• {name} — {limit} kg" for (limit, _), name in zip(game.STAGES, STAGE_NAMES)) +
    "\n\n👥 <b>In a group</b> everyone builds one snowman together.\n"
    "👤 <b>In private chat</b> you have your own snowman.\n"
    f"🤝 Invite a friend: +{game.REFERRAL_BONUS} kg and 1 extra snow add.\n"
    "🧠 Make a 5, 10 or 15-question quiz about yourself. If a friend gets 80% (4/5, 8/10, 12/15), "
    "they get 1 extra snow add.\n"
    "🛷 <b>Sled race</b>: in the Mini App ride down the hill and collect snow. 10 runs a day, the first 3 earn kg for your snowman."
)


def roll_toast(res: dict) -> str:
    roll = res["roll"]
    if roll.kind == "sovga":
        head = f"🎁 Santa's gift! +{roll.total} kg"
    elif roll.kind == "oltin":
        head = f"✨ Golden snow! +{roll.total} kg"
    else:
        head = f"❄️ +{roll.total} kg of snow added!"
    if roll.streak_bonus:
        head += f"\n🔥 {res['streak']} days in a row (+{roll.streak_bonus} kg bonus)"
    return head


def stage_up(name: str, kg: int) -> str:
    return f"🎉 <b>{esc(name)}</b> reached a new stage: <b>{stage_name(kg)}</b>!"


def already_added(wait: str) -> str:
    return f"Snow added ✅\nNext one in {wait}."


def melt_notice(lost: int, kg: int, is_group: bool) -> str:
    who = "Nobody added snow yesterday" if is_group else "You didn't add snow yesterday"
    return f"☀️ {who} — the snowman melted by <b>{lost} kg</b>!\nNow: <b>{kg} kg</b>. Add snow quickly ❄️"


def group_top(rows, place: int) -> str:
    if not rows:
        return "🏆 <b>Leaderboard</b>\n\nNobody has added snow yet. Be the first! ❄️"
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>Most active</b>\n"]
    for i, r in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        streak = f" 🔥{r['streak']}" if r["streak"] >= 2 else ""
        lines.append(f"{mark} {esc(r['first_name'] or PLAYER)} — <b>{r['total']} kg</b>{streak}")
    lines.append(f"\n🌍 Your group's snowman is <b>#{place}</b> overall")
    return "\n".join(lines)


def global_top(rows, place: int, my_kg: int) -> str:
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🌍 <b>Biggest snowmen</b>\n"]
    for i, r in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        lines.append(f"{mark} {'👥' if r['is_group'] else '👤'} {esc(_title(r))} — <b>{r['kg']} kg</b>")
    if not rows:
        lines.append("Empty so far. Be the first!")
    lines.append(f"\n📍 Your snowman: <b>#{place}</b> ({my_kg} kg)")
    return "\n".join(lines)


def invite(link: str, count: int) -> str:
    return (f"🤝 <b>Invite your friends!</b>\n\n"
            f"For every new friend you get <b>+{game.REFERRAL_BONUS} kg</b> and 1 extra snow add, "
            f"and your friend gets <b>+{game.WELCOME_BONUS} kg</b> as a gift.\n\n"
            f"Your link:\n{link}\n\n👥 Invited: <b>{count}</b>")


def referral_reward(name: str, kg: int, chances: int) -> str:
    return (f"🎉 <b>{esc(name)}</b> joined the game with your link!\n\n"
            f"🎁 Your gift: <b>+{game.REFERRAL_BONUS} kg</b> of snow and <b>1 extra snow add</b>.\n"
            f"❄️ Snowman: {kg} kg · Extra adds: {chances}\n\n👇 Tap the button and add snow right now!")


def bonus_used(res: dict) -> str:
    r = res["roll"]
    kind = {"sovga": "🎁 Santa's gift!", "oltin": "✨ Golden snow!"}.get(r.kind, "❄️ Snow added!")
    left = f"\nExtra adds left: {res['left']}." if res["left"] else ""
    return f"{kind} <b>+{r.total} kg</b>\nSnowman: <b>{res['after']} kg</b> · {stage_name(res['after'])}{left}"


NO_CHANCES = "No extra adds left. Invite a friend or score 80% in a friend's quiz! 🧠"


def quiz_result_notice(name: str, score: int, total: int) -> str:
    if score == total:
        mood = "Knows you perfectly! 🏆"
    elif score >= game.quiz_reward_needed(total):
        mood = "Knows you well! 👏"
    elif score * 5 >= total * 2:
        mood = "Not so much 🤔"
    else:
        mood = "Doesn't know you at all 😅"
    return f"🧠 <b>{esc(name)}</b> took your quiz: <b>{score}/{total}</b>\n{mood}"


def welcome_group() -> str:
    return ("Hi! ⛄ Now everyone in this group builds a <b>snowman</b> together.\n"
            "Every member can add snow once every 2 hours. Whoever adds the most tops the leaderboard!")


SHARE_TEXT = "I'm building a snowman in Telegram ⛄ Join me and let's grow it together!"


def quiz_invite(owner: str, size: int = 5) -> str:
    return (f"🧠 <b>{esc(owner)}</b> sent you a quiz: <b>«How well do you know me?»</b>\n\n"
            f"{size} questions. Get at least {game.quiz_reward_needed(size)} right and win: 🎁 +1 extra snow add!\n\n"
            "👇 Tap the button to start")


def reminder(items: list) -> str:
    if len(items) == 1:
        title, grp = items[0]
        where = f"in «{esc(title)}»" if grp else "to your snowman"
        return f"⏰ Time to add snow!\n❄️ Add snow {where} — let it grow! ⛄"
    lines = "\n".join(f"• {'👥 ' + esc(t) if g else '👤 Your snowman'}" for t, g in items)
    return f"⏰ Time to add snow!\n\n{lines}"


NOTIFY_OFF = "🔕 Reminders are off. Send /eslatma to turn them back on."
NOTIFY_PAUSED = "🔕 The game has ended, so snow reminders are no longer sent."
NOTIFY_ON = "🔔 Reminders are on. I'll let you know when it's time to add snow!"
STAFF_GRANTED_NOTICE = "🔑 You got access: tap a player in the Mini App leaderboard to open their private chat."


def contact_card(r) -> str:
    name = esc(r["first_name"] or PLAYER)
    lines = [f"✉️ Contact <b>{name}</b>", "", f'👉 <a href="tg://user?id={r["user_id"]}">Open profile</a>']
    if r["username"]:
        lines.append(f"👉 @{esc(r['username'])}")
    lines += [f"🆔 <code>{r['user_id']}</code>", "",
              "<i>If the person has no username and a hidden profile, the link may not open.</i>"]
    return "\n".join(lines)


# ---------- story ----------
def story_caption(link: str) -> str:
    return (f"⛄ Let's build a snowman! Join via the link: +{game.STORY_JOIN_BONUS} kg, "
            f"first one gets +{game.STORY_FIRST_BONUS} kg 🎁\n{link}")


def story_intro(link: str, next_day, joined: int, pending: bool) -> str:
    lines = [f"📲 <b>Post it to your story and get +{game.STORY_BONUS} kg!</b>", "",
             "1️⃣ Save this picture and post it to your Telegram story.",
             "2️⃣ Add your link to the story (as text or a «link» sticker):",
             f"<code>{esc(link)}</code>", "",
             "🎁 <b>Bonuses:</b>",
             f"• As soon as the first person joins via your link — <b>+{game.STORY_BONUS} kg</b> for you (automatic)",
             f"• Every newcomer from your story gets <b>+{game.STORY_JOIN_BONUS} kg</b>, the first one <b>+{game.STORY_FIRST_BONUS} kg</b>",
             f"• For each of them you also get the usual invite bonus (+{game.REFERRAL_BONUS} kg)", "",
             "Nobody joined? Send a screenshot of your story — an admin will check it and give the bonus.",
             f"<i>The story bonus is given once every {game.STORY_PERIOD_DAYS} days.</i>"]
    if joined:
        lines.append(f"\n👥 Joined from your story: <b>{joined}</b>")
    if next_day:
        lines.append(f"\n✅ You got this week's bonus. Next one from <b>{_ddmm(next_day)}</b>.")
    elif pending:
        lines.append("\n⏳ Your screenshot is being checked by an admin.")
    return "\n".join(lines)


STORY_SEND_PROOF = ("📸 Send a <b>screenshot</b> of your story to this chat.\n"
                    "The story and the link must be visible. I'll wait for 1 hour.")
STORY_PROOF_RECEIVED = "✅ Screenshot received! I'll tell you about the bonus after it's checked."
STORY_ALREADY_PENDING = "⏳ Your previous screenshot is still being checked. Please wait a bit."


def story_wait(next_day) -> str:
    return (f"✅ You already got this week's story bonus.\nNext one from <b>{_ddmm(next_day)}</b>. "
            "Keep posting — people joining from your story still get their bonus!")


def story_approved(kg: int) -> str:
    return f"🎉 Your story is approved! <b>+{game.STORY_BONUS} kg</b> of snow for you.\nSnowman: <b>{kg} kg</b>. Thanks! ⛄"


STORY_REJECTED = ("😕 Screenshot not approved: the bot link wasn't visible in the story.\n"
                  "Add the link and send a new screenshot via the «📲 Post to story» button.")


def story_join_welcome(bonus: int, first: bool, owner: str) -> str:
    if first:
        return f"🥇 You're the <b>first</b> to join from <b>{esc(owner)}</b>'s story! <b>+{bonus} kg</b> of snow for you 🎁"
    return f"🎁 You joined from <b>{esc(owner)}</b>'s story — <b>+{bonus} kg</b> of snow for you!"


def story_owner_reward(kg: int) -> str:
    return f"📲 Your story worked — someone joined via your link! Story bonus <b>+{game.STORY_BONUS} kg</b>. Now: <b>{kg} kg</b>"


# ---------- donations ----------
DONATE = ("⭐ <b>Support the Snowman!</b>\n\n"
          "The game is free and will stay free. Donations pay for servers and new games.\n\n"
          "🎁 Thank-you gift: every <b>1 ⭐ = +1 kg</b> for your snowman.\n\n"
          f"Pick an amount or tap «✍️ Other amount» to enter your own (from {game.DONATE_MIN} ⭐).")
DONATE_TITLE = "Donate to the Snowman"
PAYSUPPORT = ("💬 <b>Payment support</b>\n\nDonations are accepted in Telegram Stars. If something went wrong or you need a refund, "
              "write here — an admin will reply. Please include the ID from your receipt.")


def donate_desc(stars: int) -> str:
    return f"{stars} ⭐ donation — thank you! Gift: +{stars} kg for your snowman ❄️"


def donate_thanks(name: str, stars: int, kg) -> str:
    tail = f" It's now <b>{kg} kg</b> ⛄" if kg else ""
    return (f"💛 <b>Thank you so much, {esc(name)}!</b>\n\n"
            f"You donated <b>{stars} ⭐</b>. Gift: <b>+{stars} kg</b> added to your snowman.{tail}")


def donate_label(stars: int) -> str:
    return f"{stars} ⭐ donation"


DONATE_ASK = (f"✍️ How many ⭐ would you like to donate? Type a number ({game.DONATE_MIN} to {game.DONATE_MAX}).\n"
              "For example: <code>77</code>")


def donate_bad_amount() -> str:
    return f"Enter an amount from {game.DONATE_MIN} to {game.DONATE_MAX} ⭐. For example: <code>77</code>"


DONATE_GROUP = "⭐ To donate, message the bot privately: /donat"
PRECHECKOUT_ERR = "This payment has expired. Tap /donat again."

# ---------- buttons ----------
BTN_PLAY = "⛄ Play"
BTN_STORY = f"📲 Post to story · +{game.STORY_BONUS} kg"
BTN_STORY_SHORT = "📲 Post to story"
BTN_PROOF = "📸 Send screenshot"
BTN_ADD_GROUP = "➕ Add to group"
BTN_DONATE = "⭐ Donate"
BTN_DONATE_CUSTOM = "✍️ Other amount"
BTN_ADD = "❄️ Add snow"
BTN_TOP = "🏆 Leaderboard"
BTN_RULES = "❓ Rules"
BTN_PERSONAL = "👤 My snowman"
BTN_INVITE = "🤝 Invite a friend"
BTN_BACK = "⬅️ Back"
BTN_SHARE = "📤 Send to friends"
BTN_SHOW_SNOWMAN = "⛄ Show the snowman"
BTN_SEE_SNOWMAN = "⛄ See the snowman"
BTN_SEE_MINE = "⛄ See my snowman"
BTN_QUIZ_RESULTS = "🧠 See results"
BTN_QUIZ_START = "🧠 Start the quiz"
BTN_NOTIFY_OFF = "🔕 Turn off reminders"
BTN_IG_FOLLOW = "📸 Follow on Instagram"
BTN_IG_CLAIM = f"🎁 I followed · get +{game.IG_BONUS} kg"
BTN_SLED = "🛷 Sled race"

# ---------- misc ----------
GROUP_DEFAULT = "Group"
PLAYER = "Player"
FRIEND = "friend"
OWNER_FALLBACK = "Your friend"
WELCOME_GIFT = f"🎁 Thanks to your friend's invite you get +{game.WELCOME_BONUS} kg of snow!"
QUIZ_NOT_FOUND = "😕 Quiz not found."
QUIZ_ONLY_APP = "The quiz only works in the Mini App."
QUIZ_OWN = "🧠 This is your quiz. See in the Mini App who knows you best!"
IG_TEXT = (f"📸 Follow our Instagram and get a <b>+{game.IG_BONUS} kg</b> bonus!\n\n"
           "1️⃣ Open the page with the button below and follow\n"
           "2️⃣ Come back and tap «I followed»")
IG_ALREADY = "You've already got this bonus 🙂"
NEED_START = "Tap /start in the bot first."
IG_TOAST = f"🎉 +{game.IG_BONUS} kg added!"


def ig_thanks(kg: int) -> str:
    return f"🎉 Thanks for following us on Instagram!\n<b>+{game.IG_BONUS} kg</b> added to your snowman. It's now <b>{kg} kg</b> ⛄"


def added_by(name: str) -> str:
    return f"\n👏 Thanks to snow from {esc(name)}!"


def my_id(uid: int) -> str:
    return f"🆔 Your Telegram ID: <code>{uid}</code>"


LANG_SET = "✅ Language: English. Let's play! ⛄"


# ---------- card picture ----------
def card_next(name: str, need: int) -> str:
    return f"{name}: {need} kg to go"


CARD_MAX = "Top stage!"


def card_today(n: int) -> str:
    return f"Today: {n} people"


CARD_MELTING = "Melting!"
STORY_IMG = ("Let's build", "a snowman!", "A winter game in Telegram", "for the first one!", "for story visitors",
             "Grow a snowman with your friends", "Tap the link and play")


def sled_reward(kg: int, left: int, total: int) -> str:
    tail = f" Prize runs left today: {left}." if left else " No more prize runs today — come back tomorrow!"
    return f"🛷 Sled race: <b>+{kg} kg</b> for your snowman! Now: <b>{total} kg</b>.{tail}"


COMMANDS_PRIVATE = [("start", "Start the game"), ("qor", "Add snow"), ("reyting", "Leaderboard"),
                    ("yordam", "Rules"),
                    ("story", f"Post to story, get +{game.STORY_BONUS} kg"), ("donat", "⭐ Support with Stars"),
                    ("til", "🌐 Change language"), ("paysupport", "Payment support")]
COMMANDS_GROUP = [("qorodam", "Show the group snowman"), ("qor", "Add snow"),
                  ("reyting", "Most active"), ("yordam", "Rules")]


def human_wait(seconds: int) -> str:
    h, m = seconds // 3600, (seconds % 3600) // 60
    return f"{h} h {m} min" if h else f"{max(m, 1)} min"


# bot haqida: /start dan oldin ko'rinadigan "Bu bot nima qila oladi?" (512 belgigacha) va profildagi qisqa tavsif (120)
BOT_DESCRIPTION = """❄️ Welcome to the Snowman game!

Build one snowman together with your friends.

🧤 How to play:
• Tap «Add snow» every 2 hours
• Your snowman grows and reaches new stages
• If nobody adds snow, the snowman melts a little
• Whoever adds the most becomes the «Most active»

🎁 New accessories unlock (hat, scarf, buttons).
🛷 Sled race and 🧠 a «How well do you know me?» quiz.

👥 Invite your friends and build the biggest snowman before the holidays!"""
BOT_SHORT = "⛄ Build a snowman with friends and race on sleds! Play in private chat and in groups."


def contest_me(place: int, kg: int, need: int) -> str:
    if place == 1:
        return "🥇 <b>You're in 1st place right now!</b> Rivals are close — hold your spot!"
    if place <= 10:
        return f"🔥 <b>You're #{place} right now.</b> Only <b>{need} kg</b> to 1st place!"
    return f"📍 <b>You're #{place} right now</b> ({kg} kg). <b>{need} kg</b> to 1st place — a lot can change in a day!"


CONTEST_NONE = "⛄ <b>You have no snow yet.</b> Start now — the gift box and sled race give kg fast!"


# o'yin yopiq paytdagi xabar
GAME_CLOSED = "⛄ <b>Thank you for being with us!</b> ❤️\n\nSee you again in December 2027! ❄️"
GAME_CLOSED_SHORT = "Thank you for being with us! ❤️\nSee you again in December 2027! ❄️"
