"""Pydantic-схемы запросов и ответов API."""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class OverlayTransform(BaseModel):
    asset_id: str
    x: float = 0.0  # смещение в координатах холста витрины (px)
    y: float = 0.0
    scale: float = 1.0
    rotation: float = 0.0
    trim_start: float = 0.0
    trim_end: Optional[float] = None
    loop_mode: Literal["direct", "crossfade", "boomerang"] = "direct"
    crossfade_sec: float = Field(default=0.5, ge=0.1, le=3.0)
    fx_shadow: float = Field(default=0.0, ge=0.0, le=50.0)
    fx_shadow_color: str = "#000000"
    fx_glow: float = Field(default=0.0, ge=0.0, le=50.0)
    fx_glow_color: str = "#67c1f5"


class SlotAssignment(BaseModel):
    asset_id: str
    fit: Literal["cover", "contain"] = "cover"
    offset_x: float = 0.0
    offset_y: float = 0.0
    scale: float = 1.0
    trim_start: float = 0.0
    trim_end: Optional[float] = None
    loop_mode: Literal["direct", "crossfade", "boomerang"] = "direct"
    crossfade_sec: float = Field(default=0.5, ge=0.1, le=3.0)
    fx_shadow: float = Field(default=0.0, ge=0.0, le=50.0)
    fx_shadow_color: str = "#000000"
    fx_glow: float = Field(default=0.0, ge=0.0, le=50.0)
    fx_glow_color: str = "#67c1f5"


class BackgroundConfig(BaseModel):
    enabled: bool = False
    asset_id: Optional[str] = None
    # Первая витрина иллюстраций на фоне шириной 1920 px.
    showcase_x: float = 495.0
    showcase_y: float = 256.0
    bg_scale: float = Field(default=1.0, ge=0.5, le=3.0)
    # Что делать с зазором между 506 и 100 в превью/рендере уже зашито в геометрию слотов


class RenderRequest(BaseModel):
    preset_id: Literal[
        "workshop_5",
        "featured_1",
        "artwork_2",
        "artwork_4",
    ]
    composition_mode: Literal["unified", "per_slot"] = "unified"
    # Настройки геометрии
    workshop_slot_width: int = Field(default=150, ge=100, le=220)
    height: int = Field(default=500, ge=150, le=1800)
    # Контент
    background: BackgroundConfig = Field(default_factory=BackgroundConfig)
    unified_media: Optional[OverlayTransform] = None
    layers: List[OverlayTransform] = Field(default_factory=list)
    slot_media: Dict[str, SlotAssignment] = Field(default_factory=dict)
    # Экспорт и качество
    output_format: Literal["auto", "gif", "png"] = "auto"
    fps: int = Field(default=25, ge=8, le=50)
    max_file_mb: float = Field(default=4.9, ge=1.0, le=8.0)
    output_dir: Optional[str] = None


class RenderedSlotInfo(BaseModel):
    slot_id: str
    filename: str
    format: str
    width: int
    height: int
    size_bytes: int
    size_mb: float
    fps_used: Optional[int] = None
    colors_used: Optional[int] = None
    patched_hex: bool = False
    preview_url: str


class RenderResponse(BaseModel):
    job_id: str
    zip_url: str
    saved_dir: Optional[str] = None
    preset_id: str
    console_command: str
    upload_url: str
    invisible_char: str
    slots: List[RenderedSlotInfo]
    warnings: List[str] = Field(default_factory=list)


class FetchBackgroundRequest(BaseModel):
    query: str


class FetchAvatarAssetRequest(BaseModel):
    query: str
    item_type: Literal["avatar", "frame"] = "avatar"


class OpenFolderRequest(BaseModel):
    path: str


class FindLoopsRequest(BaseModel):
    asset_id: str
    min_dur: float = Field(default=2.0, ge=0.5, le=15.0)
    max_dur: float = Field(default=6.0, ge=1.0, le=20.0)
    top_k: int = Field(default=5, ge=1, le=10)


class LoopCandidate(BaseModel):
    rank: int
    start: float
    end: float
    duration: float
    match_percent: float
    recommended_mode: Literal["direct", "crossfade", "boomerang"]


class FindLoopsResponse(BaseModel):
    asset_id: str
    video_duration: float
    candidates: List[LoopCandidate]


class PreviewLoopRequest(BaseModel):
    asset_id: str
    trim_start: float = 0.0
    trim_end: Optional[float] = None
    loop_mode: Literal["direct", "crossfade", "boomerang"] = "direct"
    crossfade_sec: float = Field(default=0.5, ge=0.1, le=3.0)
