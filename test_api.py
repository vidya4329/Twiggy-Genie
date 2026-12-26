"""HTTP API tests. Needs the packages in requirements.txt."""
import os
import tempfile
import unittest

from app import database

try:
    from fastapi.testclient import TestClient

    from app.main import app
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, "FastAPI is not installed")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, database, "DB_PATH", database.DB_PATH)
        database.DB_PATH = os.path.join(self.tmp.name, "test.db")
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_pages_and_reads(self):
        for path in ("/", "/app.js", "/styles.css", "/health", "/docs", "/api/restaurants",
                     "/api/restaurants/r1/menu", "/api/menu/search?vegetarian=true", "/api/cart/demo-user"):
            with self.subTest(path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/api/restaurants/zzz/menu").status_code, 404)

    def test_full_flow(self):
        c = self.client
        r = c.post("/api/genie/search", json={"message": "spicy veg under 300"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.post("/api/cart", json={"item_id": "m1"}).status_code, 200)
        self.assertEqual(c.put("/api/cart/demo-user/m1", json={"quantity": 2}).json()["total"], 480)
        self.assertTrue(c.post("/api/checkout/preview", json={"budget": 500}).json()["can_place_order"])
        self.assertEqual(c.post("/api/orders", json={"confirmed": False}).status_code, 400)
        oid = c.post("/api/orders", json={"confirmed": True}).json()["order_id"]
        self.assertEqual(c.get(f"/api/orders/{oid}").status_code, 200)
        self.assertEqual(c.get(f"/api/orders/{oid}/status").json()["status"], "confirmed")
        self.assertEqual(c.post("/api/orders", json={"confirmed": True}).status_code, 409)

    def test_validation_and_cors(self):
        self.assertEqual(self.client.post("/api/cart", json={"item_id": "m1", "quantity": 0}).status_code, 422)
        r = self.client.options("/api/cart", headers={
            "Origin": "http://localhost:5500", "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type"})
        self.assertEqual(r.headers.get("access-control-allow-origin"), "http://localhost:5500")


if __name__ == "__main__":
    unittest.main()
