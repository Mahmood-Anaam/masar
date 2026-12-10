"""Production start entry point: bootstrap administrators, then serve (deployment §7)."""

import sys
import types

import pytest

from masar import serve


@pytest.fixture
def fake_uvicorn(monkeypatch):
    calls = []
    module = types.SimpleNamespace(run=lambda app, **kwargs: calls.append((app, kwargs)))
    monkeypatch.setitem(sys.modules, "uvicorn", module)
    return calls


@pytest.fixture
def bootstrap_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(serve, "call_command", lambda name: calls.append(name))
    return calls


def test_runs_bootstrap_then_serves_asgi_app(fake_uvicorn, bootstrap_calls, monkeypatch):
    monkeypatch.setattr(serve.django, "setup", lambda: None)
    serve.main([])
    assert bootstrap_calls == ["bootstrap_admin"]
    assert fake_uvicorn == [("config.asgi:application", {"host": "0.0.0.0", "port": 8000})]  # noqa: S104


def test_port_and_host_come_from_arguments(fake_uvicorn, bootstrap_calls, monkeypatch):
    monkeypatch.setattr(serve.django, "setup", lambda: None)
    serve.main(["--host", "127.0.0.1", "--port", "9000"])
    assert fake_uvicorn[0][1] == {"host": "127.0.0.1", "port": 9000}


def test_bootstrap_failure_never_blocks_the_server(fake_uvicorn, monkeypatch, capsys):
    def boom(name):
        raise RuntimeError("database unreachable")

    monkeypatch.setattr(serve.django, "setup", lambda: None)
    monkeypatch.setattr(serve, "call_command", boom)
    serve.main([])
    assert len(fake_uvicorn) == 1
    assert "database unreachable" in capsys.readouterr().err
