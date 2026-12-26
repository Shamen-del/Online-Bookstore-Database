-- SQL injection: the same input, glued into the text versus passed as a parameter. Read-only.
BEGIN READ ONLY;
DO $$
DECLARE attack TEXT := $x$nobody' OR '1'='1$x$; n BIGINT;
BEGIN
  EXECUTE 'SELECT count(*) FROM users WHERE email = ''' || attack || '''' INTO n;
  RAISE NOTICE 'Vulnerable (concatenation): % rows leaked', n;
  EXECUTE 'SELECT count(*) FROM users WHERE email = $1' INTO n USING attack;
  RAISE NOTICE 'Safe (parameter): % rows', n;
END $$;
ROLLBACK;
