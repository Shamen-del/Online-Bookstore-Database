# Restore
Restore into a new, empty database and compare before replacing anything:

    createdb -U postgres bookstore_restored
    pg_restore -U postgres -d bookstore_restored backup/bookstore_YYYYMMDD_HHMMSS.dump

On a different server, first create the four `bk_` roles (run the `DO` block at the top of `sql/04_security.sql`).
