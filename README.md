# Online Bookstore Management System
**Author:** Shamen Kalmurzaev  
**University:** American University of Central Asia (AUCA)  
**Course:** Databases  
**DBMS:** PostgreSQL

Python (Flask) + PostgreSQL. Database course project.

## Run it
1. Install PostgreSQL 15+ and Python 3.10+.
2. `createdb -U postgres bookstore`
3. `pip install -r requirements.txt`
4. Set the connection string if your password is not `postgres`:
   - macOS/Linux: `export DATABASE_URL=postgresql://postgres:PASSWORD@localhost/bookstore`
   - Windows PowerShell: `$env:DATABASE_URL="postgresql://postgres:PASSWORD@localhost/bookstore"`
5. `python app/seed.py` (**erases** the database's public schema, then loads demo data)
6. `python app/app.py` and open http://localhost:5001

Demo logins (password `demo12345`): admin@book.test, inventory@book.test, clerk@book.test, customer@book.test

## Roles
| Function | Admin | Inventory | Clerk | Customer |
|---|---|---|---|---|
| Browse and search books | yes | yes | yes | yes |
| Add/edit books, manage stock | yes | yes | | |
| Register walk-in customers | yes | | yes | |
| Place orders | yes | | yes | own |
| View orders and invoices | yes | | yes | own |
| Record payments, ship, complete | yes | | yes | |
| Cancel an unpaid order | yes | | yes | own |
| Reports, user management | yes | | | |

## SQL scripts
Run them with psql from the project folder after seeding, for example `psql -U postgres -d bookstore -f sql/06_transactions.sql`.
`seed.py` already runs 01, 02 and 04, so do not run those again by hand.

| File | Shows |
|---|---|
| 01_schema, 02_logic | tables, constraints, triggers, view |
| 03_queries | report queries (joins, HAVING, subquery, CTE, window) |
| 04_security | roles, GRANT, row-level security |
| 05_basic_queries | INSERT, UPDATE, DELETE, SELECT basics |
| 06_transactions | COMMIT, ROLLBACK, SAVEPOINT |
| 07_indexing | EXPLAIN ANALYZE before and after an index |
| 08_sql_injection | vulnerable and safe query |
| 09_security_test | the database refusing access |
| 10_csv | CSV import and export |

Backup: `sh backup/backup.sh` or `.\backup\backup.ps1`. Restore: see `backup/RESTORE.md`.
Full design notes: [docs/database_design.md](docs/database_design.md).

## Database design
![ER diagram](docs/er_diagram.png)

**Normalization (3NF).** Every non-key column depends on the whole key and nothing else.
Authors are linked through `book_authors` (many-to-many). Publisher and category names are stored once.
Invoice totals and paid amounts are computed in the view `v_invoices`, not stored.
`order_items.unit_price` is not redundant: it records the price at the time of sale.
`customers.full_name` is kept apart from `users.full_name` because walk-in customers have no account.

**Business rules** (`sql/02_logic.sql`)
- Selling takes stock atomically; stock can never be negative, even with two buyers at once.
- An order is one transaction: if one book is short, nothing is saved.
- No overpayment. Full payment sets the order to `paid`.
- Status flow: new → paid → shipped → completed, or new → cancelled (only without payments).
- Cancelling returns books to stock. Order items and payments cannot be edited.

**Security.** Hashed passwords, parameterized queries, CSRF tokens, role checks on the server.
Access is checked twice: in the application, and by PostgreSQL roles with row-level security (`sql/04_security.sql`).

**Limitations.** No online payment gateway (staff record payments), no refunds.

## Defense walkthrough
1. Register a new customer and log in.
2. As inventory: add a book, record a supply, show the movement history.
3. As customer: order 2 books; show the invoice and reduced stock.
4. Try ordering more than is in stock (the form blocks it; the trigger is the backstop).
5. As clerk: record a partial payment, then the rest; ship and complete the order.
6. As customer: show order history; open `/reports` to show "Forbidden".
7. As admin: show reports and explain the SQL in `sql/03_queries.sql`; add and deactivate a staff user.
8. In psql: run `09_security_test.sql`, `06_transactions.sql` and `07_indexing.sql`.

To demonstrate a trigger directly in psql:
`UPDATE orders SET status='completed' WHERE status='new';`
