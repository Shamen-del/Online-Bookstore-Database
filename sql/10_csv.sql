-- CSV import and export. Run with psql from the project folder.
CREATE TEMP TABLE import_authors (name TEXT);
\copy import_authors FROM 'data/authors.csv' WITH (FORMAT csv, HEADER true)
INSERT INTO authors(name) SELECT DISTINCT trim(name) FROM import_authors
  WHERE trim(name) <> '' ON CONFLICT (name) DO NOTHING;
\copy (SELECT isbn, title, price, stock_qty FROM books ORDER BY title) TO 'data/books_export.csv' WITH (FORMAT csv, HEADER true)
