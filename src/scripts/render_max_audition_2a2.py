#!/usr/bin/env python3
"""VESPERA Iteration 2A2 — extra exaggerated/max audition set (data/iter_2a2/audition_max/).

Renders the same 3 representative G1/G2 tracks as the main 2A2 audition through
deliberately extreme parameter snapshots ("everything to the max") so the
customer can hear the exaggerated character of WARMTH / CHAMBER / feedback.
Files are loudness-normalized to -20 dBFS RMS with a -1 dBFS peak ceiling,
48 kHz float32 stereo, 16 s usable excerpts.

user/ is strictly read-only; outputs go to gitignored data/iter_2a2/audition_max/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import proto_warmth_chamber_2a as proto  # noqa: E402

MY_DI_DIR = ROOT / "user/gtr_audio/my_di"
AUD_DIR = ROOT / "data/iter_2a2/audition_max"
SR = 48000

TRACKS = [
    ("G1_20_rach", "G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav"),
    ("G2_18_legnani_fp_bridge", "G2_TT-Custom_Legnani_Kapris-op20-7_akkordy-forte-i-piano_bridzh.wav"),
    ("G2_tsvetok_melody", "G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav"),
]

MAX_PRESETS: dict[str, dict[str, Any]] = {
    "MAX_Warmth_Triode": {
        "CORE_WARMTH": 100.0, "CORE_CHAMBER": 0.0, "CORE_VOICING": "PIANO",
        "ADV_HAMMER_ATTACK": 100.0, "ADV_TRIODE_BIAS": 100.0, "ADV_OPTO_SUSTAIN": 100.0,
        "ADV_FEEDBACK_BLOOM": 0.0, "ADV_SOUNDBOARD_WIDTH": 0.0,
    },
    "MAX_Chamber_PIANO": {
        "CORE_WARMTH": 100.0, "CORE_CHAMBER": 100.0, "CORE_VOICING": "PIANO",
        "ADV_HAMMER_ATTACK": 100.0, "ADV_TRIODE_BIAS": 100.0, "ADV_OPTO_SUSTAIN": 100.0,
        "ADV_BODY_SIZE": 1.25, "ADV_BODY_DAMPING": 0.0, "ADV_FHOLE_AIR": 100.0,
        "ADV_FEEDBACK_BLOOM": 100.0, "ADV_SOUNDBOARD_WIDTH": 100.0,
        "ADV_SUB_ANCHOR_HZ": 60.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "MAX_Chamber_CELLO": {
        "CORE_WARMTH": 100.0, "CORE_CHAMBER": 100.0, "CORE_VOICING": "CELLO",
        "ADV_HAMMER_ATTACK": 100.0, "ADV_TRIODE_BIAS": 100.0, "ADV_OPTO_SUSTAIN": 100.0,
        "ADV_BODY_SIZE": 1.25, "ADV_BODY_DAMPING": 0.0, "ADV_FHOLE_AIR": 100.0,
        "ADV_FEEDBACK_BLOOM": 100.0, "ADV_SOUNDBOARD_WIDTH": 100.0,
        "ADV_SUB_ANCHOR_HZ": 60.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "MAX_Chamber_ORGAN": {
        "CORE_WARMTH": 100.0, "CORE_CHAMBER": 100.0, "CORE_VOICING": "ORGAN",
        "ADV_HAMMER_ATTACK": 100.0, "ADV_TRIODE_BIAS": 100.0, "ADV_OPTO_SUSTAIN": 100.0,
        "ADV_BODY_SIZE": 1.25, "ADV_BODY_DAMPING": 0.0, "ADV_FHOLE_AIR": 100.0,
        "ADV_FEEDBACK_BLOOM": 100.0, "ADV_SOUNDBOARD_WIDTH": 100.0,
        "ADV_SUB_ANCHOR_HZ": 60.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "MAX_Feedback_Bloom": {
        "CORE_WARMTH": 100.0, "CORE_CHAMBER": 100.0, "CORE_VOICING": "CELLO",
        "ADV_HAMMER_ATTACK": 100.0, "ADV_TRIODE_BIAS": 100.0, "ADV_OPTO_SUSTAIN": 100.0,
        "ADV_BODY_SIZE": 1.00, "ADV_BODY_DAMPING": 0.0, "ADV_FHOLE_AIR": 100.0,
        "ADV_FEEDBACK_BLOOM": 100.0, "ADV_SOUNDBOARD_WIDTH": 100.0,
        "ADV_SUB_ANCHOR_HZ": 60.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
}


def db(v: float) -> float:
    return float(20.0 * np.log10(max(abs(v), 1e-30)))


def load_my_di(name: str, max_s: float = 16.0, peak_dbfs: float = -6.0) -> tuple[np.ndarray, int]:
    data, sr = sf.read(str(MY_DI_DIR / name), always_2d=True, dtype="float64")
    amp = np.max(np.abs(data), axis=1)
    idx = np.where(amp > 10.0 ** (-60.0 / 20.0))[0]
    t0 = max(0.0, idx[0] / sr - 0.2) if len(idx) else 0.0
    t1 = min(len(data) / sr, idx[-1] / sr + 0.8) if len(idx) else len(data) / sr
    dur = min(max_s, t1 - t0)
    tc = 0.5 * (t0 + t1)
    a = max(0.0, min(tc - dur / 2.0, t1 - dur))
    seg = data[int(round(a * sr)):int(round((a + dur) * sr))]
    if seg.shape[1] == 1:
        seg = np.repeat(seg, 2, axis=1)
    seg = seg[:, :2]
    pk = float(np.max(np.abs(seg)))
    if pk > 0.0:
        seg = seg * (10.0 ** (peak_dbfs / 20.0) / pk)
    return seg, int(sr)


def normalize_audition(x: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    arr = np.asarray(x, dtype=np.float64)
    rms = float(np.sqrt(np.mean(arr * arr)))
    peak = float(np.max(np.abs(arr)))
    target_rms = 10.0 ** (-20.0 / 20.0)
    peak_lim = 10.0 ** (-1.0 / 20.0)
    scale = min(target_rms / max(rms, 1e-12), peak_lim / max(peak, 1e-12))
    out = (arr * scale).astype(np.float32)
    return out, {
        "rms_dbfs": round(db(float(np.sqrt(np.mean(out.astype(np.float64) ** 2)))), 3),
        "peak_dbfs": round(db(float(np.max(np.abs(out)))), 3),
        "frames": int(len(out)),
    }


def main() -> int:
    AUD_DIR.mkdir(parents=True, exist_ok=True)
    for old in AUD_DIR.glob("*.wav"):
        old.unlink()
    manifest: dict[str, Any] = {}
    pre_peaks: dict[str, float] = {}
    for clip_key, fname_src in TRACKS:
        xin, sr_in = load_my_di(fname_src)
        for pname, overrides in MAX_PRESETS.items():
            snap = proto.snapshot(**overrides)
            y, dbg = proto.process(xin, sr_in, snap, return_debug=True)
            pre_peaks[f"{clip_key}_{pname}"] = round(db(float(np.max(np.abs(dbg["pre_limiter"])))), 3)
            y_norm, meta = normalize_audition(y)
            out_name = f"{clip_key}_{pname}.wav"
            sf.write(str(AUD_DIR / out_name), y_norm, sr_in, subtype="FLOAT")
            manifest[out_name] = {"clip": clip_key, "preset": pname,
                                  "source_file": fname_src, **meta}
    meta_path = AUD_DIR / "max_audition_manifest.json"
    meta_path.write_text(json.dumps({"dir": "data/iter_2a2/audition_max",
                                     "count": len(manifest),
                                     "pre_limiter_peak_dbfs": pre_peaks,
                                     "files": manifest}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"dir": str(AUD_DIR), "count": len(manifest),
                      "max_pre_limiter_peak_dbfs": max(pre_peaks.values())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
