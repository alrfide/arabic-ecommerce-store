import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from store import Store, page  # noqa: E402


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.s = Store(":memory:")
        self.a = self.s.add_product("قهوة", "12.50", 10, "غذائية")
        self.b = self.s.add_product("عسل", "35", 3, "غذائية")

    def test_checkout_total_and_stock(self):
        r = self.s.checkout("أحمد", [(self.a, 2), (self.b, 1)])
        self.assertEqual(r["total"], "60.00")
        stock = {p["id"]: p["stock"] for p in self.s.products()}
        self.assertEqual((stock[self.a], stock[self.b]), (8, 2))

    def test_insufficient_stock_rejected_atomically(self):
        with self.assertRaises(ValueError):
            self.s.checkout("أحمد", [(self.a, 1), (self.b, 99)])
        stock = {p["id"]: p["stock"] for p in self.s.products()}
        self.assertEqual(stock[self.a], 10)  # لم يُخصم شيء

    def test_empty_cart_and_bad_qty(self):
        with self.assertRaises(ValueError):
            self.s.checkout("أحمد", [])
        with self.assertRaises(ValueError):
            self.s.checkout("أحمد", [(self.a, 0)])

    def test_cancel_restores_stock(self):
        r = self.s.checkout("سارة", [(self.b, 3)])
        self.s.set_status(r["order_id"], "cancelled")
        self.assertEqual(self.s.products()[1]["stock"], 3)
        with self.assertRaises(ValueError):
            self.s.set_status(r["order_id"], "confirmed")

    def test_status_flow_and_summary(self):
        r = self.s.checkout("سارة", [(self.a, 4)])
        self.s.set_status(r["order_id"], "confirmed")
        self.s.set_status(r["order_id"], "delivered")
        summ = self.s.summary()
        self.assertEqual(summ["revenue"], "50.00")
        self.assertEqual(summ["by_status"]["delivered"], 1)

    def test_category_filter_and_page_escaping(self):
        self.s.add_product("<script>x</script>", "1", 1, "أخرى")
        self.assertEqual(len(self.s.products("غذائية")), 2)
        self.assertNotIn("<script>x", page(self.s))


if __name__ == "__main__":
    unittest.main()
