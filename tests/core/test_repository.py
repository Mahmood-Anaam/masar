"""Files the deployment needs must be tracked by git (Wasmer builds from the repository)."""

import shutil
import subprocess
from pathlib import Path

import pytest
from django.conf import settings

REQUIRED_TRACKED = [
    "locale/ar/LC_MESSAGES/django.mo",
    "locale/en/LC_MESSAGES/django.mo",
    "static/css/app.css",
    "static/vendor/htmx.min.js",
]


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
@pytest.mark.parametrize("relative", REQUIRED_TRACKED)
def test_deployment_artifacts_are_not_git_ignored(relative):
    result = subprocess.run(  # noqa: S603 - fixed arguments
        [shutil.which("git"), "check-ignore", "-q", relative],
        cwd=Path(settings.BASE_DIR),
        check=False,
    )
    assert result.returncode == 1, f"{relative} is ignored by .gitignore"
