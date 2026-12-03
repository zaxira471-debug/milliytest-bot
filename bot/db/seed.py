"""Initial Milliy Sertifikat subjects, topics, and textbook materials seed."""

from __future__ import annotations

import sqlite3
from typing import Any

from bot.db.database import Database

SEED_DATA: list[dict[str, Any]] = [
    {
        "slug": "matematika",
        "name": "Matematika",
        "emoji": "📐",
        "description": "Milliy sertifikat matematika fani asosiy va murakkab bo'limlari",
        "topics": [
            {
                "title": "Logarifm va ko'rsatkichli tenglamalar",
                "difficulty_level": "Yuqori",
                "description": "Logarifmik tenglama, tengsizlik va asos almashtirish usullari.",
                "materials": [
                    {
                        "title": "11-sinf Algebra: Logarifmik funksiyalar",
                        "material_type": "textbook",
                        "pages_hint": "42–68-betlar",
                        "description": "Asosiy xossalar, aniqlanish sohasi (O'QS) va tengsizlik yechish.",
                    },
                    {
                        "title": "Logarifm formulalari — tezkor jadval",
                        "material_type": "link",
                        "url": "https://uzedu.uz",
                        "description": "Imtihon oldidan takrorlash uchun qisqa formulalar to'plami.",
                    },
                ],
            },
            {
                "title": "Trigonometriya va teskari funksiyalar",
                "difficulty_level": "Yuqori",
                "description": "Trigonometrik ayniyatlar, arcsin/arccos va ildiz tanlash.",
                "materials": [
                    {
                        "title": "10-sinf Algebra: Trigonometrik tenglamalar",
                        "material_type": "textbook",
                        "pages_hint": "75–112-betlar",
                        "description": "Birlik aylana yordamida oraliqdagi ildizlarni topish.",
                    },
                ],
            },
            {
                "title": "Hosila va uning tatbiqlari",
                "difficulty_level": "O'rta",
                "description": "Ekstremum, o'sish-kamayish oraliqlari va urinma tenglamasi.",
                "materials": [
                    {
                        "title": "11-sinf Algebra: Hosila va funksiya tadqiqi",
                        "material_type": "textbook",
                        "pages_hint": "95–134-betlar",
                        "description": "Maksimum va minimum qiymatlarni topish masalalari.",
                    },
                ],
            },
            {
                "title": "Integral va yuzalarni hisoblash",
                "difficulty_level": "Yuqori",
                "description": "Aniq integral, egri chiziqli trapetsiya yuzi va hajmlar.",
                "materials": [
                    {
                        "title": "11-sinf Algebra: Boshlang'ich funksiya va integral",
                        "material_type": "textbook",
                        "pages_hint": "140–178-betlar",
                        "description": "Nyuton–Leybnits formulasi va murakkab shakllar yuzi.",
                    },
                ],
            },
            {
                "title": "Stereometriya (fazoviy jismlar)",
                "difficulty_level": "Yuqori",
                "description": "Prizma, piramida, silindr, konus va kesim yuzalari.",
                "materials": [
                    {
                        "title": "11-sinf Geometriya: Ko'pyoqlar va aylanish jismlari",
                        "material_type": "textbook",
                        "pages_hint": "28–89-betlar",
                        "description": "Ikki yoqli burchak va fazoda masofa topish.",
                    },
                ],
            },
            {
                "title": "Kombinatorika va ehtimollar nazariyasi",
                "difficulty_level": "O'rta",
                "description": "O'rinlashtirish, guruhlash, shartli ehtimollik masalalari.",
                "materials": [
                    {
                        "title": "9–11-sinf: Ehtimollar nazariyasi asoslari",
                        "material_type": "textbook",
                        "pages_hint": "182–208-betlar",
                        "description": "Bernulli formulasi va klassik ehtimollik misollari.",
                    },
                ],
            },
            {
                "title": "Parametrli tenglama va tengsizliklar",
                "difficulty_level": "Yuqori",
                "description": "Yechimlar sonini grafik va analitik usulda tekshirish.",
                "materials": [
                    {
                        "title": "Parametrli masalalarni grafik yechish qo'llanmasi",
                        "material_type": "plan",
                        "pages_hint": "Kuniga 5 ta masala",
                        "description": "Kvadrat uchhad ildizlari joylashuvi bo'yicha 4 ta qoidani yodlash.",
                    },
                ],
            },
        ],
    },
    {
        "slug": "ingliz-tili",
        "name": "Ingliz tili",
        "emoji": "🇬🇧",
        "description": "CEFR / Milliy sertifikat (Reading, Listening, Grammar, Writing)",
        "topics": [
            {
                "title": "Reading: Inference & Author's Tone",
                "difficulty_level": "Yuqori",
                "description": "Matnda yashirin berilgan fikr va muallif munosabatini aniqlash.",
                "materials": [
                    {
                        "title": "CEFR B2–C1 Reading strategiyasi",
                        "material_type": "plan",
                        "pages_hint": "Part 4–5 mashqlar",
                        "description": "Kalit so'zlarni parol (paraphrase) orqali topish usuli.",
                    },
                ],
            },
            {
                "title": "Mixed Conditionals & Inversion",
                "difficulty_level": "Yuqori",
                "description": "Aralash shart ergash gaplar va inkor inversion tuzilmalar.",
                "materials": [
                    {
                        "title": "Advanced Grammar: Conditionals & Inversion",
                        "material_type": "textbook",
                        "pages_hint": "Unit 18–21",
                        "description": "Had I known / Not only did... tuzilmalari mashqlari.",
                    },
                ],
            },
            {
                "title": "Listening: Multiple Choice & Distractors",
                "difficulty_level": "O'rta",
                "description": "Chalg'ituvchi javoblarni ajratish va tez qayd olish.",
                "materials": [
                    {
                        "title": "Listening Part 3–4 amaliy tavsiyalar",
                        "material_type": "plan",
                        "pages_hint": "Kunlik 20 daqiqa audio",
                        "description": "Spiker fikrini o'zgartiradigan so'zlar (however, actually) ga e'tibor.",
                    },
                ],
            },
            {
                "title": "Writing Task 2: Argumentative Essay",
                "difficulty_level": "Yuqori",
                "description": "Cohesion/coherence, akademik leksika va aniq tezis tuzish.",
                "materials": [
                    {
                        "title": "CEFR Writing Essay tuzilmasi va bog'lovchilar",
                        "material_type": "textbook",
                        "pages_hint": "4 ta asosiy qism",
                        "description": "Introduction, 2 ta Body paragraph va Conclusion shabloni.",
                    },
                ],
            },
            {
                "title": "Academic Vocabulary & Collocations",
                "difficulty_level": "O'rta",
                "description": "Barqaror so'z birikmalari va fe'lli iboralar (phrasal verbs).",
                "materials": [
                    {
                        "title": "Top 300 B2–C1 Collocations",
                        "material_type": "plan",
                        "pages_hint": "Kuniga 15 ta ibora",
                        "description": "Kontekst ichida gap tuzib yodlash rejasi.",
                    },
                ],
            },
        ],
    },
    {
        "slug": "pedagogika",
        "name": "Pedagogika",
        "emoji": "📚",
        "description": "Attestatsiya va kasbiy sertifikat pedagogika-psixologiya mavzulari",
        "topics": [
            {
                "title": "Blum taksonomiyasi va o'quv maqsadlari",
                "difficulty_level": "O'rta",
                "description": "Bilish, tushunish, qo'llash, tahlil, sintez va baholash bosqichlari.",
                "materials": [
                    {
                        "title": "Pedagogik mahorat: Blum taksonomiyasi jadvali",
                        "material_type": "textbook",
                        "pages_hint": "24–38-betlar",
                        "description": "Har bir bosqichga mos fe'llar va topshiriq turlari.",
                    },
                ],
            },
            {
                "title": "Formativ va Summativ baholash",
                "difficulty_level": "O'rta",
                "description": "Kriterial baholash, rubrikalar va qayta aloqa (feedback).",
                "materials": [
                    {
                        "title": "Zamonaviy baholash metodikasi",
                        "material_type": "textbook",
                        "pages_hint": "51–74-betlar",
                        "description": "Rubrika tuzish va o'quvchi rivojini kuzatish.",
                    },
                ],
            },
            {
                "title": "Ta'lim qonunchiligi va me'yoriy hujjatlar",
                "difficulty_level": "Yuqori",
                "description": "Ta'lim to'g'risidagi qonun, DTS va kasb standartlari.",
                "materials": [
                    {
                        "title": "O'zbekiston ta'lim qonunchiligi konspekti",
                        "material_type": "link",
                        "url": "https://lex.uz",
                        "description": "Rasmiy hujjatlar va moddalar bo'yicha qisqa sharh.",
                    },
                ],
            },
            {
                "title": "Inklyuziv va shaxsga yo'naltirilgan ta'lim",
                "difficulty_level": "O'rta",
                "description": "Differensial yondashuv va har bir o'quvchi ehtiyojiga moslash.",
                "materials": [
                    {
                        "title": "Inklyuziv ta'lim asoslari",
                        "material_type": "textbook",
                        "pages_hint": "102–126-betlar",
                        "description": "Individual ta'lim trayektoriyasini tuzish misollari.",
                    },
                ],
            },
        ],
    },
    {
        "slug": "ona-tili",
        "name": "Ona tili va adabiyot",
        "emoji": "📖",
        "description": "Milliy sertifikat ona tili grammatikasi, badiiy matn va esse",
        "topics": [
            {
                "title": "Qo'shma gap turlari va tinish belgilari",
                "difficulty_level": "Yuqori",
                "description": "Bog'langan, ergashgan va bog'lovchisiz qo'shma gaplar.",
                "materials": [
                    {
                        "title": "9-sinf Ona tili: Sintaksis va punktuatsiya",
                        "material_type": "textbook",
                        "pages_hint": "35–90-betlar",
                        "description": "Ergash gap turlarini aniq savol bilan ajratish.",
                    },
                ],
            },
            {
                "title": "Badiiy san'atlar va g'azal tahlili",
                "difficulty_level": "Yuqori",
                "description": "Tashbeh, istiora, tajnis, tazod va aruz vazni asoslari.",
                "materials": [
                    {
                        "title": "Mumtoz adabiyot: Badiiy san'atlar lug'ati",
                        "material_type": "textbook",
                        "pages_hint": "12–48-betlar",
                        "description": "Navoiy va Bobur g'azallaridan namuna tahlillar.",
                    },
                ],
            },
            {
                "title": "Esse yozish mezonlari (Qisqa va tahliliy)",
                "difficulty_level": "O'rta",
                "description": "Mantiqiy izchillik, imlo va dalillash tuzilmasi.",
                "materials": [
                    {
                        "title": "Milliy sertifikat esse tekshiruv varag'i",
                        "material_type": "plan",
                        "pages_hint": "Haftasiga 2 ta esse",
                        "description": "Kirish, 2 ta asosli dalil va xulosa yozish tartibi.",
                    },
                ],
            },
        ],
    },
    {
        "slug": "fizika",
        "name": "Fizika",
        "emoji": "⚛️",
        "description": "Milliy sertifikat fizika masalalari va formulalar tizimi",
        "topics": [
            {
                "title": "Elektromagnetizm va induksiya",
                "difficulty_level": "Yuqori",
                "description": "Lorens kuchi, Faradey qonuni va o'zinduksiya masalalari.",
                "materials": [
                    {
                        "title": "11-sinf Fizika: Elektromagnit induksiya",
                        "material_type": "textbook",
                        "pages_hint": "54–88-betlar",
                        "description": "Magnit oqimi o'zgarishi va Lens qoidasi.",
                    },
                ],
            },
            {
                "title": "Termodinamika va molekulyar fizika",
                "difficulty_level": "O'rta",
                "description": "Ideal gaz holat tenglamasi, izojarayonlar va FIK.",
                "materials": [
                    {
                        "title": "10-sinf Fizika: Termodinamika asoslari",
                        "material_type": "textbook",
                        "pages_hint": "92–135-betlar",
                        "description": "P-V grafiklar ostidagi yuzani hisoblash orqali ish topish.",
                    },
                ],
            },
            {
                "title": "Kvant fizikasi va fotoeffekt",
                "difficulty_level": "O'rta",
                "description": "Eynshteyn tenglamasi, chiqish ishi va tormozlovchi kuchlanish.",
                "materials": [
                    {
                        "title": "11-sinf Fizika: Kvant hodisalari",
                        "material_type": "textbook",
                        "pages_hint": "165–194-betlar",
                        "description": "Foton energiyasi va qizil chegara formulalari.",
                    },
                ],
            },
        ],
    },
]


async def seed_initial_data(db: Database) -> dict[str, int]:
    """Populate initial Milliy Sertifikat subjects, topics and materials idempotently."""
    def _op(conn: sqlite3.Connection) -> dict[str, int]:
        added_subjects = 0
        added_topics = 0
        added_materials = 0

        for s_idx, subj in enumerate(SEED_DATA, start=1):
            row_s = conn.execute("SELECT id FROM subjects WHERE slug = ?", (subj["slug"],)).fetchone()
            if row_s is None:
                cur = conn.execute(
                    """
                    INSERT INTO subjects (slug, name, emoji, description, sort_order)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (subj["slug"], subj["name"], subj["emoji"], subj["description"], s_idx),
                )
                subject_id = int(cur.lastrowid)
                added_subjects += 1
            else:
                subject_id = int(row_s["id"])

            for t_idx, topic in enumerate(subj["topics"], start=1):
                row_t = conn.execute(
                    "SELECT id FROM topics WHERE subject_id = ? AND title = ?",
                    (subject_id, topic["title"]),
                ).fetchone()
                if row_t is None:
                    cur_t = conn.execute(
                        """
                        INSERT INTO topics (subject_id, title, description, difficulty_level, sort_order)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            subject_id,
                            topic["title"],
                            topic["description"],
                            topic["difficulty_level"],
                            t_idx,
                        ),
                    )
                    topic_id = int(cur_t.lastrowid)
                    added_topics += 1
                else:
                    topic_id = int(row_t["id"])

                for mat in topic.get("materials", []):
                    exists_m = conn.execute(
                        "SELECT 1 FROM materials WHERE topic_id = ? AND title = ?",
                        (topic_id, mat["title"]),
                    ).fetchone()
                    if exists_m is None:
                        conn.execute(
                            """
                            INSERT INTO materials (
                                topic_id, title, material_type, url, pages_hint, description
                            )
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                topic_id,
                                mat["title"],
                                mat["material_type"],
                                mat.get("url", ""),
                                mat.get("pages_hint", ""),
                                mat.get("description", ""),
                            ),
                        )
                        added_materials += 1

        return {
            "subjects": added_subjects,
            "topics": added_topics,
            "materials": added_materials,
        }

    return await db.run(_op)
