-- Transaction demo. Run with psql on freshly seeded data; errors in parts 2 and 3 are expected.
\echo '1. COMMIT: a supply and its history row are saved together'
BEGIN;
UPDATE books SET stock_qty = stock_qty + 5 WHERE book_id = 1;
INSERT INTO stock_movements(book_id, change, reason, user_id)
  SELECT 1, 5, 'supply', user_id FROM users WHERE role = 'inventory' LIMIT 1;
COMMIT;

\echo '2. Atomicity: the second line asks for too many copies, so the whole order disappears'
SELECT count(*) AS orders_before FROM orders;
BEGIN;
INSERT INTO orders(customer_id, created_by) VALUES (1, 1);
INSERT INTO order_items(order_id, book_id, quantity) VALUES (currval('orders_order_id_seq'), 1, 1);
INSERT INTO order_items(order_id, book_id, quantity) VALUES (currval('orders_order_id_seq'), 6, 999);
ROLLBACK;
SELECT count(*) AS orders_after FROM orders;

\echo '3. SAVEPOINT: undo only the failed line and keep the rest'
BEGIN;
INSERT INTO orders(customer_id, created_by) VALUES (1, 1);
INSERT INTO order_items(order_id, book_id, quantity) VALUES (currval('orders_order_id_seq'), 1, 1);
SAVEPOINT second_line;
INSERT INTO order_items(order_id, book_id, quantity) VALUES (currval('orders_order_id_seq'), 6, 999);
ROLLBACK TO SAVEPOINT second_line;
INSERT INTO invoices(order_id) VALUES (currval('orders_order_id_seq'));
COMMIT;
SELECT order_id, total FROM v_invoices ORDER BY order_id DESC LIMIT 1;

-- Isolation: open two psql windows. In both run BEGIN; then an UPDATE of the same book's stock.
-- The second one waits until the first commits (row lock), so two buyers cannot take the last copy.
