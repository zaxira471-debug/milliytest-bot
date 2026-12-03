# MilliyTest Bot — Texnik Arxitektura va Sxema

Ushbu hujjat **MilliyTest Bot** ("Qaysi mavzu qiyin? Birgalikda aniqlaymiz") Telegram botining to‘liq tizim sxemasi, ma'lumotlar bazasi modeli, foydalanuvchi oqimlari va fon xizmatlarini tushuntiradi.

---

## 1. Umumiy arxitektura sxemasi

```mermaid
flowchart TB
    TG["Telegram Bot API<br/>(Foydalanuvchi / O'qituvchi / Admin)"] <--> DP["aiogram 3.15 Dispatcher<br/>(bot/main.py)"]

    subgraph Handlers["Handlerlar (bot/handlers/)"]
        H1["start.py<br/>Bosh menyu & Loyiha haqida"]
        H2["subjects.py<br/>Fan → Mavzu → Ovoz berish"]
        H3["top_topics.py<br/>TOP-10 & Filtrlar"]
        H4["stats.py<br/>Shaxsiy / Haftalik / Oylik / Reja"]
        H5["materials.py<br/>Darsliklar, PDF, Havolalar"]
        H6["reminders.py<br/>Imtihon taymeri & Eslatmalar"]
        H7["teacher.py<br/>O'qituvchi analitikasi & Kontent FSM"]
    end

    DP --> Handlers

    subgraph Services["Servislar (bot/services/)"]
        S1["analytics.py<br/>TOP-10, 7d/30d, Progress, Study Plan"]
        S2["charts.py<br/>Pillow PNG grafik generator"]
        S3["scheduler.py<br/>Kunlik eslatma va taymer (asyncio)"]
    end

    Handlers --> Services
    Handlers --> Repo["Repository (bot/db/models.py)"]
    Services --> Repo

    Repo --> DB["Database Async Wrapper<br/>(bot/db/database.py — WAL + Lock)"]
    DB --> SQLite[("SQLite<br/>data/milliytest.db")]
    S3 --> TG
```

---

## 2. Foydalanuvchi oqimi (User Flow)

```mermaid
flowchart LR
    A["/start"] --> B["Fan tanlash"]
    B --> C["Mavzu tanlash (Pagination)"]
    C --> D{"Qiyinlikka ovoz berish"}
    D -->|"🔴 Qiyin"| E["Avtomatik Shaxsiy rejaga qo'shiladi"]
    D -->|"🟡 O'rtacha / 🟢 Oson"| F["Statistika yangilanadi"]
    D -->|"✅ O'zlashtirdim"| G["Shaxsiy rejadagi band yopiladi"]
    C --> H["📖 Mavzu materiallari (Darslik / PDF / Link)"]
    E --> I["🗓 Kunlik Tayyorlik Rejasi"]
    I --> J["⏰ Eslatma va Imtihon Taymeri"]
```

---

## 3. Ma'lumotlar bazasi sxemasi (SQLite ERD)

```mermaid
erDiagram
    users ||--o{ votes : casts
    users ||--o{ vote_events : logs
    users ||--o{ study_plans : owns
    subjects ||--o{ topics : contains
    topics ||--o{ votes : receives
    topics ||--o{ vote_events : records
    topics ||--o{ materials : attaches
    topics ||--o{ study_plans : scheduled_in

    users {
        int user_id PK
        text username
        text full_name
        text role "student | teacher"
        text exam_date "YYYY-MM-DD"
        text reminder_time "HH:MM"
        int reminder_enabled
        text last_reminded_on "YYYY-MM-DD"
    }

    subjects {
        int id PK
        text slug UK
        text name UK
        text emoji
        int sort_order
        int is_active
    }

    topics {
        int id PK
        int subject_id FK
        text title
        text difficulty_level
        int sort_order
    }

    votes {
        int id PK
        int user_id FK
        int topic_id FK
        text status "hard | medium | easy | learned"
        text updated_at
    }

    vote_events {
        int id PK
        int user_id FK
        int topic_id FK
        text status
        text created_at
    }

    materials {
        int id PK
        int topic_id FK
        text title
        text material_type "textbook | pdf | link | video | plan"
        text url
        text telegram_file_id
        text pages_hint
    }

    study_plans {
        int id PK
        int user_id FK
        int topic_id FK
        int is_done
        text note
    }
```

### Nega ham `votes`, ham `vote_events` bor?
- `votes` (`UNIQUE(user_id, topic_id)`) — har bir foydalanuvchining joriy holatini saqlaydi, shuning uchun umumiy **TOP-10** da bir kishi bitta mavzuga ikki marta ovoz berib reytingni sun'iy oshirolmaydi.
- `vote_events` — vaqt bo'yicha o'zgarishlar tarixini saqlaydi, shuning uchun **Haftalik (7 kun)** va **Oylik (30 kun)** statistika va dinamika grafiklari aniq hisoblanadi.

---

## 4. Kunlik eslatma va taymer mexanizmi (`bot/services/scheduler.py`)

1. `ReminderScheduler` har `REMINDER_POLL_SECONDS` (standart `30` soniya) da ishlaydi.
2. `TIMEZONE` (standart `Asia/Tashkent`) bo'yicha joriy `HH:MM` va `YYYY-MM-DD` aniqlanadi.
3. `reminder_enabled = 1`, `reminder_time = HH:MM` va `last_reminded_on != today` bo'lgan foydalanuvchilarga xabar yuboriladi:
   - Imtihongacha necha kun qolgani (`exam_date - today`).
   - Foydalanuvchi `"🔴 Qiyin"` deb belgilagan top 3 mavzu.
4. Xabar muvaffaqiyatli ketgach `last_reminded_on = today` belgilanadi (bir kunda ikki marta yuborilmaydi).
5. Agar foydalanuvchi botni bloklagan bo'lsa (`TelegramForbiddenError`), `reminder_enabled` avtomatik `0` qilinadi.

---

## 5. Grafiklar (`bot/services/charts.py`)

Og'ir `matplotlib` o'rniga to'g'ridan-to'g'ri **Pillow (`PIL`)** ishlatilgan:
- `render_top_topics_chart` — TOP-10 eng qiyin mavzular gorizontal bar grafigi.
- `render_activity_chart` — Haftalik (7 kun) va oylik (30 kun) ovoz berish dinamikasi.
- `render_personal_progress_chart` — Foydalanuvchining shaxsiy tayyorgarlik darajasi va fanlar kesimidagi progress barlari.
