"""
Zero-dependency .env loader for Pehchan Unisex Salon.
Ensures environment variables from the project root .env file are always loaded
into os.environ when the application starts, even without python-dotenv installed.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
ENV_FILE = BASE_DIR / ".env"


def load_env(override: bool = False) -> None:
    """Load key=value pairs from .env into os.environ."""
    if os.getenv("PYTEST_RUNNING") == "1":
        return
    if not ENV_FILE.exists():
        return

    try:
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                    val = val[1:-1]
                # Skip placeholder template values like <Your_...>
                if val.startswith("<") and val.endswith(">"):
                    val = ""
                if override or key not in os.environ or not os.environ.get(key):
                    os.environ[key] = val
    except Exception as e:
        print(f"[Env Loader Warning] Failed to parse .env: {e}")
