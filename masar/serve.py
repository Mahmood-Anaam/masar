"""Production start entry point: ``python -m masar.serve``.

Wasmer Edge runs the start command without a shell, so ``cmd1 && cmd2`` is not available.
This module does both steps in one Python process:

1. invite the first administrators (``bootstrap_admin``, idempotent), and
2. serve the ASGI application with uvicorn.

A bootstrap failure is logged to stderr and never prevents the site from starting.
uvicorn is imported lazily because the Wasmer Django preset provides it at runtime.
"""

import argparse
import os
import sys
import traceback

import django
from django.core.management import call_command

ASGI_APP = "config.asgi:application"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m masar.serve")
    parser.add_argument("--host", default="0.0.0.0")  # noqa: S104 - container listener
    parser.add_argument("--port", type=int, default=8000)
    return parser.parse_args(argv)


def run_bootstrap() -> None:
    """Run ``bootstrap_admin``; report but swallow any error so the server still starts."""
    try:
        call_command("bootstrap_admin")
    except Exception:  # noqa: BLE001 - start-up must never fail because of the bootstrap
        print("bootstrap_admin: failed; the server starts anyway.", file=sys.stderr)
        traceback.print_exc()


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
    django.setup()
    run_bootstrap()

    import uvicorn

    uvicorn.run(ASGI_APP, host=args.host, port=args.port)


if __name__ == "__main__":  # pragma: no cover
    main()
