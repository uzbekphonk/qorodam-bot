# ⛄ Qor odam o'yini — Telegram Mini App

Do'stlar bilan birga qor odam yasaladigan o'yin. Telegram ichida ochiladigan Mini App, shaxsiy chatda ham, guruhda ham ishlaydi.

## O'yin

- Kuniga 1 marta **«❄️ Qor qo'shish»**: 3–10 kg qor tushadi, qor odam animatsiya bilan o'sadi.
- **Oltin qor** (10%): 2 baravar ko'p. **Qorbobo sovg'asi** (3%): +25 kg.
- Har kuni ketma-ket qo'shsangiz 🔥 +1 kg bonus (5 kg gacha).
- Bir kun hech kim qo'shmasa, qor odam **10% eriydi** va bot eslatma yuboradi.
- 6 bosqich: Qor bo'lagi → Kichkina qor odam → Qor odam → Katta qor odam → Qor qal'asi → Qor saroyi.
- **Guruhda** hamma bitta qor odamni yasaydi, reytingda eng faol a'zolar ko'rinadi.
- **Shaxsiy chatda** o'z qor odamingiz bo'ladi, reytingda esa dunyodagi eng katta qor odamlar.
- Do'st taklif qilsangiz +20 kg, do'stingizga +10 kg.

## Ishga tushirish (Mac)

1. `.env` faylida `BOT_TOKEN=` ga BotFather bergan tokenni yozing.
2. Terminal'da: `cd ~/Downloads/qorodam_bot && bash start.sh`
3. Ekranda **MINI APP MANZILI** chiqadi. Bot o'zi Cloudflare orqali HTTPS manzil ochadi, ro'yxatdan o'tish shart emas.
4. Guruhda ishlashi uchun shu manzilni BotFather'ga qo'ying:
   `/mybots` → bot → **Bot Settings** → **Configure Mini App** → **Enable Mini App** → manzilni yuboring.
5. Telegram'da botga `/start` yozing va **⛄ O'ynash** tugmasini bosing.

Terminal oynasi yopilsa yoki kompyuter uxlasa, bot to'xtaydi. Cloudflare manzili har safar ishga tushganda yangilanadi.
Shaxsiy chatdagi tugmalar o'zi yangilanadi, lekin guruh uchun BotFather'dagi manzilni ham yangilash kerak.
Doimiy ishlashi uchun serverga ko'chiring va `.env` ga `WEBAPP_URL=https://sizning-domeningiz` yozing.

## Render'da (doimiy, bepul)

Loyihada `render.yaml` bor: Render undan bepul web service va bepul Postgres bazani o'zi yaratadi.
Render'da bot **webhook** rejimida ishlaydi: 15 daqiqa ishlatilmasa uxlaydi, Telegram'dan xabar kelsa yoki Mini App ochilsa,
taxminan 1 daqiqada uyg'onadi. Ma'lumotlar Postgres'da saqlanadi, shuning uchun uxlaganda yo'qolmaydi.

1. Kodni GitHub'ga yuklang, Render'da **New → Blueprint** orqali shu repo'ni tanlang.
2. Render so'raganda `BOT_TOKEN` ga BotFather bergan tokenni kiriting.
3. Deploy tugagach, xizmat manzili (`https://qorodam-bot-xxxx.onrender.com`) chiqadi. Uni BotFather'ga qo'ying:
   `/mybots` → bot → **Bot Settings** → **Configure Mini App** → **Enable Mini App**.
   Menyu tugmasi va webhook'ni bot o'zi sozlaydi.

Muhim: Render'ning bepul Postgres bazasi muddatli. Muddati tugashidan oldin pullik tarifga o'ting yoki boshqa bazaga ko'chiring.

## Guruhda o'ynash

Botni guruhga qo'shing va `/qorodam` yozing. Chiqqan **⛄ O'ynash** tugmasini bosgan har bir a'zo guruhning umumiy qor odamiga qor qo'shadi.

## Buyruqlar

| Buyruq | Vazifasi |
|---|---|
| `/start` | O'yinni boshlash |
| `/qorodam` | Qor odam kartasi va O'ynash tugmasi |
| `/qor` | Chatning o'zidan qor qo'shish |
| `/reyting` | Reyting |
| `/yordam` | Qoidalar |
| `/story` | Storyga qo'yish yo'riqnomasi va 9:16 rasm |
| `/stat` | 📊 Statistika (faqat admin) |
| `/ruxsat` | Reytingdan yozish ruxsatlari: `/ruxsat @username` yoki `/ruxsat 123456` (faqat admin) |
| `/ruxsat_ol` | Ruxsatni olib tashlash: `/ruxsat_ol @username` (faqat admin) |
| `/post` | Hammaga post yuborish (faqat admin) |

Admin — Render > Environment dagi `ADMIN_IDS` (Telegram ID, bir nechta bo'lsa vergul bilan).

## Story bonusi

- Har bir o'yinchining shaxsiy story havolasi bor: `t.me/<bot>?start=s_<ID>`. Mini App'dagi **📲 Storyga qo'yish**
  tugmasi Telegram story oynasini 9:16 rasm va shu havola bilan ochadi (`/story.png`).
- Havoladan birinchi odam kirishi bilan story egasiga **+30 kg** (avtomatik). Hech kim kirmasa, egasi skrinshot yuboradi —
  admin yoki `/ruxsat` berilgan odam ✅ bossa **+30 kg**. Story bonusi **7 kunda 1 marta**.
- Storydan kirgan har bir yangi odamga **+20 kg**, birinchisiga **+50 kg**. Story egasi har biri uchun odatdagi taklif bonusini oladi.
- Telegram botlarga storyni ko'rishga ruxsat bermaydi, shuning uchun tekshiruv havola yoki skrinshot orqali.

## Admin statistikasi va reyting

- Admin kartasida **📊 Statistika**: foydalanuvchilar, faollar, kirdi/chiqdi (bloklaganlar, qaytganlar, guruhlar),
  qor, takliflar, story, viktorina, bosqichlar va 7 kunlik jadval.
- Mini App reytingida hamma o'yinchilar ko'rinadi (50 tadan yuklanadi). Admin va ruxsat berilganlar o'yinchi ustiga
  bossa, uning lichkasi ochiladi; boshqalarga ID va username yuborilmaydi.

## Sinash

```
python tests/simulate.py        # bot buyruqlari, guruh, taklif, erish
python tests/test_miniapp.py    # Mini App API, xavfsizlik, ekran skrinshotlari
python tests/test_admin.py      # statistika, ruxsatlar, tuzatishlar
python tests/test_story.py      # story bonuslari
```

## Fayllar

- `bot.py`: bot, veb-server va tunnelni ishga tushiradi
- `webapi.py`: Mini App API (Telegram imzosini tekshiradi)
- `webapp/index.html`: Mini App ekrani
- `game.py`: o'yin qoidalari
- `db.py`: ma'lumotlar bazasi (SQLite, `qorodam.db`)
- `render.py`: chatga yuboriladigan qor odam rasmi
- `texts.py`: bot matnlari
