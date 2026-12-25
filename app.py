import os, secrets, sqlite3
from flask import Flask, abort, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
DB = os.path.join(app.root_path, "orders.db")

CATEGORIES = ["Gents", "Ladies", "Kids"]
# id, name, category, price (Rs), old price, best seller. Apni watches yahan dalein.
PRODUCTS = {p[0]: dict(zip(("id", "name", "cat", "price", "old", "best"), p)) for p in [
    (1, "Classic leather watch", "Gents", 4500, 5800, True),
    (2, "Steel chronograph", "Gents", 7200, None, True),
    (3, "Black dial sport watch", "Gents", 3900, 4800, False),
    (4, "Rose gold watch", "Ladies", 5200, None, True),
    (5, "Slim mesh strap watch", "Ladies", 4100, 5500, False),
    (6, "Pearl dial watch", "Ladies", 4800, None, True),
    (7, "Kids digital watch", "Kids", 1500, 2000, False),
    (8, "Kids colour strap watch", "Kids", 1200, None, False),
]}

with sqlite3.connect(DB) as db:
    db.execute("""CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, name TEXT,
        phone TEXT, address TEXT, items TEXT, total INTEGER,
        created TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")

def csrf_token():
    return session.setdefault("csrf", secrets.token_hex(16))

@app.before_request
def check_csrf():
    if request.method == "POST" and request.form.get("csrf") != session.get("csrf", ""):
        abort(400)

def cart_lines():
    return [(PRODUCTS[int(i)], q) for i, q in session.get("cart", {}).items() if int(i) in PRODUCTS]

@app.context_processor
def shared():
    logo = os.path.exists(os.path.join(app.static_folder, "img", "logo.png"))
    return dict(categories=CATEGORIES, csrf=csrf_token, has_logo=logo,
                cart_count=sum(q for _, q in cart_lines()))

@app.route("/")
def home():
    items = list(PRODUCTS.values())
    return render_template("index.html",
        discounted=[p for p in items if p["old"]], best=[p for p in items if p["best"]])

@app.route("/shop")
def shop():
    cat, q = request.args.get("cat", ""), request.args.get("q", "").strip().lower()
    found = [p for p in PRODUCTS.values()
             if (not cat or p["cat"] == cat) and q in p["name"].lower()]
    return render_template("shop.html", products=found, heading=cat or "All products")

@app.post("/cart/<int:pid>")
def update_cart(pid):
    if pid not in PRODUCTS:
        abort(404)
    cart = session.get("cart", {})
    qty = cart.get(str(pid), 0) + request.form.get("step", 1, type=int)
    if qty > 0:
        cart[str(pid)] = min(qty, 20)
    else:
        cart.pop(str(pid), None)
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.route("/cart", methods=["GET", "POST"])
def cart():
    lines = cart_lines()
    total = sum(p["price"] * q for p, q in lines)  # price sirf server se
    error = None
    if request.method == "POST" and lines:
        f = {k: request.form.get(k, "").strip() for k in ("name", "phone", "address")}
        if all(f.values()):
            with sqlite3.connect(DB) as db:
                order = db.execute(
                    "INSERT INTO orders(name,phone,address,items,total) VALUES(?,?,?,?,?)",
                    (*f.values(), ", ".join(f"{p['name']} x{q}" for p, q in lines), total)).lastrowid
            session.pop("cart")
            return render_template("cart.html", order=order, lines=[], total=0, cart_count=0)
        error = "Name, phone aur address teeno likhein."
    return render_template("cart.html", lines=lines, total=total, error=error)

if __name__ == "__main__":
    app.run()
