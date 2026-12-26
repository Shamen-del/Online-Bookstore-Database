-- Online Bookstore Management System (PostgreSQL 14+). Schema is in 3NF.
DROP SCHEMA public CASCADE;  CREATE SCHEMA public;

CREATE TABLE users (
  user_id       SERIAL PRIMARY KEY,
  email         VARCHAR(120) NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  full_name     VARCHAR(100) NOT NULL,
  role          VARCHAR(20) NOT NULL CHECK (role IN ('admin','inventory','clerk','customer')),
  is_active     BOOLEAN NOT NULL DEFAULT TRUE
);
-- A customer may exist without a login (walk-in buyer registered by a clerk).
CREATE TABLE customers (
  customer_id SERIAL PRIMARY KEY,
  user_id     INT UNIQUE REFERENCES users ON DELETE SET NULL,
  full_name   VARCHAR(100) NOT NULL,
  phone       VARCHAR(30) NOT NULL,
  address     VARCHAR(200) NOT NULL
);
CREATE TABLE publishers (publisher_id SERIAL PRIMARY KEY, name VARCHAR(100) NOT NULL UNIQUE);
CREATE TABLE categories (category_id  SERIAL PRIMARY KEY, name VARCHAR(60)  NOT NULL UNIQUE);
CREATE TABLE authors    (author_id    SERIAL PRIMARY KEY, name VARCHAR(100) NOT NULL UNIQUE);
CREATE TABLE books (
  book_id       SERIAL PRIMARY KEY,
  isbn          VARCHAR(20) NOT NULL UNIQUE,
  title         VARCHAR(200) NOT NULL,
  publisher_id  INT NOT NULL REFERENCES publishers,
  category_id   INT NOT NULL REFERENCES categories,
  price         NUMERIC(10,2) NOT NULL CHECK (price > 0),
  stock_qty     INT NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
  reorder_level INT NOT NULL DEFAULT 3 CHECK (reorder_level >= 0),
  is_active     BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE book_authors (               -- many-to-many
  book_id   INT REFERENCES books ON DELETE CASCADE,
  author_id INT REFERENCES authors,
  PRIMARY KEY (book_id, author_id)
);
CREATE TABLE orders (
  order_id    SERIAL PRIMARY KEY,
  customer_id INT NOT NULL REFERENCES customers,
  created_by  INT NOT NULL REFERENCES users,
  status      VARCHAR(12) NOT NULL DEFAULT 'new'
              CHECK (status IN ('new','paid','shipped','completed','cancelled')),
  created_at  TIMESTAMP NOT NULL DEFAULT now()
);
CREATE TABLE order_items (
  order_id   INT REFERENCES orders,
  book_id    INT REFERENCES books,
  quantity   INT NOT NULL CHECK (quantity > 0),
  unit_price NUMERIC(10,2) NOT NULL,      -- price at the time of sale, set by trigger
  PRIMARY KEY (order_id, book_id)
);
CREATE TABLE invoices (                   -- total is derived from order_items (see view)
  invoice_id SERIAL PRIMARY KEY,
  order_id   INT NOT NULL UNIQUE REFERENCES orders,
  issued_at  TIMESTAMP NOT NULL DEFAULT now()
);
CREATE TABLE payments (
  payment_id  SERIAL PRIMARY KEY,
  invoice_id  INT NOT NULL REFERENCES invoices,
  amount      NUMERIC(10,2) NOT NULL CHECK (amount > 0),
  method      VARCHAR(10) NOT NULL CHECK (method IN ('cash','card','transfer')),
  received_by INT NOT NULL REFERENCES users,
  paid_at     TIMESTAMP NOT NULL DEFAULT now()
);
CREATE TABLE stock_movements (
  movement_id SERIAL PRIMARY KEY,
  book_id     INT NOT NULL REFERENCES books,
  change      INT NOT NULL CHECK (change <> 0),
  reason      VARCHAR(10) NOT NULL CHECK (reason IN ('supply','sale','cancel','writeoff')),
  order_id    INT REFERENCES orders,
  user_id     INT NOT NULL REFERENCES users,
  moved_at    TIMESTAMP NOT NULL DEFAULT now()
);
CREATE INDEX ON books (title);
CREATE INDEX ON orders (customer_id);
CREATE INDEX ON payments (invoice_id);
