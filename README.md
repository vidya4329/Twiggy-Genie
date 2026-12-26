# Twiggy Genie – AI-Powered Food Discovery and Ordering Assistant

Describe what you want to eat, browse restaurants, build a cart, check out and track a simulated order.

"Genie" understands requests with **rule-based text parsing** in `app/nlp.py`. It does not call a language
model, needs no API key and works offline once installed.

## Requirements
Python 3.11 or later.

## Run

Windows (Command Prompt), from this folder:
```bat
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open <http://127.0.0.1:8000>. API docs are at <http://127.0.0.1:8000/docs>.
Don't double-click `index.html`; the page needs the server.

**Separate frontend server (optional):** with the API running on port 8000, serve `app/static` on port
3000, 5173, 5500, 5501 or 8080 (for example `python -m http.server 5500 -d app/static`). CORS allows any
localhost port. For other origins set `TWIGGY_CORS_ORIGINS` and, in the page, `window.TWIGGY_API_BASE`.

## Database
SQLite. `twiggy.db` and the demo data are created automatically at first start, or by
`python scripts/init_db.py`. To reset, stop the server and delete `twiggy.db`.

To replace the demo data with your own CSV files (**this also deletes carts and orders**):
```bash
python scripts/import_dataset.py --restaurants restaurants.csv --menu menu_items.csv
```
Columns:
- restaurants: `id,name,cuisine,city,rating,delivery_minutes`
- menu: `id,restaurant_id,name,description,price,category,is_vegetarian,is_spicy,allergens` (allergens separated by `;`)

## Try it
`spicy vegetarian food under ₹300, allergic to peanuts, in Hyderabad` should show Paneer Tikka Bowl and Veg Dum Biryani.

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/restaurants` | List restaurants (`city`, `cuisine`) |
| GET | `/api/restaurants/{rid}/menu` | Restaurant menu |
| GET | `/api/menu/search` | Filtered search |
| POST | `/api/genie/search` | Natural-language search |
| POST | `/api/cart` | Add to cart |
| GET | `/api/cart/{uid}` | View cart |
| PUT | `/api/cart/{uid}/{item_id}` | Set quantity (0 removes) |
| POST | `/api/checkout/preview` | Check budget, diet, allergies |
| POST | `/api/orders` | Place order (`confirmed: true`) |
| GET | `/api/orders/{oid}` | Order details |
| GET | `/api/orders/{oid}/status` | Order status |

Order status is simulated: it advances every 60 seconds (`TWIGGY_STATUS_STEP_SECONDS`) through
confirmed, preparing, out for delivery and delivered.

## MCP server (optional)
With the API running, open a second terminal, activate the environment and run `python -m mcp_server.server`.
The endpoint is `http://127.0.0.1:8001/mcp`.

## Tests
```bash
python -m unittest -v
```

## Limitations
- One shared demo user (`demo-user`) and no authentication. Do not expose this publicly as a real ordering service.
- No payments, and no real delivery.
- Allergy checks use recorded menu tags and text. They cannot detect missing data or cross-contamination.
- The parser understands English phrases like the examples above, not arbitrary conversation.
- The demo records are placeholders. Check any official dataset and competition requirements before submitting.
