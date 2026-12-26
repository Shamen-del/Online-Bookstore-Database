"""End-to-end check of every defense scenario. WARNING: resets the database."""
import sys, runpy, re
sys.path.insert(0, "app")
runpy.run_path("app/seed.py")
from app import app, one, q

def client(email=None, password="demo12345"):
    c = app.test_client(); c.get("/login")
    if email:
        assert post(c, "/login", email=email, password=password).status_code == 200
    return c
def post(c, url, **data):
    with c.session_transaction() as s: tok = s.get("csrf")
    return c.post(url, data={**data, "csrf": tok}, follow_redirects=True)
def val(sql):
    with app.app_context(): return list(one(sql).values())[0]
ok = lambda cond, name: (print("PASS" if cond else "FAIL", name), cond or sys.exit(1))

anon = client()
post(anon, "/register", email="new@x.kg", password="longpassword", full_name="New Person", phone="1", address="a")
new = client("new@x.kg", "longpassword")
ok(b"New Person (customer)" in new.get("/").data, "registration and login")
admin, inv, clerk = client("admin@book.test"), client("inventory@book.test"), client("clerk@book.test")
post(inv, "/books/new", isbn="111", title="Test Book", authors="A One, B Two", publisher="P", category="C", price="20", reorder_level="2", is_active="on")
bid = val("SELECT book_id FROM books WHERE isbn='111'")
post(inv, f"/books/{bid}/edit", isbn="111", title="Test Book 2", authors="A One", publisher="P", category="C", price="25", reorder_level="2", is_active="on")
ok(val(f"SELECT price FROM books WHERE book_id={bid}") == 25, "add and edit book")
post(inv, "/stock", book_id=bid, reason="supply", quantity=5)
ok(val(f"SELECT stock_qty FROM books WHERE book_id={bid}") == 5, "supply")
r = post(inv, "/stock", book_id=bid, reason="writeoff", quantity=50)
ok(r.status_code == 200 and val(f"SELECT stock_qty FROM books WHERE book_id={bid}") == 5, "stock cannot go negative")

post(new, "/orders/new", **{f"qty_{bid}": "2"})
oid = val("SELECT max(order_id) FROM orders")
ok(val(f"SELECT total FROM v_invoices WHERE order_id={oid}") == 50 and val(f"SELECT stock_qty FROM books WHERE book_id={bid}") == 3, "order creates invoice and takes stock")
n = val("SELECT count(*) FROM orders")
r = post(new, "/orders/new", **{"qty_1": "1", f"qty_{bid}": "99"})
ok(b"Not enough stock" in r.data and val("SELECT count(*) FROM orders") == n, "oversell rolls back whole order")
r = post(clerk, f"/orders/{oid}/pay", amount="60", method="cash")
ok(b"exceeds the balance" in r.data, "overpayment rejected")
post(clerk, f"/orders/{oid}/pay", amount="20", method="cash")
ok(val(f"SELECT status FROM orders WHERE order_id={oid}") == "new", "partial payment")
r = post(new, f"/orders/{oid}/status", status="cancelled")
ok(b"cannot be cancelled" in r.data, "no cancel after payment")
post(clerk, f"/orders/{oid}/pay", amount="30", method="card")
ok(val(f"SELECT status FROM orders WHERE order_id={oid}") == "paid", "full payment marks paid")
r = post(clerk, f"/orders/{oid}/status", status="completed")
ok(b"Cannot change order status" in r.data, "status order enforced")
post(clerk, f"/orders/{oid}/status", status="shipped"); post(clerk, f"/orders/{oid}/status", status="completed")
ok(val(f"SELECT status FROM orders WHERE order_id={oid}") == "completed", "ship and complete")
post(new, "/orders/new", **{f"qty_{bid}": "3"}); o2 = val("SELECT max(order_id) FROM orders")
post(new, f"/orders/{o2}/status", status="cancelled")
ok(val(f"SELECT stock_qty FROM books WHERE book_id={bid}") == 3, "cancel restores stock")

ok(new.get("/orders/1").status_code == 404, "customer cannot see others' orders")
for c, url in [(new,"/reports"),(new,"/users"),(new,"/stock"),(new,"/customers"),(clerk,"/reports"),(clerk,"/books/new"),(inv,"/orders")]:
    assert c.get(url).status_code == 403, url
ok(post(new, f"/orders/{oid}/pay", amount="1", method="cash").status_code == 403, "role restrictions")
ok(anon.post("/orders/new", data={}).status_code == 400, "CSRF protection")
for c, urls in [(admin,["/","/reports","/users","/stock","/customers","/orders","/orders/1","/orders/new",f"/books/{bid}/edit"])]:
    for u in urls: assert c.get(u).status_code == 200, u
ok(True, "all pages render, including reports")
post(admin, "/users", full_name="S", email="s@book.test", password="longpassword", role="clerk")
uid = val("SELECT user_id FROM users WHERE email='s@book.test'")
s = client("s@book.test", "longpassword"); post(admin, "/users", user_id=uid)
ok(s.get("/customers").status_code == 302, "admin adds and deactivates staff")

import psycopg
post(clerk, "/customers/2/edit", full_name="Dana Updated", phone="5", address="b")
ok(val("SELECT full_name FROM customers WHERE customer_id=2") == "Dana Updated", "clerk edits a customer")
def denied(role, sql, uid=""):
    with app.app_context():
        from app import db
        q("SELECT set_config('app.user_id', %s, false)", [uid]); q(f"SET ROLE {role}")
        try:
            db().execute(sql); return False
        except psycopg.errors.InsufficientPrivilege:
            return True
cu = str(val("SELECT user_id FROM users WHERE email='customer@book.test'"))
with app.app_context():
    q("SELECT set_config('app.user_id', %s, false)", [cu]); q("SET ROLE bk_customer")
    ok({r["customer_id"] for r in q("SELECT customer_id FROM orders")} == {1}, "database hides other customers' orders")
ok(denied("bk_customer", "SELECT * FROM users", cu), "database: customer cannot read users")
ok(denied("bk_customer", "INSERT INTO orders(customer_id,created_by) VALUES (2,1)", cu), "database: no orders for someone else")
ok(denied("bk_clerk", "UPDATE books SET price=1"), "database: clerk cannot change prices")
ok(denied("bk_inventory", "SELECT * FROM payments"), "database: inventory cannot see payments")
