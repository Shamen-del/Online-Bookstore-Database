-- Shows the database itself refusing access. Run with psql after seeding; errors are expected.
\set ON_ERROR_STOP off
BEGIN;
SELECT set_config('app.user_id', user_id::text, true) FROM users WHERE email = 'customer@book.test';
SET LOCAL ROLE bk_customer;
\echo 'A customer sees only their own orders'
SELECT order_id, customer_id, status FROM orders ORDER BY order_id;
\echo 'and may not read the users table'
SELECT * FROM users;
ROLLBACK;
BEGIN;
SET LOCAL ROLE bk_clerk;
\echo 'A clerk may not change prices'
UPDATE books SET price = 1;
ROLLBACK;
