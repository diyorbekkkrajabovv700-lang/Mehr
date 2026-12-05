"""
Mehr — o'zaro yordam platformasi.
Odamlar yordam so'rab e'lon joylaydi, ko'ngillilar esa yordam berishni taklif qiladi.

Ishga tushirish:
    pip install -r requirements.txt
    python app.py
"""
import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template,
    request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("MEHR_DB", os.path.join(BASE_DIR, "mehr.db"))
SECRET_FILE = os.path.join(BASE_DIR, ".secret_key")


def load_secret_key():
    env = os.environ.get("MEHR_SECRET")
    if env:
        return env
    if os.path.exists(SECRET_FILE):
        with open(SECRET_FILE, encoding="utf-8") as f:
            return f.read().strip()
    key = secrets.token_hex(32)
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        f.write(key)
    return key


app = Flask(__name__)
app.config.update(
    SECRET_KEY=load_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)

CATEGORIES = {
    "food": ("Oziq-ovqat", "🍞"),
    "medicine": ("Dori-darmon", "💊"),
    "blood": ("Qon topshirish", "🩸"),
    "education": ("Ta'lim", "📚"),
    "transport": ("Transport", "🚗"),
    "clothes": ("Kiyim-kechak", "🧥"),
    "household": ("Uy yumushlari", "🏠"),
    "other": ("Boshqa", "🤝"),
}

REGIONS = [
    "Toshkent shahri", "Toshkent viloyati", "Andijon", "Buxoro", "Farg'ona",
    "Jizzax", "Xorazm", "Namangan", "Navoiy", "Qashqadaryo",
    "Qoraqalpog'iston", "Samarqand", "Sirdaryo", "Surxondaryo",
]

URGENCY = {
    "low": "Shoshilinch emas",
    "normal": "Oddiy",
    "high": "Shoshilinch",
}

STATUS = {
    "open": "Ochiq",
    "in_progress": "Yordam berilmoqda",
    "resolved": "Hal qilindi",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT,
    region TEXT,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS help_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    region TEXT NOT NULL,
    urgency TEXT NOT NULL DEFAULT 'normal',
    contact TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL REFERENCES help_requests(id) ON DELETE CASCADE,
    helper_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(request_id, helper_id)
);

CREATE INDEX IF NOT EXISTS idx_req_status ON help_requests(status);
CREATE INDEX IF NOT EXISTS idx_req_created ON help_requests(created_at);
"""


# ---------------------------------------------------------------- DB helpers

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.executescript(SCHEMA)
        cols = {r[1] for r in db.execute("PRAGMA table_info(users)")}
        if "is_admin" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- auth / csrf

def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    if "user" not in g:
        g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if g.user is None:
            session.clear()
    return g.user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Davom etish uchun tizimga kiring.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            return redirect(url_for("login", next=request.path))
        if not user["is_admin"]:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


@app.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token")
        if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
            abort(400, "CSRF token noto'g'ri. Sahifani yangilab qayta urinib ko'ring.")


@app.context_processor
def inject_globals():
    return {
        "current_user": current_user(),
        "csrf_token": csrf_token,
        "CATEGORIES": CATEGORIES,
        "REGIONS": REGIONS,
        "URGENCY": URGENCY,
        "STATUS": STATUS,
        "year": datetime.now().year,
    }


@app.template_filter("timeago")
def timeago(value):
    if not value:
        return ""
    dt = datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    sec = int((datetime.now(timezone.utc) - dt).total_seconds())
    if sec < 60:
        return "hozirgina"
    if sec < 3600:
        return f"{sec // 60} daqiqa oldin"
    if sec < 86400:
        return f"{sec // 3600} soat oldin"
    if sec < 86400 * 30:
        return f"{sec // 86400} kun oldin"
    return dt.strftime("%d.%m.%Y")


# ---------------------------------------------------------------- queries

def fetch_stats():
    db = get_db()
    row = db.execute(
        """
        SELECT
          (SELECT COUNT(*) FROM help_requests) AS total,
          (SELECT COUNT(*) FROM help_requests WHERE status = 'resolved') AS resolved,
          (SELECT COUNT(*) FROM help_requests WHERE status != 'resolved') AS active,
          (SELECT COUNT(DISTINCT helper_id) FROM offers) AS helpers
        """
    ).fetchone()
    return dict(row)


def query_requests(q="", category="", region="", status="", limit=60):
    sql = """
        SELECT r.*, u.name AS author_name,
               (SELECT COUNT(*) FROM offers o WHERE o.request_id = r.id) AS offer_count
        FROM help_requests r JOIN users u ON u.id = r.user_id
        WHERE 1 = 1
    """
    params = []
    if q:
        sql += " AND (r.title LIKE ? OR r.description LIKE ?)"
        like = f"%{q}%"
        params += [like, like]
    if category in CATEGORIES:
        sql += " AND r.category = ?"
        params.append(category)
    if region in REGIONS:
        sql += " AND r.region = ?"
        params.append(region)
    if status in STATUS:
        sql += " AND r.status = ?"
        params.append(status)
    else:
        sql += " AND r.status != 'resolved'"
    sql += """
        ORDER BY CASE r.urgency WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                 r.created_at DESC
        LIMIT ?
    """
    params.append(limit)
    return get_db().execute(sql, params).fetchall()


def get_request_or_404(req_id):
    row = get_db().execute(
        """SELECT r.*, u.name AS author_name FROM help_requests r
           JOIN users u ON u.id = r.user_id WHERE r.id = ?""",
        (req_id,),
    ).fetchone()
    if row is None:
        abort(404)
    return row


# ---------------------------------------------------------------- pages

@app.route("/")
def index():
    stats = fetch_stats()
    latest = query_requests(limit=6)
    return render_template("index.html", stats=stats, latest=latest)


@app.route("/requests")
def requests_list():
    args = {k: request.args.get(k, "").strip() for k in ("q", "category", "region", "status")}
    items = query_requests(**args)
    return render_template("requests.html", items=items, filters=args)


@app.route("/api/requests")
def api_requests():
    args = {k: request.args.get(k, "").strip() for k in ("q", "category", "region", "status")}
    items = query_requests(**args)
    html = render_template("_cards.html", items=items)
    return jsonify({"count": len(items), "html": html})


@app.route("/api/stats")
def api_stats():
    return jsonify(fetch_stats())


@app.route("/requests/new", methods=["GET", "POST"])
@login_required
def new_request():
    user = current_user()
    form = {"contact": user["phone"] or "", "region": user["region"] or ""}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in
                ("title", "description", "category", "region", "urgency", "contact")}
        errors = []
        if not (5 <= len(form["title"]) <= 120):
            errors.append("Sarlavha 5–120 belgi bo'lishi kerak.")
        if not (20 <= len(form["description"]) <= 2000):
            errors.append("Tavsif 20–2000 belgi bo'lishi kerak.")
        if form["category"] not in CATEGORIES:
            errors.append("Toifani tanlang.")
        if form["region"] not in REGIONS:
            errors.append("Hududni tanlang.")
        if form["urgency"] not in URGENCY:
            errors.append("Muhimlik darajasini tanlang.")
        if not (5 <= len(form["contact"]) <= 100):
            errors.append("Aloqa ma'lumotini kiriting (telefon yoki Telegram).")
        if errors:
            for e in errors:
                flash(e, "error")
        else:
            db = get_db()
            cur = db.execute(
                """INSERT INTO help_requests
                   (user_id, title, description, category, region, urgency, contact, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (user["id"], form["title"], form["description"], form["category"],
                 form["region"], form["urgency"], form["contact"], now_iso()),
            )
            db.commit()
            flash("E'loningiz joylandi. Tez orada kimdir yordam beradi degan umiddamiz.", "success")
            return redirect(url_for("request_detail", req_id=cur.lastrowid))
    return render_template("new_request.html", form=form)


@app.route("/requests/<int:req_id>")
def request_detail(req_id):
    item = get_request_or_404(req_id)
    db = get_db()
    offers = db.execute(
        """SELECT o.*, u.name AS helper_name, u.phone AS helper_phone, u.email AS helper_email
           FROM offers o JOIN users u ON u.id = o.helper_id
           WHERE o.request_id = ? ORDER BY o.created_at""",
        (req_id,),
    ).fetchall()
    user = current_user()
    is_owner = user is not None and user["id"] == item["user_id"]
    my_offer = None
    if user is not None:
        my_offer = next((o for o in offers if o["helper_id"] == user["id"]), None)
    # Aloqa ma'lumoti faqat egasi va yordam taklif qilganlarga ko'rinadi
    can_see_contact = is_owner or my_offer is not None
    return render_template(
        "request_detail.html", item=item, offers=offers, is_owner=is_owner,
        my_offer=my_offer, can_see_contact=can_see_contact,
    )


@app.route("/requests/<int:req_id>/offer", methods=["POST"])
@login_required
def offer_help(req_id):
    item = get_request_or_404(req_id)
    user = current_user()
    if item["user_id"] == user["id"]:
        flash("O'z e'loningizga yordam taklif qila olmaysiz.", "error")
    elif item["status"] == "resolved":
        flash("Bu e'lon allaqachon hal qilingan.", "info")
    else:
        message = request.form.get("message", "").strip()[:500]
        db = get_db()
        try:
            db.execute(
                "INSERT INTO offers (request_id, helper_id, message, created_at) VALUES (?, ?, ?, ?)",
                (req_id, user["id"], message, now_iso()),
            )
            if item["status"] == "open":
                db.execute("UPDATE help_requests SET status = 'in_progress' WHERE id = ?", (req_id,))
            db.commit()
            flash("Rahmat! Endi aloqa ma'lumotlari sizga ochiq — bog'laning.", "success")
        except sqlite3.IntegrityError:
            flash("Siz bu e'longa allaqachon yordam taklif qilgansiz.", "info")
    return redirect(url_for("request_detail", req_id=req_id))


@app.route("/requests/<int:req_id>/withdraw", methods=["POST"])
@login_required
def withdraw_offer(req_id):
    item = get_request_or_404(req_id)
    db = get_db()
    db.execute("DELETE FROM offers WHERE request_id = ? AND helper_id = ?", (req_id, current_user()["id"]))
    left = db.execute("SELECT COUNT(*) FROM offers WHERE request_id = ?", (req_id,)).fetchone()[0]
    if left == 0 and item["status"] == "in_progress":
        db.execute("UPDATE help_requests SET status = 'open' WHERE id = ?", (req_id,))
    db.commit()
    flash("Taklifingiz bekor qilindi.", "info")
    return redirect(url_for("request_detail", req_id=req_id))


@app.route("/requests/<int:req_id>/resolve", methods=["POST"])
@login_required
def resolve_request(req_id):
    item = get_request_or_404(req_id)
    if item["user_id"] != current_user()["id"]:
        abort(403)
    db = get_db()
    if item["status"] == "resolved":
        db.execute("UPDATE help_requests SET status = 'open', resolved_at = NULL WHERE id = ?", (req_id,))
        flash("E'lon qayta ochildi.", "info")
    else:
        db.execute("UPDATE help_requests SET status = 'resolved', resolved_at = ? WHERE id = ?", (now_iso(), req_id))
        flash("Ajoyib! Muammo hal bo'lganidan xursandmiz.", "success")
    db.commit()
    return redirect(url_for("request_detail", req_id=req_id))


@app.route("/requests/<int:req_id>/delete", methods=["POST"])
@login_required
def delete_request(req_id):
    item = get_request_or_404(req_id)
    user = current_user()
    if item["user_id"] != user["id"] and not user["is_admin"]:
        abort(403)
    db = get_db()
    db.execute("DELETE FROM help_requests WHERE id = ?", (req_id,))
    db.commit()
    flash("E'lon o'chirildi.", "info")
    if user["is_admin"] and item["user_id"] != user["id"]:
        return redirect(url_for("admin_panel"))
    return redirect(url_for("profile"))


# ---------------------------------------------------------------- admin

@app.route("/admin")
@admin_required
def admin_panel():
    db = get_db()
    stats = fetch_stats()
    stats["users"] = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    users = db.execute(
        """SELECT u.*,
                  (SELECT COUNT(*) FROM help_requests r WHERE r.user_id = u.id) AS req_count,
                  (SELECT COUNT(*) FROM offers o WHERE o.helper_id = u.id) AS offer_count
           FROM users u ORDER BY u.created_at DESC"""
    ).fetchall()
    reqs = db.execute(
        """SELECT r.*, u.name AS author_name,
                  (SELECT COUNT(*) FROM offers o WHERE o.request_id = r.id) AS offer_count
           FROM help_requests r JOIN users u ON u.id = r.user_id
           ORDER BY r.created_at DESC"""
    ).fetchall()
    return render_template("admin.html", stats=stats, users=users, reqs=reqs)


@app.route("/admin/users/<int:user_id>/toggle-admin", methods=["POST"])
@admin_required
def admin_toggle(user_id):
    if user_id == current_user()["id"]:
        flash("O'zingizdan admin huquqini ololmaysiz.", "error")
    else:
        db = get_db()
        db.execute("UPDATE users SET is_admin = 1 - is_admin WHERE id = ?", (user_id,))
        db.commit()
        flash("Foydalanuvchi huquqi o'zgartirildi.", "success")
    return redirect(url_for("admin_panel", tab="users"))


@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    if user_id == current_user()["id"]:
        flash("O'z hisobingizni bu yerdan o'chira olmaysiz.", "error")
    else:
        db = get_db()
        db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        db.commit()
        flash("Foydalanuvchi va uning e'lonlari o'chirildi.", "info")
    return redirect(url_for("admin_panel", tab="users"))


@app.route("/profile")
@login_required
def profile():
    user = current_user()
    db = get_db()
    my_requests = db.execute(
        """SELECT r.*, (SELECT COUNT(*) FROM offers o WHERE o.request_id = r.id) AS offer_count
           FROM help_requests r WHERE r.user_id = ? ORDER BY r.created_at DESC""",
        (user["id"],),
    ).fetchall()
    my_help = db.execute(
        """SELECT r.*, u.name AS author_name, o.created_at AS offered_at,
                  (SELECT COUNT(*) FROM offers x WHERE x.request_id = r.id) AS offer_count
           FROM offers o JOIN help_requests r ON r.id = o.request_id
           JOIN users u ON u.id = r.user_id
           WHERE o.helper_id = ? ORDER BY o.created_at DESC""",
        (user["id"],),
    ).fetchall()
    return render_template("profile.html", my_requests=my_requests, my_help=my_help)


@app.route("/about")
def about():
    return render_template("about.html")


# ---------------------------------------------------------------- auth routes

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def safe_next(target):
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("index")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("index"))
    form = {}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("name", "email", "phone", "region")}
        form["email"] = form["email"].lower()
        password = request.form.get("password", "")
        errors = []
        if not (2 <= len(form["name"]) <= 60):
            errors.append("Ism 2–60 belgi bo'lishi kerak.")
        if not EMAIL_RE.match(form["email"]):
            errors.append("Email manzil noto'g'ri.")
        if len(password) < 6:
            errors.append("Parol kamida 6 belgidan iborat bo'lsin.")
        if form["region"] and form["region"] not in REGIONS:
            errors.append("Hudud noto'g'ri.")
        db = get_db()
        if not errors and db.execute("SELECT 1 FROM users WHERE email = ?", (form["email"],)).fetchone():
            errors.append("Bu email bilan allaqachon ro'yxatdan o'tilgan.")
        if errors:
            for e in errors:
                flash(e, "error")
        else:
            cur = db.execute(
                "INSERT INTO users (name, email, phone, region, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (form["name"], form["email"], form["phone"][:30], form["region"],
                 generate_password_hash(password), now_iso()),
            )
            db.commit()
            session.clear()
            session["user_id"] = cur.lastrowid
            flash(f"Xush kelibsiz, {form['name']}!", "success")
            return redirect(safe_next(request.args.get("next")))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("index"))
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Qaytganingiz bilan, {user['name']}!", "success")
            return redirect(safe_next(request.args.get("next")))
        flash("Email yoki parol noto'g'ri.", "error")
    return render_template("login.html", email=email)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Tizimdan chiqdingiz.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------- errors

@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, message="Sahifa topilmadi."), 404


@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403, message="Bu amalni bajarishga ruxsatingiz yo'q."), 403


@app.errorhandler(400)
def bad_request(e):
    return render_template("error.html", code=400, message=getattr(e, "description", "Noto'g'ri so'rov.")), 400


init_db()


def create_superuser():
    """Terminal orqali super user (admin) yaratish yoki mavjudini admin qilish."""
    import getpass
    print("=== Super user yaratish ===")
    email = input("Email: ").strip().lower()
    if not EMAIL_RE.match(email):
        raise SystemExit("Email noto'g'ri.")
    with sqlite3.connect(DB_PATH) as db:
        row = db.execute("SELECT id, name FROM users WHERE email = ?", (email,)).fetchone()
        if row:
            db.execute("UPDATE users SET is_admin = 1 WHERE id = ?", (row[0],))
            print(f"'{row[1]}' endi admin.")
            return
        name = input("Ism: ").strip() or "Admin"
        pw = getpass.getpass("Parol: ")
        if len(pw) < 6:
            raise SystemExit("Parol kamida 6 belgi bo'lsin.")
        if pw != getpass.getpass("Parolni takrorlang: "):
            raise SystemExit("Parollar mos emas.")
        db.execute(
            "INSERT INTO users (name, email, password_hash, created_at, is_admin) VALUES (?, ?, ?, ?, 1)",
            (name, email, generate_password_hash(pw), now_iso()),
        )
    print("Super user yaratildi. Endi saytga kirib /admin sahifasini oching.")


@app.cli.command("createsuperuser")
def createsuperuser_cmd():
    """flask --app app createsuperuser"""
    create_superuser()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "createsuperuser":
        create_superuser()
        raise SystemExit
    debug = os.environ.get("MEHR_DEBUG", "1") == "1"
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=debug)
