#!/usr/bin/env python3
"""Urban Bags backend v2 - pure Python standard library (no pip install needed).

Run:    python3 server.py        ->  http://localhost:8000
Admin:  /admin  (password is printed on first start and saved in .admin_password,
        or set your own with the ADMIN_PASSWORD environment variable)
"""
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
DB_PATH = os.path.join(BASE, "urbanbags.db")
PORT = int(os.environ.get("PORT", 8000))

SHIPPING_FLAT = 250          # PKR
FREE_SHIPPING_OVER = 8000    # PKR
SESSION_TTL = 30 * 24 * 3600
ADMIN_TTL = 8 * 3600
ORDER_STATUSES = ("pending", "confirmed", "shipped", "delivered", "cancelled")
PAYMENTS = ("cod", "card", "easypaisa", "jazzcash")
COUPONS = {
    "WELCOME10": {"type": "percent", "value": 10, "label": "10% off"},
    "FREESHIP": {"type": "freeship", "label": "Free shipping"},
}

mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/avif", ".avif")
mimetypes.add_type("text/javascript", ".js")

# The 12 sample products shipped in earlier versions. They are replaced by the photo catalog below
# the first time the new version starts (matched by name, so products you added yourself stay).
OLD_SEED_NAMES = (
    "Metro Backpack", "Campus Pro Backpack", "Daily Roll Backpack", "Cloud Crossbody", "Street Sling",
    "Olive Mini Crossbody", "Everyday Tote", "Market Tote", "Studio Tote", "Work Mode Laptop Bag",
    "Brief Slim Laptop Bag", "Commuter Laptop Sleeve Bag",
)
OLD_SEED_REVIEW_PREFIXES = ("Mera Metro Backpack", "Laptop bag ka padding", "Tan crossbody ka colour", "Tote bag mein 3 books")

# name, style, price (PKR), colour, badge, description, bestseller, photo file in static/images/products/
# NOTE: prices and stock below are SAMPLE values - change them in the Admin panel.
SEED_PRODUCTS = [
    ("Croc Chain Top-Handle Bag", "handbag", 6499, "white", "Best Seller",
     "Croc-embossed top-handle bag with gold zips, a gold chain and a wide detachable shoulder strap. Dress it up or carry it daily.",
     1, "croc-top-handle.jpg"),
    ("Illustrated Art Tote", "tote", 3999, "red", "New",
     "Bold red structured tote with a hand-illustrated print and two sturdy top handles. A conversation starter.",
     0, "art-tote.jpg"),
    ("Bow Mini Crossbody", "crossbody", 2999, "red", "Best Seller",
     "Cute mini bag with a cream bow, top handle and gold chain strap. Fits your phone, cards and lip balm.",
     1, "bow-mini-crossbody.jpg"),
    ("Lace Cutout Evening Bag", "shoulder", 4499, "black", "",
     "Black bag with floral cutout detailing and tassel accents. A statement piece for weddings and dinners.",
     0, "lace-cutout-bag.jpg"),
    ("Feather Print School Backpack", "backpack", 4299, "black", "New",
     "Roomy multi-compartment backpack with a colourful feather print, side bottle pocket and a matching pencil pouch.",
     0, "feather-backpack.jpg"),
    ("Sport Daypack", "backpack", 3499, "red", "Best Seller",
     "Bold red backpack with multiple zip compartments and padded straps. Made for college, gym and weekend trips.",
     1, "sport-daypack.jpg"),
    ("3-Piece Handbag Set", "handbag", 7499, "blue", "Best Seller",
     "Matching trio: a bucket-style tote with tassel, a chain crossbody and a clutch pouch. Great value and a great gift.",
     1, "handbag-set-3pc.jpg"),
    ("Black & White Street Backpack", "backpack", 4999, "black", "",
     "Two-tone backpack with a buckle front pocket, multiple zips and padded straps for everyday carry.",
     0, "bw-street-backpack.jpg"),
    ("Grey Flap Handbag", "handbag", 4999, "grey", "",
     "Structured flap bag with a metal top handle, gold-tone clasp detail and a long detachable shoulder strap.",
     0, "grey-flap-handbag.jpg"),
    ("Croc Baguette Shoulder Bag", "shoulder", 2799, "multi", "Best Seller",
     "Trendy baguette shoulder bag with a croc texture. Available in black, green, brown, lilac, yellow and white.",
     1, "croc-baguette.jpg"),
    ("Lace Floral Handbag", "handbag", 5499, "beige", "New",
     "Elegant beige handbag with lace floral panels, gold hardware, twin handles and a long strap.",
     0, "lace-floral-handbag.jpg"),
    ("Barrel Crossbody Bag", "crossbody", 3799, "cream", "",
     "Barrel-shaped cream bag with twin handles and a wide printed strap for easy hands-free carrying.",
     0, "barrel-crossbody.jpg"),
    ("Gold Marble Tote", "tote", 4499, "white", "",
     "White tote with gold crackle detailing, metallic handles and a detachable strap.",
     0, "marble-tote.jpg"),
    ("Floral Canvas Tote", "tote", 1999, "multi", "",
     "Lightweight printed tote bags in green, navy and mustard florals. Perfect for groceries, classes and picnics.",
     0, "floral-tote.jpg"),
    ("Bow & Heart Shoulder Bag", "shoulder", 3299, "black", "",
     "Soft black shoulder bag with ribbon bows and a heart charm. Compact, cute and everyday-ready.",
     0, "bow-heart-shoulder.jpg"),
    ("Tan Boxy Handbag", "handbag", 5999, "tan", "",
     "Classic tan boxy bag with a top handle and an adjustable crossbody strap. Goes with everything.",
     0, "tan-boxy-handbag.jpg"),
    ("Pastel Charm Backpack", "backpack", 3999, "multi", "New",
     "Soft pastel backpacks with a front zip pocket and cute bear charms. Available in mint, lilac, cream and more.",
     0, "pastel-backpack.jpg"),
]

# SAMPLE reviews so the page is not empty. Replace them with real customer reviews before going live.
SEED_REVIEWS = [
    ("Ayesha K.", "Student, Lahore", 5, "Backpack ka colour aur quality dono pasand aaye. Roz college le jati hoon aur ab tak koi masla nahi aaya!"),
    ("Hamza R.", "Software Engineer, Karachi", 5, "Backpack mein laptop aur charger aaram se aa jata hai. Straps comfortable hain aur look bhi sleek hai."),
    ("Sana M.", "Designer, Islamabad", 5, "Handbag ka colour bilkul pictures jaisa hai. Gift ke liye perfect tha, delivery bhi fast thi."),
    ("Usman T.", "MBA Student, Multan", 4, "Tote mein books aur lunch aaram se aa jate hain. Highly recommend."),
]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{10,16}$")
IMG_EXTS = ("jpg", "jpeg", "png", "webp", "avif", "svg")


class ApiError(Exception):
    def __init__(self, msg, status=400):
        super().__init__(msg)
        self.msg, self.status = msg, status


# ------------------------------------------------------------------ database
def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def add_column(conn, table, col, decl):
    if not any(r[1] == col for r in conn.execute(f"PRAGMA table_info({table})")):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")


def init_db():
    conn = db()
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, style TEXT NOT NULL, price INTEGER NOT NULL,
        color TEXT NOT NULL, badge TEXT DEFAULT '', description TEXT,
        bestseller INTEGER DEFAULT 0, stock INTEGER DEFAULT 50, image TEXT);
    CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS reviews(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, role TEXT, rating INTEGER, text TEXT, created REAL, product_id INTEGER);
    CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, phone TEXT, email TEXT, address TEXT, city TEXT,
        payment TEXT, subtotal INTEGER, shipping INTEGER, total INTEGER,
        status TEXT DEFAULT 'pending', created REAL,
        discount INTEGER DEFAULT 0, coupon TEXT, user_id INTEGER);
    CREATE TABLE IF NOT EXISTS order_items(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER, product_id INTEGER, name TEXT, price INTEGER, qty INTEGER);
    CREATE TABLE IF NOT EXISTS subscribers(
        id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE, created REAL);
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT UNIQUE, phone TEXT,
        salt TEXT, pw_hash TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS sessions(
        token TEXT PRIMARY KEY, user_id INTEGER, created REAL);
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT, phone TEXT,
        message TEXT, created REAL);
    """)
    # upgrade databases created by the first version of the site
    add_column(conn, "reviews", "product_id", "INTEGER")
    add_column(conn, "orders", "discount", "INTEGER DEFAULT 0")
    add_column(conn, "orders", "coupon", "TEXT")
    add_column(conn, "orders", "user_id", "INTEGER")
    add_column(conn, "products", "image", "TEXT")
    # photo catalog (version 2). Fresh databases get it directly; databases from earlier versions get the
    # old sample products swapped out. Old orders keep their item names/prices, and product ids are never reused.
    if conn.execute("SELECT value FROM meta WHERE key='catalog'").fetchone() is None:
        marks = ",".join("?" * len(OLD_SEED_NAMES))
        conn.execute(f"DELETE FROM products WHERE name IN ({marks})", OLD_SEED_NAMES)
        for pre in OLD_SEED_REVIEW_PREFIXES:
            conn.execute("DELETE FROM reviews WHERE product_id IS NULL AND text LIKE ?", (pre + "%",))
        conn.executemany(
            "INSERT INTO products(name,style,price,color,badge,description,bestseller,image) VALUES(?,?,?,?,?,?,?,?)",
            SEED_PRODUCTS)
        conn.executemany(
            "INSERT INTO reviews(name,role,rating,text,created) VALUES(?,?,?,?,?)",
            [(n, r, s_, t, time.time()) for n, r, s_, t in SEED_REVIEWS])
        conn.execute("INSERT INTO meta(key,value) VALUES('catalog','2')")
    conn.commit()
    conn.close()


# ------------------------------------------------------------------ security helpers
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()
    return salt, h


def admin_password():
    pw = os.environ.get("ADMIN_PASSWORD")
    if pw:
        return pw
    path = os.path.join(BASE, ".admin_password")
    if os.path.isfile(path):
        with open(path) as f:
            return f.read().strip()
    pw = secrets.token_urlsafe(9)
    with open(path, "w") as f:
        f.write(pw)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return pw


ADMIN_TOKENS = {}   # token -> expiry
_hits = {}


def rate_limited(key, limit, window):
    now = time.time()
    arr = [t for t in _hits.get(key, []) if now - t < window]
    if len(arr) >= limit:
        _hits[key] = arr
        return True
    arr.append(now)
    _hits[key] = arr
    return False


def norm_phone(p):
    return re.sub(r"\D", "", p or "")[-10:]


def find_image(*parts):
    """URL of static/images/<parts>.<ext>. Real photos (jpg/png/webp) win over the built-in svg art,
    so dropping e.g. static/images/products/1.jpg replaces product 1's picture automatically."""
    base = os.path.join(STATIC, "images", *parts)
    for ext in IMG_EXTS:
        path = f"{base}.{ext}"
        if os.path.isfile(path):
            return "/images/" + "/".join(parts) + f".{ext}?v={int(os.path.getmtime(path))}"
    return None


RASTER_EXTS = ("jpg", "jpeg", "png", "webp", "avif")


def product_image(pid, fname=None):
    """Picture for a product. Priority: your own override static/images/products/<id>.jpg (png/webp/...)
    > the photo named in the database > an old <id>.svg drawing."""
    folder = os.path.join(STATIC, "images", "products")
    for ext in RASTER_EXTS:
        path = os.path.join(folder, f"{pid}.{ext}")
        if os.path.isfile(path):
            return f"/images/products/{pid}.{ext}?v={int(os.path.getmtime(path))}"
    if fname:
        name = os.path.basename(str(fname))
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return f"/images/products/{name}?v={int(os.path.getmtime(path))}"
    return find_image("products", str(pid))


# ------------------------------------------------------------------ pricing
def build_quote(conn, items, coupon_code, strict):
    """Price a cart from DB prices only. strict=True raises on any problem (used for real orders)."""
    if not isinstance(items, list) or not items or len(items) > 30:
        raise ApiError("Cart khali hai")
    merged = {}
    for it in items:
        try:
            pid, qty = int(it["id"]), int(it["qty"])
        except (KeyError, TypeError, ValueError):
            raise ApiError("Cart item galat hai")
        if not 1 <= qty <= 10:
            raise ApiError("Product ya quantity galat hai")
        merged[pid] = min(10, merged.get(pid, 0) + qty)
    lines, warnings, subtotal = [], [], 0
    for pid, qty in merged.items():
        row = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if not row:
            if strict:
                raise ApiError("Cart mein ek product ab available nahi hai")
            warnings.append(f"Product #{pid} ab available nahi hai")
            continue
        if row["stock"] < qty:
            msg = (f"{row['name']} ka stock kam hai (sirf {row['stock']} bache)" if row["stock"] > 0
                   else f"{row['name']} out of stock hai")
            if strict:
                raise ApiError(msg, 409)
            warnings.append(msg)
        subtotal += row["price"] * qty
        lines.append({"id": row["id"], "name": row["name"], "price": row["price"], "qty": qty,
                      "color": row["color"], "style": row["style"], "stock": row["stock"],
                      "image": product_image(row["id"], row["image"])})
    discount, free_ship, coupon, coupon_error = 0, False, None, None
    code = (coupon_code or "").strip().upper()
    if code:
        c = COUPONS.get(code)
        if not c:
            coupon_error = "Ye coupon code sahi nahi hai"
            if strict:
                raise ApiError(coupon_error)
        else:
            coupon = code
            if c["type"] == "percent":
                discount = subtotal * c["value"] // 100
            else:
                free_ship = True
    after = subtotal - discount
    shipping = 0 if (not lines or free_ship or after >= FREE_SHIPPING_OVER) else SHIPPING_FLAT
    return {"lines": lines, "subtotal": subtotal, "discount": discount, "shipping": shipping,
            "total": after + shipping, "coupon": coupon, "coupon_error": coupon_error,
            "coupon_label": COUPONS[coupon]["label"] if coupon else None, "warnings": warnings}


def order_with_items(conn, row):
    d = dict(row)
    d["items"] = [dict(i) for i in conn.execute(
        "SELECT product_id,name,price,qty FROM order_items WHERE order_id=?", (d["id"],))]
    return d


# ------------------------------------------------------------------ HTTP handler
class Handler(BaseHTTPRequestHandler):
    server_version = "UrbanBags/2.0"

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")
        super().end_headers()

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

    # ---------- helpers ----------
    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 100_000:
                raise ApiError("Request bohat bari hai", 413)
            data = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, json.JSONDecodeError):
            raise ApiError("invalid JSON")
        if not isinstance(data, dict):
            raise ApiError("invalid JSON")
        return data

    def ip(self):
        return self.client_address[0]

    def current_user(self):
        h = self.headers.get("Authorization", "")
        if not h.startswith("Bearer "):
            return None
        tok = h[7:].strip()
        if not tok:
            return None
        conn = db()
        row = conn.execute(
            "SELECT u.id,u.name,u.email,u.phone FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token=? AND s.created>?", (tok, time.time() - SESSION_TTL)).fetchone()
        conn.close()
        return dict(row) if row else None

    def require_user(self):
        u = self.current_user()
        if not u:
            raise ApiError("Pehle login karein", 401)
        return u

    def require_admin(self):
        tok = self.headers.get("X-Admin-Token", "")
        exp = ADMIN_TOKENS.get(tok)
        if not tok or not exp or exp < time.time():
            raise ApiError("Admin login zaroori hai", 401)

    # ---------- routing ----------
    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def route(self, method):
        url = urlparse(self.path)
        path, qs = url.path, parse_qs(url.query)
        try:
            if path.startswith("/api/"):
                data = self.read_json() if method == "POST" else {}
                return self.api(method, path, qs, data)
            if method != "GET":
                raise ApiError("not found", 404)
            return self.serve_static(path)
        except ApiError as e:
            self.send_json({"error": e.msg}, e.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # never leak internals to the browser
            print("ERROR", repr(e))
            try:
                self.send_json({"error": "Server mein masla aa gaya. Thori der baad try karein."}, 500)
            except Exception:
                pass

    def api(self, method, path, qs, d):
        if method == "GET":
            if path == "/api/products":
                return self.api_products(qs)
            m = re.fullmatch(r"/api/products/(\d+)", path)
            if m:
                return self.api_product(int(m.group(1)))
            if path == "/api/meta":
                return self.api_meta()
            if path == "/api/reviews":
                return self.api_reviews(qs)
            if path == "/api/me":
                return self.send_json({"user": self.require_user()})
            if path == "/api/my-orders":
                return self.api_my_orders()
            if path == "/api/admin/orders":
                return self.api_admin_orders()
            if path == "/api/admin/messages":
                return self.api_admin_messages()
        else:
            routes = {
                "/api/quote": self.api_quote, "/api/orders": self.api_create_order,
                "/api/subscribe": self.api_subscribe, "/api/reviews": self.api_add_review,
                "/api/register": self.api_register, "/api/login": self.api_login,
                "/api/logout": self.api_logout, "/api/contact": self.api_contact,
                "/api/track": self.api_track, "/api/admin/login": self.api_admin_login,
            }
            if path in routes:
                return routes[path](d)
            m = re.fullmatch(r"/api/admin/orders/(\d+)/status", path)
            if m:
                return self.api_admin_status(int(m.group(1)), d)
            m = re.fullmatch(r"/api/admin/products/(\d+)", path)
            if m:
                return self.api_admin_product(int(m.group(1)), d)
        raise ApiError("not found", 404)

    # ---------- catalogue ----------
    def api_products(self, qs):
        where, params = [], []
        q = (qs.get("q", [""])[0]).strip()[:80]
        if q:
            where.append("(name LIKE ? OR description LIKE ? OR style LIKE ? OR color LIKE ?)")
            params += [f"%{q}%"] * 4
        for field in ("style", "color"):
            vals = [v for v in qs.get(field, []) if v]
            if vals:
                where.append(f"{field} IN ({','.join('?' * len(vals))})")
                params += vals
        try:
            if qs.get("min_price", [""])[0]:
                where.append("price >= ?")
                params.append(int(qs["min_price"][0]))
            if qs.get("max_price", [""])[0]:
                where.append("price <= ?")
                params.append(int(qs["max_price"][0]))
        except ValueError:
            raise ApiError("bad price")
        if qs.get("bestseller", [""])[0] == "1":
            where.append("bestseller = 1")
        order = {"price_asc": "price ASC", "price_desc": "price DESC",
                 "name": "name ASC"}.get(qs.get("sort", [""])[0], "bestseller DESC, id ASC")
        sql = "SELECT * FROM products"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY " + order
        conn = db()
        rows = [dict(r) for r in conn.execute(sql, params)]
        conn.close()
        for r in rows:
            r["image"] = product_image(r["id"], r["image"])
        self.send_json({"products": rows, "count": len(rows)})

    def api_product(self, pid):
        conn = db()
        row = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        conn.close()
        if not row:
            raise ApiError("Product nahi mila", 404)
        p = dict(row)
        p["image"] = product_image(p["id"], p["image"])
        self.send_json(p)

    def api_meta(self):
        conn = db()
        styles = [r[0] for r in conn.execute("SELECT DISTINCT style FROM products ORDER BY style")]
        colors = [r[0] for r in conn.execute("SELECT DISTINCT color FROM products ORDER BY color")]
        lo, hi = conn.execute("SELECT MIN(price), MAX(price) FROM products").fetchone()
        conn.close()
        self.send_json({"styles": styles, "colors": colors, "min_price": lo, "max_price": hi,
                        "shipping_flat": SHIPPING_FLAT, "free_shipping_over": FREE_SHIPPING_OVER,
                        "hero": find_image("hero"),
                        "category_images": {s: find_image("categories", s) for s in styles}})

    # ---------- reviews / newsletter / contact ----------
    def api_reviews(self, qs):
        conn = db()
        pid = qs.get("product_id", [""])[0]
        if pid.isdigit():
            rows = conn.execute("SELECT name,role,rating,text,created FROM reviews WHERE product_id=? "
                                "ORDER BY id DESC LIMIT 30", (int(pid),))
        else:
            rows = conn.execute("SELECT name,role,rating,text,created FROM reviews ORDER BY id DESC LIMIT 12")
        out = [dict(r) for r in rows]
        conn.close()
        self.send_json({"reviews": out})

    def api_add_review(self, d):
        if rate_limited(f"review:{self.ip()}", 5, 600):
            raise ApiError("Bohat zyada reviews. Thori der baad try karein.", 429)
        name = str(d.get("name", "")).strip()[:60]
        text = str(d.get("text", "")).strip()[:400]
        try:
            rating = int(d.get("rating", 5))
        except (TypeError, ValueError):
            rating = 0
        if not name or len(text) < 5 or not 1 <= rating <= 5:
            raise ApiError("Naam, review text aur 1-5 rating zaroori hain.")
        pid = None
        conn = db()
        if d.get("product_id") not in (None, ""):
            try:
                pid = int(d["product_id"])
            except (TypeError, ValueError):
                conn.close()
                raise ApiError("Product galat hai")
            if not conn.execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone():
                conn.close()
                raise ApiError("Product nahi mila", 404)
        conn.execute("INSERT INTO reviews(name,role,rating,text,created,product_id) VALUES(?,?,?,?,?,?)",
                     (name, str(d.get("role", ""))[:60], rating, text, time.time(), pid))
        conn.commit()
        conn.close()
        self.send_json({"ok": True}, 201)

    def api_subscribe(self, d):
        email = str(d.get("email", "")).strip().lower()[:120]
        if not EMAIL_RE.match(email):
            raise ApiError("Valid email likhein.")
        conn = db()
        conn.execute("INSERT OR IGNORE INTO subscribers(email,created) VALUES(?,?)", (email, time.time()))
        conn.commit()
        conn.close()
        self.send_json({"ok": True, "coupon": "WELCOME10"})

    def api_contact(self, d):
        if rate_limited(f"contact:{self.ip()}", 5, 600):
            raise ApiError("Bohat zyada messages. Thori der baad try karein.", 429)
        name = str(d.get("name", "")).strip()[:80]
        email = str(d.get("email", "")).strip()[:120]
        phone = str(d.get("phone", "")).strip()[:20]
        msg = str(d.get("message", "")).strip()[:2000]
        if len(name) < 2 or not EMAIL_RE.match(email) or len(msg) < 10:
            raise ApiError("Naam, sahi email aur kam az kam 10 harf ka message likhein.")
        conn = db()
        conn.execute("INSERT INTO messages(name,email,phone,message,created) VALUES(?,?,?,?,?)",
                     (name, email, phone, msg, time.time()))
        conn.commit()
        conn.close()
        self.send_json({"ok": True}, 201)

    # ---------- accounts ----------
    def new_session(self, conn, uid):
        conn.execute("DELETE FROM sessions WHERE created<?", (time.time() - SESSION_TTL,))
        tok = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO sessions(token,user_id,created) VALUES(?,?,?)", (tok, uid, time.time()))
        return tok

    def api_register(self, d):
        if rate_limited(f"auth:{self.ip()}", 10, 600):
            raise ApiError("Bohat zyada koshishein. Thori der baad try karein.", 429)
        name = str(d.get("name", "")).strip()[:80]
        email = str(d.get("email", "")).strip().lower()[:120]
        phone = str(d.get("phone", "")).strip()[:20]
        pw = str(d.get("password", ""))
        errs = []
        if len(name) < 2:
            errs.append("Naam likhein")
        if not EMAIL_RE.match(email):
            errs.append("Valid email likhein")
        if phone and not PHONE_RE.match(phone):
            errs.append("Phone number theek nahi hai")
        if len(pw) < 8 or len(pw) > 100:
            errs.append("Password kam az kam 8 harf ka hona chahiye")
        if errs:
            raise ApiError(", ".join(errs))
        salt, h = hash_pw(pw)
        conn = db()
        try:
            cur = conn.execute("INSERT INTO users(name,email,phone,salt,pw_hash,created) VALUES(?,?,?,?,?,?)",
                               (name, email, phone, salt, h, time.time()))
        except sqlite3.IntegrityError:
            conn.close()
            raise ApiError("Is email se account pehle se bana hua hai. Login karein.", 409)
        uid = cur.lastrowid
        tok = self.new_session(conn, uid)
        conn.commit()
        conn.close()
        self.send_json({"token": tok, "user": {"id": uid, "name": name, "email": email, "phone": phone}}, 201)

    def api_login(self, d):
        if rate_limited(f"auth:{self.ip()}", 10, 600):
            raise ApiError("Bohat zyada koshishein. Thori der baad try karein.", 429)
        email = str(d.get("email", "")).strip().lower()[:120]
        pw = str(d.get("password", ""))[:100]
        conn = db()
        row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        salt = row["salt"] if row else "00" * 16
        _, h = hash_pw(pw, salt)
        if not row or not hmac.compare_digest(h, row["pw_hash"]):
            conn.close()
            raise ApiError("Email ya password galat hai", 401)
        tok = self.new_session(conn, row["id"])
        conn.commit()
        conn.close()
        self.send_json({"token": tok, "user": {"id": row["id"], "name": row["name"],
                                               "email": row["email"], "phone": row["phone"]}})

    def api_logout(self, d):
        h = self.headers.get("Authorization", "")
        if h.startswith("Bearer "):
            conn = db()
            conn.execute("DELETE FROM sessions WHERE token=?", (h[7:].strip(),))
            conn.commit()
            conn.close()
        self.send_json({"ok": True})

    def api_my_orders(self):
        u = self.require_user()
        conn = db()
        rows = conn.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 50", (u["id"],)).fetchall()
        out = [order_with_items(conn, r) for r in rows]
        conn.close()
        self.send_json({"orders": out})

    # ---------- cart / orders ----------
    def api_quote(self, d):
        conn = db()
        try:
            q = build_quote(conn, d.get("items"), d.get("coupon"), strict=False)
        finally:
            conn.close()
        self.send_json(q)

    def api_create_order(self, d):
        if rate_limited(f"order:{self.ip()}", 10, 600):
            raise ApiError("Bohat zyada orders. Thori der baad try karein.", 429)
        cust = {k: str(d.get(k, "")).strip() for k in ("name", "phone", "email", "address", "city")}
        payment = d.get("payment", "cod")
        errs = []
        if len(cust["name"]) < 2:
            errs.append("Naam likhein")
        if not PHONE_RE.match(cust["phone"]):
            errs.append("Valid phone number likhein")
        if cust["email"] and not EMAIL_RE.match(cust["email"]):
            errs.append("Email theek nahi hai")
        if len(cust["address"]) < 8:
            errs.append("Poora address likhein")
        if len(cust["city"]) < 2:
            errs.append("City likhein")
        if payment not in PAYMENTS:
            errs.append("Payment method select karein")
        if errs:
            raise ApiError(", ".join(errs))
        cust = {"name": cust["name"][:80], "phone": cust["phone"][:20], "email": cust["email"][:120],
                "address": cust["address"][:300], "city": cust["city"][:60]}
        user = self.current_user()
        conn = db()
        try:
            conn.execute("BEGIN IMMEDIATE")
            q = build_quote(conn, d.get("items"), d.get("coupon"), strict=True)
            cur = conn.execute(
                "INSERT INTO orders(name,phone,email,address,city,payment,subtotal,shipping,total,discount,coupon,user_id,created) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (cust["name"], cust["phone"], cust["email"], cust["address"], cust["city"], payment,
                 q["subtotal"], q["shipping"], q["total"], q["discount"], q["coupon"],
                 user["id"] if user else None, time.time()))
            oid = cur.lastrowid
            for ln in q["lines"]:
                ok = conn.execute("UPDATE products SET stock = stock - ? WHERE id=? AND stock >= ?",
                                  (ln["qty"], ln["id"], ln["qty"])).rowcount
                if not ok:
                    raise ApiError(f"{ln['name']} ka stock kam hai", 409)
                conn.execute("INSERT INTO order_items(order_id,product_id,name,price,qty) VALUES(?,?,?,?,?)",
                             (oid, ln["id"], ln["name"], ln["price"], ln["qty"]))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        self.send_json({"ok": True, "order_id": oid, "subtotal": q["subtotal"], "discount": q["discount"],
                        "shipping": q["shipping"], "total": q["total"]}, 201)

    def api_track(self, d):
        if rate_limited(f"track:{self.ip()}", 20, 600):
            raise ApiError("Bohat zyada koshishein. Thori der baad try karein.", 429)
        try:
            oid = int(str(d.get("order_id", "")).strip().lstrip("#"))
        except ValueError:
            raise ApiError("Order number sahi likhein")
        phone = norm_phone(str(d.get("phone", "")))
        conn = db()
        row = conn.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not row or len(phone) < 10 or norm_phone(row["phone"]) != phone:
            conn.close()
            raise ApiError("Is order number aur phone se koi order nahi mila", 404)
        o = order_with_items(conn, row)
        conn.close()
        keep = ("id", "status", "created", "city", "payment", "subtotal", "discount", "shipping", "total", "items")
        self.send_json({"order": {k: o[k] for k in keep}})

    # ---------- admin ----------
    def api_admin_login(self, d):
        if rate_limited(f"admin:{self.ip()}", 5, 600):
            raise ApiError("Bohat zyada koshishein. Thori der baad try karein.", 429)
        if not hmac.compare_digest(str(d.get("password", "")), admin_password()):
            raise ApiError("Password galat hai", 401)
        now = time.time()
        for t in [t for t, e in ADMIN_TOKENS.items() if e < now]:
            del ADMIN_TOKENS[t]
        tok = secrets.token_urlsafe(32)
        ADMIN_TOKENS[tok] = now + ADMIN_TTL
        self.send_json({"token": tok})

    def api_admin_orders(self):
        self.require_admin()
        conn = db()
        rows = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 300").fetchall()
        orders = [order_with_items(conn, r) for r in rows]
        revenue = conn.execute("SELECT COALESCE(SUM(total),0) FROM orders WHERE status!='cancelled'").fetchone()[0]
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM orders WHERE status='pending'").fetchone()[0]
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        conn.close()
        self.send_json({"orders": orders, "stats": {"orders": count, "revenue": revenue,
                                                    "pending": pending, "users": users},
                        "statuses": list(ORDER_STATUSES)})

    def api_admin_messages(self):
        self.require_admin()
        conn = db()
        rows = [dict(r) for r in conn.execute("SELECT * FROM messages ORDER BY id DESC LIMIT 100")]
        conn.close()
        self.send_json({"messages": rows})

    def api_admin_status(self, oid, d):
        self.require_admin()
        status = d.get("status")
        if status not in ORDER_STATUSES:
            raise ApiError("Status galat hai")
        conn = db()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()
            if not row:
                raise ApiError("Order nahi mila", 404)
            if row["status"] == "cancelled" and status != "cancelled":
                raise ApiError("Cancelled order dobara active nahi ho sakta", 409)
            if status == "cancelled" and row["status"] != "cancelled":
                for it in conn.execute("SELECT product_id,qty FROM order_items WHERE order_id=?", (oid,)):
                    conn.execute("UPDATE products SET stock = stock + ? WHERE id=?", (it["qty"], it["product_id"]))
            conn.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        self.send_json({"ok": True})

    def api_admin_product(self, pid, d):
        self.require_admin()
        sets, params = [], []
        try:
            if "price" in d:
                price = int(d["price"])
                if not 1 <= price <= 1_000_000:
                    raise ValueError
                sets.append("price=?")
                params.append(price)
            if "stock" in d:
                stock = int(d["stock"])
                if not 0 <= stock <= 100_000:
                    raise ValueError
                sets.append("stock=?")
                params.append(stock)
        except (TypeError, ValueError):
            raise ApiError("Price ya stock ki value galat hai")
        if not sets:
            raise ApiError("Kuch change nahi kiya")
        conn = db()
        n = conn.execute(f"UPDATE products SET {','.join(sets)} WHERE id=?", params + [pid]).rowcount
        conn.commit()
        conn.close()
        if not n:
            raise ApiError("Product nahi mila", 404)
        self.send_json({"ok": True})

    # ---------- static files / pages ----------
    def serve_static(self, raw_path):
        path = unquote(raw_path)
        if len(path) > 1:
            path = path.rstrip("/")
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        full = os.path.normpath(os.path.join(STATIC, rel))
        status = 200
        if not full.startswith(STATIC + os.sep):
            full = ""
        elif not os.path.isfile(full) and "." not in os.path.basename(rel) and os.path.isfile(full + ".html"):
            full += ".html"          # clean URLs: /shop -> shop.html
        if not full or not os.path.isfile(full):
            status = 404
            full = os.path.join(STATIC, "404.html")
            if not os.path.isfile(full):
                body = b"Page not found"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        with open(full, "rb") as f:
            body = f.read()
        self.send_response(status)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or "javascript" in ctype else ""))
        self.send_header("Content-Length", str(len(body)))
        if ctype.startswith("image/") or ctype.startswith("font/"):
            self.send_header("Cache-Control", "public, max-age=3600")
        else:
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    init_db()
    pw = admin_password()
    print(f"Urban Bags chal raha hai: http://localhost:{PORT}")
    print(f"Admin panel:             http://localhost:{PORT}/admin   (password: {pw})")
    try:
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except OSError as e:
        print(f"Server start nahi hua ({e}). Port {PORT} pehle se use mein ho sakta hai; doosra port try karein: PORT=5000 python3 server.py")
    except KeyboardInterrupt:
        print("\nServer band.")
