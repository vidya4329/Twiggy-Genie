import json
import os
import uuid
from datetime import datetime, timezone

from . import nlp
from .allergens import conflicts, is_known
from .database import connect

MAX_QUANTITY = 20
STATUSES = ["confirmed", "preparing", "out_for_delivery", "delivered"]


def restaurants(city=None, cuisine=None):
    with connect() as c:
        q = "SELECT * FROM restaurants WHERE 1=1"
        a = []
        if city:
            q += " AND lower(city)=lower(?)"
            a.append(city)
        if cuisine:
            q += " AND lower(cuisine) LIKE ?"
            a.append("%" + cuisine.lower() + "%")
        return [dict(x) for x in c.execute(q, a).fetchall()]


def menu(rid):
    """Menu items for a restaurant, or None if the restaurant does not exist."""
    with connect() as c:
        if not c.execute("SELECT 1 FROM restaurants WHERE id=?", (rid,)).fetchone():
            return None
        return [dict(x) for x in c.execute("SELECT * FROM menu_items WHERE restaurant_id=?", (rid,)).fetchall()]


def search(q="", vegetarian=False, spicy=None, max_price=None, allergies=None, city=None, non_vegetarian=False):
    with connect() as c:
        sql = ("SELECT m.*,r.name restaurant_name,r.city,r.delivery_minutes FROM menu_items m "
               "JOIN restaurants r ON r.id=m.restaurant_id WHERE 1=1")
        a = []
        if q:
            sql += " AND (lower(m.name) LIKE ? OR lower(m.description) LIKE ?)"
            a += ["%" + q.lower() + "%"] * 2
        if vegetarian:
            sql += " AND m.is_vegetarian=1"
        if non_vegetarian:
            sql += " AND m.is_vegetarian=0"
        if spicy is not None:
            sql += " AND m.is_spicy=?"
            a.append(int(spicy))
        if max_price is not None:
            sql += " AND m.price<=?"
            a.append(max_price)
        if city:
            sql += " AND lower(r.city)=lower(?)"
            a.append(city)
        rows = [dict(x) for x in c.execute(sql, a).fetchall()]
    return [x for x in rows if not conflicts(x, allergies)]


def genie_search(message, allergies=None):
    """Understand a natural-language request and return matching dishes."""
    with connect() as c:
        cities = [r[0] for r in c.execute("SELECT DISTINCT city FROM restaurants")]
        words = " ".join(f"{r[0]} {r[1]}" for r in c.execute("SELECT name,category FROM menu_items")).split()
    intent = nlp.parse(message, cities, words)
    intent["allergies"] = sorted(set(intent["allergies"]) | set(allergies or []))
    items = search("", intent["vegetarian"], intent["spicy"], intent["max_price"], intent["allergies"],
                   intent["city"], intent["diet"] == "non-vegetarian")

    def text(x):
        return f"{x['name']} {x['description']} {x['category']}".lower()

    if intent["keywords"]:
        items = [x for x in items if any(k in text(x) for k in intent["keywords"])]
    items = [x for x in items if not any(k in text(x) for k in intent["excluded"])]
    warnings = list(intent.pop("notes"))
    unknown = [a for a in intent["allergies"] if not is_known(a)]
    if unknown:
        warnings.append("I can't reliably check for: " + ", ".join(unknown) +
                        ". Please confirm with the restaurant before ordering.")
    if intent["allergies"]:
        warnings.append("Allergy filtering relies on recorded menu data and cannot rule out cross-contamination.")
    return {"intent": intent, "items": items, "warnings": warnings}


def _cart(c, uid):
    rows = [dict(x) for x in c.execute(
        """SELECT m.id item_id,m.name,m.description,m.price,m.allergens,m.is_vegetarian,m.restaurant_id,
        ca.quantity,r.name restaurant_name FROM carts ca JOIN menu_items m ON m.id=ca.item_id
        JOIN restaurants r ON r.id=m.restaurant_id WHERE ca.user_id=?""", (uid,)).fetchall()]
    return {"user_id": uid, "items": rows, "total": round(sum(x["price"] * x["quantity"] for x in rows), 2)}


def cart(uid):
    with connect() as c:
        return _cart(c, uid)


def add(uid, iid, qty):
    with connect() as c:
        if not c.execute("SELECT id FROM menu_items WHERE id=?", (iid,)).fetchone():
            raise ValueError("Menu item not found")
        c.execute("INSERT INTO carts VALUES(?,?,?) ON CONFLICT(user_id,item_id) "
                  "DO UPDATE SET quantity=min(quantity+excluded.quantity,?)", (uid, iid, qty, MAX_QUANTITY))
        return _cart(c, uid)


def set_quantity(uid, iid, qty):
    """Set a cart line's quantity; zero removes it."""
    with connect() as c:
        if qty <= 0:
            done = c.execute("DELETE FROM carts WHERE user_id=? AND item_id=?", (uid, iid))
        else:
            done = c.execute("UPDATE carts SET quantity=? WHERE user_id=? AND item_id=?",
                             (min(qty, MAX_QUANTITY), uid, iid))
        if not done.rowcount:
            raise ValueError("Item is not in the cart")
        return _cart(c, uid)


def _validate(ca, budget, dietary, allergies):
    problems = []
    if not ca["items"]:
        problems.append("Cart is empty")
    if budget is not None and ca["total"] > budget:
        problems.append("Cart total exceeds budget")
    diet = (dietary or "").lower()
    for x in ca["items"]:
        hit = conflicts(x, allergies)
        if hit:
            problems.append(x["name"] + " contains allergen: " + ", ".join(hit))
        if diet in ("veg", "vegetarian") and not x["is_vegetarian"]:
            problems.append(x["name"] + " is not vegetarian")
    return {"can_place_order": not problems, "requires_confirmation": True, "cart": ca, "problems": problems}


def preview(uid, budget=None, dietary=None, allergies=None):
    return _validate(cart(uid), budget, dietary, allergies)


def place(uid, confirmed, budget=None, dietary=None, allergies=None):
    if not confirmed:
        raise PermissionError("Explicit confirmation is required")
    with connect() as c:
        # Lock before reading so a double submit cannot create two orders.
        c.execute("BEGIN IMMEDIATE")
        p = _validate(_cart(c, uid), budget, dietary, allergies)
        if not p["can_place_order"]:
            raise ValueError("; ".join(p["problems"]))
        oid = "ord_" + uuid.uuid4().hex[:10]
        now = datetime.now(timezone.utc).isoformat()
        c.execute("INSERT INTO orders VALUES(?,?,?,?,?,?)",
                  (oid, uid, json.dumps(p["cart"]["items"]), p["cart"]["total"], "confirmed", now))
        c.execute("DELETE FROM carts WHERE user_id=?", (uid,))
    return {"order_id": oid, "status": "confirmed", "total": p["cart"]["total"], "created_at": now}


def order(oid):
    with connect() as c:
        x = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
    if not x:
        return None
    d = dict(x)
    d["items"] = json.loads(d.pop("items_json"))
    # Simulated progress: one stage per step, based on the order's age.
    step = max(1, int(os.getenv("TWIGGY_STATUS_STEP_SECONDS", "60")))
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(d["created_at"])).total_seconds()
    d["status"] = STATUSES[min(len(STATUSES) - 1, max(0, int(age // step)))]
    return d
