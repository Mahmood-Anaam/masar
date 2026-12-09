"""Every public table must have Row Level Security enabled (design §10)."""

import pytest
from django.core.management import call_command
from django.db import connection

UNPROTECTED_SQL = """
    SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r' AND NOT c.relrowsecurity
"""


def _unprotected_tables():
    with connection.cursor() as cursor:
        cursor.execute(UNPROTECTED_SQL)
        return [row[0] for row in cursor.fetchall()]


@pytest.mark.django_db
def test_migrations_leave_no_public_table_without_rls():
    assert _unprotected_tables() == []


@pytest.mark.django_db
def test_enable_rls_command_protects_new_tables():
    with connection.cursor() as cursor:
        cursor.execute("CREATE TABLE public.rls_probe (id int)")
    assert "rls_probe" in _unprotected_tables()
    call_command("enable_rls")
    assert _unprotected_tables() == []
