import os, re, secrets, functools
from pathlib import Path
import psycopg
from psycopg.rows import dict_row
from flask import Flask, g, request, session, redirect, url_for, render_template, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_SAMESITE="Lax")
DSN = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@localhost/bookstore")
QUERIES = Path(__file__).resolve().parent.parent / "sql" / "03_queries.sql"
STAFF = ("admin", "inventory", "clerk")

def db():
    if "db" not in g:
        g.db = psycopg.connect(DSN, row_factory=dict_row, autocommit=True)
    return g.db

def q(sql, args=None):
    cur = db().execute(sql, args)
    return cur.fetchall() if cur.description else []

def one(sql, args=None):
    rows = q(sql, args)
    return rows[0] if rows else None

@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()

@app.before_request
def load_user():
    g.user = None
    if "uid" in session:
        g.user = one("SELECT * FROM users WHERE user_id=%s AND is_active", [session["uid"]])
    if g.user:   # from here on PostgreSQL itself enforces this user's rights (04_security.sql)
        q("SELECT set_config('app.user_id', %s, false)", [str(g.user["user_id"])])
        q(f'SET ROLE bk_{g.user["role"]}')   # role is limited by a CHECK constraint
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400)

def roles(*allowed):
    def deco(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            if not g.user:
                return redirect(url_for("login"))
            if allowed and g.user["role"] not in allowed:
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco

@app.errorhandler(psycopg.Error)
def db_error(e):
    """Show database rule violations (triggers, constraints) as readable messages."""
    flash((e.diag.message_primary or "Database error"), "error")
    return redirect(request.referrer or url_for("books"))

def my_customer_id():
    row = one("SELECT customer_id FROM customers WHERE user_id=%s", [g.user["user_id"]])
    return row["customer_id"] if row else None

def create_user(email, password, name, role):
    if len(password) < 8:
        raise ValueError("Password must have at least 8 characters")
    return one("""INSERT INTO users(email,password_hash,full_name,role)
                  VALUES (%s,%s,%s,%s) RETURNING user_id""",
               [email.strip().lower(), generate_password_hash(password), name.strip(), role])["user_id"]

@app.errorhandler(ValueError)
def bad_value(e):
    flash(str(e), "error")
    return redirect(request.referrer or url_for("books"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        with db().transaction():
            uid = create_user(f["email"], f["password"], f["full_name"], "customer")
            q("INSERT INTO customers(user_id,full_name,phone,address) VALUES (%s,%s,%s,%s)",
              [uid, f["full_name"], f["phone"], f["address"]])
        flash("Account created. Please log in.")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = one("SELECT * FROM users WHERE email=%s AND is_active", [request.form["email"].strip().lower()])
        if u and check_password_hash(u["password_hash"], request.form["password"]):
            session.clear()
            session["uid"] = u["user_id"]
            return redirect(url_for("books"))
        flash("Wrong email or password", "error")
    return render_template("login.html")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
def books():
    s = request.args.get("s", "").strip()
    rows = q("""SELECT b.*, c.name AS category, p.name AS publisher,
                       string_agg(a.name, ', ' ORDER BY a.name) AS authors
                FROM books b JOIN categories c USING (category_id) JOIN publishers p USING (publisher_id)
                LEFT JOIN book_authors ba USING (book_id) LEFT JOIN authors a USING (author_id)
                GROUP BY b.book_id, c.name, p.name
                HAVING (b.title || ' ' || c.name || ' ' || COALESCE(string_agg(a.name,' '),'')) ILIKE %s
                ORDER BY b.title""", [f"%{s}%"])
    if not g.user or g.user["role"] not in ("admin", "inventory"):
        rows = [r for r in rows if r["is_active"]]
    return render_template("books.html", books=rows, s=s)

@app.route("/books/new", methods=["GET", "POST"])
@app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@roles("admin", "inventory")
def book_form(book_id=None):
    book = one("SELECT * FROM books WHERE book_id=%s", [book_id]) if book_id else None
    if book_id and not book:
        abort(404)
    if request.method == "POST":
        f = request.form
        names = [n.strip() for n in f["authors"].split(",") if n.strip()]
        if not names:
            raise ValueError("Enter at least one author")
        with db().transaction():
            ids = {}
            for table, key in (("publishers", "publisher_id"), ("categories", "category_id")):
                ids[key] = one(f"""INSERT INTO {table}(name) VALUES (%s)
                    ON CONFLICT (name) DO UPDATE SET name=EXCLUDED.name RETURNING {key}""",
                    [f[key.removesuffix("_id")].strip()])[key]
            vals = [f["isbn"], f["title"], ids["publisher_id"], ids["category_id"], f["price"],
                    f["reorder_level"], "is_active" in f]
            if book_id:
                q("""UPDATE books SET isbn=%s,title=%s,publisher_id=%s,category_id=%s,price=%s,
                     reorder_level=%s,is_active=%s WHERE book_id=%s""", vals + [book_id])
                q("DELETE FROM book_authors WHERE book_id=%s", [book_id])
                bid = book_id
            else:
                bid = one("""INSERT INTO books(isbn,title,publisher_id,category_id,price,reorder_level,is_active)
                             VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING book_id""", vals)["book_id"]
            for n in dict.fromkeys(names):
                aid = one("""INSERT INTO authors(name) VALUES (%s)
                    ON CONFLICT (name) DO UPDATE SET name=EXCLUDED.name RETURNING author_id""", [n])["author_id"]
                q("INSERT INTO book_authors VALUES (%s,%s)", [bid, aid])
        flash("Book saved")
        return redirect(url_for("books"))
    extra = {}
    if book:
        extra = one("""SELECT p.name AS publisher, c.name AS category,
              (SELECT string_agg(a.name, ', ') FROM book_authors ba JOIN authors a USING (author_id)
               WHERE ba.book_id=b.book_id) AS authors
              FROM books b JOIN publishers p USING (publisher_id) JOIN categories c USING (category_id)
              WHERE b.book_id=%s""", [book_id])
    return render_template("book_form.html", book={**(book or {"is_active": True, "reorder_level": 3}), **extra})

@app.route("/stock", methods=["GET", "POST"])
@roles("admin", "inventory")
def stock():
    if request.method == "POST":
        f = request.form
        qty = int(f["quantity"])
        if qty <= 0:
            raise ValueError("Quantity must be positive")
        change = qty if f["reason"] == "supply" else -qty
        with db().transaction():
            q("UPDATE books SET stock_qty=stock_qty+%s WHERE book_id=%s", [change, f["book_id"]])
            q("INSERT INTO stock_movements(book_id,change,reason,user_id) VALUES (%s,%s,%s,%s)",
              [f["book_id"], change, f["reason"] if f["reason"] == "supply" else "writeoff", g.user["user_id"]])
        flash("Stock updated")
        return redirect(url_for("stock"))
    return render_template("stock.html",
        books=q("SELECT book_id,title,stock_qty FROM books ORDER BY title"),
        moves=q("""SELECT m.moved_at, b.title, m.change, m.reason, m.order_id, u.full_name
                   FROM stock_movements m JOIN books b USING (book_id) JOIN users u USING (user_id)
                   ORDER BY m.movement_id DESC LIMIT 50"""))

@app.route("/customers", methods=["GET", "POST"])
@roles("admin", "clerk")
def customers():
    if request.method == "POST":
        f = request.form
        q("INSERT INTO customers(full_name,phone,address) VALUES (%s,%s,%s)",
          [f["full_name"], f["phone"], f["address"]])
        flash("Customer registered")
        return redirect(url_for("customers"))
    return render_template("customers.html", customers=q("SELECT * FROM customers ORDER BY full_name"))

@app.route("/customers/<int:customer_id>/edit", methods=["GET", "POST"])
@roles("admin", "clerk")
def edit_customer(customer_id):
    c = one("SELECT * FROM customers WHERE customer_id=%s", [customer_id])
    if not c:
        abort(404)
    if request.method == "POST":
        f = request.form
        q("UPDATE customers SET full_name=%s, phone=%s, address=%s WHERE customer_id=%s",
          [f["full_name"], f["phone"], f["address"], customer_id])
        flash("Customer updated")
        return redirect(url_for("customers"))
    return render_template("customer_form.html", c=c)

@app.route("/orders/new", methods=["GET", "POST"])
@roles("admin", "clerk", "customer")
def new_order():
    is_cust = g.user["role"] == "customer"
    if request.method == "POST":
        cid = my_customer_id() if is_cust else int(request.form["customer_id"])
        items = [(int(k[4:]), int(v)) for k, v in request.form.items()
                 if re.fullmatch(r"qty_\d+", k) and v.strip() not in ("", "0")]
        if not items:
            raise ValueError("Choose at least one book")
        with db().transaction():   # all items succeed, or nothing is saved
            oid = one("INSERT INTO orders(customer_id,created_by) VALUES (%s,%s) RETURNING order_id",
                      [cid, g.user["user_id"]])["order_id"]
            for book_id, qty in sorted(items):
                q("INSERT INTO order_items(order_id,book_id,quantity) VALUES (%s,%s,%s)", [oid, book_id, qty])
            q("INSERT INTO invoices(order_id) VALUES (%s)", [oid])
        flash(f"Order #{oid} created")
        return redirect(url_for("order", order_id=oid))
    return render_template("new_order.html", is_cust=is_cust,
        books=q("SELECT * FROM books WHERE is_active AND stock_qty>0 ORDER BY title"),
        customers=[] if is_cust else q("SELECT * FROM customers ORDER BY full_name"))

@app.route("/orders")
@roles("admin", "clerk", "customer")
def orders():
    cid = my_customer_id() if g.user["role"] == "customer" else None
    return render_template("orders.html", orders=q("""SELECT v.*, c.full_name
        FROM v_invoices v JOIN customers c USING (customer_id)
        WHERE %(c)s::int IS NULL OR v.customer_id=%(c)s::int ORDER BY v.order_id DESC""", {"c": cid}))

def get_order(order_id):
    """Row-level access: a customer can open only their own orders."""
    o = one("""SELECT v.*, c.full_name, c.phone, c.address FROM v_invoices v
               JOIN customers c USING (customer_id) WHERE v.order_id=%s""", [order_id])
    if not o or (g.user["role"] == "customer" and o["customer_id"] != my_customer_id()):
        abort(404)
    return o

@app.route("/orders/<int:order_id>")
@roles("admin", "clerk", "customer")
def order(order_id):
    o = get_order(order_id)
    return render_template("order.html", o=o,
        items=q("""SELECT b.title, i.quantity, i.unit_price, i.quantity*i.unit_price AS amount
                   FROM order_items i JOIN books b USING (book_id) WHERE i.order_id=%s ORDER BY b.title""", [order_id]),
        payments=q("""SELECT p.* FROM payments p JOIN invoices USING (invoice_id)
                      WHERE order_id=%s ORDER BY paid_at""", [order_id]))

@app.post("/orders/<int:order_id>/pay")
@roles("admin", "clerk")
def pay(order_id):
    o = get_order(order_id)
    q("INSERT INTO payments(invoice_id,amount,method,received_by) VALUES (%s,%s,%s,%s)",
      [o["invoice_id"], request.form["amount"], request.form["method"], g.user["user_id"]])
    flash("Payment recorded")
    return redirect(url_for("order", order_id=order_id))

@app.post("/orders/<int:order_id>/status")
@roles("admin", "clerk", "customer")
def status(order_id):
    get_order(order_id)
    new = request.form["status"]
    if g.user["role"] == "customer" and new != "cancelled":
        abort(403)
    q("UPDATE orders SET status=%s WHERE order_id=%s", [new, order_id])
    flash(f"Order is now {new}")
    return redirect(url_for("order", order_id=order_id))

@app.route("/reports")
@roles("admin")
def reports():
    out = []
    for block in QUERIES.read_text().split("-- name: ")[1:]:
        title, sql = block.split("\n", 1)
        out.append((title, q(sql)))
    return render_template("reports.html", reports=out)

@app.route("/users", methods=["GET", "POST"])
@roles("admin")
def users():
    if request.method == "POST":
        f = request.form
        if "user_id" in f:
            if int(f["user_id"]) == g.user["user_id"]:
                raise ValueError("You cannot deactivate yourself")
            q("UPDATE users SET is_active = NOT is_active WHERE user_id=%s", [f["user_id"]])
        else:
            if f["role"] not in STAFF:
                abort(400)
            create_user(f["email"], f["password"], f["full_name"], f["role"])
        return redirect(url_for("users"))
    return render_template("users.html", users=q("SELECT * FROM users ORDER BY role, full_name"), staff=STAFF)

if __name__ == "__main__":
    app.run(port=5001)
