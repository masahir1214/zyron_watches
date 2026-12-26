import os, sqlite3, time
from contextlib import contextmanager

ROOT = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(ROOT, "store.db")

@contextmanager
def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    try:
        with con:  # commit, ya error par rollback
            yield con
    finally:
        con.close()

def query(sql, *args):
    with connect() as con:
        return con.execute(sql, args).fetchall()

def recent(key, window):
    """How many times this key was recorded in the last `window` seconds (shared by all workers)."""
    return query("SELECT COUNT(*) FROM attempts WHERE key=? AND at>?", key, time.time() - window)[0][0]

def record(key):
    with connect() as con:
        con.execute("DELETE FROM attempts WHERE at<?", (time.time() - 86400,))
        con.execute("INSERT INTO attempts VALUES(?,?)", (key, time.time()))

def init():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY, name TEXT UNIQUE, image TEXT);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, cat INTEGER,
            price INTEGER, old INTEGER, stock INTEGER, best INTEGER, image TEXT);
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT,
            items TEXT, total INTEGER, status TEXT DEFAULT 'New', created TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        """)
        con.execute("""CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, product INTEGER, order_id INTEGER,
            name TEXT, rating INTEGER, text TEXT, created TIMESTAMP DEFAULT CURRENT_TIMESTAMP, UNIQUE(product, order_id))""")
        if "description" not in [c["name"] for c in con.execute("PRAGMA table_info(products)")]:
            con.execute("ALTER TABLE products ADD COLUMN description TEXT DEFAULT ''")
        have = [c["name"] for c in con.execute("PRAGMA table_info(orders)")]
        for column in ("payment TEXT DEFAULT 'COD'", "fee INTEGER DEFAULT 0", "reference TEXT DEFAULT ''"):
            if column.split()[0] not in have:
                con.execute("ALTER TABLE orders ADD COLUMN " + column)
        if "image" not in [c["name"] for c in con.execute("PRAGMA table_info(reviews)")]:
            con.execute("ALTER TABLE reviews ADD COLUMN image TEXT")
        con.execute("CREATE TABLE IF NOT EXISTS attempts(key TEXT, at REAL)")
        if "approved" not in [c["name"] for c in con.execute("PRAGMA table_info(reviews)")]:
            con.execute("ALTER TABLE reviews ADD COLUMN approved INTEGER DEFAULT 0")
        if not con.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone():
            con.executemany("INSERT INTO categories(id,name) VALUES(?,?)", [(1, "Gents"), (2, "Ladies"), (3, "Kids")])
            con.executemany("INSERT INTO products(name,cat,price,old,stock,best) VALUES(?,?,?,?,10,?)", [
                ("Classic leather watch", 1, 4500, 5800, 1), ("Steel chronograph", 1, 7200, None, 1),
                ("Black dial sport watch", 1, 3900, 4800, 0), ("Rose gold watch", 2, 5200, None, 1),
                ("Slim mesh strap watch", 2, 4100, 5500, 0), ("Pearl dial watch", 2, 4800, None, 1),
                ("Kids digital watch", 3, 1500, 2000, 0), ("Kids colour strap watch", 3, 1200, None, 0)])
            con.execute("INSERT INTO settings VALUES('seeded','1')")
