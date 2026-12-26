-- Basic operations. Everything runs inside a transaction that is rolled back, so data is unchanged.
BEGIN;
INSERT INTO categories(name) VALUES ('Poetry') RETURNING *;
UPDATE categories SET name = 'Poetry and Drama' WHERE name = 'Poetry' RETURNING *;
DELETE FROM categories WHERE name = 'Poetry and Drama' RETURNING *;

SELECT title, price FROM books WHERE price BETWEEN 10 AND 40 ORDER BY price DESC;
SELECT title FROM books WHERE title ILIKE '%design%';
SELECT DISTINCT method FROM payments;
SELECT title, stock_qty,
       CASE WHEN stock_qty = 0 THEN 'sold out'
            WHEN stock_qty <= reorder_level THEN 'reorder' ELSE 'ok' END AS stock_state
FROM books ORDER BY stock_qty LIMIT 5;
SELECT b.title, a.name AS author FROM books b
  JOIN book_authors ba USING (book_id) JOIN authors a USING (author_id) ORDER BY b.title;
SELECT c.full_name, COUNT(o.order_id) AS orders FROM customers c
  LEFT JOIN orders o USING (customer_id) GROUP BY c.customer_id ORDER BY orders DESC;
ROLLBACK;
