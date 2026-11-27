"""Получение и кэширование фонов профиля Steam (профиль, ТП, Магазин очков, URL)."""

from __future__ import annotations

import hashlib
import html
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus, unquote

import httpx

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

CDN_PREFIX_SHARED = "https://shared.fastly.steamstatic.com/community_assets/images/items"
CDN_PREFIX_PUBLIC = "https://cdn.fastly.steamstatic.com/steamcommunity/public/images/items"


def _guess_ext_from_url(url: str, content_type: str = "") -> str:
    clean = url.split("?")[0].lower()
    for ext in (".webm", ".mp4", ".gif", ".png", ".jpg", ".jpeg", ".webp"):
        if clean.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext
    ct = content_type.lower()
    if "webm" in ct:
        return ".webm"
    if "mp4" in ct:
        return ".mp4"
    if "gif" in ct:
        return ".gif"
    if "png" in ct:
        return ".png"
    if "webp" in ct:
        return ".webp"
    return ".jpg"


def _build_item_cdn_candidates(appid: int | str, filename: str) -> List[str]:
    fname = filename.lstrip("/")
    return [
        f"{CDN_PREFIX_SHARED}/{appid}/{fname}",
        f"{CDN_PREFIX_PUBLIC}/{appid}/{fname}",
    ]


async def _download_to_cache(
    client: httpx.AsyncClient,
    urls: List[str],
    cache_dir: Path,
) -> tuple[Path, str]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    last_err: Optional[Exception] = None

    for url in urls:
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]
        # Проверим уже кэшированный файл с любым поддерживаемым расширением
        for existing in cache_dir.glob(f"{key}.*"):
            if existing.is_file() and existing.stat().st_size > 100:
                return existing, url

        try:
            resp = await client.get(url, follow_redirects=True, timeout=30.0)
            if resp.status_code != 200 or len(resp.content) < 100:
                last_err = RuntimeError(f"HTTP {resp.status_code} для {url}")
                continue
            ext = _guess_ext_from_url(str(resp.url), resp.headers.get("content-type", ""))
            out_path = cache_dir / f"{key}{ext}"
            out_path.write_bytes(resp.content)
            return out_path, str(resp.url)
        except Exception as exc:  # noqa: BLE001
            last_err = exc

    raise ValueError(f"Не удалось скачать фон Steam: {last_err}")


def _extract_profile_background_urls(body: str) -> tuple[List[str], str]:
    """Извлекает ссылки на анимированный (.mp4/.webm) или статичный фон из HTML профиля Steam."""
    # 1. Анимированный фон: <div class="profile_animated_background"><video ...><source src="..."></video></div>
    anim_block = re.search(
        r'class="[^"]*profile_animated_background[^"]*"[^>]*>(.*?)</video>',
        body,
        re.S | re.I,
    )
    if anim_block:
        chunk = anim_block.group(1)
        sources = re.findall(r'src="([^"]+)"', chunk, re.I)
        mp4s = [html.unescape(s) for s in sources if ".mp4" in s.lower()]
        webms = [html.unescape(s) for s in sources if ".webm" in s.lower()]
        ordered = mp4s + webms + [html.unescape(s) for s in sources]
        if ordered:
            return list(dict.fromkeys(ordered)), "steam_profile_animated"

    # 2. Статичный фон профиля
    bg_match = re.search(
        r'class="[^"]*(?:profile_background_image_content|has_profile_background)[^"]*"[^>]*style="[^"]*background-image:\s*url\(\s*[\'"]?([^\'")\s]+)',
        body,
        re.I,
    )
    if not bg_match:
        bg_match = re.search(
            r'profile_background_image_content[^>]+style="[^"]*url\(\s*[\'"]?([^\'")\s]+)',
            body,
            re.I,
        )
    if bg_match:
        return [html.unescape(bg_match.group(1))], "steam_profile_static"

    return [], ""


async def _resolve_profile_url(client: httpx.AsyncClient, url: str) -> Dict[str, Any]:
    resp = await client.get(url, follow_redirects=True, timeout=20.0)
    if resp.status_code != 200:
        raise ValueError(f"Steam вернул статус {resp.status_code} для профиля")

    body = resp.text
    title_match = re.search(r"<title>(.*?)</title>", body, re.S)
    title = html.unescape(title_match.group(1)).strip() if title_match else "Steam Профиль"

    urls, source_type = _extract_profile_background_urls(body)
    if urls:
        return {"title": title, "urls": urls, "source_type": source_type}

    raise ValueError(
        "На этом профиле Steam не найден надетый фон (либо профиль скрыт / без фона)."
    )


async def _resolve_market_url(client: httpx.AsyncClient, url: str) -> Dict[str, Any]:
    resp = await client.get(url, follow_redirects=True, timeout=20.0)
    if resp.status_code != 200:
        raise ValueError(f"Торговая площадка вернула статус {resp.status_code}")

    body = resp.text
    # Ищем g_rgAssets
    assets_match = re.search(r"var\s+g_rgAssets\s*=\s*(\{.*?\});\s*\n", body, re.S)
    candidate_urls: List[str] = []
    title = "Фон с Торговой площадки"

    if assets_match:
        try:
            assets_json = json.loads(assets_match.group(1))
            # Обходим вложенный dict 753 -> context -> assetid
            for app_dict in assets_json.values():
                if not isinstance(app_dict, dict):
                    continue
                for ctx_dict in app_dict.values():
                    if not isinstance(ctx_dict, dict):
                        continue
                    for item in ctx_dict.values():
                        if not isinstance(item, dict):
                            continue
                        title = item.get("market_name") or item.get("name") or title
                        for action in item.get("actions", []) or []:
                            link = action.get("link")
                            if link and ("images/items/" in link or "economy/image" in link):
                                candidate_urls.append(link)
                        bg_hash = item.get("background_color")
                        _ = bg_hash
                        for desc in item.get("descriptions", []) or []:
                            val = str(desc.get("value", ""))
                            for found in re.findall(
                                r"https?://[^\s\"'<>]+(?:images/items/|economy/profilebackground/)[^\s\"'<>]+",
                                val,
                            ):
                                candidate_urls.append(found)
        except json.JSONDecodeError:
            pass

    # Fallback по HTML страницы
    if not candidate_urls:
        for found in re.findall(
            r"https?://[^\s\"'<>]+/(?:community_assets|steamcommunity/public)/images/items/\d+/[^\s\"'<>]+?\.(?:jpg|jpeg|png|webm|mp4)",
            body,
            re.I,
        ):
            candidate_urls.append(found.replace("\\/", "/"))

    # Отфильтруем совсем мелкие превью если есть полные ссылки
    deduped = list(dict.fromkeys(candidate_urls))
    if not deduped:
        raise ValueError(
            "Не удалось вытащить полноразмерный файл фона со страницы ТП. Попробуйте ссылку на профиль или прямой URL."
        )

    return {"title": unquote(title), "urls": deduped, "source_type": "steam_market"}


async def _resolve_points_shop_reward(
    client: httpx.AsyncClient, defid: str
) -> Dict[str, Any]:
    api_url = (
        f"https://api.steampowered.com/ILoyaltyRewardsService/QueryRewardItems/v1/"
        f"?definitionids[0]={defid}"
    )
    resp = await client.get(api_url, timeout=15.0)
    if resp.status_code != 200:
        raise ValueError(f"Steam Points API вернул {resp.status_code}")

    defs = resp.json().get("response", {}).get("definitions", [])
    if not defs:
        raise ValueError(f"Предмет Магазина очков defid={defid} не найден")

    d = defs[0]
    appid = d.get("appid")
    item_class = int(d.get("community_item_class") or 0)
    cid = d.get("community_item_data", {}) or {}
    title = cid.get("item_title") or cid.get("item_name") or f"Reward {defid}"

    # Для анимированных аватаров (15) и рамок (14) анимация лежит в item_image_small (GIF/APNG),
    # а item_image_large — статичный постер. Для фонов (3) — в item_movie_mp4/webm или item_image_large.
    if item_class in (14, 15):
        keys = (
            ("item_movie_mp4", "item_movie_webm", "item_image_small", "item_image_large")
            if cid.get("animated")
            else ("item_image_large", "item_image_small", "item_movie_mp4", "item_movie_webm")
        )
    else:
        keys = ("item_movie_mp4", "item_movie_webm", "item_image_large", "item_image_small")

    urls: List[str] = []
    for key in keys:
        val = cid.get(key)
        if val:
            urls.extend(_build_item_cdn_candidates(appid, val))

    if not urls:
        raise ValueError("У выбранного предмета Магазина очков нет медиафайла")

    resolved_type = (
        "frame" if item_class == 14 else ("avatar" if item_class == 15 else "background")
    )
    return {
        "title": title,
        "urls": urls,
        "item_class": item_class,
        "resolved_type": resolved_type,
        "source_type": "steam_points_animated" if cid.get("animated") else "steam_points_static",
    }


def _extract_profile_avatar_urls(body: str) -> tuple[str, str]:
    """Извлекает ссылки на аватар и рамку аватара из HTML профиля Steam."""
    avatar_url = ""
    avatar_frame_url = ""
    ava_block = re.search(
        r'<div class="playerAvatar profile_header_size.*?<div class="playerAvatarAutoSizeInner">(.*?)</div>\s*</div>',
        body,
        re.S,
    )
    if ava_block:
        inner = ava_block.group(1)
        frame_m = re.search(r'<div class="profile_avatar_frame">(.*?)</div>', inner, re.S)
        if frame_m:
            f_imgs = re.findall(r'<img[^>]+src="([^"]+)"', frame_m.group(1))
            if f_imgs:
                avatar_frame_url = html.unescape(f_imgs[-1])
            inner_wo_frame = inner.replace(frame_m.group(0), "")
        else:
            inner_wo_frame = inner
        a_sources = re.findall(r'<source[^>]+src="([^"]+)"', inner_wo_frame, re.I)
        a_imgs = re.findall(r'(?:src|srcset)="([^"\s]+)"', inner_wo_frame)
        if a_sources:
            avatar_url = html.unescape(a_sources[0])
        elif a_imgs:
            avatar_url = html.unescape(a_imgs[-1])
    return avatar_url, avatar_frame_url


async def _resolve_profile_avatar_url(
    client: httpx.AsyncClient, url: str, item_type: str
) -> Dict[str, Any]:
    resp = await client.get(url, follow_redirects=True, timeout=20.0)
    if resp.status_code != 200:
        raise ValueError(f"Steam вернул статус {resp.status_code} для профиля")

    body = resp.text
    name_m = re.search(r'<span class="actual_persona_name">(.*?)</span>', body, re.S)
    persona_name = html.unescape(name_m.group(1)).strip() if name_m else "Steam Профиль"

    avatar_url, avatar_frame_url = _extract_profile_avatar_urls(body)
    if item_type == "frame":
        if not avatar_frame_url:
            raise ValueError("На этом профиле Steam не надета рамка аватара (либо профиль скрыт).")
        return {
            "title": f"Рамка {persona_name}",
            "urls": [avatar_frame_url],
            "source_type": "steam_profile_frame",
            "resolved_type": "frame",
        }

    if not avatar_url:
        raise ValueError("На этом профиле Steam не найден аватар (либо профиль скрыт).")
    return {
        "title": f"Аватар {persona_name}",
        "urls": [avatar_url],
        "source_type": "steam_profile_avatar",
        "resolved_type": "avatar",
    }


async def fetch_steam_avatar_asset(
    query: str, item_type: str, cache_dir: Path
) -> Dict[str, Any]:
    """Скачивает аватар или рамку аватара Steam (профиль, Магазин очков или прямой URL)."""
    raw = query.strip()
    if not raw:
        raise ValueError("Введите ссылку на профиль Steam, Магазин очков или прямой URL.")

    norm_type = "frame" if item_type == "frame" else "avatar"
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8"}

    async with httpx.AsyncClient(headers=headers) as client:
        reward_match = re.search(r"store\.steampowered\.com/points/shop/.*/reward/(\d+)", raw, re.I)
        if not reward_match and raw.isdigit():
            reward_match = re.match(r"^(\d+)$", raw)

        if reward_match:
            resolved = await _resolve_points_shop_reward(client, reward_match.group(1))
        elif re.search(r"steamcommunity\.com/(?:id|profiles)/", raw, re.I):
            resolved = await _resolve_profile_avatar_url(client, raw, norm_type)
        elif raw.startswith("http://") or raw.startswith("https://"):
            resolved = {
                "title": "Рамка аватара" if norm_type == "frame" else "Аватар",
                "urls": [raw],
                "source_type": "direct_url",
                "resolved_type": norm_type,
            }
        else:
            raise ValueError(
                "Не распознан формат ссылки. Вставьте URL профиля Steam, "
                "Магазина очков (.../reward/12345) или прямую ссылку на изображение/GIF."
            )

        local_path, final_url = await _download_to_cache(client, resolved["urls"], cache_dir)
        return {
            "title": resolved["title"],
            "source_type": resolved["source_type"],
            "source_url": final_url,
            "local_path": local_path,
            "resolved_type": resolved.get("resolved_type", norm_type),
        }


async def fetch_steam_background(query: str, cache_dir: Path) -> Dict[str, Any]:
    """Определяет тип ввода (профиль / ТП / Магазин очков / прямой URL) и скачивает фон в кэш."""
    raw = query.strip()
    if not raw:
        raise ValueError("Введите ссылку на профиль Steam, ТП, Магазин очков или прямой URL.")

    headers = {"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8"}

    async with httpx.AsyncClient(headers=headers) as client:
        # 1. Ссылка на Магазин очков Steam (/reward/<id>)
        reward_match = re.search(r"store\.steampowered\.com/points/shop/.*/reward/(\d+)", raw, re.I)
        if not reward_match and raw.isdigit():
            reward_match = re.match(r"^(\d+)$", raw)

        if reward_match:
            resolved = await _resolve_points_shop_reward(client, reward_match.group(1))
        elif re.search(r"steamcommunity\.com/market/listings/753/", raw, re.I):
            resolved = await _resolve_market_url(client, raw)
        elif re.search(r"steamcommunity\.com/(?:id|profiles)/", raw, re.I):
            resolved = await _resolve_profile_url(client, raw)
        elif raw.startswith("http://") or raw.startswith("https://"):
            resolved = {"title": "Фон по URL", "urls": [raw], "source_type": "direct_url"}
        else:
            raise ValueError(
                "Не распознан формат ссылки. Вставьте URL профиля Steam, листинга ТП (753), "
                "Магазина очков (.../reward/12345) или прямую ссылку на .jpg/.png/.mp4/.webm."
            )

        local_path, final_url = await _download_to_cache(client, resolved["urls"], cache_dir)
        return {
            "title": resolved["title"],
            "source_type": resolved["source_type"],
            "source_url": final_url,
            "local_path": local_path,
        }


def _normalize_profile_url(raw: str) -> str:
    s = raw.strip()
    if s.startswith("http://") or s.startswith("https://"):
        return s
    if s.isdigit() and len(s) >= 17:
        return f"https://steamcommunity.com/profiles/{s}"
    return f"https://steamcommunity.com/id/{s.strip('/')}"


async def fetch_full_profile(query: str, cache_dir: Path) -> Dict[str, Any]:
    """Импортирует публичный профиль Steam: имя, аватар, рамку, уровень, описание, значки, счётчики и фон."""
    url = _normalize_profile_url(query)
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8"}

    async with httpx.AsyncClient(headers=headers) as client:
        resp = await client.get(url, follow_redirects=True, timeout=20.0)
        if resp.status_code != 200:
            raise ValueError(f"Steam вернул статус {resp.status_code}")

        body = resp.text
        if "g_rgProfileData" not in body and "profile_header" not in body:
            raise ValueError("Не удалось распознать страницу профиля Steam")

        # Имя
        name_m = re.search(r'<span class="actual_persona_name">(.*?)</span>', body, re.S)
        persona_name = html.unescape(name_m.group(1)).strip() if name_m else "Профиль Steam"

        # Локация и флаг
        loc_m = re.search(r'<div class="header_location">(.*?)</div>', body, re.S)
        location = ""
        if loc_m:
            location = html.unescape(re.sub(r"<[^>]+>", " ", loc_m.group(1)))
            location = re.sub(r"\s+", " ", location).strip()

        # Описание профиля
        sum_m = re.search(r'<div class="profile_summary">(.*?)</div>', body, re.S)
        summary = ""
        if sum_m:
            s_txt = re.sub(r"<br\s*/?>", "\n", sum_m.group(1))
            summary = html.unescape(re.sub(r"<[^>]+>", "", s_txt)).strip()

        # Аватар и рамка аватара
        avatar_url, avatar_frame_url = _extract_profile_avatar_urls(body)

        # Уровень
        lvl_m = re.search(r'class="friendPlayerLevel\s+([^"]+)"[^>]*>\s*<span class="friendPlayerLevelNum">(\d+)</span>', body)
        level = int(lvl_m.group(2)) if lvl_m else 1
        level_class = lvl_m.group(1).strip() if lvl_m else "lvl_10"

        # Любимый значок
        fav_badge = None
        fav_block = re.search(r'<div class="profile_header_badge">(.*?)</div>\s*</div>\s*</div>', body, re.S)
        if fav_block:
            fb = fav_block.group(1)
            b_img = re.search(r'<img[^>]+src="([^"]+)"', fb)
            b_name = re.search(r'<div class="name[^"]*">(.*?)</div>', fb, re.S)
            b_xp = re.search(r'<div class="xp[^"]*">(.*?)</div>', fb, re.S)
            if b_img or b_name:
                fav_badge = {
                    "icon_url": html.unescape(b_img.group(1)) if b_img else "",
                    "name": html.unescape(re.sub(r"<[^>]+>", "", b_name.group(1))).strip() if b_name else "",
                    "xp": html.unescape(re.sub(r"<[^>]+>", "", b_xp.group(1))).strip() if b_xp else "",
                }

        # Награды и значки в правой колонке
        awards_icons: List[str] = []
        awards_m = re.search(r'<div[^>]+class="profile_awards"[^>]*>(.*?)<div[^>]+class="profile_badges"', body, re.S)
        if awards_m:
            awards_icons = [html.unescape(u) for u in re.findall(r'<img[^>]+src="([^"]+)"', awards_m.group(1))[:4]]

        badges_icons: List[str] = []
        badges_m = re.search(r'<div[^>]+class="profile_badges"[^>]*>(.*?)<div[^>]+class="profile_item_links"', body, re.S)
        if badges_m:
            badges_icons = [html.unescape(u) for u in re.findall(r'<img[^>]+src="([^"]+)"', badges_m.group(1))[:4]]

        # Счётчики в правой колонке
        counts: List[Dict[str, str]] = []
        for lbl, tot in re.findall(
            r'<span class="count_link_label">(.*?)</span>.*?<span class="profile_count_link_total">\s*(.*?)\s*</span>',
            body,
            re.S,
        ):
            c_lbl = html.unescape(re.sub(r"<[^>]+>", "", lbl)).strip()
            c_tot = html.unescape(re.sub(r"<[^>]+>", "", tot)).strip()
            if c_lbl:
                counts.append({"label": c_lbl, "total": c_tot})

        # Наличие прозрачной/спец темы (например Dying Light)
        is_transparent_theme = bool(
            re.search(r'body\.|Steam3000Theme|DyingLight|has_profile_background', body)
            and ("--gradient-background: rgba(0, 0, 0, 0)" in body or "Dying" in body)
        )

        # Фон профиля (если надет)
        bg_info = None
        try:
            bg_urls, _ = _extract_profile_background_urls(body)
            if bg_urls:
                local_path, final_url = await _download_to_cache(client, bg_urls, cache_dir)
                bg_info = {
                    "title": f"Фон {persona_name}",
                    "source_url": final_url,
                    "local_path": local_path,
                }
        except Exception:  # noqa: BLE001
            bg_info = None

        return {
            "persona_name": persona_name,
            "location": location,
            "summary": summary,
            "avatar_url": avatar_url,
            "avatar_frame_url": avatar_frame_url,
            "level": level,
            "level_class": level_class,
            "favorite_badge": fav_badge,
            "awards_icons": awards_icons,
            "badges_icons": badges_icons,
            "counts": counts[:8],
            "is_transparent_theme": is_transparent_theme,
            "background": bg_info,
        }


# Кэш каталога Магазина очков (TTL 10 минут)
_POINTS_CACHE_TTL_SEC = 600.0
_POINTS_QUERY_CACHE: Dict[str, tuple[float, Dict[str, Any]]] = {}
_POINTS_SEARCH_LIST_CACHE: Dict[str, tuple[float, List[Dict[str, Any]], List[Dict[str, Any]]]] = {}
_POINTS_ITEMS_INDEX: Dict[int, Dict[str, Any]] = {}

_CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _normalize_search_text(text: str) -> str:
    s = (text or "").lower().replace("ё", "е")
    s = re.sub(r"[^\w\s]+", " ", s, flags=re.U)
    return re.sub(r"\s+", " ", s).strip()


def _cyrillic_to_latin_variants(text: str) -> List[str]:
    """Генерирует латинизированные варианты кириллического запроса для фолбэка поиска игр."""
    low = (text or "").lower().strip()
    if not re.search(r"[а-яё]", low):
        return []

    def _translit(src: str, k_char: str = "k") -> str:
        s = src
        s = re.sub(r"ия\b", "ia", s)
        s = re.sub(r"кс", "x", s)
        s = re.sub(r"дж", "j", s)
        out: List[str] = []
        for ch in s:
            if ch == "к":
                out.append(k_char)
            else:
                out.append(_CYR_TO_LAT.get(ch, ch))
        return re.sub(r"\s+", " ", "".join(out)).strip()

    variants = [_translit(low, "k")]
    if "к" in low:
        variants.append(_translit(low, "c"))
    return [v for v in dict.fromkeys(variants) if v and v != low]


def _detect_extra_steam_languages(query: str) -> List[str]:
    """Подбирает вероятные языки Steam по алфавиту запроса (если RU/EN не дали результатов)."""
    if re.search(r"[\u3040-\u30ff]", query):
        return ["japanese"]
    if re.search(r"[\u4e00-\u9fff]", query):
        return ["schinese", "tchinese", "japanese"]
    if re.search(r"[\uac00-\ud7af]", query):
        return ["koreana"]
    if re.search(r"[іїєґІЇЄҐ]", query):
        return ["ukrainian"]
    return ["polish", "german", "french", "spanish"]


POINTS_CLASS_BY_TYPE: Dict[str, int] = {
    "background": 3,
    "frame": 14,
    "avatar": 15,
}


def _parse_reward_definitions(
    defs: List[Dict[str, Any]],
    app_names: Optional[Dict[int, str]] = None,
    item_class: int = 3,
) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    app_names = app_names or {}
    for d in defs:
        # 3=фоны профиля, 14=рамки аватаров, 15=аватары
        if int(d.get("community_item_class") or 0) != item_class:
            continue
        cid = d.get("community_item_data", {}) or {}
        appid = d.get("appid")
        defid = d.get("defid")
        if item_class == 3:
            media = cid.get("item_movie_mp4") or cid.get("item_movie_webm") or cid.get("item_image_large")
            thumb = cid.get("item_image_large") or media
        else:
            # У анимированных аватаров (15) и рамок (14) анимация лежит в item_image_small (GIF/APNG)
            if cid.get("animated"):
                media = (
                    cid.get("item_movie_mp4")
                    or cid.get("item_movie_webm")
                    or cid.get("item_image_small")
                    or cid.get("item_image_large")
                )
            else:
                media = cid.get("item_image_large") or cid.get("item_image_small")
            thumb = cid.get("item_image_large") or cid.get("item_image_small") or media

        if not media or not appid or not defid:
            continue
        loc_title = (cid.get("item_title") or "").strip()
        eng_title = (cid.get("item_name") or "").strip()
        title = loc_title or eng_title or f"Item {defid}"
        item = {
            "defid": int(defid),
            "appid": int(appid),
            "item_class": item_class,
            "game_name": app_names.get(int(appid), ""),
            "title": title,
            "english_title": eng_title or title,
            "animated": bool(cid.get("animated")),
            "point_cost": int(d.get("point_cost") or 0),
            "media_url": f"{CDN_PREFIX_SHARED}/{appid}/{media.lstrip('/')}",
            "thumb_url": f"{CDN_PREFIX_SHARED}/{appid}/{thumb.lstrip('/')}",
        }
        prev = _POINTS_ITEMS_INDEX.get(int(defid))
        if prev:
            if not item["game_name"] and prev.get("game_name"):
                item["game_name"] = prev["game_name"]
            # Сохраняем русское/локализованное название если повторно пришло на другом языке
            if re.search(r"[а-яёА-ЯЁ]", prev.get("title", "")) and not re.search(r"[а-яёА-ЯЁ]", item["title"]):
                item["title"] = prev["title"]
        _POINTS_ITEMS_INDEX[int(defid)] = item
        items.append(item)
    return items


async def _query_reward_items(
    client: httpx.AsyncClient,
    *,
    item_class: int = 3,
    count: int = 50,
    language: str = "russian",
    cursor: str = "",
    search_term: str = "",
    appids: Optional[List[int]] = None,
) -> tuple[List[Dict[str, Any]], str, int, int]:
    params: Dict[str, Any] = {
        "count": count,
        "community_item_classes[0]": item_class,
        "language": language,
    }
    if cursor:
        params["cursor"] = cursor
    if search_term:
        params["search_term"] = search_term
    if appids:
        for idx, aid in enumerate(appids):
            params[f"appids[{idx}]"] = aid

    try:
        resp = await client.get(
            "https://api.steampowered.com/ILoyaltyRewardsService/QueryRewardItems/v1/",
            params=params,
        )
        if resp.status_code != 200:
            return [], "", 0, 0
        rjson = resp.json().get("response", {}) or {}
        raw_defs = rjson.get("definitions", []) or []
        raw_next = rjson.get("next_cursor") or ""
        next_cur = raw_next if (len(raw_defs) >= count and raw_next != cursor) else ""
        total = int(rjson.get("total_count") or len(raw_defs))
        return raw_defs, next_cur, total, len(raw_defs)
    except Exception:  # noqa: BLE001
        return [], "", 0, 0


async def _storesearch_appids(client: httpx.AsyncClient, term: str) -> Dict[int, str]:
    app_names: Dict[int, str] = {}
    try:
        s_resp = await client.get(
            f"https://store.steampowered.com/api/storesearch/?term={quote_plus(term)}&l=russian&cc=US"
        )
        if s_resp.status_code == 200:
            for g in (s_resp.json().get("items") or [])[:6]:
                gid = g.get("id")
                gname = (g.get("name") or "").strip()
                if gid:
                    app_names[int(gid)] = gname
    except Exception:  # noqa: BLE001
        pass
    return app_names


def _score_background_item(
    item: Dict[str, Any],
    norm_q: str,
    tokens: List[str],
    direct_hit_ids: set[int],
    app_rank: Dict[int, int],
) -> int:
    title_n = _normalize_search_text(item.get("title", ""))
    eng_n = _normalize_search_text(item.get("english_title", ""))
    game_n = _normalize_search_text(item.get("game_name", ""))
    combined = f"{title_n} {eng_n} {game_n}".strip()

    score = 0
    if norm_q and (norm_q == title_n or norm_q == eng_n):
        score += 120
    elif norm_q and (norm_q in title_n or norm_q in eng_n):
        score += 80

    if tokens:
        if all(t in title_n for t in tokens) or all(t in eng_n for t in tokens):
            score += 55
        elif all(t in combined for t in tokens):
            score += 35

    if norm_q and norm_q in game_n:
        score += 45

    if item["defid"] in direct_hit_ids:
        score += 20

    if item["appid"] in app_rank:
        score += max(8, 28 - app_rank[item["appid"]] * 4)

    return score


async def search_points_shop_items(
    query: str = "",
    cursor: str = "",
    count: int = 24,
    animated_only: bool = False,
    item_type: str = "background",
) -> Dict[str, Any]:
    """Поиск и пагинация предметов Магазина очков Steam (фоны, аватары, рамки) с мультиязычным поиском."""
    import asyncio

    item_class = POINTS_CLASS_BY_TYPE.get(item_type, 3)
    q = query.strip()
    cur = cursor.strip()
    lim = max(1, min(int(count), 40))
    cache_key = f"{item_class}|{q.lower()}|{cur}|{lim}|{int(animated_only)}"

    now = time.monotonic()
    cached = _POINTS_QUERY_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _POINTS_CACHE_TTL_SEC:
        return cached[1]

    headers = {"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8"}
    items: List[Dict[str, Any]] = []
    next_cursor = ""
    total_count = 0
    matched_games: List[Dict[str, Any]] = []

    async with httpx.AsyncClient(headers=headers, timeout=14.0) as client:
        # 1. Прямой AppID или ссылка на игру в магазине Steam
        app_match = re.search(r"store\.steampowered\.com/app/(\d+)", q, re.I)
        if not app_match and q.isdigit():
            app_match = re.match(r"^(\d+)$", q)

        if app_match:
            appid = int(app_match.group(1))
            scan_cur = cur
            pages_left = 3 if animated_only else 1
            seen_ids: set[int] = set()
            while pages_left > 0:
                defs, scan_cur, total_count, _ = await _query_reward_items(
                    client,
                    item_class=item_class,
                    count=50 if animated_only else lim,
                    language="russian",
                    cursor=scan_cur,
                    appids=[appid],
                )
                page_items = _parse_reward_definitions(defs, item_class=item_class)
                next_cursor = scan_cur
                for it in page_items:
                    if animated_only and not it["animated"]:
                        continue
                    if it["defid"] not in seen_ids:
                        seen_ids.add(it["defid"])
                        items.append(it)
                pages_left -= 1
                if not scan_cur or len(items) >= lim:
                    break

        elif q:
            # 2. Умный текстовый поиск (локализации названий + поиск игр в Store + транслит-фолбэк)
            list_key = f"{item_class}|{q.lower()}|{int(animated_only)}"
            offset = 0
            if cur.startswith("offset:"):
                try:
                    offset = max(0, int(cur.split(":", 1)[1]))
                except ValueError:
                    offset = 0

            cached_list = _POINTS_SEARCH_LIST_CACHE.get(list_key)
            if offset > 0 and cached_list and (now - cached_list[0]) < _POINTS_CACHE_TTL_SEC:
                ranked_all, matched_games = cached_list[1], cached_list[2]
            else:
                # Запускаем параллельно: поиск по RU-названиям, EN-названиям и Store Search
                (ru_res, en_res, app_names) = await asyncio.gather(
                    _query_reward_items(client, item_class=item_class, count=50, language="russian", search_term=q),
                    _query_reward_items(client, item_class=item_class, count=50, language="english", search_term=q),
                    _storesearch_appids(client, q),
                )

                # Если запрос на кириллице и Store Search не нашёл игр — пробуем латинизацию (напр. "элден ринг" -> "elden ring")
                translit_defs: List[Dict[str, Any]] = []
                if not app_names:
                    for t_query in _cyrillic_to_latin_variants(q)[:2]:
                        t_apps, t_rew = await asyncio.gather(
                            _storesearch_appids(client, t_query),
                            _query_reward_items(client, item_class=item_class, count=30, language="russian", search_term=t_query),
                        )
                        for aid, gname in t_apps.items():
                            app_names.setdefault(aid, gname)
                        translit_defs.extend(t_rew[0])
                        if app_names:
                            break

                # Если по RU/EN не нашлось ничего — пробуем дополнительные локализации Steam (PL/DE/FR/ES/JP/ZH/UA)
                extra_lang_defs: List[Dict[str, Any]] = []
                if not ru_res[0] and not en_res[0] and not app_names and not translit_defs:
                    extra_langs = _detect_extra_steam_languages(q)
                    extra_results = await asyncio.gather(
                        *[
                            _query_reward_items(client, item_class=item_class, count=30, language=lng, search_term=q)
                            for lng in extra_langs
                        ]
                    )
                    for er in extra_results:
                        extra_lang_defs.extend(er[0])

                app_items_defs: List[Dict[str, Any]] = []
                if app_names:
                    matched_games = [{"appid": aid, "name": gname} for aid, gname in app_names.items()]
                    app_items_defs, _, _, _ = await _query_reward_items(
                        client,
                        item_class=item_class,
                        count=50,
                        language="russian",
                        appids=list(app_names.keys()),
                    )

                merged: Dict[int, Dict[str, Any]] = {}
                direct_hit_ids: set[int] = set()

                for raw_list, is_direct in (
                    (ru_res[0], True),
                    (en_res[0], False),
                    (translit_defs, True),
                    (extra_lang_defs, True),
                    (app_items_defs, False),
                ):
                    for it in _parse_reward_definitions(raw_list, app_names, item_class=item_class):
                        did = it["defid"]
                        if is_direct:
                            direct_hit_ids.add(did)
                        if did not in merged:
                            merged[did] = it
                        else:
                            # Сохраняем более локализованный title (RU) и заполняем game_name
                            if re.search(r"[а-яёА-ЯЁ]", it["title"]) and not re.search(r"[а-яёА-ЯЁ]", merged[did]["title"]):
                                merged[did]["title"] = it["title"]
                            if it.get("english_title") and not merged[did].get("english_title"):
                                merged[did]["english_title"] = it["english_title"]
                            if it.get("game_name") and not merged[did].get("game_name"):
                                merged[did]["game_name"] = it["game_name"]

                norm_q = _normalize_search_text(q)
                tokens = [t for t in norm_q.split(" ") if len(t) >= 2]
                for cached_it in _POINTS_ITEMS_INDEX.values():
                    if cached_it.get("item_class", 3) != item_class:
                        continue
                    did = cached_it["defid"]
                    if did in merged:
                        continue
                    hay = _normalize_search_text(
                        f"{cached_it.get('title', '')} {cached_it.get('english_title', '')} {cached_it.get('game_name', '')}"
                    )
                    if norm_q and (norm_q in hay or (tokens and all(t in hay for t in tokens))):
                        merged[did] = cached_it

                app_rank = {aid: idx for idx, aid in enumerate(app_names.keys())}
                ranked_all = list(merged.values())
                if animated_only:
                    ranked_all = [it for it in ranked_all if it["animated"]]

                ranked_all.sort(
                    key=lambda it: (
                        _score_background_item(it, norm_q, tokens, direct_hit_ids, app_rank),
                        1 if it["animated"] else 0,
                        it["point_cost"],
                    ),
                    reverse=True,
                )
                _POINTS_SEARCH_LIST_CACHE[list_key] = (now, ranked_all, matched_games)

            total_count = len(ranked_all)
            items = ranked_all[offset : offset + lim]
            next_cursor = f"offset:{offset + lim}" if (offset + lim) < total_count else ""

        else:
            # 3. Общий каталог выбранного типа с пагинацией
            scan_cur = cur
            pages_left = 5 if animated_only else 1
            seen_ids = set()

            while pages_left > 0:
                defs, scan_cur, page_total, _ = await _query_reward_items(
                    client,
                    item_class=item_class,
                    count=50 if animated_only else lim,
                    language="russian",
                    cursor=scan_cur,
                )
                if not defs:
                    next_cursor = ""
                    break
                total_count = page_total or total_count
                page_items = _parse_reward_definitions(defs, item_class=item_class)
                next_cursor = scan_cur

                for it in page_items:
                    if animated_only and not it["animated"]:
                        continue
                    if it["defid"] not in seen_ids:
                        seen_ids.add(it["defid"])
                        items.append(it)

                pages_left -= 1
                if not scan_cur or len(items) >= lim:
                    break

    if animated_only:
        items = [it for it in items if it["animated"]]

    result = {
        "items": items[:40],
        "next_cursor": next_cursor,
        "total_count": total_count,
        "matched_games": matched_games,
    }
    _POINTS_QUERY_CACHE[cache_key] = (now, result)
    return result


async def search_points_shop_backgrounds(
    query: str = "",
    cursor: str = "",
    count: int = 24,
    animated_only: bool = False,
) -> Dict[str, Any]:
    """Поиск и пагинация ТОЛЬКО фонов профиля в Магазине очков Steam с мультиязычным поиском."""
    return await search_points_shop_items(
        query=query,
        cursor=cursor,
        count=count,
        animated_only=animated_only,
        item_type="background",
    )


async def fetch_featured_backgrounds(count: int = 12) -> List[Dict[str, Any]]:
    """Подгружает свежие фоны профиля из публичного Steam Points API для быстрого теста/выбора."""
    res = await search_points_shop_backgrounds(count=count)
    return res["items"]
