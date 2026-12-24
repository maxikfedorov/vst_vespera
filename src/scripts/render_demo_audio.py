#!/usr/bin/env python3
"""VESPERA Iteration 6 — loudness-matched A/B demo WAVs into dist/demo_audio/.

Reads user/gtr_audio/my_di/* read-only, renders 4 presets through the release
vespera_cli, and writes 24-bit 48 kHz WAVs matched by ITU-R BS.1770 integrated
loudness (target -20 LUFS, peak ceiling -1 dBFS).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "build_linux" / "vespera_cli"
MY_DI = ROOT / "user" / "gtr_audio" / "my_di"
OUT_DIR = ROOT / "dist" / "demo_audio"
TMP = ROOT / ".temp" / "iter_6" / "demo"
TRACK = MY_DI / "G2_TT-Custom_Rakhmaninov_Prelyudiya-Cis-moll_pervye-4-takta-agitato_korotkaya-fraza-4-trioli.wav"
PRESETS = [
    ("02_rachmaninoff_concert_grand.wav", "P1", "Rachmaninoff Concert Grand"),
    ("03_solo_cello_cantilena.wav", "P3", "Solo Cello Cantilena"),
    ("04_cathedral_principal.wav", "P8", "Cathedral Principal 8'+4'"),
    ("05_crystal_halo.wav", "P12", "Crystal Halo (No Shimmer)"),
]
DURATION_S = 12.0
TARGET_LUFS = -20.0
PEAK_CEIL_DBFS = -1.0


def integrated_lufs(x: np.ndarray, sr: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1.0, -1.69065929318241, 0.73248077421585]
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, -1.99004745483398, 0.99007225036621]
    y = signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=0), axis=0)
    block = int(round(0.4 * sr))
    hop = int(round(0.1 * sr))
    if len(y) < block:
        ms = float(np.mean(y ** 2))
        return -0.691 + 10.0 * np.log10(max(ms * y.shape[1], 1e-30))
    powers = []
    for start in range(0, len(y) - block + 1, hop):
        seg = y[start:start + block]
        powers.append(float(np.sum(np.mean(seg ** 2, axis=0))))
    powers = np.asarray(powers)
    abs_gate = -70.0
    loud = -0.691 + 10.0 * np.log10(np.maximum(powers, 1e-30))
    keep = loud > abs_gate
    if not np.any(keep):
        return -1000.0
    rel = -0.691 + 10.0 * np.log10(np.mean(powers[keep])) - 10.0
    keep &= loud > rel
    if not np.any(keep):
        return -1000.0
    return float(-0.691 + 10.0 * np.log10(np.mean(powers[keep])))


def pick_excerpt(sr: int) -> tuple[np.ndarray, float]:
    data, fsr = sf.read(str(TRACK), always_2d=True, dtype="float64")
    if fsr != sr:
        g = np.gcd(int(fsr), sr)
        data = signal.resample_poly(data, sr // g, int(fsr) // g, axis=0)
    data = data[:, :2]
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    amp = np.max(np.abs(data), axis=1)
    idx = np.where(amp > 10.0 ** (-60.0 / 20.0))[0]
    t0 = idx[0] / sr if len(idx) else 0.0
    t1 = idx[-1] / sr if len(idx) else len(data) / sr
    dur = min(DURATION_S, max(1.0, t1 - t0))
    tc = 0.5 * (t0 + t1)
    a = max(t0, min(tc - dur / 2.0, t1 - dur))
    seg = data[int(round(a * sr)):int(round((a + dur) * sr))]
    peak = float(np.max(np.abs(seg))) or 1.0
    seg = seg * (10.0 ** (-6.0 / 20.0) / peak)
    return seg, round(a, 3)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    sr = 48000
    dry, start_s = pick_excerpt(sr)
    dry_path = TMP / "dry_in.wav"
    sf.write(str(dry_path), dry.astype(np.float32), sr, subtype="FLOAT")

    renders: list[tuple[str, str, np.ndarray]] = [("01_dry.wav", "Dry DI", dry)]
    for out_name, preset, label in PRESETS:
        raw_path = TMP / f"{out_name}.raw.wav"
        p = subprocess.run(
            [str(CLI), "--in", str(dry_path), "--out", str(raw_path), "--preset", preset],
            capture_output=True, text=True, check=True,
        )
        info = json.loads(p.stdout.strip().splitlines()[-1])
        if info.get("non_finite", 0) != 0:
            raise SystemExit(f"non-finite output for {label}")
        y, fsr = sf.read(str(raw_path), always_2d=True, dtype="float64")
        if fsr != sr or y.shape[1] < 2:
            raise SystemExit(f"unexpected render format for {label}")
        renders.append((out_name, label, y[:, :2]))

    peak_ceiling = 10.0 ** (PEAK_CEIL_DBFS / 20.0)
    entries = []
    for out_name, label, y in renders:
        lufs_in = integrated_lufs(y, sr)
        gain = 10.0 ** ((TARGET_LUFS - lufs_in) / 20.0)
        y2 = y * gain
        peak = float(np.max(np.abs(y2)))
        limited = False
        if peak > peak_ceiling:
            y2 *= peak_ceiling / peak
            limited = True
        out_path = OUT_DIR / out_name
        sf.write(str(out_path), y2.astype(np.float64), sr, subtype="PCM_24")
        lufs_out = integrated_lufs(y2, sr)
        rms = float(np.sqrt(np.mean(y2 ** 2)))
        entries.append({
            "file": out_name, "label": label, "preset": next(
                (pr for n, pr, _ in PRESETS if n == out_name), "dry"),
            "duration_s": round(len(y2) / sr, 3), "sample_rate": sr, "bit_depth": 24,
            "lufs_measured": round(lufs_out, 3),
            "gain_db_applied": round(20.0 * np.log10(gain), 3),
            "peak_dbfs": round(20.0 * np.log10(max(peak if not limited else peak_ceiling, 1e-30)), 3),
            "rms_dbfs": round(20.0 * np.log10(max(rms, 1e-30)), 3),
            "peak_limited": limited, "bytes": out_path.stat().st_size,
        })
    summary = {
        "source": str(TRACK.relative_to(ROOT)),
        "excerpt_start_s": start_s, "target_lufs": TARGET_LUFS,
        "peak_ceiling_dbfs": PEAK_CEIL_DBFS, "files": entries,
        "max_lufs_spread_db": round(
            max(e["lufs_measured"] for e in entries) - min(e["lufs_measured"] for e in entries), 3),
    }
    (OUT_DIR / "demo_manifest.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
