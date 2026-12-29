# -*- coding: utf-8 -*-
"""原创应用图标生成器（stdlib 实现，无第三方依赖）。

设计：朱砂圆角方印 + 宣纸太极 + 外环八卦爻组，与软件「宣纸/墨色/朱砂」主题一致。
输出多尺寸 PNG-in-ICO（16/24/32/48/64/128/256），可直接用于 PyInstaller 与 Qt QIcon。
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parent.parent
ICO_PATH = ROOT / "src" / "iching" / "ui" / "resources" / "iching.ico"
PREVIEW_PNG = ROOT / "docs" / "screenshots" / "icon_preview.png"

MASTER = 512
SIZES = (16, 24, 32, 48, 64, 128, 256)

VERMILION_TOP = (196, 71, 54)
VERMILION_BOTTOM = (150, 43, 32)
GOLD = (214, 173, 106)
PAPER = (246, 242, 233)
INK = (36, 59, 62)
DARK_INK = (25, 43, 46)
TRANSPARENT = (0, 0, 0, 0)

# 八卦三爻（自内而外：1 实、0 断），与项目二进制映射一致：111 乾、110 兑、101 离…
TRIGRAMS = (
    (1, 1, 1),  # 乾
    (1, 1, 0),  # 兑
    (1, 0, 1),  # 离
    (1, 0, 0),  # 震
    (0, 1, 1),  # 巽
    (0, 1, 0),  # 坎
    (0, 0, 1),  # 艮
    (0, 0, 0),  # 坤
)


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )


def _rounded_square_sdf(x: float, y: float, half: float, radius: float) -> float:
    qx = abs(x) - (half - radius)
    qy = abs(y) - (half - radius)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - radius


def _in_trigram_bar(x: float, y: float, angle: float, radius: float, bar_len: float,
                    bar_thick: float, broken: bool) -> bool:
    """把点投影到以 angle 为中心、radius 为径向距离的切线小爻。"""
    ca, sa = math.cos(angle), math.sin(angle)
    # 径向坐标 u，切向坐标 v
    u = x * ca + y * sa
    v = -x * sa + y * ca
    if abs(u - radius) > bar_thick / 2:
        return False
    if broken:
        gap = bar_len * 0.22
        seg = (bar_len - gap) / 2
        return (gap / 2 <= abs(v) <= gap / 2 + seg)
    return abs(v) <= bar_len / 2


def _master_pixel(x: float, y: float) -> tuple[int, int, int, int]:
    """x, y ∈ [-1, 1]，y 向下为正；返回 RGBA。"""
    # 圆角方印
    d = _rounded_square_sdf(x, y, 0.97, 0.23)
    if d > 0:
        return TRANSPARENT

    grad = (x + y + 2.0) / 4.0
    bg = _mix(VERMILION_TOP, VERMILION_BOTTOM, grad)
    # 内嵌金色细边
    if -0.026 < d < -0.014:
        bg = _mix(bg, GOLD, 0.72)

    r = math.hypot(x, y)
    # 外圈八卦三爻
    if 0.73 < r < 0.93:
        for idx, trigram in enumerate(TRIGRAMS):
            angle = -math.pi / 2 + idx * (math.pi / 4)  # 乾在上
            for k, solid in enumerate(trigram):
                if _in_trigram_bar(x, y, angle, 0.775 + k * 0.052, 0.118, 0.020, not solid):
                    return (*PAPER, 255)

    disc_r = 0.66
    if r > disc_r + 0.022:
        return (*bg, 255)
    if r > disc_r:
        return (*GOLD, 255)
    if r > disc_r - 0.020:
        return (*DARK_INK, 255)

    # 太极：S 形分界（上半右凸、下半左凸）
    taiji_r = disc_r - 0.026
    if r > taiji_r:
        return (*PAPER, 255)

    half = taiji_r / 2
    if y <= 0:
        xb = math.sqrt(max(0.0, half * half - (y + half) ** 2)) if y >= -taiji_r else 0.0
        boundary = -xb  # 下半左凸
    else:
        xb = math.sqrt(max(0.0, half * half - (y - half) ** 2)) if y <= taiji_r else 0.0
        boundary = xb   # 上半右凸
    is_ink = x < boundary

    # 鱼眼
    eye_r = taiji_r * 0.145
    if math.hypot(x, y - half) <= eye_r:
        is_ink = False
    elif math.hypot(x, y + half) <= eye_r:
        is_ink = True

    return (*(INK if is_ink else PAPER), 255)


def _render_master() -> list[tuple[int, int, int, int]]:
    pixels: list[tuple[int, int, int, int]] = []
    for row in range(MASTER):
        y = (row + 0.5) / MASTER * 2 - 1
        for col in range(MASTER):
            x = (col + 0.5) / MASTER * 2 - 1
            pixels.append(_master_pixel(x, y))
    return pixels


def _downsample(master: Sequence[tuple[int, int, int, int]], size: int) -> list[tuple[int, int, int, int]]:
    """盒式滤波降采样，保留边缘平滑与半透明角。"""
    scale = MASTER // size
    out: list[tuple[int, int, int, int]] = []
    for y in range(size):
        y0 = y * scale
        for x in range(size):
            x0 = x * scale
            sr = sg = sb = sa = 0
            for dy in range(scale):
                base = (y0 + dy) * MASTER + x0
                for dx in range(scale):
                    r, g, b, a = master[base + dx]
                    # 预乘 alpha 避免透明黑边
                    sr += r * a
                    sg += g * a
                    sb += b * a
                    sa += a
            count = scale * scale
            if sa == 0:
                out.append(TRANSPARENT)
            else:
                out.append((sr // sa, sg // sa, sb // sa, sa // count))
    return out


def _png_rgba(width: int, height: int, pixels: Sequence[tuple[int, int, int, int]]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter None
        for x in range(width):
            raw.extend(pixels[y * width + x])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def _store_rgb_png(master: Sequence[tuple[int, int, int, int]]) -> bytes:
    """生成应用商店要求的不透明直角 512×512 RGB PNG。

    图案与安装包图标同源，仅把圆角印章外的透明角补齐为同一朱砂渐变底色，
    因此既与安装包一致，又满足「直角、不得切圆角、不可透明底」的上架规范。
    """
    raw = bytearray()
    for row in range(MASTER):
        y = (row + 0.5) / MASTER * 2 - 1
        raw.append(0)  # filter None
        for col in range(MASTER):
            x = (col + 0.5) / MASTER * 2 - 1
            r, g, b, a = master[row * MASTER + col]
            grad = (x + y + 2.0) / 4.0
            bg = _mix(VERMILION_TOP, VERMILION_BOTTOM, grad)
            if a == 0:
                raw.extend(bg)
            elif a == 255:
                raw.extend((r, g, b))
            else:
                t = a / 255.0
                raw.extend((
                    round(r * t + bg[0] * (1 - t)),
                    round(g * t + bg[1] * (1 - t)),
                    round(b * t + bg[2] * (1 - t)),
                ))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", MASTER, MASTER, 8, 2, 0, 0, 0)  # 8-bit RGB, 无 alpha
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def _build_ico(entries: Sequence[tuple[int, bytes]]) -> bytes:
    count = len(entries)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    dir_entries = bytearray()
    blobs = bytearray()
    for size, png in entries:
        dim = 0 if size == 256 else size
        dir_entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset))
        blobs.extend(png)
        offset += len(png)
    return header + bytes(dir_entries) + bytes(blobs)


def generate(ico_path: Path = ICO_PATH, preview_path: Path | None = PREVIEW_PNG,
             store_png: Path | None = None) -> Path:
    master = _render_master()
    entries: list[tuple[int, bytes]] = []
    for size in SIZES:
        rgba = _downsample(master, size)
        entries.append((size, _png_rgba(size, size, rgba)))
        if size == 256 and preview_path is not None:
            preview_path.parent.mkdir(parents=True, exist_ok=True)
            preview_path.write_bytes(entries[-1][1])
    ico_path.parent.mkdir(parents=True, exist_ok=True)
    ico_path.write_bytes(_build_ico(entries))
    if store_png is not None:
        store_png.parent.mkdir(parents=True, exist_ok=True)
        store_png.write_bytes(_store_rgb_png(master))
    return ico_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="生成原创应用图标（ICO 与商店 512 PNG）")
    parser.add_argument("--store-png", type=Path, default=None, help="额外输出 512×512 不透明直角 PNG 的路径")
    args = parser.parse_args()
    out = generate(store_png=args.store_png)
    print(f"[OK] 生成图标: {out} ({out.stat().st_size} bytes)")
    if args.store_png:
        print(f"[OK] 商店图标: {args.store_png} ({args.store_png.stat().st_size} bytes)")
