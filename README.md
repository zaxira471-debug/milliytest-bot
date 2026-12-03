# MilliyTest Bot — "Qaysi mavzu qiyin? Birgalikda aniqlaymiz"

Milliy sertifikat va attestatsiya imtihonlariga tayyorlanuvchi o‘quvchilar hamda o‘qituvchilar uchun **to‘liq ishchi Telegram bot** (`Python 3.12` + `aiogram 3` + `SQLite` + `Pillow`).

---

## Asosiy imkoniyatlar

- **📚 Fan va mavzular kesimida ovoz berish:**
  - Tayyor Milliy sertifikat fanlari (`Matematika`, `Ingliz tili`, `Pedagogika`, `Ona tili va adabiyot`, `Fizika`) va ularning asosiy mavzulari bazaga oldindan kiritilgan (`bot/db/seed.py`).
  - Har bir mavzuda foydalanuvchi o‘z holatini belgilaydi: `🔴 Qiyin`, `🟡 O'rtacha`, `🟢 Oson`, `✅ O'zlashtirdim`.
- **🔥 TOP-10 eng qiyin mavzular:**
  - Umumiy, oxirgi **7 kun**, oxirgi **30 kun** va alohida **fan kesimida** reyting.
  - Telegram ichida **Pillow PNG grafik** sifatida yuklab olish tugmasi.
- **📊 Shaxsiy, haftalik va oylik statistika:**
  - Shaxsiy tayyorgarlik foizi (`Completion %`), fanlar bo‘yicha progress barlar va PNG hisobot.
  - Oxirgi 7 va 30 kunlik faollik grafigi.
- **📖 Darslik materiallari va 🗓 Shaxsiy tayyorlik rejasi:**
  - Har bir mavzuga biriktirilgan darslik betlari, qo‘llanmalar, havolalar va PDF fayllar.
  - Foydalanuvchi `"🔴 Qiyin"` deb belgilagan mavzular avtomatik ravishda shaxsiy kunlik tayyorlik rejasiga tushadi (`✅ O'zlashtirdim` bosilganda bajarilgan deb belgilanadi).
- **⏰ Kunlik eslatma va imtihon taymeri:**
  - Imtihon sanasini kiritish (`KK.OO.YYYY`) va necha kun qolganini hisoblash (`Calendar countdown`).
  - Istalgan soatga (`HH:MM`) kunlik eslatma yoqish (`Asia/Tashkent` vaqti bo‘yicha avtomatik fon xizmati).
- **👨‍🏫 O‘qituvchilar va Admin paneli:**
  - **Weak-topic insights:** o‘quvchilar eng ko‘p qiynalayotgan mavzular va materiali yetishmayotgan bo‘limlar ro‘yxati + PNG grafik.
  - Botning o‘zidan turib yangi fan, yangi mavzu va mavzuga **PDF fayl / havola / darslik sahifasi** qo‘shish (FSM orqali).

---

## Loyiha tuzilmasi

```text
milliytest-bot/
├── bot/
│   ├── config.py               # .env sozlamalari (BOT_TOKEN, ADMIN_IDS, TIMEZONE)
│   ├── main.py                 # Bot va background scheduler ishga tushirish nuqtasi
│   ├── db/
│   │   ├── database.py         # SQLite (WAL mode + foreign keys + async wrapper)
│   │   ├── models.py           # Users, Subjects, Topics, Votes, Materials, StudyPlans
│   │   └── seed.py             # Boshlang'ich fanlar, mavzular va darslik materiallari
│   ├── handlers/
│   │   ├── start.py            # /start, /help, bosh menyu
│   │   ├── subjects.py         # Fan → Mavzu → Ovoz berish oqimi
│   │   ├── top_topics.py       # TOP-10 eng qiyin mavzular va PNG grafik
│   │   ├── stats.py            # Shaxsiy/Haftalik/Oylik statistika va Tayyorlik rejasi
│   │   ├── materials.py        # Darslik materiallari va PDF/havola yuborish
│   │   ├── reminders.py        # Imtihon sanasi va kunlik eslatma FSM
│   │   └── teacher.py          # O'qituvchi analitikasi va kontent qo'shish FSM
│   ├── keyboards/
│   │   ├── callbacks.py        # Typed CallbackData sxemalari
│   │   └── menus.py            # Reply va Inline klaviaturalar
│   └── services/
│       ├── analytics.py        # TOP-10, statistika, study plan va teacher insights
│       ├── charts.py           # Pillow yordamida PNG grafiklar chizish
│       └── scheduler.py        # Kunlik eslatma background xizmati
├── deploy/
│   └── milliytest-bot.service  # VPS uchun systemd service fayli
├── tests/                      # Pytest avtotestlari (DB, analytics, charts, handlers, scheduler)
├── ARCHITECTURE.md             # Batafsil texnik arxitektura va Mermaid diagrammalar
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── run.py
```

Batafsil texnik sxema va ma'lumotlar bazasi diagrammalari [ARCHITECTURE.md](ARCHITECTURE.md) faylida keltirilgan.

---

## Tezkor ishga tushirish (Lokal yoki VPS)

### 1. Repozitoriyni yuklab olish va sozlash

```bash
git clone https://github.com/zaxira471-debug/milliytest-bot.git
cd milliytest-bot

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
```

`.env` faylini ochib `@BotFather` bergan tokenni va o‘zingizning Telegram ID ingizni kiriting:

```env
BOT_TOKEN=1234567890:AAF...sizning_tokeningiz
ADMIN_IDS=123456789
DB_PATH=data/milliytest.db
TIMEZONE=Asia/Tashkent
DEFAULT_REMINDER_TIME=20:00
```

### 2. Botni ishga tushirish

```bash
python -m bot.main
# yoki
python run.py
```

Birinchi ishga tushishda `data/milliytest.db` avtomatik yaratiladi va boshlang‘ich fanlar, mavzular hamda materiallar bilan to‘ldiriladi.

### 3. Docker orqali ishga tushirish

```bash
cp .env.example .env
# .env ichiga BOT_TOKEN yozing
docker compose up -d --build
```

### 4. VPS da `systemd` bilan doimiy ishga tushirish

`deploy/milliytest-bot.service` faylini `/etc/systemd/system/milliytest-bot.service` ga nusxalab yoqing:

```bash
sudo cp deploy/milliytest-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now milliytest-bot
```

---

## Testlarni tekshirish

```bash
pytest -v
```
