"""FastAPI сервер Steam Auto Profile."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .loop_finder import find_best_loops
from .media_engine import MediaInfo, inspect_media, render_loop_preview_webp, render_showcase
from .models import (
    FetchAvatarAssetRequest,
    FetchBackgroundRequest,
    FindLoopsRequest,
    FindLoopsResponse,
    LoopCandidate,
    OpenFolderRequest,
    PreviewLoopRequest,
    RenderRequest,
    RenderResponse,
)
from .presets import presets_as_dict
from .steam_fetcher import (
    fetch_full_profile,
    fetch_steam_avatar_asset,
    fetch_steam_background,
    search_points_shop_backgrounds,
    search_points_shop_items,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
WORKSPACE_DIR = BASE_DIR / "workspace"
UPLOADS_DIR = WORKSPACE_DIR / "uploads"
CACHE_DIR = WORKSPACE_DIR / "cache"
JOBS_DIR = WORKSPACE_DIR / "jobs"
PROJECTS_DIR = WORKSPACE_DIR / "projects"
DEFAULT_OUTPUT_DIR = BASE_DIR / "output"

for d in (UPLOADS_DIR, CACHE_DIR, JOBS_DIR):
    d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Steam Auto Profile Studio", version="0.2.0")
EXECUTOR = ThreadPoolExecutor(max_workers=2)

# Реестр загруженных ассетов и статусов фоновых задач рендера
ASSETS: Dict[str, MediaInfo] = {}
JOBS_STATUS: Dict[str, dict] = {}


def _asset_to_dict(info: MediaInfo, preview_url: str) -> dict:
    return {
        "asset_id": info.asset_id,
        "filename": info.filename,
        "width": info.width,
        "height": info.height,
        "is_animated": info.is_animated,
        "has_alpha": info.has_alpha,
        "duration": info.duration,
        "fps": info.fps,
        "media_kind": info.media_kind,
        "preview_url": preview_url,
    }


def _get_asset(asset_id: str) -> MediaInfo:
    if asset_id in ASSETS:
        return ASSETS[asset_id]
    for folder in (UPLOADS_DIR, CACHE_DIR):
        for candidate in folder.glob(f"{asset_id}.*"):
            info = inspect_media(asset_id, candidate)
            ASSETS[asset_id] = info
            return info
    raise HTTPException(status_code=404, detail=f"Медиафайл {asset_id} не найден")


@app.get("/api/health")
def api_health() -> dict:
    return {
        "ok": True,
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "ffprobe": shutil.which("ffprobe") is not None,
        "default_output_dir": str(DEFAULT_OUTPUT_DIR),
    }


@app.get("/api/presets")
def api_presets() -> dict:
    return presets_as_dict()


# В проектах храним только настройки и ссылки на исходники из uploads/cache.
@app.get("/api/projects")
def api_projects() -> list:
    projects = []
    for path in PROJECTS_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            projects.append({"id": path.stem, "name": data["name"], "updated": path.stat().st_mtime})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(projects, key=lambda item: item["updated"], reverse=True)


@app.get("/api/projects/{project_id}")
def api_project(project_id: uuid.UUID) -> dict:
    try:
        return json.loads((PROJECTS_DIR / f"{project_id.hex}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="Не удалось прочитать проект") from exc


@app.post("/api/projects")
def api_save_project(data: dict) -> dict:
    name = data.get("name")
    snapshot = data.get("snapshot")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise HTTPException(status_code=400, detail="Введите название проекта")
    if not isinstance(snapshot, dict) or snapshot.get("version") != 1:
        raise HTTPException(status_code=400, detail="Неизвестный формат проекта")
    project_id = uuid.uuid5(uuid.NAMESPACE_URL, name.strip().casefold()).hex
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    path = PROJECTS_DIR / f"{project_id}.json"
    if path.exists() and data.get("replace_id") != project_id:
        raise HTTPException(status_code=409, detail=project_id)
    temp = PROJECTS_DIR / f"{uuid.uuid4().hex}.tmp"
    try:
        temp.write_text(json.dumps({"name": name.strip(), "snapshot": snapshot}, ensure_ascii=False), encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return {"id": project_id}


@app.post("/api/upload")
async def api_upload(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Пустое имя файла")

    ext = Path(file.filename).suffix.lower() or ".bin"
    asset_id = uuid.uuid4().hex[:12]
    dest = UPLOADS_DIR / f"{asset_id}{ext}"

    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    try:
        info = inspect_media(asset_id, dest, original_name=file.filename)
    except Exception as exc:  # noqa: BLE001
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    ASSETS[asset_id] = info
    return _asset_to_dict(info, f"/workspace/uploads/{dest.name}")


def _build_fetched_asset_payload(res: dict) -> dict:
    local_path: Path = res["local_path"]
    asset_id = local_path.stem
    info = inspect_media(asset_id, local_path, original_name=res["title"])
    ASSETS[asset_id] = info
    payload = _asset_to_dict(info, f"/workspace/cache/{local_path.name}")
    payload["title"] = res["title"]
    payload["source_type"] = res["source_type"]
    payload["source_url"] = res["source_url"]
    if res.get("resolved_type"):
        payload["resolved_type"] = res["resolved_type"]
    return payload


@app.post("/api/backgrounds/fetch")
async def api_fetch_background(req: FetchBackgroundRequest) -> dict:
    try:
        res = await fetch_steam_background(req.query, CACHE_DIR)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Ошибка сети при запросе Steam: {exc}") from exc

    return _build_fetched_asset_payload(res)


@app.get("/api/backgrounds/featured")
async def api_featured_backgrounds(
    q: str = "",
    cursor: str = "",
    count: int = 24,
    animated_only: bool = False,
) -> dict:
    return await search_points_shop_backgrounds(
        query=q,
        cursor=cursor,
        count=count,
        animated_only=animated_only,
    )


@app.post("/api/avatars/fetch")
async def api_fetch_avatar_asset(req: FetchAvatarAssetRequest) -> dict:
    try:
        res = await fetch_steam_avatar_asset(req.query, req.item_type, CACHE_DIR)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Ошибка сети при запросе Steam: {exc}") from exc

    payload = _build_fetched_asset_payload(res)
    local_path: Path = res["local_path"]
    if local_path.suffix.lower() == ".png" and not payload.get("is_animated"):
        try:
            from PIL import Image

            with Image.open(local_path) as im:
                if getattr(im, "n_frames", 1) > 1:
                    payload["is_animated"] = True
        except Exception:  # noqa: BLE001
            pass
    return payload


@app.get("/api/avatars/featured")
async def api_featured_avatar_items(
    item_type: str = "avatar",
    q: str = "",
    cursor: str = "",
    count: int = 24,
    animated_only: bool = False,
) -> dict:
    if item_type not in ("avatar", "frame"):
        raise HTTPException(status_code=400, detail="item_type должен быть 'avatar' или 'frame'")
    return await search_points_shop_items(
        query=q,
        cursor=cursor,
        count=count,
        animated_only=animated_only,
        item_type=item_type,
    )


@app.post("/api/media/find-loops", response_model=FindLoopsResponse)
async def api_find_loops(req: FindLoopsRequest) -> FindLoopsResponse:
    info = _get_asset(req.asset_id)
    if not info.is_animated:
        raise HTTPException(status_code=400, detail="Поиск петель доступен только для видео и GIF")

    min_d = min(req.min_dur, req.max_dur - 0.2) if req.max_dur > 0.7 else req.min_dur
    max_d = max(req.max_dur, min_d + 0.3)

    try:
        video_dur, matches = await asyncio.to_thread(
            find_best_loops,
            info.path,
            min_d,
            max_d,
            req.top_k,
            12.0,
            info.duration,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Ошибка анализа петель: {exc}") from exc

    return FindLoopsResponse(
        asset_id=req.asset_id,
        video_duration=video_dur,
        candidates=[
            LoopCandidate(
                rank=m.rank,
                start=m.start,
                end=m.end,
                duration=m.duration,
                match_percent=m.match_percent,
                recommended_mode=m.recommended_mode,
            )
            for m in matches
        ],
    )


@app.post("/api/media/preview-loop")
async def api_preview_loop(req: PreviewLoopRequest) -> dict:
    info = _get_asset(req.asset_id)
    if not info.is_animated:
        raise HTTPException(status_code=400, detail="Предпросмотр петли доступен только для анимации")

    start = round(max(0.0, req.trim_start), 2)
    end = round(req.trim_end if req.trim_end is not None else (info.duration or 5.0), 2)
    cf = round(req.crossfade_sec, 2)
    ext = ".webp" if info.has_alpha else ".mp4"
    key_raw = f"hq2|{info.asset_id}|{start:.2f}|{end:.2f}|{req.loop_mode}|{cf:.2f}|{ext}"
    h = hashlib.sha1(key_raw.encode("utf-8")).hexdigest()[:16]
    prev_dir = CACHE_DIR / "loop_previews"
    out_path = prev_dir / f"{info.asset_id}_{h}{ext}"

    try:
        await asyncio.to_thread(
            render_loop_preview_webp,
            info,
            start,
            end,
            req.loop_mode,
            cf,
            out_path,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Ошибка генерации предпросмотра: {exc}") from exc

    return {
        "preview_url": f"/workspace/cache/loop_previews/{out_path.name}",
        "media_kind": "webp" if ext == ".webp" else "video",
    }


@app.post("/api/profile/import")
async def api_import_profile(req: FetchBackgroundRequest) -> dict:
    try:
        prof = await fetch_full_profile(req.query, CACHE_DIR)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Ошибка при загрузке профиля Steam: {exc}") from exc

    bg_payload = None
    if prof.get("background"):
        bg_data = prof["background"]
        local_path: Path = bg_data["local_path"]
        asset_id = local_path.stem
        info = inspect_media(asset_id, local_path, original_name=bg_data["title"])
        ASSETS[asset_id] = info
        bg_payload = _asset_to_dict(info, f"/workspace/cache/{local_path.name}")
        bg_payload["title"] = bg_data["title"]
        bg_payload["source_url"] = bg_data["source_url"]

    prof["background"] = bg_payload
    return prof


@app.post("/api/render", response_model=RenderResponse)
def api_render(req: RenderRequest) -> RenderResponse:
    job_id = uuid.uuid4().hex[:10]
    job_dir = JOBS_DIR / job_id
    try:
        return render_showcase(req, _get_asset, job_id, job_dir)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def _run_render_job(job_id: str, req: RenderRequest) -> None:
    job_dir = JOBS_DIR / job_id

    def on_progress(pct: int, msg: str) -> None:
        JOBS_STATUS[job_id]["progress"] = pct
        JOBS_STATUS[job_id]["message"] = msg

    try:
        res = render_showcase(req, _get_asset, job_id, job_dir, progress_cb=on_progress)
        JOBS_STATUS[job_id] = {
            "job_id": job_id,
            "status": "done",
            "progress": 100,
            "message": "Готово!",
            "result": res.model_dump(),
            "error": None,
        }
    except Exception as exc:  # noqa: BLE001
        JOBS_STATUS[job_id] = {
            "job_id": job_id,
            "status": "error",
            "progress": 0,
            "message": "Ошибка сборки",
            "result": None,
            "error": str(exc),
        }


@app.post("/api/render/start")
def api_render_start(req: RenderRequest) -> dict:
    job_id = uuid.uuid4().hex[:10]
    JOBS_STATUS[job_id] = {
        "job_id": job_id,
        "status": "running",
        "progress": 2,
        "message": "Запуск FFmpeg...",
        "result": None,
        "error": None,
    }
    EXECUTOR.submit(_run_render_job, job_id, req)
    return {"job_id": job_id}


@app.get("/api/render/status/{job_id}")
def api_render_status(job_id: str) -> dict:
    state = JOBS_STATUS.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    return state


@app.get("/api/dialog/pick-folder")
def api_pick_folder(initial: str = "") -> dict:
    """Открывает нативный диалог выбора папки Windows через отдельный процесс tkinter."""
    code = (
        "import sys, tkinter as tk; from tkinter import filedialog; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
        "d = filedialog.askdirectory(initialdir=sys.argv[1] if len(sys.argv)>1 and sys.argv[1] else None, "
        "title='Выберите папку для сохранения файлов Steam'); "
        "print(d or '')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code, initial],
        capture_output=True,
        text=True,
        check=False,
    )
    chosen = (proc.stdout or "").strip()
    return {"path": chosen}


@app.post("/api/open-folder")
def api_open_folder(req: OpenFolderRequest) -> dict:
    target = Path(req.path)
    if not target.exists():
        raise HTTPException(status_code=404, detail="Папка не найдена")
    os.startfile(str(target))  # noqa: S606
    return {"ok": True}


app.mount("/workspace", StaticFiles(directory=str(WORKSPACE_DIR)), name="workspace")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))
