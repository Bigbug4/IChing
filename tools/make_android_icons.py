# -*- coding: utf-8 -*-
"""从原创图标母版导出 Android 各密度启动图标 PNG（stdlib 实现）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_icon  # noqa: E402

RES = ROOT / "android" / "app" / "src" / "main" / "res"
DENSITIES = (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192))


def resample(master: list[tuple[int, int, int, int]], size: int) -> list[tuple[int, int, int, int]]:
    """区域平均重采样，支持任意输出尺寸（源 512×512，预乘 alpha）。"""
    src = make_icon.MASTER
    out: list[tuple[int, int, int, int]] = []
    for y in range(size):
        y0, y1 = y * src / size, (y + 1) * src / size
        for x in range(size):
            x0, x1 = x * src / size, (x + 1) * src / size
            total = weight = 0.0
            sr = sg = sb = sa = 0.0
            for sy in range(int(y0), min(src, int(y1) + 1)):
                wy = min(y1, sy + 1) - max(y0, sy)
                if wy <= 0:
                    continue
                for sx in range(int(x0), min(src, int(x1) + 1)):
                    wx = min(x1, sx + 1) - max(x0, sx)
                    if wx <= 0:
                        continue
                    w = wx * wy
                    r, g, b, a = master[sy * src + sx]
                    sr += r * a * w
                    sg += g * a * w
                    sb += b * a * w
                    sa += a * w
                    weight += w
            if weight == 0 or sa == 0:
                out.append(make_icon.TRANSPARENT)
            else:
                out.append((
                    round(sr / sa),
                    round(sg / sa),
                    round(sb / sa),
                    round(sa / weight),
                ))
            total += weight
    return out


def main() -> None:
    master = make_icon._render_master()
    for density, size in DENSITIES:
        pixels = resample(master, size)
        png = make_icon._png_rgba(size, size, pixels)
        target = RES / f"mipmap-{density}" / "ic_launcher.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(png)
        print(f"[OK] {target.relative_to(ROOT)} ({size}x{size}, {len(png)} bytes)")


if __name__ == "__main__":
    main()
