# -*- coding: utf-8 -*-
"""生成原创起卦音效资产（纯 stdlib，无第三方素材与版权依赖）。

输出 16-bit PCM / 22050 Hz / 单声道 WAV，同时写入桌面资源目录与 Android assets，
保证两端共用同一套波形与时间轴事件表。可重复运行，结果确定性一致。
"""

from __future__ import annotations

import math
import shutil
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = ROOT / "src" / "iching" / "ui" / "resources" / "audio"
ANDROID_DIR = ROOT / "android" / "app" / "src" / "main" / "assets" / "audio"

SAMPLE_RATE = 22050
PEAK = 0.45  # 留出系统音量余量，避免与语音播报叠加时削波


def _tone(partials: list[tuple[float, float, float]], duration: float,
          attack: float = 0.004, noise: float = 0.0) -> list[float]:
    """按 (频率, 振幅, 衰减系数) 合成谐波叠加波形。"""
    count = int(SAMPLE_RATE * duration)
    samples: list[float] = []
    seed = 20261229
    for i in range(count):
        t = i / SAMPLE_RATE
        env = min(1.0, t / attack) if attack > 0 else 1.0
        value = 0.0
        for freq, amp, decay in partials:
            value += amp * math.exp(-decay * t) * math.sin(2.0 * math.pi * freq * t)
        if noise > 0:
            # 确定性伪随机噪声（铜钱碰撞的瞬态质感）
            seed = (1103515245 * seed + 12345) & 0x7FFFFFFF
            n = (seed / 0x7FFFFFFF) * 2.0 - 1.0
            value += noise * n * math.exp(-45.0 * t)
        samples.append(value * env)
    return samples


def _normalize(samples: list[float], peak: float = PEAK) -> list[float]:
    top = max((abs(x) for x in samples), default=1.0) or 1.0
    scale = peak / top
    return [max(-1.0, min(1.0, x * scale)) for x in samples]


def _write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = b"".join(struct.pack("<h", int(x * 32767)) for x in _normalize(samples))
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(SAMPLE_RATE)
        fh.writeframes(frames)


def build() -> dict[str, int]:
    """生成全部音效并返回 {文件名: 字节数}。"""
    sounds: dict[str, list[float]] = {
        # 起势：温润玉磬，缓慢起音、柔和余韵
        "intro.wav": _tone([(392.0, 1.0, 6.0), (588.0, 0.42, 8.0), (784.0, 0.18, 11.0)], 0.42, 0.012),
        # 铜钱抛掷：短促金属清响（两种音高交替，避免机械重复）
        "coin_a.wav": _tone(
            [(2180.0, 1.0, 34.0), (3310.0, 0.55, 42.0), (4720.0, 0.22, 55.0)],
            0.14, 0.001, noise=0.28,
        ),
        "coin_b.wav": _tone(
            [(2420.0, 1.0, 36.0), (3660.0, 0.50, 44.0), (5180.0, 0.20, 58.0)],
            0.14, 0.001, noise=0.25,
        ),
        # 静爻落定：素弦低吟
        "line_static.wav": _tone([(440.0, 1.0, 12.0), (880.0, 0.30, 18.0)], 0.28, 0.004),
        # 动爻落定：朱砂亮音，带轻微泛音颤动
        "line_moving.wav": _tone(
            [(523.25, 1.0, 10.0), (784.0, 0.45, 13.0), (1046.5, 0.22, 16.0)],
            0.34, 0.003,
        ),
        # 六爻成卦：沉稳钟磬收束
        "complete.wav": _tone(
            [(196.0, 1.0, 3.2), (294.0, 0.55, 4.0), (392.0, 0.36, 5.2), (588.0, 0.15, 7.0)],
            0.95, 0.008,
        ),
    }
    sizes: dict[str, int] = {}
    for name, samples in sounds.items():
        desktop_path = DESKTOP_DIR / name
        _write_wav(desktop_path, samples)
        android_path = ANDROID_DIR / name
        android_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(desktop_path, android_path)
        sizes[name] = desktop_path.stat().st_size
    return sizes


if __name__ == "__main__":
    result = build()
    for key, size in result.items():
        print(f"{key:18s} {size:7d} bytes")
    print("total:", sum(result.values()), "bytes")
