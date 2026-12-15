#!/usr/bin/env python3
"""متجر إلكتروني عربي خفيف — Arabic RTL mini e-commerce store.

Python standard library only (http.server + sqlite3). No dependencies,
works offline. Catalog, cart, checkout with stock-safe atomic orders,
order status flow, and a sales summary.
"""
import html
import json
import os
import sqlite3
import threading
from decimal import Decimal, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

DB_PATH = os.environ.get("STORE_DB", "store.db")
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT DEFAULT '',
  price TEXT NOT NULL, stock INTEGER NOT NULL DEFAULT 0, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS orders(
  id INTEGER PRIMARY KEY, customer TEXT NOT NULL, phone TEXT DEFAULT '',
  total TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new',
  created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS order_items(
  order_id INTEGER, product_id INTEGER, name TEXT, price TEXT, qty INTEGER);
"""
STATUSES = ["new", "confirmed", "shipped", "delivered", "cancelled"]


def money(v):
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def connect(path=DB_PATH):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


class Store:
    def __init__(self, path=DB_PATH):
        self.conn = connect(path)

    def add_product(self, name, price, stock=0, category=""):
        if not str(name).strip():
            raise ValueError("اسم المنتج مطلوب")
        if money(price) < 0 or int(stock) < 0:
            raise ValueError("السعر والمخزون لا يكونان سالبين")
        with _lock, self.conn:
            cur = self.conn.execute(
                "INSERT INTO products(name,category,price,stock) VALUES(?,?,?,?)",
                (str(name).strip(), category, str(money(price)), int(stock)))
            return cur.lastrowid

    def products(self, category=None):
        q = "SELECT * FROM products WHERE active=1"
        args = []
        if category:
            q += " AND category=?"
            args.append(category)
        return [dict(r) for r in self.conn.execute(q + " ORDER BY id", args)]

    def checkout(self, customer, items, phone=""):
        """items: list of (product_id, qty). Atomic: stock check + decrement + order."""
        if not str(customer).strip():
            raise ValueError("اسم العميل مطلوب")
        if not items:
            raise ValueError("السلة فارغة")
        with _lock, self.conn:
            total = Decimal("0")
            lines = []
            for pid, qty in items:
                qty = int(qty)
                if qty <= 0:
                    raise ValueError("الكمية يجب أن تكون موجبة")
                row = self.conn.execute(
                    "SELECT * FROM products WHERE id=? AND active=1", (pid,)).fetchone()
                if row is None:
                    raise ValueError(f"منتج غير موجود: {pid}")
                if row["stock"] < qty:
                    raise ValueError(f"المخزون لا يكفي: {row['name']}")
                total += money(row["price"]) * qty
                lines.append((pid, row["name"], row["price"], qty))
            for pid, _n, _p, qty in lines:
                self.conn.execute("UPDATE products SET stock=stock-? WHERE id=?", (qty, pid))
            cur = self.conn.execute(
                "INSERT INTO orders(customer,phone,total) VALUES(?,?,?)",
                (str(customer).strip(), phone, str(money(total))))
            oid = cur.lastrowid
            self.conn.executemany(
                "INSERT INTO order_items VALUES(?,?,?,?,?)",
                [(oid, pid, n, p, q) for pid, n, p, q in lines])
            return {"order_id": oid, "total": str(money(total)), "items": len(lines)}

    def set_status(self, order_id, status):
        if status not in STATUSES:
            raise ValueError("حالة غير صالحة")
        with _lock, self.conn:
            row = self.conn.execute("SELECT status FROM orders WHERE id=?", (order_id,)).fetchone()
            if row is None:
                raise ValueError("طلب غير موجود")
            if row["status"] == "cancelled" and status != "cancelled":
                raise ValueError("طلب ملغي لا يُعاد فتحه")
            if status == "cancelled" and row["status"] != "cancelled":
                for it in self.conn.execute(
                        "SELECT product_id,qty FROM order_items WHERE order_id=?", (order_id,)):
                    self.conn.execute("UPDATE products SET stock=stock+? WHERE id=?",
                                      (it["qty"], it["product_id"]))
            self.conn.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
        return {"order_id": order_id, "status": status}

    def summary(self):
        rows = self.conn.execute(
            "SELECT status, COUNT(*) c, COALESCE(SUM(CAST(total AS REAL)),0) s "
            "FROM orders GROUP BY status").fetchall()
        revenue = sum(Decimal(str(r["s"])) for r in rows if r["status"] != "cancelled")
        return {"by_status": {r["status"]: r["c"] for r in rows},
                "revenue": str(money(revenue)),
                "products": self.conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]}


def page(store):
    cards = "".join(
        f"<div class=card><h3>{html.escape(p['name'])}</h3>"
        f"<p>{html.escape(p['category'])}</p><b>{p['price']}</b>"
        f"<span>المتبقي: {p['stock']}</span></div>" for p in store.products())
    return ("<!doctype html><html lang=ar dir=rtl><meta charset=utf-8>"
            "<title>متجري</title><style>body{font-family:sans-serif;background:#0f172a;color:#e2e8f0}"
            ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px}"
            ".card{background:#1e293b;border-radius:12px;padding:16px}b{color:#fbbf24;display:block}"
            "</style><h1>متجري الإلكتروني</h1><div class=grid>" + cards + "</div></html>")


def make_handler(store):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/":
                self._send(200, page(store), "text/html; charset=utf-8")
            elif u.path == "/api/products":
                self._send(200, store.products(parse_qs(u.query).get("category", [None])[0]))
            elif u.path == "/api/summary":
                self._send(200, store.summary())
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if self.path == "/api/products":
                    pid = store.add_product(body["name"], body["price"],
                                            body.get("stock", 0), body.get("category", ""))
                    self._send(201, {"id": pid})
                elif self.path == "/api/checkout":
                    items = [(i["product_id"], i["qty"]) for i in body["items"]]
                    self._send(201, store.checkout(body["customer"], items, body.get("phone", "")))
                elif self.path == "/api/orders/status":
                    self._send(200, store.set_status(body["order_id"], body["status"]))
                else:
                    self._send(404, {"error": "not found"})
            except (ValueError, KeyError) as e:
                self._send(400, {"error": str(e)})
    return H


def seed(store):
    if not store.products():
        store.add_product("قهوة عربية 500غ", "12.50", 40, "مواد غذائية")
        store.add_product("عسل سدر طبيعي", "35", 15, "مواد غذائية")
        store.add_product("سماعات لاسلكية", "22.99", 25, "إلكترونيات")


if __name__ == "__main__":
    store = Store()
    seed(store)
    port = int(os.environ.get("PORT", "8000"))
    print(f"المتجر يعمل على http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), make_handler(store)).serve_forever()
