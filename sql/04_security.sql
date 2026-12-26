-- Database-level access control: one PostgreSQL role per application role, plus row-level security.
-- After login the app runs SET ROLE bk_<role>, so these rules apply to the web app and to psql alike.
DO $$
DECLARE r TEXT;
BEGIN
  FOREACH r IN ARRAY ARRAY['bk_admin','bk_inventory','bk_clerk','bk_customer'] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('CREATE ROLE %I NOLOGIN', r);
    END IF;
  END LOOP;
END $$;

GRANT USAGE ON SCHEMA public TO bk_admin, bk_inventory, bk_clerk, bk_customer;
GRANT SELECT ON books, authors, publishers, categories, book_authors
  TO bk_admin, bk_inventory, bk_clerk, bk_customer;

-- Catalogue and stock
GRANT INSERT, UPDATE ON books, authors, publishers, categories TO bk_admin, bk_inventory;
GRANT INSERT, DELETE ON book_authors TO bk_admin, bk_inventory;
GRANT SELECT, INSERT ON stock_movements TO bk_admin, bk_inventory;
GRANT SELECT (user_id, full_name) ON users TO bk_inventory, bk_clerk;
GRANT SELECT, INSERT, UPDATE ON users TO bk_admin;

-- Sales (nobody may delete; payments and items cannot be updated)
GRANT SELECT ON customers, orders, order_items, invoices, payments, v_invoices TO bk_admin, bk_clerk, bk_customer;
GRANT INSERT ON orders, order_items, invoices TO bk_admin, bk_clerk, bk_customer;
GRANT UPDATE (status) ON orders TO bk_admin, bk_clerk, bk_customer;
GRANT INSERT, UPDATE ON customers TO bk_admin, bk_clerk;
GRANT INSERT ON payments TO bk_admin, bk_clerk;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO bk_admin, bk_inventory, bk_clerk, bk_customer;

-- Triggers update stock and status on the user's behalf, so they run with the owner's rights.
ALTER FUNCTION trg_item_insert()  SECURITY DEFINER SET search_path = public, pg_temp;
ALTER FUNCTION trg_payment()      SECURITY DEFINER SET search_path = public, pg_temp;
ALTER FUNCTION trg_payment_done() SECURITY DEFINER SET search_path = public, pg_temp;
ALTER FUNCTION trg_status()       SECURITY DEFINER SET search_path = public, pg_temp;
ALTER VIEW v_invoices SET (security_invoker = true);   -- the view obeys the caller's policies

CREATE FUNCTION my_customer_id() RETURNS INT LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = public, pg_temp AS $$
  SELECT customer_id FROM customers
  WHERE user_id = NULLIF(current_setting('app.user_id', true), '')::int
$$;

ALTER TABLE customers   ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders      ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices    ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments    ENABLE ROW LEVEL SECURITY;

CREATE POLICY staff ON customers   TO bk_admin, bk_clerk USING (true) WITH CHECK (true);
CREATE POLICY staff ON orders      TO bk_admin, bk_clerk USING (true) WITH CHECK (true);
CREATE POLICY staff ON order_items TO bk_admin, bk_clerk USING (true) WITH CHECK (true);
CREATE POLICY staff ON invoices    TO bk_admin, bk_clerk USING (true) WITH CHECK (true);
CREATE POLICY staff ON payments    TO bk_admin, bk_clerk USING (true) WITH CHECK (true);

CREATE POLICY own_read ON customers FOR SELECT TO bk_customer USING (customer_id = my_customer_id());
CREATE POLICY own_read ON orders FOR SELECT TO bk_customer USING (customer_id = my_customer_id());
CREATE POLICY own_new  ON orders FOR INSERT TO bk_customer WITH CHECK (
  customer_id = my_customer_id() AND status = 'new'
  AND created_by = current_setting('app.user_id')::int);
CREATE POLICY own_cancel ON orders FOR UPDATE TO bk_customer
  USING (customer_id = my_customer_id()) WITH CHECK (status = 'cancelled');
-- The subqueries below are themselves filtered by the policy on orders / invoices.
CREATE POLICY own ON order_items TO bk_customer
  USING (order_id IN (SELECT order_id FROM orders)) WITH CHECK (order_id IN (SELECT order_id FROM orders));
CREATE POLICY own ON invoices TO bk_customer
  USING (order_id IN (SELECT order_id FROM orders)) WITH CHECK (order_id IN (SELECT order_id FROM orders));
CREATE POLICY own ON payments FOR SELECT TO bk_customer
  USING (invoice_id IN (SELECT invoice_id FROM invoices));
