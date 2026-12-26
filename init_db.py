"""Create the SQLite tables and load the demo data (safe to run repeatedly)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.database import DB_PATH, init_db

init_db()
print(f"Database ready: {DB_PATH}")
