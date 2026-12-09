"""Tests for masar.core.db.build_database_config (design §11, risk R2)."""

from masar.core.db import build_database_config

POOLER = "postgresql://postgres.ref:secret@aws-0-eu-central-1.pooler.supabase.com:6543/postgres"


def test_pooler_url_disables_server_side_cursors_and_prepared_statements():
    cfg = build_database_config(POOLER)
    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["DISABLE_SERVER_SIDE_CURSORS"] is True
    assert cfg["OPTIONS"]["prepare_threshold"] is None
    assert cfg["CONN_MAX_AGE"] == 0


def test_remote_url_requires_ssl():
    assert build_database_config(POOLER)["OPTIONS"]["sslmode"] == "require"


def test_pooler_url_parts_are_parsed():
    cfg = build_database_config(POOLER)
    assert cfg["NAME"] == "postgres"
    assert cfg["USER"] == "postgres.ref"
    assert cfg["PASSWORD"] == "secret"
    assert cfg["HOST"] == "aws-0-eu-central-1.pooler.supabase.com"
    assert cfg["PORT"] == 6543


def test_direct_local_url_keeps_persistent_connections_without_ssl():
    cfg = build_database_config("postgresql://u:p@localhost:5432/masar")
    assert cfg["DISABLE_SERVER_SIDE_CURSORS"] is False
    assert cfg["CONN_MAX_AGE"] == 60
    assert "sslmode" not in cfg["OPTIONS"]
    assert "prepare_threshold" not in cfg["OPTIONS"]


def test_password_with_special_characters_is_decoded():
    cfg = build_database_config("postgresql://u:p%40ss%2Fw@localhost:5432/masar")
    assert cfg["PASSWORD"] == "p@ss/w"
