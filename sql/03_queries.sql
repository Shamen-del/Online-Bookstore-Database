-- Report queries. The app loads this file, so what you defend is what runs.
-- name: Monthly sales
SELECT to_char(o.created_at,'YYYY-MM') AS month, COUNT(DISTINCT o.order_id) AS orders,
       SUM(i.quantity) AS books_sold, SUM(i.quantity*i.unit_price) AS sales
FROM orders o JOIN order_items i USING (order_id)
WHERE o.status <> 'cancelled' GROUP BY 1 ORDER BY 1;

-- name: Best-selling books (window function)
SELECT RANK() OVER (ORDER BY SUM(i.quantity) DESC) AS rank, b.title,
       SUM(i.quantity) AS copies, SUM(i.quantity*i.unit_price) AS sales
FROM order_items i JOIN books b USING (book_id) JOIN orders o USING (order_id)
WHERE o.status <> 'cancelled' GROUP BY b.book_id, b.title ORDER BY rank, b.title LIMIT 10;

-- name: Sales by category, share of total (CTE)
WITH s AS (
  SELECT c.name AS category, SUM(i.quantity*i.unit_price) AS sales
  FROM order_items i JOIN orders o USING (order_id) JOIN books b USING (book_id)
       JOIN categories c USING (category_id)
  WHERE o.status <> 'cancelled' GROUP BY c.name)
SELECT category, sales, ROUND(100*sales/SUM(sales) OVER (),1) AS percent FROM s ORDER BY sales DESC;

-- name: Customers spending above average (HAVING and subquery)
SELECT c.full_name, COUNT(DISTINCT o.order_id) AS orders, SUM(i.quantity*i.unit_price) AS spent
FROM customers c JOIN orders o USING (customer_id) JOIN order_items i USING (order_id)
WHERE o.status <> 'cancelled'
GROUP BY c.customer_id, c.full_name
HAVING SUM(i.quantity*i.unit_price) > (
  SELECT AVG(t) FROM (SELECT SUM(i2.quantity*i2.unit_price) AS t
    FROM orders o2 JOIN order_items i2 USING (order_id)
    WHERE o2.status <> 'cancelled' GROUP BY o2.customer_id) x)
ORDER BY spent DESC;

-- name: Unpaid invoices
SELECT v.invoice_id, c.full_name, v.total, v.paid, v.total - v.paid AS balance
FROM v_invoices v JOIN customers c USING (customer_id)
WHERE v.status = 'new' AND v.total > v.paid ORDER BY balance DESC;

-- name: Low stock
SELECT title, stock_qty, reorder_level FROM books
WHERE is_active AND stock_qty <= reorder_level ORDER BY stock_qty;

-- name: Books never sold (NOT EXISTS)
SELECT b.title, b.stock_qty FROM books b
WHERE NOT EXISTS (SELECT 1 FROM order_items i JOIN orders o USING (order_id)
                  WHERE i.book_id=b.book_id AND o.status <> 'cancelled')
ORDER BY b.title;
