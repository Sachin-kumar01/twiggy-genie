import json, sqlite3, glob
def conn():
    c = sqlite3.connect("genie.db", timeout=10); c.row_factory = sqlite3.Row; return c

def pick(d, *keys, default=None):
    for k in keys:
        if d.get(k) not in (None, ""): return d[k]
    return default

def truthy(v): return str(v).lower() in ("true", "1", "yes")

def load(kind):
    f = glob.glob(f"data/**/{kind}*.json", recursive=True)
    if not f: raise RuntimeError(f"{kind}.json not found in data/")
    d = json.load(open(f[0], encoding="utf-8"))
    return d if isinstance(d, list) else d[kind]

def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, pw TEXT, token TEXT UNIQUE, profile TEXT);
        CREATE TABLE IF NOT EXISTS rest(id TEXT PRIMARY KEY, data TEXT);
        CREATE TABLE IF NOT EXISTS dish(id TEXT PRIMARY KEY, rid TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS cart(uid INT, dish TEXT, qty INT, PRIMARY KEY(uid,dish));
        CREATE TABLE IF NOT EXISTS confirm(id TEXT PRIMARY KEY, uid INT, snap TEXT, exp REAL, used INT DEFAULT 0);
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, uid INT, items TEXT, total REAL, eta INT, created REAL, cancelled INT DEFAULT 0);
        """)
        if c.execute("SELECT 1 FROM rest").fetchone(): return
        for r in load("restaurants"):
            c.execute("INSERT INTO rest VALUES(?,?)", (str(pick(r,"id","restaurant_id")), json.dumps(r)))
        for d in load("dishes"):
            c.execute("INSERT INTO dish VALUES(?,?,?)", (str(pick(d,"id","dish_id")), str(pick(d,"restaurant_id","restaurantId")), json.dumps(d)))
