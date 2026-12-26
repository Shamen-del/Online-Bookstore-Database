-- Business rules live in the database, so no client can bypass them.

-- Selling: copy the current price, take stock atomically, log the movement.
CREATE FUNCTION trg_item_insert() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE o orders;
BEGIN
  SELECT * INTO o FROM orders WHERE order_id = NEW.order_id FOR UPDATE;
  IF o.status <> 'new' OR EXISTS (SELECT 1 FROM invoices WHERE order_id = o.order_id) THEN
    RAISE EXCEPTION 'Order % is closed for new items', o.order_id;
  END IF;
  UPDATE books SET stock_qty = stock_qty - NEW.quantity
   WHERE book_id = NEW.book_id AND is_active AND stock_qty >= NEW.quantity
   RETURNING price INTO NEW.unit_price;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Not enough stock (or book unavailable) for book %', NEW.book_id;
  END IF;
  INSERT INTO stock_movements(book_id, change, reason, order_id, user_id)
  VALUES (NEW.book_id, -NEW.quantity, 'sale', o.order_id, o.created_by);
  RETURN NEW;
END $$;
CREATE TRIGGER item_insert BEFORE INSERT ON order_items
  FOR EACH ROW EXECUTE FUNCTION trg_item_insert();

CREATE FUNCTION trg_item_frozen() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Order items cannot be changed; cancel the order instead'; END $$;
CREATE TRIGGER item_frozen BEFORE UPDATE OR DELETE ON order_items
  FOR EACH ROW EXECUTE FUNCTION trg_item_frozen();

CREATE VIEW v_invoices AS
SELECT i.invoice_id, i.order_id, o.customer_id, o.status, i.issued_at,
       (SELECT COALESCE(SUM(quantity*unit_price),0) FROM order_items WHERE order_id=o.order_id) AS total,
       (SELECT COALESCE(SUM(amount),0) FROM payments WHERE invoice_id=i.invoice_id) AS paid
FROM invoices i JOIN orders o USING (order_id);

-- Payments: no overpayment, no paying cancelled orders; full payment marks order paid.
CREATE FUNCTION trg_payment() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE inv v_invoices; oid INT;
BEGIN
  SELECT order_id INTO oid FROM invoices WHERE invoice_id = NEW.invoice_id;
  PERFORM 1 FROM orders WHERE order_id = oid FOR UPDATE;   -- serialise concurrent payments
  SELECT * INTO inv FROM v_invoices WHERE invoice_id = NEW.invoice_id;
  IF inv.status <> 'new' THEN RAISE EXCEPTION 'This order does not accept payments'; END IF;
  IF NEW.amount > inv.total - inv.paid THEN
    RAISE EXCEPTION 'Payment exceeds the balance due (%)', inv.total - inv.paid;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER payment_check BEFORE INSERT ON payments
  FOR EACH ROW EXECUTE FUNCTION trg_payment();

CREATE FUNCTION trg_payment_done() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  UPDATE orders o SET status='paid' FROM v_invoices v
   WHERE v.invoice_id = NEW.invoice_id AND v.order_id = o.order_id AND v.paid >= v.total;
  RETURN NULL;
END $$;
CREATE TRIGGER payment_done AFTER INSERT ON payments
  FOR EACH ROW EXECUTE FUNCTION trg_payment_done();

CREATE FUNCTION trg_payment_frozen() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Recorded payments cannot be changed'; END $$;
CREATE TRIGGER payment_frozen BEFORE UPDATE OR DELETE ON payments
  FOR EACH ROW EXECUTE FUNCTION trg_payment_frozen();

-- Allowed status changes: new -> paid -> shipped -> completed, or new -> cancelled.
CREATE FUNCTION trg_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (OLD.status, NEW.status) NOT IN (('new','paid'),('paid','shipped'),
                                      ('shipped','completed'),('new','cancelled')) THEN
    RAISE EXCEPTION 'Cannot change order status from % to %', OLD.status, NEW.status;
  END IF;
  IF NEW.status = 'paid' AND NOT EXISTS (SELECT 1 FROM v_invoices
       WHERE order_id=NEW.order_id AND paid >= total) THEN
    RAISE EXCEPTION 'Order is not fully paid';
  END IF;
  IF NEW.status = 'cancelled' THEN
    IF EXISTS (SELECT 1 FROM v_invoices WHERE order_id=NEW.order_id AND paid > 0) THEN
      RAISE EXCEPTION 'An order with payments cannot be cancelled';
    END IF;
    UPDATE books b SET stock_qty = b.stock_qty + i.quantity
      FROM order_items i WHERE i.order_id = NEW.order_id AND i.book_id = b.book_id;
    INSERT INTO stock_movements(book_id, change, reason, order_id, user_id)
    SELECT book_id, quantity, 'cancel', NEW.order_id, NEW.created_by
      FROM order_items WHERE order_id = NEW.order_id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER status_check BEFORE UPDATE OF status ON orders
  FOR EACH ROW EXECUTE FUNCTION trg_status();
