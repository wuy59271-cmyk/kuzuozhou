"""Content catalog loading and lookup."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
TRACKS_PATH = REPO_ROOT / "library" / "tracks.yaml"

_catalog_cache: dict[str, Any] | None = None
_item_index: dict[str, dict[str, Any]] | None = None


def load_catalog() -> dict[str, Any]:
    global _catalog_cache, _item_index
    if _catalog_cache is not None:
        return _catalog_cache
    if not TRACKS_PATH.is_file():
        raise RuntimeError(f"tracks.yaml not found: {TRACKS_PATH}")
    raw = yaml.safe_load(TRACKS_PATH.read_text(encoding="utf-8"))
    _catalog_cache = raw
    _item_index = {}
    for track in raw.get("tracks", []):
        for item in track.get("items") or []:
            item_id = item.get("item_id")
            if item_id:
                _item_index[item_id] = item
    return _catalog_cache


def get_catalog_item(item_id: str) -> dict[str, Any] | None:
    load_catalog()
    assert _item_index is not None
    return _item_index.get(item_id)
