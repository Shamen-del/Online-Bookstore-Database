-- Indexing demo on a throwaway table of 300,000 rows.
CREATE TEMP TABLE sales_bench AS
SELECT g AS id, 1 + g % 5000 AS customer_id,
       DATE '2024-01-01' + (g % 900) AS sold_on, (g % 90 + 5)::numeric(10,2) AS amount
FROM generate_series(1, 300000) g;
ANALYZE sales_bench;
\echo 'WITHOUT INDEX'
EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM sales_bench WHERE customer_id = 42 AND sold_on >= '2025-01-01';
CREATE INDEX ON sales_bench (customer_id, sold_on);
ANALYZE sales_bench;
\echo 'WITH COMPOSITE INDEX'
EXPLAIN (ANALYZE, BUFFERS) SELECT * FROM sales_bench WHERE customer_id = 42 AND sold_on >= '2025-01-01';
