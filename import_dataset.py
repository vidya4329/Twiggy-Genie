import argparse,csv,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from app.database import init_db,connect
def yes(x):return str(x).strip().lower() in ("true","yes","1","y")
p=argparse.ArgumentParser();p.add_argument("--restaurants",required=True);p.add_argument("--menu",required=True);a=p.parse_args();init_db()
with connect() as c:
 c.execute("DELETE FROM carts");c.execute("DELETE FROM orders");c.execute("DELETE FROM menu_items");c.execute("DELETE FROM restaurants")
 with open(a.restaurants,encoding="utf-8-sig",newline="") as f:
  for x in csv.DictReader(f):c.execute("INSERT INTO restaurants VALUES(?,?,?,?,?,?)",(x["id"],x["name"],x.get("cuisine",""),x.get("city",""),float(x.get("rating") or 4),int(float(x.get("delivery_minutes") or 30))))
 with open(a.menu,encoding="utf-8-sig",newline="") as f:
  for x in csv.DictReader(f):c.execute("INSERT INTO menu_items VALUES(?,?,?,?,?,?,?,?,?)",(x["id"],x["restaurant_id"],x["name"],x.get("description",""),float(x["price"]),x.get("category",""),int(yes(x.get("is_vegetarian"))),int(yes(x.get("is_spicy"))),x.get("allergens","")))
print("Dataset imported.")
