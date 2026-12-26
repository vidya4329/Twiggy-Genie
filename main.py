import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import services
from .database import init_db


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="Twiggy Genie Commerce API", lifespan=lifespan)

# Any localhost port is allowed for development. Add other origins with TWIGGY_CORS_ORIGINS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("TWIGGY_CORS_ORIGINS", "").split(",") if o.strip()],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)


class Add(BaseModel):
    user_id: str = "demo-user"
    item_id: str
    quantity: int = Field(1, ge=1, le=20)


class Quantity(BaseModel):
    quantity: int = Field(ge=0, le=20)


class Genie(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    allergies: list[str] = []


class Preview(BaseModel):
    user_id: str = "demo-user"
    budget: float | None = Field(None, ge=0)
    dietary: str | None = None
    allergies: list[str] = []


class Place(Preview):
    confirmed: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/restaurants")
def get_restaurants(city: str | None = None, cuisine: str | None = None):
    return {"restaurants": services.restaurants(city, cuisine)}


@app.get("/api/restaurants/{rid}/menu")
def get_menu(rid: str):
    items = services.menu(rid)
    if items is None:
        raise HTTPException(404, "Restaurant not found")
    return {"items": items}


@app.get("/api/menu/search")
def search(q: str = "", vegetarian: bool = False, spicy: bool | None = None, max_price: float | None = None,
           allergies: str = "", city: str | None = None):
    names = [x.strip() for x in allergies.split(",") if x.strip()]
    return {"items": services.search(q, vegetarian, spicy, max_price, names, city)}


@app.post("/api/genie/search")
def genie(body: Genie):
    return services.genie_search(body.message, body.allergies)


@app.post("/api/cart")
def add(body: Add):
    try:
        return services.add(body.user_id, body.item_id, body.quantity)
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.get("/api/cart/{uid}")
def get_cart(uid: str):
    return services.cart(uid)


@app.put("/api/cart/{uid}/{item_id}")
def update_cart(uid: str, item_id: str, body: Quantity):
    try:
        return services.set_quantity(uid, item_id, body.quantity)
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.post("/api/checkout/preview")
def checkout(b: Preview):
    return services.preview(b.user_id, b.budget, b.dietary, b.allergies)


@app.post("/api/orders")
def create_order(b: Place):
    try:
        return services.place(b.user_id, b.confirmed, b.budget, b.dietary, b.allergies)
    except PermissionError as e:
        raise HTTPException(400, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.get("/api/orders/{oid}")
def get_order(oid: str):
    x = services.order(oid)
    if not x:
        raise HTTPException(404, "Order not found")
    return x


@app.get("/api/orders/{oid}/status")
def status(oid: str):
    x = services.order(oid)
    if not x:
        raise HTTPException(404, "Order not found")
    return {"order_id": oid, "status": x["status"],
            "simulation": "confirmed → preparing → out_for_delivery → delivered"}


# Mounted last so it never hides an API route. Serves index.html at "/".
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
