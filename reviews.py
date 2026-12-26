import json, sqlite3, time
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from db import connect, query

bp = Blueprint("reviews", __name__)
tries = {}  # ip -> review koshishon ke times

def digits(phone):
    return "".join(c for c in phone if c.isdigit())[-10:]

def get_product(pid):
    rows = query("SELECT p.*, c.name AS category FROM products p JOIN categories c ON c.id=p.cat WHERE p.id=?", pid)
    return rows[0] if rows else abort(404)

@bp.route("/product/<int:pid>")
def product(pid):
    items = query("SELECT * FROM reviews WHERE product=? ORDER BY id DESC", pid)
    average = round(sum(r["rating"] for r in items) / len(items), 1) if items else None
    return render_template("product.html", p=get_product(pid), reviews=items, average=average)

@bp.post("/product/<int:pid>/review")
def add(pid):
    get_product(pid)
    done = redirect(url_for("reviews.product", pid=pid, _anchor="reviews"))
    ip = request.remote_addr
    tries[ip] = [t for t in tries.get(ip, []) if time.time() - t < 600] + [time.time()]
    if len(tries[ip]) > 8:
        flash("Bohat zyada koshishein. Thori dair baad try karein.")
        return done
    order_id = request.form.get("order", "").strip().lstrip("#")
    phone, text = digits(request.form.get("phone", "")), request.form.get("text", "").strip()[:600]
    rating = request.form.get("rating", 0, type=int)
    if not (order_id.isdecimal() and len(order_id) < 10 and len(phone) == 10 and text and 1 <= rating <= 5):
        flash("Order number, phone, rating aur review sab sahi likhein.")
        return done
    with connect() as con:
        order = con.execute("SELECT * FROM orders WHERE id=? AND status='Delivered'", (int(order_id),)).fetchone()
        if not order or digits(order["phone"]) != phone or pid not in [i[0] for i in json.loads(order["items"])]:
            flash("Is product ka koi delivered order in details se nahi mila.")
            return done
        try:
            con.execute("INSERT INTO reviews(product,order_id,name,rating,text) VALUES(?,?,?,?,?)",
                        (pid, order["id"], order["name"].split()[0][:30], rating, text))
            flash("Shukriya! Aap ka review lag gaya.")
        except sqlite3.IntegrityError:
            flash("Is order par aap review de chuke hain.")
    return done
