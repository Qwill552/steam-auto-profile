"""Автопоиск зацикленных фрагментов (Loop Finder) на базе FFmpeg + NumPy."""

from __future__ import annotations

import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import numpy as np


@dataclass
class LoopMatch:
    rank: int
    start: float
    end: float
    duration: float
    match_percent: float
    recommended_mode: str


def _probe_video_stream(media_path: Path) -> Tuple[float, float]:
    """Возвращает (duration_sec, fps) через ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        "-show_format",
        str(media_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise ValueError("ffprobe не смог прочитать видеофайл")

    info = json.loads(proc.stdout or "{}")
    v_stream = next(
        (s for s in info.get("streams", []) if s.get("codec_type") == "video"),
        None,
    )
    if not v_stream:
        raise ValueError("Видеопоток не найден")

    r_fps = str(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "24/1")
    num, _, den = r_fps.partition("/")
    try:
        fps = float(num) / max(float(den or 1), 1.0)
    except ValueError:
        fps = 24.0
    if not (1.0 <= fps <= 120.0):
        fps = 24.0

    dur_raw = v_stream.get("duration") or info.get("format", {}).get("duration") or 0
    try:
        duration = float(dur_raw)
    except (TypeError, ValueError):
        duration = 0.0

    return max(0.0, duration), fps


def _decode_rgb24_pipe(
    media_path: Path,
    width: int,
    height: int,
    fps: float,
    start_sec: float | None = None,
    duration_sec: float | None = None,
) -> np.ndarray:
    """Декодирует видео (или его участок) через ffmpeg pipe в массив (N, H, W, 3) float32."""
    cmd = ["ffmpeg", "-v", "error"]
    if start_sec is not None and start_sec > 0:
        cmd.extend(["-ss", f"{start_sec:.3f}"])
    cmd.extend(["-i", str(media_path)])
    if duration_sec is not None and duration_sec > 0:
        cmd.extend(["-t", f"{duration_sec:.3f}"])

    cmd.extend([
        "-an",
        "-sn",
        "-dn",
        "-vf",
        f"fps={fps:.4f},scale={width}:{height}:flags=bilinear",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ])

    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0 or not proc.stdout:
        return np.empty((0, height, width, 3), dtype=np.float32)

    frame_bytes = width * height * 3
    usable = (len(proc.stdout) // frame_bytes) * frame_bytes
    if usable <= 0:
        return np.empty((0, height, width, 3), dtype=np.float32)

    arr = np.frombuffer(proc.stdout[:usable], dtype=np.uint8)
    return arr.reshape((-1, height, width, 3)).astype(np.float32)


def _rmse_to_match_percent(rmse: float) -> float:
    """Преобразует RMSE (в шкале 0..255) в интуитивный % совпадения."""
    # rmse=0 -> 99.9%, rmse=5 -> ~94.2%, rmse=12 -> ~84.3%, rmse=25 -> ~64.5%
    pct = 100.0 * math.exp(-((rmse / 42.0) ** 1.35))
    return round(max(5.0, min(99.9, pct)), 1)


def _recommend_mode(match_percent: float) -> str:
    if match_percent >= 88.0:
        return "direct"
    if match_percent >= 72.0:
        return "crossfade"
    return "boomerang"


def _coarse_search(
    frames: np.ndarray,
    fps_coarse: float,
    min_dur: float,
    max_dur: float,
    top_k: int,
) -> List[Tuple[int, int, float]]:
    """Грубый поиск кандидатов (start_idx, end_idx, score) по окну из 3 кадров."""
    n = frames.shape[0]
    if n < 6:
        return []

    min_f = max(3, int(round(min_dur * fps_coarse)))
    max_f = min(n - 3, int(round(max_dur * fps_coarse)))
    if min_f >= max_f:
        min_f = max(3, min(min_f, n - 4))
        max_f = max(min_f + 1, n - 3)
    if max_f <= min_f or n - max_f <= 2:
        return []

    # Яркость и контраст для отбраковки чёрных/пустых кадров
    luma = frames.mean(axis=(1, 2, 3))
    contrast = frames.std(axis=(1, 2, 3))
    valid_content = (luma >= 9.0) & (contrast >= 4.5)
    # Если почти всё видео тёмное/монотонное, смягчаем порог
    if valid_content.mean() < 0.15:
        valid_content = luma >= 3.0

    # Разница соседних кадров: статика и резкие склейки сцен
    adj_diff = np.abs(frames[1:] - frames[:-1]).mean(axis=(1, 2, 3))
    med_adj = float(np.median(adj_diff)) if len(adj_diff) else 0.0
    std_adj = float(np.std(adj_diff)) if len(adj_diff) else 0.0
    cut_thresh = max(24.0, med_adj + 4.5 * std_adj, float(np.percentile(adj_diff, 96)) * 2.1)
    is_cut = (adj_diff > cut_thresh).astype(np.int32)
    cut_prefix = np.concatenate(([0], np.cumsum(is_cut)))

    # Локальная активность движения (окно 3 кадра)
    motion_pad = np.pad(adj_diff, (1, 1), mode="edge")
    local_motion = (motion_pad[:-1] + motion_pad[1:]) * 0.5
    if len(local_motion) < n:
        local_motion = np.pad(local_motion, (0, n - len(local_motion)), mode="edge")
    static_thresh = max(0.45, min(1.2, med_adj * 0.35))
    is_active = local_motion >= static_thresh

    raw_candidates: List[Tuple[int, int, float]] = []

    # Перебор допустимых длин d в кадрах; векторизованно по всей временной оси
    for d in range(min_f, max_f + 1):
        m = n - d
        if m <= 3:
            continue

        # Покадровая MSE для сдвига d
        diff_sq = np.mean((frames[:m] - frames[d:]) ** 2, axis=(1, 2, 3))
        # Окно из 3 последовательных кадров (учитывает вектор движения)
        win_mse = (diff_sq[:-2] + diff_sq[1:-1] + diff_sq[2:]) / 3.0
        win_rmse = np.sqrt(np.maximum(win_mse, 0.0))

        cnt = len(win_rmse)
        starts = np.arange(cnt)
        ends = starts + d

        # Отбраковка чёрных кадров, статики и внутренних склеек сцен
        no_cuts = (cut_prefix[ends] - cut_prefix[starts + 2]) == 0
        good_frames = (
            valid_content[starts]
            & valid_content[starts + 1]
            & valid_content[ends]
            & valid_content[ends + 1]
        )
        active_pair = is_active[starts + 1] | is_active[ends + 1]

        mask = no_cuts & good_frames & active_pair
        if not np.any(mask):
            # Fallback без фильтра активности/склеек, если видео очень короткое или статичное
            mask = good_frames & no_cuts
        if not np.any(mask):
            mask = good_frames
        if not np.any(mask):
            continue

        # Небольшой бонус более плавным фрагментам без скачка скорости на стыке
        scores = np.where(mask, win_rmse, 1e9)
        # Берём несколько лучших пиков для каждого d, чтобы ускорить NMS
        take = min(6, cnt)
        best_idx = np.argpartition(scores, take - 1)[:take]
        for idx in best_idx:
            sc = float(scores[idx])
            if sc < 1e8:
                raw_candidates.append((int(idx), int(idx + d), sc))

    if not raw_candidates:
        return []

    raw_candidates.sort(key=lambda item: item[2])

    # Временной NMS (Non-Maximum Suppression) для неповторяющихся кандидатов
    selected: List[Tuple[int, int, float]] = []
    min_sep = max(4, int(round(0.75 * fps_coarse)))
    want = max(top_k * 2, top_k + 3)

    for s_idx, e_idx, sc in raw_candidates:
        overlaps = False
        for sel_s, sel_e, _ in selected:
            inter = max(0, min(e_idx, sel_e) - max(s_idx, sel_s))
            union = max(e_idx, sel_e) - min(s_idx, sel_s)
            iou = inter / max(union, 1)
            if iou > 0.45 and abs(s_idx - sel_s) < min_sep and abs(e_idx - sel_e) < min_sep:
                overlaps = True
                break
            if abs(s_idx - sel_s) < min_sep // 2 and abs(e_idx - sel_e) < min_sep // 2:
                overlaps = True
                break
        if not overlaps:
            selected.append((s_idx, e_idx, sc))
            if len(selected) >= want:
                break

    return selected


def _finetune_candidate(
    media_path: Path,
    t_start_coarse: float,
    t_end_coarse: float,
    video_duration: float,
    fine_fps: float,
    min_dur: float,
    max_dur: float,
    radius_frames: int = 8,
) -> Tuple[float, float, float]:
    """Уточняет границы ±8 кадров на 256x144 и возвращает (t_start, t_end, match_percent)."""
    pad_sec = (radius_frames + 3) / fine_fps
    s_win_start = max(0.0, t_start_coarse - pad_sec)
    s_win_dur = min(video_duration - s_win_start, (t_start_coarse - s_win_start) + pad_sec + (3.0 / fine_fps))

    e_win_start = max(0.0, t_end_coarse - pad_sec)
    e_win_dur = min(video_duration - e_win_start, (t_end_coarse - e_win_start) + pad_sec + (3.0 / fine_fps))

    s_frames = _decode_rgb24_pipe(media_path, 256, 144, fine_fps, s_win_start, s_win_dur)
    e_frames = _decode_rgb24_pipe(media_path, 256, 144, fine_fps, e_win_start, e_win_dur)

    if len(s_frames) < 4 or len(e_frames) < 4:
        return round(t_start_coarse, 2), round(t_end_coarse, 2), 75.0

    # Ограничимся окнами длиной ~17 кадров (центр ±8)
    s_center = min(len(s_frames) - 3, max(0, int(round((t_start_coarse - s_win_start) * fine_fps))))
    e_center = min(len(e_frames) - 3, max(0, int(round((t_end_coarse - e_win_start) * fine_fps))))

    s_lo = max(0, s_center - radius_frames)
    s_hi = min(len(s_frames) - 3, s_center + radius_frames)
    e_lo = max(0, e_center - radius_frames)
    e_hi = min(len(e_frames) - 3, e_center + radius_frames)

    best_rmse = 1e9
    best_t_start = t_start_coarse
    best_t_end = t_end_coarse

    # Предварительно формируем 3-кадровые окна
    for si in range(s_lo, s_hi + 1):
        ts = s_win_start + (si / fine_fps)
        win_s = s_frames[si : si + 3]
        for ei in range(e_lo, e_hi + 1):
            te = e_win_start + (ei / fine_fps)
            dur = te - ts
            if dur < min_dur or dur > max_dur:
                continue
            win_e = e_frames[ei : ei + 3]
            mse = float(np.mean((win_s - win_e) ** 2))
            rmse = math.sqrt(max(mse, 0.0))
            if rmse < best_rmse:
                best_rmse = rmse
                best_t_start = ts
                best_t_end = te

    if best_rmse >= 1e8:
        # Если фильтр длительности отсёк все пары, берём ближайший без жёсткого ограничения
        win_s = s_frames[s_center : s_center + 3]
        win_e = e_frames[e_center : e_center + 3]
        best_rmse = math.sqrt(max(float(np.mean((win_s - win_e) ** 2)), 0.0))

    match_pct = _rmse_to_match_percent(best_rmse)
    return round(best_t_start, 2), round(best_t_end, 2), match_pct


def find_best_loops(
    media_path: Path,
    min_dur: float = 2.0,
    max_dur: float = 6.0,
    top_k: int = 5,
    fps_coarse: float = 12.0,
    known_duration: float = 0.0,
) -> Tuple[float, List[LoopMatch]]:
    """Находит топ-K лучших зацикленных фрагментов в длинном видео/анимации."""
    duration, src_fps = _probe_video_stream(media_path)
    if duration <= 0.0 and known_duration > 0.0:
        duration = known_duration

    coarse_frames = _decode_rgb24_pipe(media_path, 64, 36, fps_coarse)
    if len(coarse_frames) < 6:
        raise ValueError("Не удалось декодировать достаточно кадров для анализа")

    actual_dur = len(coarse_frames) / fps_coarse
    if duration <= 0.0:
        duration = actual_dur

    if duration <= 0.8:
        raise ValueError("Файл слишком короткий для поиска петли")

    # Если видео короче заданного max_dur, аккуратно поджимаем диапазон
    eff_max = min(max_dur, max(0.8, duration - 0.05))
    eff_min = min(min_dur, max(0.4, eff_max - 0.3))

    coarse_list = _coarse_search(coarse_frames, fps_coarse, eff_min, eff_max, top_k=top_k)
    if not coarse_list:
        # Фолбэк: возвращаем первый интервал
        fallback_end = round(min(duration, eff_min + (eff_max - eff_min) * 0.5), 2)
        return round(duration, 2), [
            LoopMatch(
                rank=1,
                start=0.0,
                end=fallback_end,
                duration=round(fallback_end, 2),
                match_percent=50.0,
                recommended_mode="crossfade",
            )
        ]

    fine_fps = min(max(src_fps, 24.0), 30.0)
    refined: List[Tuple[float, float, float]] = []

    for s_idx, e_idx, _ in coarse_list:
        ts_c = s_idx / fps_coarse
        te_c = e_idx / fps_coarse
        ts_f, te_f, pct = _finetune_candidate(
            media_path=media_path,
            t_start_coarse=ts_c,
            t_end_coarse=te_c,
            video_duration=duration,
            fine_fps=fine_fps,
            min_dur=eff_min,
            max_dur=eff_max,
            radius_frames=8,
        )
        # Повторная дедупликация после fine-tuning
        if any(abs(ts_f - r[0]) < 0.45 and abs(te_f - r[1]) < 0.45 for r in refined):
            continue
        refined.append((ts_f, te_f, pct))

    refined.sort(key=lambda item: item[2], reverse=True)
    final_items: List[LoopMatch] = []
    for idx, (ts_f, te_f, pct) in enumerate(refined[:top_k], start=1):
        dur = round(max(0.2, te_f - ts_f), 2)
        final_items.append(
            LoopMatch(
                rank=idx,
                start=ts_f,
                end=te_f,
                duration=dur,
                match_percent=pct,
                recommended_mode=_recommend_mode(pct),
            )
        )

    return round(duration, 2), final_items
