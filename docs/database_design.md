# Database design

## 1. Goal
A bookstore must know what it has in stock, who ordered what, and what has been paid. The database keeps these facts consistent for four kinds of users.

## 2. Entities and relationships
![ER diagram](er_diagram.png)

- One publisher and one category have many books (1:N).
- Books and authors are many-to-many, through `book_authors`.
- A customer has many orders; books and orders are many-to-many through `order_items`.
- An order has one invoice; an invoice can have several payments.
- A user account belongs to at most one customer (1:1, optional).

## 3. Data dictionary
| Table | Holds | Key constraints |
|---|---|---|
| users | login accounts and roles | unique email, role CHECK |
| customers | contact data of buyers | optional unique user_id |
| publishers, categories, authors | reference lists | unique name |
| books | catalogue and current stock | unique ISBN, price > 0, stock >= 0 |
| book_authors | who wrote what | composite PK |
| orders | order header and status | status CHECK |
| order_items | books in an order | composite PK, quantity > 0 |
| invoices | one bill per order | unique order_id |
| payments | money received | amount > 0, method CHECK |
| stock_movements | history of stock changes | change <> 0 |

## 4. Normalization
Starting point, one flat sales sheet:

`sale(order_id, date, customer_name, phone, address, isbn, title, authors, publisher, category, list_price, unit_price, quantity)`

- **1NF:** `authors` holds several values in one cell, so there is one author per row (`book_authors`).
- **2NF:** with the key (order_id, isbn), date and customer depend only on `order_id`, and title and publisher only on `isbn`. They move to `orders` and `books`; `order_items` keeps what depends on both.
- **3NF:** phone and address depend on the customer, not on the order, so they move to `customers`. Publisher and category get their own tables so each name is stored once.

Deliberate choices:
- `order_items.unit_price` is the price at sale time. It must not change when the catalogue price does.
- `books.stock_qty` can be derived from `stock_movements`. It is stored for fast, lockable stock checks; triggers and the app update both together.
- Invoice totals are not stored; the view `v_invoices` computes them.

## 5. Integrity and security
- Constraints and triggers: `sql/01_schema.sql`, `sql/02_logic.sql`.
- Roles, GRANTs and row-level security: `sql/04_security.sql`.
- After login the app runs `SET ROLE`, so PostgreSQL checks each query. The app still connects as the database owner (needed for login and registration), so this does not protect against someone who steals that password or can run arbitrary SQL through the connection.

## 6. Indexes
Primary keys and UNIQUE constraints are indexed automatically. Extra indexes cover book titles, a customer's orders and an invoice's payments. `sql/07_indexing.sql` shows the effect of a composite index with `EXPLAIN ANALYZE`; note your own timings when you run it.
