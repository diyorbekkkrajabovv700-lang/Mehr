# Mehr — o'zaro yordam platformasi

Yordamga muhtoj odamlar e'lon joylaydi, ko'ngillilar esa "Yordam beraman" deb javob beradi.

**Backend:** Python (Flask) + SQLite · **Frontend:** HTML/CSS + JavaScript (vanilla)

## Imkoniyatlar
- Ro'yxatdan o'tish / kirish (parollar xeshlangan, CSRF himoya)
- Yordam so'rash: toifa, hudud (14 ta viloyat), muhimlik darajasi
- E'lonlarni qidirish va filtrlash — sahifa qayta yuklanmasdan (AJAX)
- "Yordam beraman" — ko'ngilliga aloqa ma'lumoti ochiladi, egasi esa ko'ngillini ko'radi
- E'lonni "hal qilindi" deb belgilash, qayta ochish, o'chirish
- Shaxsiy kabinet: mening e'lonlarim va men yordam beryotganlar
- Animatsiyalar: scroll reveal, sanoq raqamlar, hero'da interaktiv nuqtalar to'ri, magnit tugmalar, ripple, toast xabarlar
- Qorong'i rejim (tizim sozlamasiga qarab), mobilga mos, `prefers-reduced-motion` hurmat qilinadi

## Ishga tushirish
```bash
pip install -r requirements.txt
python seed.py        # ixtiyoriy: namuna ma'lumotlar (demo@mehr.uz / demo123)
python app.py         # http://127.0.0.1:5000
```

## Production (server)
```bash
set MEHR_DEBUG=0
set MEHR_SECRET=uzun-tasodifiy-kalit
waitress-serve --host 0.0.0.0 --port 8000 app:app
```

## Tuzilma
```
app.py              — barcha marshrutlar, baza, autentifikatsiya
seed.py             — namuna ma'lumotlar
templates/          — Jinja2 shablonlar
static/css/style.css
static/js/main.js
mehr.db             — SQLite baza (avtomatik yaratiladi)
```
