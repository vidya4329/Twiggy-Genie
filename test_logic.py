"""Business-logic tests. Run: python -m unittest -v"""
import os
import tempfile
import unittest

from app import database, nlp, services


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = database.DB_PATH
        database.DB_PATH = os.path.join(self.tmp.name, "test.db")
        self.addCleanup(setattr, database, "DB_PATH", self.old)
        database.init_db()

    def ids(self, message, **kw):
        return {x["id"] for x in services.genie_search(message, **kw)["items"]}


class SearchTests(Base):
    def test_readme_example(self):
        self.assertEqual(self.ids("spicy vegetarian food under ₹300, allergic to peanuts, in Hyderabad."), {"m1", "m4"})

    def test_allergy_wordings(self):
        for text in ("allergic to peanuts in Hyderabad", "I have a peanut allergy", "no peanuts please",
                     "peanut-free food", "allergic to milk and peanut", "allergy to groundnuts"):
            with self.subTest(text):
                self.assertNotIn("m2", self.ids(text))

    def test_dairy_means_milk(self):
        self.assertFalse({"m1", "m6"} & self.ids("allergic to dairy"))

    def test_unknown_allergen_warns(self):
        r = services.genie_search("allergic to kiwi")
        self.assertIn("kiwi", " ".join(r["warnings"]))

    def test_non_veg_and_mild(self):
        self.assertEqual(self.ids("non-veg food"), {"m5"})
        self.assertEqual(self.ids("not spicy"), {"m3", "m6"})

    def test_dish_city_budget(self):
        self.assertEqual(self.ids("dosa in Bangalore"), {"m7"})
        self.assertEqual(self.ids("biryani below Rs. 250"), {"m4"})
        self.assertEqual(self.ids("burger"), set())
        self.assertEqual(self.ids("food in Adilabad"), set())
        self.assertIsNone(nlp.parse("delivered within 30 minutes")["max_price"])


class CartAndOrderTests(Base):
    def test_cart_quantities(self):
        services.add("u", "m1", 15)
        self.assertEqual(services.add("u", "m1", 15)["items"][0]["quantity"], 20)
        self.assertEqual(services.set_quantity("u", "m1", 2)["total"], 480)
        self.assertEqual(services.set_quantity("u", "m1", 0)["items"], [])
        with self.assertRaises(ValueError):
            services.set_quantity("u", "m1", 1)
        with self.assertRaises(ValueError):
            services.add("u", "nope", 1)

    def test_checkout_checks(self):
        services.add("u", "m2", 1)
        services.add("u", "m5", 1)
        problems = " ".join(services.preview("u", 100, "vegetarian", ["peanut"])["problems"])
        for expected in ("budget", "peanuts", "not vegetarian"):
            self.assertIn(expected, problems)
        with self.assertRaises(ValueError):
            services.place("u", True, allergies=["peanuts"])

    def test_order_flow(self):
        services.add("u", "m1", 2)
        with self.assertRaises(PermissionError):
            services.place("u", False)
        oid = services.place("u", True, budget=500)["order_id"]
        self.assertEqual(services.order(oid)["status"], "confirmed")
        self.assertEqual(services.cart("u")["items"], [])
        with database.connect() as c:
            c.execute("UPDATE orders SET created_at='2020-01-01T00:00:00+00:00'")
        self.assertEqual(services.order(oid)["status"], "delivered")
        self.assertIsNone(services.order("missing"))


if __name__ == "__main__":
    unittest.main()
