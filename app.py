import json, os, secrets
from flask import Flask, abort, redirect, render_template, request, session, url_for
import admin
import reviews
from db import connect, init, query

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

app.config.update(MAX_CONTENT_LENGTH=10 * 1024 * 1024, SESSION_COOKIE_SAMESITE="Lax")
init()
app.register_blueprint(admin.bp)
app.register_blueprint(reviews.bp)

SELECT = """SELECT p.*, c.name AS category FROM products p JOIN categories c ON c.id = p.cat"""

def csrf_token():
    return session.setdefault("csrf", secrets.token_hex(16))

@app.before_request
def check_csrf():
    if request.method == "POST" and request.form.get("csrf") != session.get("csrf", ""):
        abort(400)

def cart_lines():
    found = {str(p["id"]): p for p in query(SELECT)}
    return [(found[i], min(q, found[i]["stock"])) for i, q in session.get("cart", {}).items()
            if i in found and found[i]["stock"] > 0]

@app.context_processor
def shared():
    cats = query("SELECT * FROM categories ORDER BY id")
    rows = {r["key"]: r["value"] for r in query("SELECT * FROM settings WHERE key != 'seeded'")}
    contact = {k[8:]: v for k, v in rows.items() if k.startswith("contact_")}
    saved = {k: "uploads/" + v for k, v in rows.items() if not k.startswith(("contact_", "pay_"))}
    saved.setdefault("logo", "img/zyron logo.jpeg")
    return dict(categories=[c["name"] for c in cats], cat_images={c["name"]: c["image"] for c in cats},
                media=saved, contact=contact, csrf=csrf_token, cart_count=sum(q for _, q in cart_lines()))

@app.route("/")
def home():
    items = query(SELECT)
    return render_template("index.html",
        discounted=[p for p in items if p["old"]], best=[p for p in items if p["best"]])

@app.route("/shop")
def shop():
    cat, q = request.args.get("cat", ""), request.args.get("q", "").strip().lower()
    found = [p for p in query(SELECT)
             if (not cat or p["category"] == cat) and q in p["name"].lower()]
    return render_template("shop.html", products=found, heading=cat or "All products")

@app.post("/cart/<int:pid>")
def update_cart(pid):
    rows = query("SELECT stock FROM products WHERE id=?", pid)
    if not rows:
        abort(404)
    cart = session.get("cart", {})
    qty = cart.get(str(pid), 0) + request.form.get("step", 1, type=int)
    qty = min(qty, 20, rows[0]["stock"])
    if qty > 0:
        cart[str(pid)] = qty
    else:
        cart.pop(str(pid), None)
    session["cart"] = cart
    return redirect(url_for("cart"))

class SoldOut(Exception):
    pass

def payment_settings():
    return {r["key"][4:]: r["value"] for r in query("SELECT * FROM settings WHERE substr(key,1,4)='pay_'")}

def place_order(customer, lines, total, payment, fee, reference):
    with connect() as con:  # stock aur order ek hi transaction mein
        for p, q in lines:
            if not con.execute("UPDATE products SET stock=stock-? WHERE id=? AND stock>=?", (q, p["id"], q)).rowcount:
                raise SoldOut(p["name"])
        items = json.dumps([(p["id"], p["name"], q, p["price"]) for p, q in lines])
        return con.execute("INSERT INTO orders(name,phone,address,items,total,payment,fee,reference) VALUES(?,?,?,?,?,?,?,?)",
                           (*customer, items, total + fee, payment, fee, reference)).lastrowid

@app.route("/cart", methods=["GET", "POST"])
def cart():
    lines = cart_lines()
    total = sum(p["price"] * q for p, q in lines)  # price sirf server se
    error = None
    pay = payment_settings()
    bank_ready = bool(pay.get("account_number") or pay.get("iban"))
    cod_fee = int(pay.get("cod_fee", 50)) if pay.get("cod_fee_on", "1") == "1" else 0
    method = request.form.get("payment", "COD")
    if method != "Bank" or not bank_ready:
        method = "COD"
    if request.method == "POST" and lines:
        f = [request.form.get(k, "").strip() for k in ("name", "phone", "address")]
        reference = request.form.get("reference", "").strip()[:60] if method == "Bank" else ""
        if not all(f):
            error = "Please enter your name, phone and address."
        elif method == "Bank" and not reference:
            error = "Please enter the transaction ID of your payment."
        else:
            try:
                fee = cod_fee if method == "COD" else 0
                order = place_order(f, lines, total, method, fee, reference)
                session.pop("cart")
                return render_template("cart.html", order=order, method=method, paid=total + fee,
                                       lines=[], total=0, cart_count=0)
            except SoldOut as e:
                error = f"Not enough stock for {e}. Please check your cart again."
    return render_template("cart.html", lines=lines, total=total, error=error,
                           pay=pay, bank_ready=bank_ready, cod_fee=cod_fee, method=method)

if __name__ == "__main__":
    app.run()
