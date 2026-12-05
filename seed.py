"""Namuna ma'lumotlar bilan bazani to'ldirish (ixtiyoriy).

    python seed.py

Demo hisob: demo@mehr.uz / demo123
"""
import sqlite3
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

from app import DB_PATH, init_db

USERS = [
    ("Dilnoza Karimova", "demo@mehr.uz", "+998 90 111 22 33", "Toshkent shahri"),
    ("Akmal Yusupov", "akmal@mehr.uz", "+998 91 222 33 44", "Samarqand"),
    ("Madina Rahimova", "madina@mehr.uz", "+998 93 333 44 55", "Farg'ona"),
    ("Jasur Tursunov", "jasur@mehr.uz", "+998 94 444 55 66", "Toshkent shahri"),
]

REQUESTS = [
    (0, "Keksa qo'shnimizga oziq-ovqat yetkazib berish kerak",
     "Chilonzor 9-kvartalda yolg'iz yashovchi 82 yoshli onaxonga haftasiga bir marta bozordan non, sut va sabzavot olib berib turadigan odam kerak. Pulini o'zlari beradilar, faqat olib borish kerak.",
     "food", "Toshkent shahri", "normal", "@dilnoza_k", 30),
    (1, "Shoshilinch: II(-) qon guruhi kerak",
     "Samarqand viloyat ko'p tarmoqli shifoxonasida operatsiya uchun II manfiy qon guruhi kerak. Donorlar viloyat qon quyish markaziga borishlari mumkin. Iltimos, tarqating!",
     "blood", "Samarqand", "high", "+998 91 222 33 44", 2),
    (2, "5-sinf o'quvchisiga matematikadan bepul yordam",
     "Farzandim matematikadan ortda qolyapti, haftada 2 marta onlayn 1 soatdan tushuntirib beradigan talaba yoki o'qituvchi izlayapmiz. Imkoniyatimiz cheklangan.",
     "education", "Farg'ona", "low", "@madina_r", 120),
    (3, "Nogironlik aravachasidagi akamni shifoxonaga olib borish",
     "Har seshanba kuni ertalab soat 9:00 da Yunusoboddan Respublika shoshilinch tibbiy yordam markaziga olib borib, qaytarib kelish kerak. Kattaroq mashina bo'lsa yaxshi.",
     "transport", "Toshkent shahri", "normal", "+998 94 444 55 66", 300),
    (1, "Qishki kiyimlar — 3 bola uchun",
     "Ko'p bolali oila uchun 4, 7 va 10 yoshli bolalarga qishki kurtka va etik kerak. Ishlatilgan bo'lsa ham bo'ladi, faqat toza va butun bo'lsin.",
     "clothes", "Samarqand", "normal", "@akmal_y", 900),
    (2, "Insulin topishda yordam",
     "Dorixonalarda kerakli insulin turi tugab qolgan. Qayerda borligini bilsangiz yoki ortiqchasi bo'lsa, xabar bering. Retsept bor.",
     "medicine", "Farg'ona", "high", "+998 93 333 44 55", 45),
]


def main():
    init_db()
    db = sqlite3.connect(DB_PATH)
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        print("Bazada allaqachon ma'lumot bor — seed o'tkazib yuborildi.")
        return
    now = datetime.now(timezone.utc)
    fmt = "%Y-%m-%d %H:%M:%S"
    ids = []
    for name, email, phone, region in USERS:
        cur = db.execute(
            "INSERT INTO users (name, email, phone, region, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (name, email, phone, region, generate_password_hash("demo123"), now.strftime(fmt)),
        )
        ids.append(cur.lastrowid)
    for owner, title, desc, cat, region, urg, contact, mins_ago in REQUESTS:
        db.execute(
            """INSERT INTO help_requests (user_id, title, description, category, region, urgency, contact, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (ids[owner], title, desc, cat, region, urg, contact, (now - timedelta(minutes=mins_ago)).strftime(fmt)),
        )
    # bitta taklif va bitta hal qilingan e'lon
    db.execute("INSERT INTO offers (request_id, helper_id, message, created_at) VALUES (1, ?, ?, ?)",
               (ids[3], "Shanba kunlari olib bora olaman.", now.strftime(fmt)))
    db.execute("UPDATE help_requests SET status = 'in_progress' WHERE id = 1")
    db.execute("INSERT INTO offers (request_id, helper_id, message, created_at) VALUES (5, ?, ?, ?)",
               (ids[0], "Bolalarimning kiyimlari bor, olib boraman.", now.strftime(fmt)))
    db.execute("UPDATE help_requests SET status = 'resolved', resolved_at = ? WHERE id = 5", (now.strftime(fmt),))
    db.commit()
    db.close()
    print("Namuna ma'lumotlar qo'shildi. Demo: demo@mehr.uz / demo123")


if __name__ == "__main__":
    main()
