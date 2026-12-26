"""Creates the tables and loads demo data. WARNING: erases the target database's public schema."""
from pathlib import Path
from app import app, db, q, one, create_user

SQL = Path(__file__).resolve().parent.parent / "sql"
PASSWORD = "demo12345"   # demo accounts only

BOOKS = [  # isbn, title, author, publisher, category, price, stock
 ("9780132350884","Clean Code","Robert C. Martin","Prentice Hall","Programming",35.00,12),
 ("9780201633610","Design Patterns","Erich Gamma","Addison-Wesley","Programming",45.00,6),
 ("9780073523323","Database System Concepts","Abraham Silberschatz","McGraw-Hill","Databases",80.00,9),
 ("9781449373320","Designing Data-Intensive Applications","Martin Kleppmann","O'Reilly","Databases",50.00,15),
 ("9780141439518","Pride and Prejudice","Jane Austen","Penguin","Classics",9.50,20),
 ("9780140449136","Crime and Punishment","Fyodor Dostoevsky","Penguin","Classics",12.00,2),
 ("9780451524935","1984","George Orwell","Signet","Fiction",10.00,25),
 ("9780062315007","The Alchemist","Paulo Coelho","HarperOne","Fiction",14.00,8)]

with app.app_context():
    for name in ("01_schema.sql", "02_logic.sql", "04_security.sql"):
        db().execute((SQL / name).read_text())
    ids = {r: create_user(f"{r}@book.test", PASSWORD, n, r) for r, n in
           [("admin","Aida Admin"),("inventory","Ivan Stock"),("clerk","Cholpon Clerk"),("customer","Nur Reader")]}
    q("INSERT INTO customers(user_id,full_name,phone,address) VALUES (%s,'Nur Reader','0700 000 001','Demo street 1')", [ids["customer"]])
    for n, p in [("Dana Buyer","0700 000 002"),("Timur Walkin","0700 000 003")]:
        q("INSERT INTO customers(full_name,phone,address) VALUES (%s,%s,'Demo street 2')", [n, p])
    for isbn, title, author, pub, cat, price, stock in BOOKS:
        pid = one("INSERT INTO publishers(name) VALUES (%s) ON CONFLICT(name) DO UPDATE SET name=EXCLUDED.name RETURNING publisher_id",[pub])["publisher_id"]
        cid = one("INSERT INTO categories(name) VALUES (%s) ON CONFLICT(name) DO UPDATE SET name=EXCLUDED.name RETURNING category_id",[cat])["category_id"]
        aid = one("INSERT INTO authors(name) VALUES (%s) RETURNING author_id",[author])["author_id"]
        bid = one("INSERT INTO books(isbn,title,publisher_id,category_id,price,stock_qty) VALUES (%s,%s,%s,%s,%s,%s) RETURNING book_id",
                  [isbn,title,pid,cid,price,stock])["book_id"]
        q("INSERT INTO book_authors VALUES (%s,%s)", [bid, aid])
        q("INSERT INTO stock_movements(book_id,change,reason,user_id) VALUES (%s,%s,'supply',%s)", [bid, stock, ids["inventory"]])
    # (customer, items, months ago, how much to pay: 'all' / amount / None, later statuses)
    for cust, items, ago, pay, later in [
        (1,[(1,1),(4,1)],2,"all",["shipped","completed"]), (2,[(5,3),(7,2)],2,"all",["shipped","completed"]),
        (3,[(3,1)],1,"all",["shipped"]), (1,[(7,1)],1,"all",[]),
        (2,[(4,2),(2,1)],0,50,[]), (3,[(8,1)],0,None,["cancelled"])]:
        oid = one("INSERT INTO orders(customer_id,created_by,created_at) VALUES (%s,%s,now() - make_interval(months => %s)) RETURNING order_id",
                  [cust, ids["clerk"], ago])["order_id"]
        for b, n in items:
            q("INSERT INTO order_items(order_id,book_id,quantity) VALUES (%s,%s,%s)", [oid, b, n])
        inv = one("INSERT INTO invoices(order_id,issued_at) SELECT order_id,created_at FROM orders WHERE order_id=%s RETURNING invoice_id",[oid])["invoice_id"]
        if pay:
            amount = one("SELECT total FROM v_invoices WHERE invoice_id=%s",[inv])["total"] if pay == "all" else pay
            q("INSERT INTO payments(invoice_id,amount,method,received_by,paid_at) SELECT %s,%s,'card',%s,issued_at FROM invoices WHERE invoice_id=%s",[inv,amount,ids["clerk"],inv])
        for s in later:
            q("UPDATE orders SET status=%s WHERE order_id=%s", [s, oid])
    print("Database ready.")
