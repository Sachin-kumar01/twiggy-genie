"""All business rules and guardrails. MCP, web and evals all go through this module."""
import json, math, time, uuid
from .db import conn, pick, truthy

class Rule(ValueError): pass

def allergens(d):
    a = pick(d, "allergens", default=[])
    if isinstance(a, str): a = a.replace("|", ",").replace(";", ",").split(",")
    return {x.strip().lower().rstrip("s") for x in a if x.strip()}

def safe(d, p):
    """Fail closed: if the data is unclear, block the dish."""
    kind = str(pick(d, "veg_type", "diet", "food_type", "is_veg", "veg", default="")).lower().replace("-", "").replace("_", "")
    veg = kind in ("veg", "vegetarian", "true", "1", "jain")
    egg = kind in ("egg", "eggetarian")
    jain = veg and (kind == "jain" or truthy(pick(d, "jain_friendly", "is_jain", "jain", default=False)))
    diet = p.get("diet", "veg")
    ok = {"veg": veg, "jain": jain, "eggetarian": veg or egg, "nonveg": True}.get(diet, False)
    mine = {a.strip().lower().rstrip("s") for a in p.get("allergens", [])}
    return ok and not (mine & allergens(d))

def rows(sql, *a):
    with conn() as c: return c.execute(sql, a).fetchall()

def get_rest(rid):
    r = rows("SELECT data FROM rest WHERE id=?", rid)
    if not r: raise Rule("Restaurant not found")
    return json.loads(r[0][0])

def is_open(r): return truthy(pick(r, "is_open", "open", default=True))

def coords(x):
    loc = x.get("location") if isinstance(x.get("location"), dict) else x
    lat, lng = pick(loc, "lat", "latitude"), pick(loc, "lng", "lon", "longitude")
    return (float(lat), float(lng)) if lat is not None and lng is not None else None

def eta(r, p, prep):
    a, b = coords(r), coords(p)
    km = 3.0
    if a and b:
        km = 111 * math.hypot(a[0]-b[0], (a[1]-b[1]) * math.cos(math.radians(a[0])))
    return int(prep + km * 3)

def view_dish(row, p):
    d, r = json.loads(row["data"]), get_rest(row["rid"])
    # Descriptions are deliberately never sent to the LLM (prompt injection)
    return {"dish_id": row["id"], "name": str(pick(d,"name","dish_name"))[:80],
            "restaurant_id": row["rid"], "restaurant": str(pick(r,"name"))[:80],
            "cuisine": str(pick(d,"cuisine",default=pick(r,"cuisine","cuisines",default=""))),
            "price": float(pick(d,"price",default=0)), "rating": float(pick(d,"rating",default=pick(r,"rating",default=0))),
            "spice": pick(d,"spice_level","spice"), "allergens": sorted(allergens(d)), "open": is_open(r),
            "eta_min": eta(r, p, float(pick(d,"prep_minutes","prep_time_min","prep_time_mins",default=pick(r,"prep_time",default=20))))}

def dishes(p, rid=None):
    city = str(p.get("city") or "").lower()
    q = rows("SELECT * FROM dish WHERE rid=?", rid) if rid else rows("SELECT * FROM dish")
    cities = {x["id"]: str(pick(json.loads(x["data"]), "city", default="")).lower() for x in rows("SELECT * FROM rest")}
    return [view_dish(x, p) for x in q if (not city or cities.get(x["rid"]) == city) and safe(json.loads(x["data"]), p)]

def search(p, query="", cuisine="", max_price=None, min_rating=0, max_eta=None):
    out = [d for d in dishes(p) if d["open"]
           and query.lower() in (d["name"]+" "+d["restaurant"]).lower()
           and cuisine.lower() in d["cuisine"].lower()
           and (max_price is None or d["price"] <= max_price)
           and d["rating"] >= min_rating and (max_eta is None or d["eta_min"] <= max_eta)]
    return sorted(out, key=lambda d: (-d["rating"], d["price"]))[:12]

def cart(uid, p):
    items = []
    for c in rows("SELECT * FROM cart WHERE uid=?", uid):
        d = view_dish(rows("SELECT * FROM dish WHERE id=?", c["dish"])[0], p)
        items.append({**d, "qty": c["qty"]})
    return {"items": items, "total": sum(i["price"]*i["qty"] for i in items), "budget": p.get("budget")}

def add(uid, p, dish_id, qty=1):
    """qty is the new quantity; 0 removes the dish."""
    if not 0 <= qty <= 20: raise Rule("Quantity must be between 0 and 20")
    row = rows("SELECT * FROM dish WHERE id=?", dish_id)
    if not row: raise Rule("Dish not found")
    if qty:
        if not safe(json.loads(row[0]["data"]), p): raise Rule("BLOCKED: allergen or diet conflict")
        if not is_open(get_rest(row[0]["rid"])): raise Rule("Restaurant is closed")
        if any(i["restaurant_id"] != row[0]["rid"] for i in cart(uid, p)["items"]):
            raise Rule("Cart can hold one restaurant only. Set the old items to quantity 0 first")
    with conn() as c:
        if qty: c.execute("INSERT OR REPLACE INTO cart VALUES(?,?,?)", (uid, dish_id, qty))
        else: c.execute("DELETE FROM cart WHERE uid=? AND dish=?", (uid, dish_id))
    return cart(uid, p)

def validate(uid, p):
    k = cart(uid, p)
    if not k["items"]: raise Rule("Cart is empty")
    for i in k["items"]:
        d = json.loads(rows("SELECT data FROM dish WHERE id=?", i["dish_id"])[0][0])
        if not safe(d, p) or not i["open"]: raise Rule(f"Order blocked: {i['name']}")
    return k

def snapshot(k): return json.dumps([[i["dish_id"], i["qty"], i["price"]] for i in k["items"]])

def preview(uid, p):
    k = validate(uid, p); cid = uuid.uuid4().hex
    with conn() as c:
        c.execute("INSERT INTO confirm(id,uid,snap,exp) VALUES(?,?,?,?)", (cid, uid, snapshot(k), time.time()+300))
    return {**k, "confirmation_id": cid, "high_value": k["total"] > 2000,
            "over_budget": bool(p.get("budget")) and k["total"] > p["budget"]}

def place(uid, p, cid, confirm_high_value=False):
    k = validate(uid, p)
    r = rows("SELECT * FROM confirm WHERE id=? AND uid=?", cid, uid)
    if not r or r[0]["used"] or r[0]["exp"] < time.time() or r[0]["snap"] != snapshot(k):
        raise Rule("Confirmation is invalid or expired, or the cart changed. Run preview_order again")
    if k["total"] > 2000 and not confirm_high_value:
        raise Rule("Total is above ₹2000: ask the user to confirm again")
    oid = uuid.uuid4().hex[:8]
    with conn() as c:
        if c.execute("UPDATE confirm SET used=1 WHERE id=? AND used=0", (cid,)).rowcount != 1: raise Rule("Already used")
        c.execute("INSERT INTO orders(id,uid,items,total,eta,created) VALUES(?,?,?,?,?,?)",
                  (oid, uid, json.dumps(k["items"]), k["total"], max(i["eta_min"] for i in k["items"]), time.time()))
        c.execute("DELETE FROM cart WHERE uid=?", (uid,))
    return track(uid, oid)

def track(uid, oid):
    r = rows("SELECT * FROM orders WHERE id=? AND uid=?", oid, uid)
    if not r: raise Rule("Order not found")
    o = r[0]; steps = ["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
    status = "CANCELLED" if o["cancelled"] else steps[min(int((time.time()-o["created"])//30), 4)]
    return {"order_id": oid, "status": status, "total": o["total"], "eta_min": o["eta"]}

def cancel(uid, oid):
    if track(uid, oid)["status"] not in ("PLACED", "ACCEPTED"): raise Rule("The order can no longer be cancelled")
    with conn() as c: c.execute("UPDATE orders SET cancelled=1 WHERE id=?", (oid,))
    return track(uid, oid)
