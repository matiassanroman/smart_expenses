import os
from pathlib import Path
from typing import Final

ROOT_DIR = Path(__file__).resolve().parent.parent

# Paths
# categories.local.json holds the personal list and is not published
_PUBLIC_CATEGORIES = ROOT_DIR / "config" / "categories.json"
_LOCAL_CATEGORIES = ROOT_DIR / "config" / "categories.local.json"
CATEGORIES_PATH: Final[Path] = Path(
    os.getenv("CATEGORIES_PATH")
    or (_LOCAL_CATEGORIES if _LOCAL_CATEGORIES.exists() else _PUBLIC_CATEGORIES)
)
