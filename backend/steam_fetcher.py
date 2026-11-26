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
    cid = d.get("community_item_data", {}) or {}
    title = cid.get("item_title") or cid.get("item_name") or f"Reward {defid}"

    urls: List[str] = []
    for key in ("item_movie_mp4", "item_movie_webm", "item_image_large"):
        val = cid.get(key)
        if val:
            urls.extend(_build_item_cdn_candidates(appid, val))

    if not urls:
        raise ValueError("У выбранного предмета Магазина очков нет файла фона")

    return {
        "title": title,
        "urls": urls,
        "source_type": "steam_points_animated" if cid.get("animated") else "steam_points_static",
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
            a_imgs = re.findall(r'(?:src|srcset)="([^"\s]+)"', inner_wo_frame)
            if a_imgs:
                avatar_url = html.unescape(a_imgs[-1])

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
_POINTS_ITEMS_INDEX: Dict[int, Dict[str, Any]] = {}


def _parse_reward_definitions(defs: List[Dict[str, Any]], app_names: Optional[Dict[int, str]] = None) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    app_names = app_names or {}
    for d in defs:
        cid = d.get("community_item_data", {}) or {}
        appid = d.get("appid")
        defid = d.get("defid")
        media = cid.get("item_movie_mp4") or cid.get("item_movie_webm") or cid.get("item_image_large")
        thumb = cid.get("item_image_large") or media
        if not media or not appid or not defid:
            continue
        item = {
            "defid": int(defid),
            "appid": int(appid),
            "game_name": app_names.get(int(appid), ""),
            "title": cid.get("item_title") or cid.get("item_name") or f"Background {defid}",
            "animated": bool(cid.get("animated")),
            "point_cost": int(d.get("point_cost") or 0),
            "media_url": f"{CDN_PREFIX_SHARED}/{appid}/{media.lstrip('/')}",
            "thumb_url": f"{CDN_PREFIX_SHARED}/{appid}/{thumb.lstrip('/')}",
        }
        _POINTS_ITEMS_INDEX[int(defid)] = item
        items.append(item)
    return items


async def search_points_shop_backgrounds(
    query: str = "",
    cursor: str = "",
    count: int = 24,
    animated_only: bool = False,
) -> Dict[str, Any]:
    """Поиск и пагинация фонов профиля в Магазине очков Steam с кэшированием."""
    q = query.strip()
    cur = cursor.strip()
    lim = max(1, min(int(count), 40))
    cache_key = f"{q.lower()}|{cur}|{lim}|{int(animated_only)}"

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
            params: Dict[str, Any] = {
                "count": lim,
                "community_item_classes": 3,
                "language": "russian",
                "appids[0]": appid,
            }
            if cur:
                params["cursor"] = cur
            resp = await client.get(
                "https://api.steampowered.com/ILoyaltyRewardsService/QueryRewardItems/v1/",
                params=params,
            )
            if resp.status_code == 200:
                rjson = resp.json().get("response", {})
                items = _parse_reward_definitions(rjson.get("definitions", []))
                next_cursor = rjson.get("next_cursor") or ""
                total_count = int(rjson.get("total_count") or len(items))

        elif q:
            # 2. Поиск игр по названию через Store Search -> получаем AppIDs -> запрашиваем их фоны
            app_names: Dict[int, str] = {}
            try:
                s_resp = await client.get(
                    f"https://store.steampowered.com/api/storesearch/?term={quote_plus(q)}&l=russian&cc=US"
                )
                if s_resp.status_code == 200:
                    for g in (s_resp.json().get("items") or [])[:6]:
                        gid = g.get("id")
                        gname = g.get("name") or ""
                        if gid:
                            app_names[int(gid)] = gname
                            matched_games.append({"appid": int(gid), "name": gname})
            except Exception:  # noqa: BLE001
                pass

            if app_names:
                params = {
                    "count": 50,
                    "community_item_classes": 3,
                    "language": "russian",
                }
                if cur:
                    params["cursor"] = cur
                for idx, aid in enumerate(app_names.keys()):
                    params[f"appids[{idx}]"] = aid

                resp = await client.get(
                    "https://api.steampowered.com/ILoyaltyRewardsService/QueryRewardItems/v1/",
                    params=params,
                )
                if resp.status_code == 200:
                    rjson = resp.json().get("response", {})
                    items = _parse_reward_definitions(rjson.get("definitions", []), app_names)
                    next_cursor = rjson.get("next_cursor") or ""
                    total_count = int(rjson.get("total_count") or len(items))

            # Дополнительно ищем по уже закэшированным названиям фонов
            ql = q.lower()
            seen_ids = {it["defid"] for it in items}
            for cached_it in _POINTS_ITEMS_INDEX.values():
                if cached_it["defid"] in seen_ids:
                    continue
                if ql in cached_it["title"].lower() or ql in cached_it.get("game_name", "").lower():
                    items.append(cached_it)
                    seen_ids.add(cached_it["defid"])

        else:
            # 3. Общий каталог с пагинацией (если animated_only — подтягиваем до 3 страниц при необходимости)
            scan_cur = cur
            pages_left = 3 if animated_only else 1
            seen_ids: set[int] = set()

            while pages_left > 0:
                params = {
                    "count": lim,
                    "community_item_classes": 3,
                    "language": "russian",
                }
                if scan_cur:
                    params["cursor"] = scan_cur
                resp = await client.get(
                    "https://api.steampowered.com/ILoyaltyRewardsService/QueryRewardItems/v1/",
                    params=params,
                )
                if resp.status_code != 200:
                    break
                rjson = resp.json().get("response", {})
                total_count = int(rjson.get("total_count") or total_count)
                page_items = _parse_reward_definitions(rjson.get("definitions", []))
                scan_cur = rjson.get("next_cursor") or ""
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


async def fetch_featured_backgrounds(count: int = 12) -> List[Dict[str, Any]]:
    """Подгружает свежие фоны профиля из публичного Steam Points API для быстрого теста/выбора."""
    res = await search_points_shop_backgrounds(count=count)
    return res["items"]
