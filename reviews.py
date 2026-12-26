import time
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from db import query

bp = Blueprint("reviews", __name__)
tries = {}  # ip -> review koshishon ke times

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
        flash("Too many attempts. Please try again later.")
        return done
    name = request.form.get("name", "").strip()[:30]
    text = request.form.get("text", "").strip()[:600]
    rating = request.form.get("rating", 0, type=int)
    if not (name and text and 1 <= rating <= 5):
        flash("Please enter your name, a rating and your review.")
        return done
    query("INSERT INTO reviews(product,name,rating,text) VALUES(?,?,?,?)", pid, name, rating, text)
    flash("Thank you! Your review has been posted.")
    return done
