"""Точные параметры витрин профиля Steam (зазоры измерены по официальному profilev2.css)."""

from dataclasses import dataclass, asdict
from typing import Dict, List, Literal


PresetId = Literal[
    "workshop_5",
    "featured_1",
    "artwork_2",
    "artwork_4",
]


@dataclass(frozen=True)
class SlotGeometry:
    id: str
    label: str
    x: int
    y: int
    width: int
    height: int
    default_filename: str


@dataclass(frozen=True)
class ShowcasePreset:
    id: PresetId
    title: str
    subtitle: str
    description: str
    category: str  # workshop | artwork
    total_width: int
    default_height: int
    gap_x: int
    gap_y: int
    supports_unified: bool
    supports_per_slot: bool
    requires_gif: bool
    needs_hex_patch: bool
    prefers_background: bool
    upload_url: str
    console_command: str
    invisible_char: str
    slots: List[SlotGeometry]


INVISIBLE_TITLE_CHAR = "ㅤ"

# Реальные измеренные зазоры Steam (из profilev2.css):
# Иллюстрации: 508px (506 + 2px border) + 7px margin + 102px (100 + 2px border) -> ровно 9px между картинками
STEAM_ARTWORK_GAP_X = 9
# Вертикальный зазор между правыми ячейками: 11px margin-bottom + 2px borders -> 13px
STEAM_ARTWORK_GAP_Y = 13
# Витрина мастерской: 5 колонок по 20% в 632px с margin: 2px (4px на экране -> ~5px при ширине слота 150px)
STEAM_WORKSHOP_SLOT_W = 122.4
STEAM_WORKSHOP_GAP_X = 4

COMMAND_ARTWORK = (
    "$J('#image_width').val(1000).attr('id',''),"
    "$J('#image_height').val(1).attr('id','');"
)
COMMAND_WORKSHOP = (
    "$J('[name=consumer_app_id]').val(480);"
    "$J('[name=file_type]').val(0);"
    "$J('[name=visibility]').val(0);"
)

UPLOAD_ARTWORK_URL = "https://steamcommunity.com/sharedfiles/edititem/767/3/"


def build_presets(
    workshop_slot_w: int = 150,
    workshop_height: int = 450,
    artwork_height: int = 600,
) -> Dict[str, ShowcasePreset]:
    """Строит актуальную геометрию слотов с точными зазорами Steam."""
    gap_x = STEAM_ARTWORK_GAP_X
    gap_y = STEAM_ARTWORK_GAP_Y
    w_gap = round(STEAM_WORKSHOP_GAP_X * workshop_slot_w / STEAM_WORKSHOP_SLOT_W)

    side_small_h = max(60, (artwork_height - 2 * gap_y) // 3)
    artwork_4_total_h = side_small_h * 3 + 2 * gap_y

    workshop_slots = [
        SlotGeometry(
            id=f"slot_{i}",
            label=f"Полоса {i}",
            x=(i - 1) * (workshop_slot_w + w_gap),
            y=0,
            width=workshop_slot_w,
            height=workshop_height,
            default_filename=f"{i}",
        )
        for i in range(1, 6)
    ]

    return {
        "workshop_5": ShowcasePreset(
            id="workshop_5",
            title="Витрина мастерской",
            subtitle="5 полос в ряд",
            description="Нарезка видео или 5 отдельных GIF для витрины «Моя мастерская»",
            category="workshop",
            total_width=workshop_slot_w * 5 + w_gap * 4,
            default_height=workshop_height,
            gap_x=w_gap,
            gap_y=0,
            supports_unified=True,
            supports_per_slot=True,
            requires_gif=True,
            needs_hex_patch=True,
            prefers_background=False,
            upload_url=UPLOAD_ARTWORK_URL,
            console_command=COMMAND_WORKSHOP,
            invisible_char=INVISIBLE_TITLE_CHAR,
            slots=workshop_slots,
        ),
        "featured_1": ShowcasePreset(
            id="featured_1",
            title="Избранная иллюстрация",
            subtitle="1 блок · 630 px",
            description="Витрина избранных иллюстраций — цельный арт или гиф без разрыва",
            category="artwork",
            total_width=630,
            default_height=artwork_height,
            gap_x=0,
            gap_y=0,
            supports_unified=True,
            supports_per_slot=False,
            requires_gif=False,
            needs_hex_patch=True,
            prefers_background=True,
            upload_url=UPLOAD_ARTWORK_URL,
            console_command=COMMAND_ARTWORK,
            invisible_char=INVISIBLE_TITLE_CHAR,
            slots=[
                SlotGeometry(
                    id="main",
                    label="Центральный блок (630px)",
                    x=0,
                    y=0,
                    width=630,
                    height=artwork_height,
                    default_filename="featured_630",
                )
            ],
        ),
        "artwork_2": ShowcasePreset(
            id="artwork_2",
            title="Витрина иллюстраций",
            subtitle="2 слота · 506 + 100 px",
            description="Длинный сплит со скрытым зазором 9 px и авто-нарезкой на 2 файла",
            category="artwork",
            total_width=506 + gap_x + 100,
            default_height=artwork_height,
            gap_x=gap_x,
            gap_y=0,
            supports_unified=True,
            supports_per_slot=True,
            requires_gif=False,
            needs_hex_patch=True,
            prefers_background=True,
            upload_url=UPLOAD_ARTWORK_URL,
            console_command=COMMAND_ARTWORK,
            invisible_char=INVISIBLE_TITLE_CHAR,
            slots=[
                SlotGeometry(
                    id="main",
                    label="Левый блок (506px)",
                    x=0,
                    y=0,
                    width=506,
                    height=artwork_height,
                    default_filename="artwork_left",
                ),
                SlotGeometry(
                    id="side_1",
                    label="Правый блок (100px)",
                    x=506 + gap_x,
                    y=0,
                    width=100,
                    height=artwork_height,
                    default_filename="artwork_right",
                ),
            ],
        ),
        "artwork_4": ShowcasePreset(
            id="artwork_4",
            title="Коллаж",
            subtitle="4 слота · 506 + 3×100 px",
            description="Основной блок слева и 3 ячейки справа — общая композиция или разные файлы",
            category="artwork",
            total_width=506 + gap_x + 100,
            default_height=artwork_4_total_h,
            gap_x=gap_x,
            gap_y=gap_y,
            supports_unified=True,
            supports_per_slot=True,
            requires_gif=False,
            needs_hex_patch=True,
            prefers_background=True,
            upload_url=UPLOAD_ARTWORK_URL,
            console_command=COMMAND_ARTWORK,
            invisible_char=INVISIBLE_TITLE_CHAR,
            slots=[
                SlotGeometry(
                    id="main",
                    label="Основной слот (506px)",
                    x=0,
                    y=0,
                    width=506,
                    height=artwork_4_total_h,
                    default_filename="collage_main",
                ),
                SlotGeometry(
                    id="side_1",
                    label="Правый верх (100px)",
                    x=506 + gap_x,
                    y=0,
                    width=100,
                    height=side_small_h,
                    default_filename="collage_side_1",
                ),
                SlotGeometry(
                    id="side_2",
                    label="Правый центр (100px)",
                    x=506 + gap_x,
                    y=side_small_h + gap_y,
                    width=100,
                    height=side_small_h,
                    default_filename="collage_side_2",
                ),
                SlotGeometry(
                    id="side_3",
                    label="Правый низ (100px)",
                    x=506 + gap_x,
                    y=(side_small_h + gap_y) * 2,
                    width=100,
                    height=side_small_h,
                    default_filename="collage_side_3",
                ),
            ],
        ),
    }


def presets_as_dict() -> Dict[str, dict]:
    """Сериализует пресеты для отдачи на фронтенд."""
    return {key: asdict(val) for key, val in build_presets().items()}
