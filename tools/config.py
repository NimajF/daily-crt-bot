"""Small helpers to read settings from the environment."""
from importlib.resources import path
import os
from pathlib import Path

# Project root = parent of the "tools" folder.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

def load_env_file(path: Path = ENV_FILE) -> None:
    """Load KEY=value lines from a .env file into os.environ.

    Variables that are already set are not changed.
    """
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"'))

def get_required(name: str) -> str:
    """Return an environment variable, or stop with a clear message."""
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing environment variable: {name}")
    return value
