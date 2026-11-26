"""FFmpeg/Pillow медиадвижок: композитинг, петли, 2-pass GIF, авто-лимит 5 МБ и ZIP."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image

from .gif_patcher import patch_gif_trailer
from .models import RenderRequest, RenderResponse, RenderedSlotInfo
from .presets import SlotGeometry, build_presets

VIDEO_EXTS = {".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
ANIM_CHECK_EXTS = VIDEO_EXTS | {".gif", ".webp"}


@dataclass
class MediaInfo:
    asset_id: str
    path: Path
    filename: str
    width: int
    height: int
    is_animated: bool
    has_alpha: bool
    duration: float
    fps: float
    media_kind: str  # image | gif | video


def inspect_media(asset_id: str, path: Path, original_name: Optional[str] = None) -> MediaInfo:
    """Анализирует загруженное видео или изображение через ffprobe/Pillow."""
    ext = path.suffix.lower()
    name = original_name or path.name

    if ext in {".png", ".jpg", ".jpeg", ".bmp"}:
        with Image.open(path) as im:
            w, h = im.size
            has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
        return MediaInfo(
            asset_id=asset_id,
            path=path,
            filename=name,
            width=w,
            height=h,
            is_animated=False,
            has_alpha=has_alpha,
            duration=0.0,
            fps=0.0,
            media_kind="image",
        )

    if ext in {".gif", ".webp"}:
        try:
            with Image.open(path) as im:
                w, h = im.size
                n_frames = getattr(im, "n_frames", 1)
                is_anim = n_frames > 1
                has_alpha = im.mode in ("RGBA", "LA", "P") and "transparency" in im.info
                dur_ms = 0
                if is_anim:
                    for i in range(min(n_frames, 300)):
                        im.seek(i)
                        dur_ms += int(im.info.get("duration", 40) or 40)
                    if n_frames > 300:
                        dur_ms = int(dur_ms * (n_frames / 300))
                duration = round(dur_ms / 1000.0, 3) if is_anim else 0.0
                fps = round(n_frames / max(duration, 0.1), 2) if is_anim else 0.0
            return MediaInfo(
                asset_id=asset_id,
                path=path,
                filename=name,
                width=w,
                height=h,
                is_animated=is_anim,
                has_alpha=has_alpha,
                duration=duration,
                fps=fps,
                media_kind="gif" if ext == ".gif" else ("gif" if is_anim else "image"),
            )
        except Exception:
            # На пропатченных GIF (0x3B->0x21) Pillow может падать на конце файла — падаем обратно на ffprobe
            pass

    # Видео через ffprobe
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        "-show_format",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise ValueError(f"ffprobe не смог прочитать файл {name}")

    info = json.loads(proc.stdout or "{}")
    v_stream = next(
        (s for s in info.get("streams", []) if s.get("codec_type") == "video"),
        None,
    )
    if not v_stream:
        raise ValueError(f"В файле {name} не найден видеопоток")

    w = int(v_stream.get("width", 0))
    h = int(v_stream.get("height", 0))
    pix_fmt = str(v_stream.get("pix_fmt", ""))
    has_alpha = "a" in pix_fmt.lower() and pix_fmt.lower() not in {"gray", "pal8"}

    r_fps = str(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "24/1")
    num, _, den = r_fps.partition("/")
    try:
        fps = round(float(num) / max(float(den or 1), 1.0), 2)
    except ValueError:
        fps = 24.0

    dur_raw = v_stream.get("duration") or info.get("format", {}).get("duration") or 0
    try:
        duration = round(float(dur_raw), 3)
    except (TypeError, ValueError):
        duration = 0.0

    return MediaInfo(
        asset_id=asset_id,
        path=path,
        filename=name,
        width=w,
        height=h,
        is_animated=True,
        has_alpha=has_alpha,
        duration=duration,
        fps=fps,
        media_kind="video",
    )


def _run_ffmpeg(args: List[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Ошибка FFmpeg: {proc.stderr.strip() or 'неизвестная ошибка'}")


def _sanitize_hex_rgb(raw: Optional[str], fallback: str = "000000") -> tuple[int, int, int]:
    s = (raw or "").strip().lstrip("#")
    if len(s) == 6 and all(c in "0123456789abcdefABCDEF" for c in s):
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    return int(fallback[0:2], 16), int(fallback[2:4], 16), int(fallback[4:6], 16)


def _apply_layer_fx_filter(
    in_label: str,
    out_label: str,
    shadow_blur: float,
    shadow_color: str,
    glow_blur: float,
    glow_color: str,
    tag_prefix: str,
) -> Tuple[Optional[str], int]:
    """Добавляет мягкую тень и/или внешнее свечение (gblur + overlay) вокруг слоя с альфа-каналом.

    Возвращает (filter_chain, margin_px), где margin_px нужно вычесть из координат x/y оверлея.
    """
    sh_b = max(0.0, float(shadow_blur or 0.0))
    gl_b = max(0.0, float(glow_blur or 0.0))
    if sh_b < 0.2 and gl_b < 0.2:
        return None, 0

    margin = max(12, int(math.ceil(max(sh_b, gl_b) * 2.2)) + 8)
    chains: List[str] = [
        f"[{in_label}]format=rgba,pad=iw+{margin * 2}:ih+{margin * 2}:{margin}:{margin}:color=black@0.0[{tag_prefix}_pad]"
    ]

    cur = f"{tag_prefix}_pad"
    # Сначала строим тень и/или свечение поверх пустого холста, затем накладываем оригинал сверху
    fg_src = f"{tag_prefix}_fg"
    split_targets = [fg_src]
    if gl_b >= 0.2:
        split_targets.append(f"{tag_prefix}_gl_src")
    if sh_b >= 0.2:
        split_targets.append(f"{tag_prefix}_sh_src")

    chains.append(f"[{cur}]split={len(split_targets)}" + "".join(f"[{t}]" for t in split_targets))

    fx_layers: List[str] = []

    if sh_b >= 0.2:
        sr, sg, sb = _sanitize_hex_rgb(shadow_color, "000000")
        sigma = max(0.5, sh_b * 0.55)
        offset = max(2, int(round(sh_b * 0.28)))
        chains.append(
            f"[{tag_prefix}_sh_src]lutrgb=r={sr}:g={sg}:b={sb},"
            f"colorchannelmixer=aa=0.72,gblur=sigma={sigma:.2f}[{tag_prefix}_sh_blur]"
        )
        # Сдвигаем тень через crop/pad в пределах того же размера
        chains.append(
            f"[{tag_prefix}_sh_blur]pad=iw+{offset}:ih+{offset}:{offset}:{offset}:color=black@0.0,"
            f"crop=iw-{offset}:ih-{offset}:0:0[{tag_prefix}_sh_ready]"
        )
        fx_layers.append(f"{tag_prefix}_sh_ready")

    if gl_b >= 0.2:
        gr, gg, gb = _sanitize_hex_rgb(glow_color, "67c1f5")
        sigma = max(0.5, gl_b * 0.65)
        chains.append(
            f"[{tag_prefix}_gl_src]lutrgb=r={gr}:g={gg}:b={gb},"
            f"colorchannelmixer=aa=0.92,gblur=sigma={sigma:.2f}[{tag_prefix}_gl_ready]"
        )
        fx_layers.append(f"{tag_prefix}_gl_ready")

    # Последовательно склеиваем: эффекты снизу -> оригинал сверху
    acc = fx_layers[0]
    for idx_fx, next_fx in enumerate(fx_layers[1:], start=1):
        merged = f"{tag_prefix}_fxm_{idx_fx}"
        chains.append(f"[{acc}][{next_fx}]overlay=0:0:format=auto[{merged}]")
        acc = merged

    chains.append(f"[{acc}][{fg_src}]overlay=0:0:format=auto[{out_label}]")
    return ";".join(chains), margin


def _try_gifsicle_optimize(gif_path: Path, max_bytes: int) -> bool:
    """Опционально дожимает тяжёлый GIF через gifsicle (если бинарник установлен в PATH)."""
    gifsicle_bin = shutil.which("gifsicle")
    if not gifsicle_bin or not gif_path.exists():
        return False

    tmp_out = gif_path.with_name(gif_path.stem + ".gopt.gif")
    for lossy in (35, 65, 95):
        proc = subprocess.run(
            [gifsicle_bin, "-O3", f"--lossy={lossy}", str(gif_path), "-o", str(tmp_out)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 200:
            if tmp_out.stat().st_size < gif_path.stat().st_size:
                tmp_out.replace(gif_path)
            else:
                tmp_out.unlink(missing_ok=True)
            if gif_path.stat().st_size <= max_bytes:
                return True
    tmp_out.unlink(missing_ok=True)
    return gif_path.stat().st_size <= max_bytes


def _build_loop_source_filter(
    input_idx: int,
    info: MediaInfo,
    trim_start: float,
    trim_end: Optional[float],
    loop_mode: str,
    crossfade_sec: float,
    target_fps: int,
    label_out: str,
) -> Tuple[str, float]:
    """Строит граф подготовки входного медиапотока (обрезка, петля, нормализация FPS)."""
    if not info.is_animated:
        return f"[{input_idx}:v]format=rgba[{label_out}]", 0.0

    start = max(0.0, trim_start or 0.0)
    max_dur = info.duration if info.duration > 0 else 10.0
    end = trim_end if (trim_end is not None and trim_end > start + 0.1) else max_dur
    end = min(end, max_dur)
    seg_dur = max(0.25, end - start)

    parts = [
        f"[{input_idx}:v]trim=start={start:.3f}:end={end:.3f}",
        "setpts=PTS-STARTPTS",
        f"fps={target_fps}",
        "format=rgba",
    ]

    if loop_mode == "boomerang" and seg_dur >= 0.4:
        # Вперёд + реверс без дублирования крайних кадров
        steps = (
            f"[{input_idx}:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS,"
            f"fps={target_fps},format=rgba,split=2[bm_f][bm_r];"
            f"[bm_r]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[bm_r2];"
            f"[bm_f][bm_r2]concat=n=2:v=1:a=0[{label_out}]"
        )
        return steps, max(0.4, seg_dur * 2 - (2.0 / target_fps))

    if loop_mode == "crossfade" and seg_dur > 0.7:
        cf = min(max(0.2, crossfade_sec), seg_dur * 0.42)
        body_dur = max(0.3, seg_dur - cf)
        mid_end = seg_dur - cf
        if mid_end > cf + (2.0 / max(target_fps, 1)):
            # Кинематографичный косинусный S-curve crossfade (без резкого линейного стыка)
            steps = (
                f"[{input_idx}:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS,"
                f"fps={target_fps},format=rgba,split=3[cf_s1][cf_s2][cf_s3];"
                f"[cf_s1]trim=start={cf:.3f}:end={mid_end:.3f},setpts=PTS-STARTPTS[cf_mid];"
                f"[cf_s2]trim=start={mid_end:.3f}:end={seg_dur:.3f},setpts=PTS-STARTPTS[cf_tail];"
                f"[cf_s3]trim=start=0:end={cf:.3f},setpts=PTS-STARTPTS[cf_head];"
                f"[cf_tail][cf_head]blend=all_expr='A*(1-(0.5-0.5*cos(PI*min(1,T/{cf:.4f}))))"
                f"+B*(0.5-0.5*cos(PI*min(1,T/{cf:.4f})))'[cf_xf];"
                f"[cf_mid][cf_xf]concat=n=2:v=1:a=0[{label_out}]"
            )
            return steps, body_dur

        steps = (
            f"[{input_idx}:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS,"
            f"fps={target_fps},format=rgba,split=2[cf_main][cf_tail];"
            f"[cf_main]trim=start={cf:.3f}:end={seg_dur:.3f},setpts=PTS-STARTPTS[cf_body];"
            f"[cf_tail]trim=start=0:end={cf:.3f},setpts=PTS-STARTPTS[cf_head];"
            f"[cf_body][cf_head]xfade=transition=fade:duration={cf:.3f}:offset={max(0.05, body_dur - cf):.3f},"
            f"trim=start=0:end={body_dur:.3f},setpts=PTS-STARTPTS[{label_out}]"
        )
        return steps, body_dur

    return ",".join(parts) + f"[{label_out}]", seg_dur


def render_loop_preview_webp(
    info: MediaInfo,
    trim_start: float,
    trim_end: Optional[float],
    loop_mode: str,
    crossfade_sec: float,
    out_path: Path,
    preview_fps: int = 30,
    max_width: int = 1280,
) -> Path:
    """Рендерит высококачественный предпросмотр петли (MP4 CRF 15 или WebP с альфой)."""
    if out_path.exists() and out_path.stat().st_size > 200:
        return out_path

    out_path.parent.mkdir(parents=True, exist_ok=True)
    is_mp4 = out_path.suffix.lower() == ".mp4"
    tmp_path = out_path.with_name(out_path.stem + ".tmp" + out_path.suffix)

    start = max(0.0, trim_start or 0.0)
    max_dur = info.duration if info.duration > 0 else 10.0
    end = trim_end if (trim_end is not None and trim_end > start + 0.1) else max_dur
    end = min(end, max_dur)

    fps = min(preview_fps, max(24, int(round(info.fps or preview_fps))))

    input_args: List[str] = []
    local_start = start
    local_end = end
    if info.media_kind == "video" and start > 0.2:
        input_args.extend(["-ss", f"{start:.3f}"])
        local_start = 0.0
        local_end = max(0.25, end - start)
    elif info.media_kind == "gif":
        input_args.extend(["-ignore_loop", "0"])

    input_args.extend(["-i", str(info.path)])

    local_info = MediaInfo(
        asset_id=info.asset_id,
        path=info.path,
        filename=info.filename,
        width=info.width,
        height=info.height,
        is_animated=info.is_animated,
        has_alpha=info.has_alpha,
        duration=max(local_end, 0.3),
        fps=float(fps),
        media_kind=info.media_kind,
    )
    loop_fc, _ = _build_loop_source_filter(
        input_idx=0,
        info=local_info,
        trim_start=local_start,
        trim_end=local_end,
        loop_mode=loop_mode,
        crossfade_sec=crossfade_sec,
        target_fps=fps,
        label_out="loop_v",
    )

    if is_mp4:
        fc = (
            f"{loop_fc};"
            f"[loop_v]scale='min({max_width},trunc(iw/2)*2)':-2:flags=lanczos,format=yuv420p[prev_out]"
        )
        _run_ffmpeg([
            *input_args,
            "-filter_complex",
            fc,
            "-map",
            "[prev_out]",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "15",
            "-movflags",
            "+faststart",
            str(tmp_path),
        ])
    else:
        fc = (
            f"{loop_fc};"
            f"[loop_v]scale='min({min(max_width, 960)},iw)':-2:flags=lanczos,format=rgba[prev_out]"
        )
        _run_ffmpeg([
            *input_args,
            "-filter_complex",
            fc,
            "-map",
            "[prev_out]",
            "-c:v",
            "libwebp",
            "-lossless",
            "0",
            "-compression_level",
            "1",
            "-q:v",
            "90",
            "-loop",
            "0",
            str(tmp_path),
        ])

    tmp_path.replace(out_path)
    return out_path


def _prepare_background_crop_filter(
    bg_input_idx: int,
    bg_info: MediaInfo,
    crop_x: int,
    crop_y: int,
    crop_w: int,
    crop_h: int,
    bg_scale: float,
    target_fps: int,
    out_label: str,
) -> str:
    """Кропает фон профиля Steam (база 1920px) под точные координаты витрины/слота."""
    scaled_w = max(1920, int(round(1920 * bg_scale)))
    # Вычисляем высоту после сохранения пропорций
    aspect = bg_info.height / max(bg_info.width, 1)
    scaled_h = max(1, int(round(scaled_w * aspect)))
    # Если фон ниже требуемого низа витрины, добавляем тёмный pad #1b2838 снизу (как в Steam)
    need_h = max(scaled_h, crop_y + crop_h + 10)
    need_w = max(scaled_w, crop_x + crop_w + 10)

    cx = max(0, min(crop_x, need_w - crop_w))
    cy = max(0, min(crop_y, need_h - crop_h))

    chain = [f"[{bg_input_idx}:v]scale={scaled_w}:{scaled_h}:flags=lanczos"]
    if bg_info.is_animated:
        chain.append(f"fps={target_fps}")
    chain.append(f"pad={need_w}:{need_h}:0:0:color=#1b2838")
    chain.append(f"crop={crop_w}:{crop_h}:{cx}:{cy}")
    chain.append("format=rgba")
    return ",".join(chain) + f"[{out_label}]"


def _encode_slot_to_gif(
    source_video_or_filter_args: List[str],
    filter_complex: str,
    map_label: str,
    out_gif: Path,
    fps: int,
    max_colors: int,
    dither: str,
    stats_mode: str = "single",
    new_palette_per_frame: bool = True,
    scale_factor: float = 1.0,
    target_w: Optional[int] = None,
    target_h: Optional[int] = None,
    is_static_source: bool = False,
) -> None:
    """Кодирует слот в GIF через palettegen/paletteuse (включая покадровую палитру без зерна)."""
    scale_expr = ""
    if scale_factor < 0.999 and target_w and target_h:
        sw = max(32, int(round(target_w * scale_factor)))
        sh = max(32, int(round(target_h * scale_factor)))
        scale_expr = f"scale={sw}:{sh}:flags=lanczos,"

    trim_static = "trim=duration=0.2,setpts=PTS-STARTPTS," if is_static_source else ""
    new_opt = ":new=1" if new_palette_per_frame else ""
    # diff_mode=rectangle при new=1 (покадровая LCT) вызывает рассинхрон палитр и мигание блоков в FFmpeg
    diff_opt = "none" if new_palette_per_frame else "rectangle"
    full_fc = (
        f"{filter_complex};"
        f"[{map_label}]{trim_static}{scale_expr}fps={fps},split=2[g_a][g_b];"
        f"[g_a]palettegen=stats_mode={stats_mode}:max_colors={max_colors}[pal];"
        f"[g_b][pal]paletteuse=dither={dither}{new_opt}:diff_mode={diff_opt}[gifout]"
    )
    args = [
        *source_video_or_filter_args,
        "-filter_complex",
        full_fc,
        "-map",
        "[gifout]",
        "-loop",
        "0",
        str(out_gif),
    ]
    _run_ffmpeg(args)


def _encode_slot_to_png(
    source_args: List[str],
    filter_complex: str,
    map_label: str,
    out_png: Path,
) -> None:
    args = [
        *source_args,
        "-filter_complex",
        filter_complex,
        "-map",
        f"[{map_label}]",
        "-frames:v",
        "1",
        str(out_png),
    ]
    _run_ffmpeg(args)


def _build_slot_filter_unified(
    slot: SlotGeometry,
    bg_info: Optional[MediaInfo],
    bg_cfg,
    overlay_info: Optional[MediaInfo],
    overlay_cfg,
    target_fps: int,
    canvas_w: int,
    canvas_h: int,
) -> Tuple[List[str], str, str, bool]:
    """Собирает FFmpeg-входы и filter_complex для одного слота в режиме unified."""
    inputs: List[str] = []
    chains: List[str] = []
    any_animated = False
    has_bg = bg_cfg.enabled and bg_info is not None

    # Определяем длительность цикла, если есть видео и анимированный фон
    # 1) Базовый холст нужного размера (canvas_w x canvas_h)
    if has_bg and bg_info is not None:
        if bg_info.is_animated:
            inputs.extend(["-stream_loop", "-1", "-i", str(bg_info.path)])
            any_animated = True
        else:
            inputs.extend(["-loop", "1", "-i", str(bg_info.path)])
        bg_idx = 0
        chains.append(
            _prepare_background_crop_filter(
                bg_input_idx=bg_idx,
                bg_info=bg_info,
                crop_x=int(round(bg_cfg.showcase_x)),
                crop_y=int(round(bg_cfg.showcase_y)),
                crop_w=canvas_w,
                crop_h=canvas_h,
                bg_scale=bg_cfg.bg_scale,
                target_fps=target_fps,
                out_label="base_canvas",
            )
        )
    else:
        chains.append(f"color=c=black@0.0:s={canvas_w}x{canvas_h}:r={target_fps},format=rgba[base_canvas]")

    current_label = "base_canvas"

    # 2) Оверлей (видео, GIF или PNG)
    if overlay_info is not None and overlay_cfg is not None:
        ov_idx = 1 if has_bg else 0
        if overlay_info.is_animated:
            any_animated = True
            if overlay_info.media_kind == "gif":
                inputs.extend(["-ignore_loop", "0", "-i", str(overlay_info.path)])
            else:
                inputs.extend(["-i", str(overlay_info.path)])
        else:
            inputs.extend(["-loop", "1", "-i", str(overlay_info.path)])

        ov_filter, ov_dur = _build_loop_source_filter(
            input_idx=ov_idx,
            info=overlay_info,
            trim_start=overlay_cfg.trim_start,
            trim_end=overlay_cfg.trim_end,
            loop_mode=overlay_cfg.loop_mode,
            crossfade_sec=overlay_cfg.crossfade_sec,
            target_fps=target_fps,
            label_out="ov_raw",
        )
        chains.append(ov_filter)

        ov_w = max(8, int(round(overlay_info.width * overlay_cfg.scale)))
        ov_h = max(8, int(round(overlay_info.height * overlay_cfg.scale)))
        ox = int(round(overlay_cfg.x))
        oy = int(round(overlay_cfg.y))

        ov_transform = f"[ov_raw]scale={ov_w}:{ov_h}:flags=lanczos"
        if abs(overlay_cfg.rotation) > 0.05:
            rad = overlay_cfg.rotation * math.pi / 180.0
            ov_transform += (
                f",rotate={rad:.5f}:ow='rotw({rad:.5f})':oh='roth({rad:.5f})':c=none"
            )
        ov_transform += "[ov_ready]"
        chains.append(ov_transform)

        fx_chain, fx_margin = _apply_layer_fx_filter(
            in_label="ov_ready",
            out_label="ov_fx",
            shadow_blur=getattr(overlay_cfg, "fx_shadow", 0.0),
            shadow_color=getattr(overlay_cfg, "fx_shadow_color", "#000000"),
            glow_blur=getattr(overlay_cfg, "fx_glow", 0.0),
            glow_color=getattr(overlay_cfg, "fx_glow_color", "#67c1f5"),
            tag_prefix="ufx",
        )
        ov_final_label = "ov_ready"
        if fx_chain:
            chains.append(fx_chain)
            ov_final_label = "ov_fx"
            ox -= fx_margin
            oy -= fx_margin

        # Если есть анимированный оверлей (не бесконечный -loop 1), ограничиваем композицию его длительностью
        shortest_flag = ":shortest=1" if overlay_info.is_animated else (
            f":shortest=1" if (has_bg and bg_info and bg_info.is_animated) else ""
        )
        # Если оба статичны — нужен явный frames:v 1 или shortest, но для GIF при анимированном фоне ограничим длительность
        chains.append(
            f"[{current_label}][{ov_final_label}]overlay=x={ox}:y={oy}:format=auto{shortest_flag}[composed]"
        )
        current_label = "composed"
    elif has_bg and bg_info and bg_info.is_animated:
        # Только анимированный фон: берём 1 цикл длительностью до 10 сек
        dur = min(bg_info.duration or 5.0, 10.0)
        chains.append(f"[{current_label}]trim=start=0:end={dur:.3f},setpts=PTS-STARTPTS[composed]")
        current_label = "composed"

    # 3) Кроп ровно под текущий слот
    chains.append(
        f"[{current_label}]crop={slot.width}:{slot.height}:{slot.x}:{slot.y}[slot_out]"
    )

    if any_animated and overlay_info is not None and not overlay_info.is_animated and has_bg and bg_info and bg_info.is_animated:
        # Статичный PNG поверх анимированного фона: ограничим 1 полным циклом фона (или 8 сек макс)
        dur = min(bg_info.duration or 5.0, 8.0)
        chains[-1] = (
            f"[{current_label}]crop={slot.width}:{slot.height}:{slot.x}:{slot.y},"
            f"trim=start=0:end={dur:.3f},setpts=PTS-STARTPTS[slot_out]"
        )

    return inputs, ";".join(chains), "slot_out", any_animated


def _build_slot_filter_per_slot(
    slot: SlotGeometry,
    bg_info: Optional[MediaInfo],
    bg_cfg,
    slot_info: Optional[MediaInfo],
    slot_cfg,
    target_fps: int,
) -> Tuple[List[str], str, str, bool]:
    """Собирает FFmpeg-входы и filter_complex для слота в режиме per_slot."""
    inputs: List[str] = []
    chains: List[str] = []
    any_animated = False
    has_bg = bg_cfg.enabled and bg_info is not None

    if has_bg and bg_info is not None:
        if bg_info.is_animated:
            inputs.extend(["-stream_loop", "-1", "-i", str(bg_info.path)])
            any_animated = True
        else:
            inputs.extend(["-loop", "1", "-i", str(bg_info.path)])
        chains.append(
            _prepare_background_crop_filter(
                bg_input_idx=0,
                bg_info=bg_info,
                crop_x=int(round(bg_cfg.showcase_x + slot.x)),
                crop_y=int(round(bg_cfg.showcase_y + slot.y)),
                crop_w=slot.width,
                crop_h=slot.height,
                bg_scale=bg_cfg.bg_scale,
                target_fps=target_fps,
                out_label="slot_base",
            )
        )
    else:
        chains.append(f"color=c=black@0.0:s={slot.width}x{slot.height}:r={target_fps},format=rgba[slot_base]")

    current_label = "slot_base"

    if slot_info is not None and slot_cfg is not None:
        s_idx = 1 if has_bg else 0
        if slot_info.is_animated:
            any_animated = True
            if slot_info.media_kind == "gif":
                inputs.extend(["-ignore_loop", "0", "-i", str(slot_info.path)])
            else:
                inputs.extend(["-i", str(slot_info.path)])
        else:
            inputs.extend(["-loop", "1", "-i", str(slot_info.path)])

        s_filter, _ = _build_loop_source_filter(
            input_idx=s_idx,
            info=slot_info,
            trim_start=slot_cfg.trim_start,
            trim_end=slot_cfg.trim_end,
            loop_mode=slot_cfg.loop_mode,
            crossfade_sec=slot_cfg.crossfade_sec,
            target_fps=target_fps,
            label_out="s_raw",
        )
        chains.append(s_filter)

        # Cover или Contain с дополнительным zoom/offset
        iw, ih = max(1, slot_info.width), max(1, slot_info.height)
        if slot_cfg.fit == "contain":
            base_scale = min(slot.width / iw, slot.height / ih)
        else:
            base_scale = max(slot.width / iw, slot.height / ih)

        eff_scale = base_scale * slot_cfg.scale
        sw = max(8, int(round(iw * eff_scale)))
        sh = max(8, int(round(ih * eff_scale)))
        ox = int(round((slot.width - sw) / 2.0 + slot_cfg.offset_x))
        oy = int(round((slot.height - sh) / 2.0 + slot_cfg.offset_y))

        chains.append(f"[s_raw]scale={sw}:{sh}:flags=lanczos[s_scaled]")
        fx_chain, fx_margin = _apply_layer_fx_filter(
            in_label="s_scaled",
            out_label="s_fx",
            shadow_blur=getattr(slot_cfg, "fx_shadow", 0.0),
            shadow_color=getattr(slot_cfg, "fx_shadow_color", "#000000"),
            glow_blur=getattr(slot_cfg, "fx_glow", 0.0),
            glow_color=getattr(slot_cfg, "fx_glow_color", "#67c1f5"),
            tag_prefix="sfx",
        )
        s_final_label = "s_scaled"
        if fx_chain:
            chains.append(fx_chain)
            s_final_label = "s_fx"
            ox -= fx_margin
            oy -= fx_margin

        shortest = ":shortest=1" if slot_info.is_animated else ""
        chains.append(
            f"[{current_label}][{s_final_label}]overlay=x={ox}:y={oy}:format=auto{shortest}[slot_merged]"
        )
        chains.append(f"[slot_merged]crop={slot.width}:{slot.height}:0:0[slot_out]")
        current_label = "slot_out"

        if any_animated and not slot_info.is_animated and has_bg and bg_info and bg_info.is_animated:
            dur = min(bg_info.duration or 5.0, 8.0)
            chains[-1] = (
                f"[slot_merged]crop={slot.width}:{slot.height}:0:0,"
                f"trim=start=0:end={dur:.3f},setpts=PTS-STARTPTS[slot_out]"
            )
    else:
        if has_bg and bg_info and bg_info.is_animated:
            dur = min(bg_info.duration or 5.0, 8.0)
            chains.append(
                f"[{current_label}]trim=start=0:end={dur:.3f},setpts=PTS-STARTPTS[slot_out]"
            )
        else:
            chains.append(f"[{current_label}]null[slot_out]")

    return inputs, ";".join(chains), "slot_out", any_animated


def render_showcase(
    req: RenderRequest,
    asset_lookup: Callable[[str], MediaInfo],
    job_id: str,
    job_dir: Path,
    progress_cb: Optional[Callable[[int, str], None]] = None,
) -> RenderResponse:
    """Рендерит все слоты витрины, вписывает в лимит МБ, патчит GIF и пакует ZIP."""
    def report(pct: int, msg: str) -> None:
        if progress_cb:
            progress_cb(max(0, min(100, pct)), msg)

    report(5, "Подготовка композиции...")
    job_dir.mkdir(parents=True, exist_ok=True)
    presets = build_presets(
        workshop_slot_w=req.workshop_slot_width,
        workshop_height=req.height,
        artwork_height=req.height,
    )
    preset = presets[req.preset_id]

    bg_info: Optional[MediaInfo] = None
    if req.background.enabled and req.background.asset_id:
        bg_info = asset_lookup(req.background.asset_id)

    overlay_info: Optional[MediaInfo] = None
    if req.composition_mode == "unified" and req.unified_media:
        overlay_info = asset_lookup(req.unified_media.asset_id)

    slot_infos: Dict[str, MediaInfo] = {}
    if req.composition_mode == "per_slot":
        for slot in preset.slots:
            assign = req.slot_media.get(slot.id)
            if assign:
                slot_infos[slot.id] = asset_lookup(assign.asset_id)

    max_bytes = int(req.max_file_mb * 1024 * 1024)
    warnings: List[str] = []

    # Определяем, какие слоты должны стать GIF, а какие могут остаться PNG
    slot_plans: List[Tuple[SlotGeometry, bool]] = []
    for slot in preset.slots:
        if req.composition_mode == "unified":
            is_anim = bool((bg_info and bg_info.is_animated) or (overlay_info and overlay_info.is_animated))
        else:
            s_info = slot_infos.get(slot.id)
            is_anim = bool((bg_info and bg_info.is_animated) or (s_info and s_info.is_animated))

        want_gif = (
            preset.requires_gif
            or req.output_format == "gif"
            or (req.output_format == "auto" and is_anim)
        )
        slot_plans.append((slot, want_gif))

    # Синхронный подбор FPS для анимированных слотов + индивидуальный подбор палитры
    fps_candidates = [req.fps]
    for fallback_fps in (20, 16, 12, 10):
        if fallback_fps < req.fps:
            fps_candidates.append(fallback_fps)

    # Профили от максимального качества (покадровая палитра без зерна) к компактным.
    # dither=none при 256 цветах на КАЖДЫЙ кадр убирает шумную сетку и экономит вес,
    # позволяя покадровой палитре влезть в 4.9 МБ без отката на глобальную палитру.
    palette_profiles = [
        ("single", True, 256, "none", 1.0),
        ("single", True, 224, "none", 1.0),
        ("single", True, 192, "none", 1.0),
        ("single", True, 256, "bayer:bayer_scale=1", 1.0),
        ("full", False, 256, "none", 1.0),
        ("full", False, 256, "bayer:bayer_scale=1", 1.0),
        ("diff", False, 192, "bayer:bayer_scale=2", 1.0),
        ("diff", False, 128, "bayer:bayer_scale=2", 1.0),
    ]

    rendered_files: Dict[str, RenderedSlotInfo] = {}
    used_fps = req.fps

    # Если нет ни одного GIF — рендерим все как PNG в 1 проход
    any_gif = any(want_gif for _, want_gif in slot_plans)

    total_slots = max(1, len(slot_plans))

    if not any_gif:
        for idx_s, (slot, _) in enumerate(slot_plans):
            report(10 + int(80 * idx_s / total_slots), f"Рендер: {slot.label}...")
            if req.composition_mode == "unified":
                inputs, fc, map_lbl, _ = _build_slot_filter_unified(
                    slot, bg_info, req.background, overlay_info, req.unified_media,
                    req.fps, preset.total_width, preset.default_height,
                )
            else:
                inputs, fc, map_lbl, _ = _build_slot_filter_per_slot(
                    slot, bg_info, req.background, slot_infos.get(slot.id),
                    req.slot_media.get(slot.id), req.fps,
                )
            fname = f"{slot.default_filename}.png"
            out_path = job_dir / fname
            _encode_slot_to_png(inputs, fc, map_lbl, out_path)
            size_b = out_path.stat().st_size
            rendered_files[slot.id] = RenderedSlotInfo(
                slot_id=slot.id,
                filename=fname,
                format="png",
                width=slot.width,
                height=slot.height,
                size_bytes=size_b,
                size_mb=round(size_b / (1024 * 1024), 2),
                patched_hex=False,
                preview_url=f"/workspace/jobs/{job_id}/{fname}",
            )
    else:
        # Ищем максимальный общий FPS, при котором все GIF слоты влезают в max_bytes
        success_all = False
        for attempt_idx, attempt_fps in enumerate(fps_candidates):
            used_fps = attempt_fps
            temp_results: Dict[str, RenderedSlotInfo] = {}
            all_within_limit = True

            for idx_s, (slot, want_gif) in enumerate(slot_plans):
                base_pct = 10 + int(80 * idx_s / total_slots)
                report(base_pct, f"Кодирование {slot.label} ({attempt_fps} FPS)...")
                if req.composition_mode == "unified":
                    inputs, fc, map_lbl, slot_animated = _build_slot_filter_unified(
                        slot, bg_info, req.background, overlay_info, req.unified_media,
                        attempt_fps, preset.total_width, preset.default_height,
                    )
                else:
                    inputs, fc, map_lbl, slot_animated = _build_slot_filter_per_slot(
                        slot, bg_info, req.background, slot_infos.get(slot.id),
                        req.slot_media.get(slot.id), attempt_fps,
                    )

                if not want_gif:
                    fname = f"{slot.default_filename}.png"
                    out_path = job_dir / fname
                    _encode_slot_to_png(inputs, fc, map_lbl, out_path)
                    size_b = out_path.stat().st_size
                    temp_results[slot.id] = RenderedSlotInfo(
                        slot_id=slot.id,
                        filename=fname,
                        format="png",
                        width=slot.width,
                        height=slot.height,
                        size_bytes=size_b,
                        size_mb=round(size_b / (1024 * 1024), 2),
                        patched_hex=False,
                        preview_url=f"/workspace/jobs/{job_id}/{fname}",
                    )
                    continue

                fname = f"{slot.default_filename}.gif"
                out_path = job_dir / fname
                slot_fitted = False
                chosen_colors = 256

                for stats_mode, new_pal, max_colors, dither, scale_f in palette_profiles:
                    _encode_slot_to_gif(
                        inputs, fc, map_lbl, out_path,
                        fps=attempt_fps, max_colors=max_colors, dither=dither,
                        stats_mode=stats_mode, new_palette_per_frame=new_pal,
                        scale_factor=scale_f, target_w=slot.width, target_h=slot.height,
                        is_static_source=not slot_animated,
                    )
                    chosen_colors = max_colors
                    if out_path.stat().st_size <= max_bytes:
                        slot_fitted = True
                        break

                if not slot_fitted and attempt_fps == fps_candidates[-1]:
                    slot_fitted = _try_gifsicle_optimize(out_path, max_bytes)

                if not slot_fitted and attempt_fps != fps_candidates[-1]:
                    # На текущем FPS этот слот не влез — понижаем FPS синхронно для всех слотов
                    all_within_limit = False
                    break

                # Если это последний доступный FPS и файл всё ещё большой — пробуем уменьшить разрешение
                if not slot_fitted:
                    for scale_f in (0.85, 0.72):
                        _encode_slot_to_gif(
                            inputs, fc, map_lbl, out_path,
                            fps=attempt_fps, max_colors=96, dither="bayer:bayer_scale=2",
                            stats_mode="diff", new_palette_per_frame=False,
                            scale_factor=scale_f, target_w=slot.width, target_h=slot.height,
                            is_static_source=not slot_animated,
                        )
                        if out_path.stat().st_size <= max_bytes:
                            slot_fitted = True
                            warnings.append(
                                f"Слот «{slot.label}» был автоматически уменьшен ({int(scale_f*100)}%) для попадания в лимит {req.max_file_mb} МБ."
                            )
                            break

                    if not slot_fitted:
                        warnings.append(
                            f"Слот «{slot.label}» всё ещё больше {req.max_file_mb} МБ. Сократите длительность фрагмента."
                        )

                patched = patch_gif_trailer(out_path) if preset.needs_hex_patch else False
                size_b = out_path.stat().st_size
                with Image.open(out_path) as gim:
                    gw, gh = gim.size

                temp_results[slot.id] = RenderedSlotInfo(
                    slot_id=slot.id,
                    filename=fname,
                    format="gif",
                    width=gw,
                    height=gh,
                    size_bytes=size_b,
                    size_mb=round(size_b / (1024 * 1024), 2),
                    fps_used=attempt_fps,
                    colors_used=chosen_colors,
                    patched_hex=patched,
                    preview_url=f"/workspace/jobs/{job_id}/{fname}",
                )

            if all_within_limit or attempt_fps == fps_candidates[-1]:
                rendered_files = temp_results
                success_all = True
                break

        if success_all and used_fps < req.fps:
            warnings.insert(
                0,
                f"Чтобы все анимации влезли в лимит {req.max_file_mb} МБ и остались синхронными, FPS автоматически снижен с {req.fps} до {used_fps}.",
            )

    # Формируем README.txt и ZIP
    readme_lines = [
        f"Steam Auto Profile — Экспорт ({preset.title})",
        "=" * 55,
        f"Страница загрузки в Steam: {preset.upload_url}",
        f"Невидимый символ для названия: {preset.invisible_char}",
        "",
        "Консольная команда (вставить в DevTools -> Console, F12 / Ctrl+Shift+J):",
        preset.console_command,
        "",
        "Порядок файлов:",
    ]
    ordered_slots = [rendered_files[s.id] for s in preset.slots if s.id in rendered_files]
    for idx, rs in enumerate(ordered_slots, 1):
        patch_note = " | Hex-патч 3B->21 применён" if rs.patched_hex else ""
        readme_lines.append(
            f"  {idx}. {rs.filename} ({rs.width}x{rs.height}, {rs.size_mb} МБ{patch_note})"
        )

    readme_path = job_dir / "README.txt"
    readme_path.write_text("\n".join(readme_lines), encoding="utf-8")

    report(94, "Упаковка архива и сохранение...")
    zip_path = job_dir / f"steam_{preset.id}_{job_id}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rs in ordered_slots:
            zf.write(job_dir / rs.filename, arcname=rs.filename)
        zf.write(readme_path, arcname="README.txt")

    saved_dir_str: Optional[str] = None
    if req.output_dir and req.output_dir.strip():
        target_dir = Path(req.output_dir.strip())
        target_dir.mkdir(parents=True, exist_ok=True)
        for rs in ordered_slots:
            shutil.copy2(job_dir / rs.filename, target_dir / rs.filename)
        shutil.copy2(readme_path, target_dir / "README.txt")
        saved_dir_str = str(target_dir)

    report(100, "Готово!")
    return RenderResponse(
        job_id=job_id,
        zip_url=f"/workspace/jobs/{job_id}/{zip_path.name}",
        saved_dir=saved_dir_str,
        preset_id=preset.id,
        console_command=preset.console_command,
        upload_url=preset.upload_url,
        invisible_char=preset.invisible_char,
        slots=ordered_slots,
        warnings=warnings,
    )
