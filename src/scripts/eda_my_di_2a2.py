#!/usr/bin/env python3
"""VESPERA Iteration 2A2 — read-only EDA of user/gtr_audio/my_di/ (20 WAV).

Measures L/R structure, useful audio bounds (files are padded with silence to
56 s), clipping, band energy, and the baseline perceptual profile
(Peak/RMS, 180-400 Hz, Centroid, Sharpness, Roughness, T1/T2/T3).

Output: docs/iterations/iter_2a2/plots/my_di_eda.json
user/ is strictly read-only; all trimming/filtering is done in memory.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import vespera_eval as ve  # noqa: E402

MY_DI_DIR = ROOT / "user/gtr_audio/my_di"
OUT_PATH = ROOT / "docs/iterations/iter_2a2/plots/my_di_eda.json"
ACTIVE_DB = -60.0          # first/last sample above this level
PRE_PAD_S = 0.20
POST_PAD_S = 0.80


def db(x: float) -> float:
    return float(20.0 * math.log10(max(abs(float(x)), 1e-30)))


def useful_bounds(data: np.ndarray, sr: int, active_db: float = ACTIVE_DB) -> tuple[float, float]:
    amp = np.max(np.abs(data), axis=1)
    idx = np.where(amp > 10.0 ** (active_db / 20.0))[0]
    if len(idx) == 0:
        return 0.0, 0.0
    t0 = max(0.0, idx[0] / sr - PRE_PAD_S)
    t1 = min(len(data) / sr, idx[-1] / sr + POST_PAD_S)
    return round(t0, 3), round(t1, 3)


def band_fraction(x: np.ndarray, sr: int, lo: float, hi: float) -> float:
    f, p = signal.welch(x, fs=sr, nperseg=min(8192, len(x)), noverlap=min(4096, len(x) // 2))
    tot = float(np.sum(p)) + 1e-30
    m = (f >= lo) & (f <= hi)
    return float(np.sum(p[m]) / tot)


def analyze_file(path: Path) -> dict[str, Any]:
    data, sr = sf.read(str(path), always_2d=True, dtype="float64")
    t0, t1 = useful_bounds(data, sr)
    seg = data[int(round(t0 * sr)):int(round(t1 * sr))]
    mono = 0.5 * (seg[:, 0] + seg[:, 1])
    all_amp = np.abs(data)
    clip_samples = int(np.sum(all_amp >= 0.999))
    peak = float(np.max(all_amp))
    corr = float(np.corrcoef(data[:, 0], data[:, 1])[0, 1]) if data.shape[1] >= 2 else 1.0
    prof = ve.evaluate_signal(seg, sr)
    f0 = float(prof["tristimulus"]["f0_hz"])
    f_frac = band_fraction(mono, sr, 180.0, 400.0)
    stats = prof["stats"]
    return {
        "file": path.name,
        "guitar": "G1" if path.name.startswith("G1_") else ("G2" if path.name.startswith("G2_") else "?"),
        "sr": int(sr),
        "channels": int(data.shape[1]),
        "subtype": sf.info(str(path)).subtype,
        "duration_total_s": round(len(data) / sr, 3),
        "lr_correlation": round(corr, 6),
        "mono_structure": "dual_mono" if corr > 0.9999 else "near_mono_stereo",
        "peak_dbfs": round(db(peak), 3),
        "clip_samples_ge_0p999": clip_samples,
        "clipping": bool(clip_samples > 0 or peak >= 10.0 ** (-0.1 / 20.0)),
        "useful_bounds_s": [t0, t1],
        "useful_duration_s": round(t1 - t0, 3),
        "rms_dbfs_useful": round(db(float(np.sqrt(np.mean(seg * seg)))), 3),
        "crest_db_useful": round(db(peak) - db(float(np.sqrt(np.mean(seg * seg)))), 3),
        "band_180_400_fraction": round(f_frac, 4),
        "spectral_centroid_hz": round(float(prof["spectral_centroid_hz"]), 2),
        "sharpness_acum": round(float(prof["sharpness_acum"]), 4),
        "roughness_asper": round(float(prof["roughness_asper"]), 4),
        "fluctuation_vacil": round(float(prof["fluctuation_vacil"]), 4),
        "f0_hz": round(f0, 2),
        "T1": round(float(prof["tristimulus"]["T1"]), 4),
        "T2": round(float(prof["tristimulus"]["T2"]), 4),
        "T3": round(float(prof["tristimulus"]["T3"]), 4),
        "audio_stats": {
            "mean": stats.get("mean"),
            "rms": stats.get("rms"),
            "peak": stats.get("peak"),
        },
    }


def main() -> int:
    t_start = time.time()
    files = sorted(MY_DI_DIR.glob("*.wav"))
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    profiles = [analyze_file(p) for p in files]
    summaries = {
        "count": len(profiles),
        "g1_count": sum(1 for p in profiles if p["guitar"] == "G1"),
        "g2_count": sum(1 for p in profiles if p["guitar"] == "G2"),
        "clipping_files": [p["file"] for p in profiles if p["clipping"]],
        "all_48khz_24bit": all(p["sr"] == 48000 and p["subtype"] == "PCM_24" for p in profiles),
        "mono_structure_counts": {
            "dual_mono": sum(1 for p in profiles if p["mono_structure"] == "dual_mono"),
            "near_mono_stereo": sum(1 for p in profiles if p["mono_structure"] == "near_mono_stereo"),
        },
        "useful_duration_s_range": [
            min(p["useful_duration_s"] for p in profiles),
            max(p["useful_duration_s"] for p in profiles),
        ],
    }
    out = {
        "iteration": "2A2",
        "source_dir": "user/gtr_audio/my_di",
        "read_only": True,
        "trim_rule": {
            "active_threshold_dbfs": ACTIVE_DB,
            "pre_pad_s": PRE_PAD_S,
            "post_pad_s": POST_PAD_S,
        },
        "elapsed_s": round(time.time() - t_start, 2),
        "summary": summaries,
        "files": profiles,
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT_PATH), "summary": summaries}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
