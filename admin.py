import hmac, json, os, sqlite3, uuid
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from db import ROOT, connect, query, recent, record

bp = Blueprint("admin", __name__, url_prefix="/admin")
UPLOADS = os.path.join(ROOT, "static", "uploads")
STATUSES = ["New", "Shipped", "Delivered", "Cancelled"]

def admin_password():
    """Pehle env variable, warna ADMIN_PASSWORD.txt (project folder mein)."""
    password = os.environ.get("ADMIN_PASSWORD")
    if password:
        return password
    try:
        with open(os.path.join(ROOT, "ADMIN_PASSWORD.txt"), "rb") as f:
            raw = f.read()
        # Windows PowerShell ka ">" UTF-16 mein likhta hai
        utf16 = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
        return raw.decode("utf-16" if utf16 else "utf-8-sig").strip()
    except FileNotFoundError:
        return None

def save_image(field):
    """Upload save karta hai; file na ho to None."""
    f = request.files.get(field)
    if not f or not f.filename:
        return None
    head = f.stream.read(12)
    f.stream.seek(0)
    ext = ("png" if head.startswith(b"\x89PNG") else "jpg" if head.startswith(b"\xff\xd8\xff")
           else "webp" if head[:4] == b"RIFF" and head[8:] == b"WEBP" else None)
    if not ext:
        raise ValueError("Only PNG, JPG or WEBP images are allowed.")
    os.makedirs(UPLOADS, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    f.save(os.path.join(UPLOADS, name))
    return name

def remove_reviews(where, value):
    """Delete reviews together with their photo files."""
    for r in query(f"SELECT image FROM reviews WHERE {where} AND image IS NOT NULL", value):
        path = os.path.join(UPLOADS, r["image"])
        if os.path.exists(path):
            os.remove(path)
    query(f"DELETE FROM reviews WHERE {where}", value)

@bp.before_request
def guard():
    if request.endpoint != "admin.login" and not session.get("admin"):
        return redirect(url_for("admin.login"))

@bp.route("/login", methods=["GET", "POST"])
def login():
    password = admin_password()
    if request.method == "POST":
        key = f"login:{request.remote_addr}"
        if recent(key, 300) >= 5:
            flash("Too many attempts. Try again in 5 minutes.")
        elif password and hmac.compare_digest(request.form.get("password", "").encode(), password.encode()):
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin.panel"))
        else:
            record(key)
            flash("Wrong password." if password else "ADMIN_PASSWORD or ADMIN_PASSWORD.txt is not set.")
    return render_template("admin.html", tab="login")

@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("admin.login"))

@bp.route("/")
@bp.route("/<tab>")
def panel(tab="products"):
    if tab not in ("products", "categories", "orders", "images", "contact", "reviews", "payment"):
        abort(404)
    return render_template("admin.html", tab=tab, statuses=STATUSES,
        pay={r["key"][4:]: r["value"] for r in query("SELECT * FROM settings WHERE substr(key,1,4)='pay_'")},
        cats=query("SELECT * FROM categories ORDER BY id"),
        products=query("SELECT * FROM products ORDER BY id DESC"),
        orders=query("SELECT * FROM orders ORDER BY id DESC"),
        reviews=query("SELECT r.*, p.name AS product_name FROM reviews r JOIN products p ON p.id=r.product ORDER BY r.id DESC"))

def back(tab):
    return redirect(url_for("admin.panel", tab=tab))

@bp.post("/product")
def product():
    f = request.form
    try:
        name, pid = f["name"].strip(), f.get("id")
        price, stock, cat = int(f["price"]), int(f["stock"]), int(f["cat"])
        old = int(f["old"]) if f.get("old") else None
        if not name or price <= 0 or stock < 0 or (old and old <= price):
            raise ValueError("Price must be above 0 and old price must be higher than the new price.")
        image = save_image("image")
        values = (name, cat, price, old, stock, int("best" in f), f.get("description", "").strip()[:2000])
        with connect() as con:
            if pid:
                con.execute("UPDATE products SET name=?,cat=?,price=?,old=?,stock=?,best=?,description=?,image=COALESCE(?,image) WHERE id=?",
                            (*values, image, pid))
            else:
                con.execute("INSERT INTO products(name,cat,price,old,stock,best,description,image) VALUES(?,?,?,?,?,?,?,?)",
                            (*values, image))
        flash("Product saved.")
    except (ValueError, KeyError) as e:
        flash(str(e))
    return back("products")

@bp.post("/product/<int:pid>/delete")
def delete_product(pid):
    query("DELETE FROM products WHERE id=?", pid)
    remove_reviews("product=?", pid)
    return back("products")

@bp.post("/category")
def category():
    name, cid = request.form.get("name", "").strip(), request.form.get("id")
    try:
        if not name:
            raise ValueError("Please enter a category name.")
        image = save_image("image")
        if cid:
            query("UPDATE categories SET name=?, image=COALESCE(?,image) WHERE id=?", name, image, cid)
        else:
            query("INSERT INTO categories(name,image) VALUES(?,?)", name, image)
        flash("Category saved.")
    except ValueError as e:
        flash(str(e))
    except sqlite3.IntegrityError:
        flash("This category already exists.")
    return back("categories")

@bp.post("/category/<int:cid>/delete")
def delete_category(cid):
    if query("SELECT 1 FROM products WHERE cat=?", cid):
        flash("Delete or move the products in this category first.")
    else:
        query("DELETE FROM categories WHERE id=?", cid)
    return back("categories")

@bp.post("/order/<int:oid>")
def order_status(oid):
    status = request.form.get("status")
    if status not in STATUSES:
        abort(400)
    with connect() as con:
        # Cancelled final hai, taake stock do dafa wapas na ho
        changed = con.execute("UPDATE orders SET status=? WHERE id=? AND status!='Cancelled'", (status, oid)).rowcount
        if changed and status == "Cancelled":
            items = con.execute("SELECT items FROM orders WHERE id=?", (oid,)).fetchone()[0]
            for pid, _, qty, _ in json.loads(items):
                con.execute("UPDATE products SET stock=stock+? WHERE id=?", (qty, pid))
    return back("orders")

@bp.app_template_filter("items")
def items_text(value):
    return ", ".join(f"{n} x{q}" for _, n, q, _ in json.loads(value))

@bp.post("/contact")
def contact():
    f = {k: request.form.get(k, "").strip() for k in ("whatsapp", "instagram", "facebook", "email")}
    number = "".join(ch for ch in f["whatsapp"] if ch.isdigit())
    if number.startswith("00"):
        number = number[2:]
    elif number.startswith("0"):  # 03xx... -> 923xx...
        number = "92" + number[1:]
    f["whatsapp"] = number
    if number and not 11 <= len(number) <= 15:
        flash("Enter the full WhatsApp number, for example 03001234567.")
    elif any(f[k] and not f[k].startswith("https://") for k in ("instagram", "facebook")):
        flash("Enter full Instagram and Facebook links starting with https://.")
    elif f["email"] and "@" not in f["email"]:
        flash("Enter a valid email.")
    else:
        for k, v in f.items():
            query("INSERT OR REPLACE INTO settings VALUES(?,?)", "contact_" + k, v)
        flash("Contact details saved.")
    return back("contact")

@bp.post("/review/<int:rid>/approve")
def approve_review(rid):
    query("UPDATE reviews SET approved=1 WHERE id=?", rid)
    return back("reviews")

@bp.post("/review/<int:rid>/delete")
def delete_review(rid):
    remove_reviews("id=?", rid)
    return back("reviews")

@bp.post("/payment")
def payment():
    f = {k: request.form.get(k, "").strip()[:80] for k in ("bank_name", "account_title", "account_number", "iban")}
    f["iban"] = f["iban"].replace(" ", "").upper()
    f["cod_fee_on"] = "1" if "cod_fee_on" in request.form else "0"
    fee = request.form.get("cod_fee", 50, type=int)
    try:
        if f["iban"] and not (f["iban"].isalnum() and 15 <= len(f["iban"]) <= 34):
            raise ValueError("Enter a valid IBAN.")
        if not 0 <= fee <= 10000:
            raise ValueError("Enter a COD charge between 0 and 10000.")
        f["cod_fee"] = str(fee)
        qr = save_image("qr")
        if qr:
            f["qr"] = qr
        for k, v in f.items():
            query("INSERT OR REPLACE INTO settings VALUES(?,?)", "pay_" + k, v)
        if "remove_qr" in request.form:
            query("DELETE FROM settings WHERE key='pay_qr'")
        flash("Payment settings saved.")
    except ValueError as e:
        flash(str(e))
    return back("payment")

@bp.post("/images")
def images():
    try:
        for key in ("logo", "slide1", "slide2"):
            name = save_image(key)
            if name:
                query("INSERT OR REPLACE INTO settings VALUES(?,?)", key, name)
        flash("Images saved.")
    except ValueError as e:
        flash(str(e))
    return back("images")
