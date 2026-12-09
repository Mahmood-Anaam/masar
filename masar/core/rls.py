"""Row Level Security enforcement for Supabase.

Supabase auto-generates a REST API over the ``public`` schema. Enabling RLS with no policies
makes every Masar table unreachable through that API with the anon key, while Django (the
table owner) keeps full access.
"""

from django.db import connection

ENABLE_RLS_SQL = """
DO $$
DECLARE t record;
BEGIN
  FOR t IN
    SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r' AND NOT c.relrowsecurity
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.relname);
  END LOOP;
END $$;
"""


def enable_rls_on_public_tables(using: str = "default") -> bool:
    """Enable RLS on every table in ``public``. Returns False on non-PostgreSQL backends."""
    from django.db import connections

    conn = connections[using] if using else connection
    if conn.vendor != "postgresql":
        return False
    with conn.cursor() as cursor:
        cursor.execute(ENABLE_RLS_SQL)
    return True
