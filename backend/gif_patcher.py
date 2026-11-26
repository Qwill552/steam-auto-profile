"""Автоматический Hex-патч GIF для обхода ограничений высоты/формата в Steam."""

from pathlib import Path


def patch_gif_trailer(file_path: Path) -> bool:
    """Заменяет финальный байт GIF Trailer (0x3B) на 0x21 (как в hexed.it из гайда).

    Возвращает True, если патч применён или байт уже равен 0x21.
    """
    data = bytearray(file_path.read_bytes())
    if len(data) < 14 or data[:3] != b"GIF":
        return False

    # Ищем последний непустой байт (на случай завершающих нулей)
    idx = len(data) - 1
    while idx > 13 and data[idx] == 0x00:
        idx -= 1

    if data[idx] == 0x3B:
        data[idx] = 0x21
        file_path.write_bytes(data)
        return True
    return data[idx] == 0x21
