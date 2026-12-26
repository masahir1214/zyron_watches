import os, time, uuid
from PIL import Image, ImageOps
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from db import ROOT, query, recent, record

bp = Blueprint("reviews", __name__)

UPLOADS = os.path.join(ROOT, "static", "uploads")

def save_photo(f):
    """Re-encode the photo: rejects non-images and drops metadata such as GPS location."""
    if not f or not f.filename:
        return None
    try:
        img = Image.open(f.stream, formats=["JPEG", "PNG", "WEBP"])
        if img.width * img.height > 40_000_000:
            raise ValueError
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ValueError("Please upload a JPG, PNG or WEBP photo.")
    img.thumbnail((1200, 1200))
    os.makedirs(UPLOADS, exist_ok=True)
    name = f"{uuid.uuid4().hex}.jpg"
    img.save(os.path.join(UPLOADS, name), "JPEG", quality=85)
    return name

def get_product(pid):
    rows = query("SELECT p.*, c.name AS category FROM products p JOIN categories c ON c.id=p.cat WHERE p.id=?", pid)
    return rows[0] if rows else abort(404)

@bp.route("/product/<int:pid>")
def product(pid):
    items = query("SELECT * FROM reviews WHERE product=? AND approved=1 ORDER BY id DESC", pid)
    average = round(sum(r["rating"] for r in items) / len(items), 1) if items else None
    return render_template("product.html", p=get_product(pid), reviews=items, average=average)

@bp.post("/product/<int:pid>/review")
def add(pid):
    get_product(pid)
    done = redirect(url_for("reviews.product", pid=pid, _anchor="reviews"))
    ip_key = f"review:{request.remote_addr}"
    if recent(ip_key, 3600) >= 3 or query("SELECT COUNT(*) FROM reviews WHERE approved=0")[0][0] >= 200:
        flash("Too many reviews right now. Please try again later.")
        return done
    name = request.form.get("name", "").strip()[:30]
    text = request.form.get("text", "").strip()[:600]
    rating = request.form.get("rating", 0, type=int)
    if not (name and text and 1 <= rating <= 5):
        flash("Please enter your name, a rating and your review.")
        return done
    try:
        image = save_photo(request.files.get("photo"))
    except ValueError as e:
        flash(str(e))
        return done
    query("INSERT INTO reviews(product,name,rating,text,image) VALUES(?,?,?,?,?)", pid, name, rating, text, image)
    record(ip_key)
    flash("Thank you! Your review will appear after approval.")
    return done
