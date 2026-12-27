"""Loads local settings from .env or database.txt and reports what is missing.
On Vercel the values come from Environment Variables."""
import os
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.abspath(__file__))
REQUIRED = ("DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVICE_KEY", "SECRET_KEY")

def load():
    load_dotenv(os.path.join(ROOT, ".env"), encoding="utf-8-sig")
    path = os.path.join(ROOT, "database.txt")
    if os.path.exists(path):
        with open(path, "rb") as f:
            raw = f.read()
        utf16 = raw.startswith((b"\xff\xfe", b"\xfe\xff"))  # PowerShell ">" writes UTF-16
        text = raw.decode("utf-16" if utf16 else "utf-8-sig").strip()
        if text.startswith(("postgresql://", "postgres://")) and "\n" not in text:
            os.environ.setdefault("DATABASE_URL", text)
        else:  # KEY=value lines
            from io import StringIO
            load_dotenv(stream=StringIO(text))
    missing = [name for name in REQUIRED if not os.environ.get(name)]
    if missing:
        raise SystemExit("\nMissing settings: " + ", ".join(missing)
                         + "\nAdd them to a .env file next to app.py (see .env.example).\n")
