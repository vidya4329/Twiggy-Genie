import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Anchored to the project folder, so the same database is used from any working directory.
DB_PATH = os.getenv("TWIGGY_DB_PATH") or str(ROOT / "twiggy.db")


@contextmanager
def connect():
    """Open a connection, commit on success, roll back on error, and always close."""
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        with c:
            yield c
    finally:
        c.close()


def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS restaurants(id TEXT PRIMARY KEY,name TEXT,cuisine TEXT,city TEXT,rating REAL,delivery_minutes INTEGER);
        CREATE TABLE IF NOT EXISTS menu_items(id TEXT PRIMARY KEY,restaurant_id TEXT REFERENCES restaurants(id),name TEXT,description TEXT,price REAL,category TEXT,is_vegetarian INTEGER,is_spicy INTEGER,allergens TEXT);
        CREATE TABLE IF NOT EXISTS carts(user_id TEXT,item_id TEXT REFERENCES menu_items(id),quantity INTEGER,PRIMARY KEY(user_id,item_id));
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,user_id TEXT,items_json TEXT,total REAL,status TEXT,created_at TEXT);
        """)
        if c.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0]==0:
            c.executemany("INSERT INTO restaurants VALUES(?,?,?,?,?,?)",[
            ("r1","Green Bowl Kitchen","South Indian, Healthy","Hyderabad",4.5,25),
            ("r2","Spice Route","Indian, Biryani","Hyderabad",4.2,35),
            ("r3","Urban Pizza","Italian","Hyderabad",4.1,30),
            ("r4","Dosa Junction","South Indian","Bengaluru",4.4,20)])
            c.executemany("INSERT INTO menu_items VALUES(?,?,?,?,?,?,?,?,?)",[
            ("m1","r1","Paneer Tikka Bowl","Spicy paneer rice bowl",240,"Bowls",1,1,"milk"),
            ("m2","r1","Peanut Chaat","Chaat with peanuts",120,"Snacks",1,1,"peanuts"),
            ("m3","r1","Veg Millet Khichdi","Millet and vegetables",180,"Meals",1,0,""),
            ("m4","r2","Veg Dum Biryani","Spicy vegetable biryani",220,"Biryani",1,1,""),
            ("m5","r2","Chicken 65","Spicy chicken starter",260,"Starters",0,1,""),
            ("m6","r3","Margherita Pizza","Cheese tomato pizza",299,"Pizza",1,0,"milk;gluten"),
            ("m7","r4","Masala Dosa","Dosa with potato masala",110,"Breakfast",1,1,"")])
