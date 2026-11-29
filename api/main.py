"""苦作舟 Content API — library + Supabase 阅读进度。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import yaml
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from agent_api import router as agent_router
from agent_chat_api import router as agent_chat_router
from auth import get_current_user_id
from config import get_nacos_settings_manager, get_settings
from config_api import router as config_router
from database import close_connections
from health import HealthResponse, get_health
from mcp_api import router as mcp_router
from progress_store import list_progress, upsert_progress
from skill_api import router as skill_router

settings = get_settings()

REPO_ROOT = Path(__file__).resolve().parent.parent
TRACKS_PATH = REPO_ROOT / "library" / "tracks.yaml"
READING_TABS = ("en", "cn", "guide")


@asynccontextmanager
async def lifespan(_: FastAPI):
    nacos_manager = get_nacos_settings_manager()
    try:
        if nacos_manager is not None:
            await nacos_manager.start()
        yield
    finally:
        if nacos_manager is not None:
            await nacos_manager.stop()
        await close_connections()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(agent_router)
app.include_router(agent_chat_router)
app.include_router(config_router)
app.include_router(mcp_router)
app.include_router(skill_router)

_catalog_cache: dict[str, Any] | None = None
_item_index: dict[str, dict[str, Any]] | None = None


def _load_catalog() -> dict[str, Any]:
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
            iid = item.get("item_id")
            if iid:
                _item_index[iid] = item
    return _catalog_cache


def _get_item(item_id: str) -> dict[str, Any]:
    _load_catalog()
    assert _item_index is not None
    item = _item_index.get(item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Unknown item_id: {item_id}")
    return item


def _resolve_reading_path(item_id: str, tab: str) -> Path:
    item = _get_item(item_id)
    reading = item.get("reading") or {}
    rel = reading.get(tab)
    if not rel:
        raise HTTPException(status_code=404, detail=f"No reading.{tab} for {item_id}")
    path = (REPO_ROOT / rel).resolve()
    if not str(path).startswith(str(REPO_ROOT.resolve())):
        raise HTTPException(status_code=400, detail="Invalid path")
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"File missing: {rel}")
    return path


def _reading_tab_pdf(item: dict[str, Any], tab: Literal["en", "cn"]) -> dict[str, Any] | None:
    reading = item.get("reading") or {}
    display_key = f"{tab}_display"
    url_key = f"{tab}_pdf_url"
    if reading.get(display_key) != "pdf":
        return None
    pdf_url = reading.get(url_key)
    if not pdf_url or not isinstance(pdf_url, str):
        raise HTTPException(
            status_code=404,
            detail=f"{display_key} is pdf but {url_key} is missing",
        )
    return {
        "format": "pdf",
        "pdf_url": pdf_url,
        "markdown": "",
    }


class ProgressUpsertBody(BaseModel):
    status: Literal["started", "completed"]


@app.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse}},
)
async def health() -> JSONResponse:
    body, status_code = await get_health()
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
    )


@app.get("/api/v1/catalog")
def get_catalog() -> dict[str, Any]:
    return _load_catalog()


@app.get("/api/v1/items/{item_id}/reading/{tab}")
def get_reading(
    item_id: str, tab: Literal["en", "cn", "guide"]
) -> dict[str, Any]:
    if tab not in READING_TABS:
        raise HTTPException(status_code=400, detail="tab must be en, cn, or guide")

    item = _get_item(item_id)

    if tab in ("en", "cn"):
        pdf_body = _reading_tab_pdf(item, tab)
        if pdf_body is not None:
            return {"item_id": item_id, "tab": tab, **pdf_body}

    path = _resolve_reading_path(item_id, tab)
    return {
        "item_id": item_id,
        "tab": tab,
        "format": "markdown",
        "markdown": path.read_text(encoding="utf-8"),
    }


@app.get("/api/v1/progress")
async def get_progress(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    try:
        items = await list_progress(user_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"items": items}


@app.put("/api/v1/progress/{item_id}")
async def put_progress(
    item_id: str,
    body: ProgressUpsertBody,
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    _get_item(item_id)
    try:
        row = await upsert_progress(user_id, item_id, body.status)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return row


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8080)
