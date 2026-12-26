# Architecture
Browser UI (`app/static`: HTML, CSS, JavaScript) -> FastAPI Commerce API (`app/main.py`) -> services (`app/services.py`) -> SQLite.
Natural-language requests are parsed by rules in `app/nlp.py`; allergen matching is in `app/allergens.py`.
MCP-capable clients -> Twiggy MCP Server (Streamable HTTP, port 8001) -> same Commerce API.
The API is the source of truth for prices and menu metadata. Allergy, vegetarian and budget checks are repeated at checkout. Order placement requires `confirmed=true`.
For production: add real authentication, PostgreSQL, HTTPS, per-user authorization, persisted order-state transitions and verified allergen provenance.
