"""Shared test fixtures for platform-specific dependencies."""

from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest


@pytest.fixture(scope="session", autouse=True)
def canonical_temp_root():
    # macOS normally returns /var/folders/... via a symlink to /private/var.
    # A profile below that alias would otherwise look like a redirected profile.
    if sys.platform != "darwin":
        yield
        return
    previous = tempfile.tempdir
    try:
        tempfile.tempdir = str(Path(tempfile.gettempdir()).resolve())
        yield
    finally:
        tempfile.tempdir = previous


@pytest.fixture
def windows_startup(monkeypatch):
    """Provide Windows startup options for tests that replace Popen with a fake."""
    if not hasattr(subprocess, "STARTUPINFO"):
        monkeypatch.setattr(subprocess, "STARTUPINFO", lambda: SimpleNamespace(dwFlags=0), raising=False)
        monkeypatch.setattr(subprocess, "STARTF_USESHOWWINDOW", 1, raising=False)
        monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)
