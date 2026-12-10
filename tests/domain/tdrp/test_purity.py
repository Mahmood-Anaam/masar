"""The domain engine must not depend on Django or other Masar packages (design §4.1)."""

import ast
from pathlib import Path

DOMAIN = Path(__file__).resolve().parents[3] / "masar" / "domain"


def test_domain_package_imports_nothing_from_django_or_other_apps():
    offending = []
    for path in DOMAIN.rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            for name in names:
                if name.startswith("django") or (
                    name.startswith("masar.") and not name.startswith("masar.domain")
                ):
                    offending.append(f"{path.name}: {name}")
    assert offending == []
