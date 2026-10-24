"""Provider registry.

Modules are imported lazily and by name. A provider that fails to import is not
a crash -- it is an unavailable rung, reported with the import error as its
reason, so one broken dependency never takes the whole ladder down.
"""

from __future__ import annotations

import importlib
from types import ModuleType

KNOWN = (
    "local_static",
    "local_render",
    "local_chrome",
    "firecrawl",
    "scrapegraph",
    "apify",
)


def load(name: str) -> ModuleType | None:
    if name not in KNOWN:
        return None
    try:
        return importlib.import_module(f"providers.{name}")
    except Exception:  # noqa: BLE001 -- see docstring: a bad module is a bad rung, not a crash
        return None
