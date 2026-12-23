#!/usr/bin/env python3
"""Iteration 3A validation: VesperaHarmNet + ML Harmony Brain + STRINGS prototype.

All checks are numerical (Pillow/numpy/scipy/soundfile); vision is never used.
Odin2_DP_notes_036-100 is a strictly held-out OOD benchmark (never trained on).
Outputs:
  docs/iterations/iter_3a/plots/validation_iter_3a.json
  docs/iterations/iter_3a/plots/*.png (scientific plots, built numerically)
  data/iter_3a/audition/*.wav (gitignored 15 audition files)
  data/iter_3a/audition/audition_manifest.json

Run:
  .venv/bin/python src/scripts/validate_iter_3a.py
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
import torch
from scipy import signal

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import proto_strings_ml_3a as P
import train_harmnet_3a as T
try:
    import vespera_eval as VE
except Exception:
    VE = None

ROOT = Path(__file__).resolve().parents[2]
ITER = ROOT / "docs" / "iterations" / "iter_3a"
PLOTS = ITER / "plots"
PLOTS.mkdir(parents=True, exist_ok=True)
DATA = ROOT / "data" / "iter_3a"
DATA.mkdir(parents=True, exist_ok=True)
TMP = DATA / "tmp"
TMP.mkdir(parents=True, exist_ok=True)
AUD = DATA / "audition"
AUD.mkdir(parents=True, exist_ok=True)
HEADER = ITER / "vespera_harmnet_weights_3a.h"
CLI = ROOT / "build_linux" / "vespera_cli"
TEST_IN = ROOT / "data" / "test_inputs"
MY_DI = ROOT / "user" / "gtr_audio" / "my_di"
ODIN = ROOT / "user" / "gtr_audio" / "Odin2_DP_notes_036-100"
SR = 48000


def db(x: float) -> float:
    return 20.0 * math.log10(max(float(x), 1e-15))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_wav(path: Path, max_s: float | None = None) -> tuple[np.ndarray, int]:
    x, sr = sf.read(str(path), dtype="float64", always_2d=True)
    if max_s is not None:
        x = x[: int(max_s * sr)]
    return x, int(sr)


def write_temp(x: np.ndarray, sr: int, tag: str) -> Path:
    p = TMP / f"{tag}_in.wav"
    sf.write(str(p), np.asarray(x, dtype=np.float32), sr, subtype="FLOAT", format="WAV")
    return p


def cli_process(x: np.ndarray, sr: int, params: dict[str, Any], tag: str,
                preset: str | None = None) -> tuple[np.ndarray, dict[str, Any]]:
    xin = np.asarray(x, dtype=np.float64)
    if xin.ndim == 1:
        xin = np.stack([xin, xin], axis=1)
    pin = write_temp(xin, sr, tag)
    pout = TMP / f"{tag}_out.wav"
    cmd: list[Any] = [str(CLI), "--in", str(pin), "--out", str(pout)]
    if preset:
        cmd += ["--preset", preset]
    for k, v in params.items():
        cmd += ["--param", f"{k}={v}"]
    cp = subprocess.run(cmd, capture_output=True, text=True, check=True)
    try:
        meta = json.loads(cp.stdout.strip().splitlines()[-1])
    except Exception:
        meta = {"raw_stdout": cp.stdout[-400:]}
    y, osr = sf.read(str(pout), dtype="float64", always_2d=True)
    if osr != sr:
        raise RuntimeError(f"CLI sample rate mismatch {osr} != {sr}")
    return y, meta


def normalize_audition(y: np.ndarray, sr: int, rms_target_db: float = -18.0,
                       peak_ceiling_db: float = -1.0) -> tuple[np.ndarray, dict[str, float]]:
    y = np.asarray(y, dtype=np.float64)
    if y.ndim == 1:
        y = np.stack([y, y], axis=1)
    y = y - y.mean(axis=0, keepdims=True)
    target_rms = 10.0 ** (rms_target_db / 20.0)
    ceil = 10.0 ** (peak_ceiling_db / 20.0)
    rms = float(np.sqrt(np.mean(y * y) + 1e-20))
    y = y * (target_rms / rms)
    # Iterative gentle tanh ceiling + RMS restore (converges to RMS target and peak <= ceiling)
    for _ in range(60):
        pk = float(np.max(np.abs(y)))
        if pk <= ceil:
            break
        # mild waveshaping: compress peaks smoothly without hard clipping
        y = ceil * np.tanh(y / ceil * 0.85) / 0.85
        rms = float(np.sqrt(np.mean(y * y) + 1e-20))
        y = y * (target_rms / rms)
    pk = float(np.max(np.abs(y)))
    if pk > ceil:
        y *= ceil / pk
        rms = float(np.sqrt(np.mean(y * y) + 1e-20))
        y *= target_rms / max(rms, 1e-12)
        pk = float(np.max(np.abs(y)))
        if pk > ceil:
            y *= ceil / pk
    rms = float(np.sqrt(np.mean(y * y) + 1e-20))
    return y.astype(np.float32), {
        "rms_dbfs": round(db(rms), 3),
        "peak_dbfs": round(db(float(np.max(np.abs(y)))), 3),
    }


# --------------------------------------------------------------------------- #
# 1. Weights / parity
# --------------------------------------------------------------------------- #
def gate_weights() -> tuple[dict[str, Any], np.ndarray]:
    if not HEADER.exists():
        return {"status": "FAIL", "detail": {"error": f"missing {HEADER}"}}, np.zeros(0, np.float32)
    flat = P.parse_weights_header(HEADER)
    size = HEADER.stat().st_size
    detail = {
        "header": str(HEADER.relative_to(ROOT)),
        "header_bytes": size,
        "under_60kb": size < 60 * 1024,
        "num_params": int(flat.size),
        "expected_params": P.HARPNET_NUM_PARAMS,
        "raw_weight_bytes": int(flat.size * 4),
        "header_sha256": sha256_file(HEADER),
        "val_chord_change_threshold": None,
    }
    # parse metadata comments for thresholds
    txt = HEADER.read_text(encoding="utf-8")
    m = re.search(r"//\s*chroma_eval_threshold:\s*([0-9.]+)", txt)
    if m:
        detail["chroma_eval_threshold"] = float(m.group(1))
    m2 = re.search(r"//\s*chord_change_threshold:\s*([0-9.]+)", txt)
    if m2:
        detail["val_chord_change_threshold"] = float(m2.group(1))
    ok = (size < 60 * 1024) and (flat.size == P.HARPNET_NUM_PARAMS)
    return {"status": "PASS" if ok else "FAIL", "detail": detail}, flat


def gate_parity(flat: np.ndarray) -> dict[str, Any]:
    torch.manual_seed(7)
    model = T.HarmNetTorch()
    model.load_flat_params(flat)
    model.eval()
    rng = np.random.Generator(np.random.PCG64(0x3A))
    feats = (rng.random((4, 96, 50)).astype(np.float32) * 0.5).astype(np.float32)
    with torch.no_grad():
        tl = model(torch.from_numpy(feats)).numpy()
    net = P.HarmNetNumpy(flat=flat)
    nl = net.forward(feats)
    diff = float(np.max(np.abs(tl - nl)))
    ok = diff < 1e-4 and int(flat.size) == P.HARPNET_NUM_PARAMS
    return {"status": "PASS" if ok else "FAIL",
            "detail": {"max_abs_diff": diff, "tolerance": 1e-4,
                       "test_shape": list(feats.shape),
                       "finite": bool(np.isfinite(nl).all())}}


# --------------------------------------------------------------------------- #
# 2. Odin II OOD benchmark (strictly held-out, never trained on)
# --------------------------------------------------------------------------- #
def estimate_f0_harmonic_sum(x: np.ndarray, sr: int, fmin: float = 25.0, fmax: float = 600.0) -> float:
    x = x - x.mean()
    n = len(x)
    w = np.hanning(n)
    X = np.abs(np.fft.rfft(x * w, n=2 ** 19))
    f = np.fft.rfftfreq(2 ** 19, 1.0 / sr)
    best_s, best_f = -1.0, 0.0
    for f0 in np.arange(fmin, fmax, 0.5):
        s = 0.0
        for h in range(1, 9):
            fh = f0 * h
            if fh > sr * 0.45:
                break
            i = int(np.searchsorted(f, fh))
            lo, hi = max(0, i - 3), min(len(X), i + 4)
            s += float(X[lo:hi].max()) / (h ** 0.3)
        if s > best_s:
            best_s, best_f = s, float(f0)
    return best_f


_ODIN_CACHE: dict[int, np.ndarray] = {}


def load_odin_actual_midi(actual_midi: int, max_s: float = 1.3) -> np.ndarray:
    """Odin files are named 12 semitones above their actual pitch (verified by FFT)."""
    if actual_midi in _ODIN_CACHE:
        return _ODIN_CACHE[actual_midi]
    file_idx = actual_midi + 12  # 036..100 files -> actual MIDI 24..88
    matches = sorted(ODIN.glob(f"{file_idx:03d}_*_DP1.wav"))
    if not matches:
        raise FileNotFoundError(f"Odin sample for actual MIDI {actual_midi} (file {file_idx}) not found")
    x, sr = sf.read(str(matches[0]), dtype="float64", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g)
    n_out = int(max_s * SR)
    y = np.zeros(n_out)
    L = min(len(x), n_out)
    y[:L] = x[:L]
    y = y - y.mean()
    pk = float(np.max(np.abs(y[: int(0.8 * SR)]))) + 1e-12
    y = y / pk * 0.85
    na = int(0.0015 * SR)
    y[:na] *= np.linspace(0.0, 1.0, na)
    nf = int(0.02 * SR)
    y[-nf:] *= np.linspace(1.0, 0.0, nf)
    _ODIN_CACHE[actual_midi] = y
    return y


def build_odin_ood() -> dict[str, Any]:
    """Odin f0 audit + held-out chords/transitions from unmodified DIS samples."""
    # f0 audit of reference notes
    f0_audit = {}
    for fn in ["036_C2_DP1.wav", "048_C3_DP1.wav", "060_C4_DP1.wav"]:
        p = ODIN / fn
        x, sr = sf.read(str(p), dtype="float64", always_2d=False)
        if x.ndim > 1:
            x = x.mean(axis=1)
        seg = x[int(0.03 * sr): int(0.03 * sr) + int(0.55 * sr)]
        f_est = estimate_f0_harmonic_sum(seg, sr)
        file_midi = int(fn[:3])
        actual_midi = file_midi - 12
        f0_audit[fn] = {
            "sr": int(sr), "measured_f0_hz": round(float(f_est), 2),
            "filename_midi_if_naive": file_midi,
            "actual_midi_verified": actual_midi,
            "actual_note_hz_from_midi": round(float(440 * 2 ** ((actual_midi - 69) / 12)), 2),
            "octave_naming_offset_semitones": 12,
            "consistent": abs(f_est - 440 * 2 ** ((actual_midi - 69) / 12)) <= 3.5,
        }
    rng = np.random.Generator(np.random.PCG64(0x0D1A))
    types = ["min", "maj", "add9", "m9", "sus2", "maj7", "power5", "octave", "cluster"]
    roots = [36, 38, 40, 43, 45, 48, 50, 52, 55, 57]
    seg_dur = 0.90
    chords = []
    # 24 single chords (polyphonic, various types/voicings)
    for i in range(24):
        root = roots[i % len(roots)]
        ctype = types[i % len(types)]
        if ctype == "cluster":
            root = 36 + (i % 8)
            offs = [0, 1, 2, 3]
        else:
            offs = list(P.CHORD_TYPES[ctype])
        notes = sorted(set(root + o for o in offs if 24 <= root + o <= 84))
        chords.append({"root": root, "type": ctype, "notes": notes})
    n_single = int(round(seg_dur * SR))
    chords_mono = []
    for ch in chords:
        y = np.zeros(n_single + int(0.12 * SR))
        for m in ch["notes"]:
            s = load_odin_actual_midi(m)
            L = min(len(s), len(y))
            y[:L] += s[:L] * 0.75
        # fade tail/edges
        nf = int(0.02 * SR)
        y[-nf:] *= np.linspace(1.0, 0.0, nf)
        pk = np.max(np.abs(y)) + 1e-12
        y *= 0.5 / pk
        chords_mono.append(y)
    ood_chords = []
    for ch, y in zip(chords, chords_mono):
        pcs = sorted(set(int(m % 12) for m in ch["notes"]))
        ood_chords.append({"kind": "chord", **ch, "pcs": pcs,
                           "audio": np.stack([y, y], axis=1)})
    # 12 transitions (two chords, 0.9 s each)
    trans_specs = []
    for i in range(12):
        c0 = chords[(i * 2) % len(chords)]
        c1 = chords[(i * 3 + 5) % len(chords)]
        if c0["notes"] == c1["notes"]:
            c1 = chords[(i * 3 + 6) % len(chords)]
        trans_specs.append((c0, c1))
    ood_trans = []
    for idx, (c0, c1) in enumerate(trans_specs):
        y0 = chords_mono[chords.index(c0)].copy()
        y1 = chords_mono[chords.index(c1)].copy()
        # trim to seg_dur, 3 ms dip at boundary
        n = n_single
        y0 = y0[:n].copy()
        y1 = y1[:n].copy()
        nf = int(0.003 * SR)
        y0[-nf:] *= np.linspace(1.0, 0.0, nf)
        y1[:nf] *= np.linspace(0.0, 1.0, nf)
        y = np.concatenate([y0, y1])
        pk = np.max(np.abs(y)) + 1e-12
        y = y * 0.5 / pk
        pcs0 = sorted(set(int(m % 12) for m in c0["notes"]))
        pcs1 = sorted(set(int(m % 12) for m in c1["notes"]))
        ood_trans.append({"kind": "transition", "c0": c0, "c1": c1,
                          "pcs0": pcs0, "pcs1": pcs1,
                          "change_time_s": seg_dur,
                          "audio": np.stack([y, y], axis=1)})
    return {"f0_audit": f0_audit, "single": ood_chords, "transitions": ood_trans,
            "seg_dur_s": seg_dur}


def evaluate_ood(flat: np.ndarray, chroma_thr: float = 0.5) -> dict[str, Any]:
    ood = build_odin_ood()
    brain = P.HarmonyBrain(sr=SR, header_path=HEADER)
    # frame-level aggregation with +/-1 frame tolerance for chord change F1
    tp_c = fp_c = fn_c = 0.0
    tp_c_gs = fp_c_gs = fn_c_gs = 0.0
    tp_g = fp_g = fn_g = 0.0
    tp_e = fp_e = fn_e = 0
    latencies = []
    per_item = []
    pc_prob_sum = np.zeros((12, 12), dtype=np.float64)
    pc_prob_cnt = np.zeros(12, dtype=np.float64)
    chg_sens = 60.0
    theta = 1.04 - 0.30 * (chg_sens / 100.0)
    for item in ood["single"] + ood["transitions"]:
        y = item["audio"]
        x_mono = y.mean(axis=1)
        res = brain.process(x_mono, harmony_mode="ADAPT", chord_sens=chg_sens)
        Tn = len(res["times"])
        times = res["times"]
        # ground truth labels per frame
        if item["kind"] == "chord":
            active_mask = np.ones(Tn, dtype=bool)
            target = np.zeros((Tn, 12), dtype=bool)
            target[:, item["pcs"]] = True
            # ignore first 25 ms and last 30 ms (attack / cut)
            active_mask &= (times >= 0.025) & (times <= ood["seg_dur_s"] - 0.03)
            chg_target = np.zeros(Tn, dtype=bool)
            changes = []
        else:
            c_t = item["change_time_s"]
            active_mask = (times >= 0.025) & (times <= 2 * c_t - 0.03)
            target = np.zeros((Tn, 12), dtype=bool)
            m0 = times < c_t - 0.005
            m1 = times >= c_t - 0.005
            target[np.ix_(m0, item["pcs0"])] = True
            target[np.ix_(m1, item["pcs1"])] = True
            # chord change target window first 30 ms after boundary
            chg_target = (times >= c_t - 0.010) & (times <= c_t + 0.030)
            changes = [c_t]
        pred = res["raw_chroma"] > chroma_thr
        g_pred = res["g_str"] > chroma_thr
        act = active_mask & (res["voicing"] > 0.35)
        if np.any(act):
            raw_act = res["raw_chroma"][act]
            tgt_act = target[act]
            for true_pc in range(12):
                m_true = tgt_act[:, true_pc]
                if np.any(m_true):
                    pc_prob_sum[true_pc] += raw_act[m_true].sum(axis=0)
                    pc_prob_cnt[true_pc] += float(m_true.sum())
            for arr_pred, acc in ((pred, 0), (g_pred, 1)):
                tp = int(np.sum(arr_pred[act] & target[act]))
                fp = int(np.sum(arr_pred[act] & ~target[act]))
                fn = int(np.sum(~arr_pred[act] & target[act]))
                if acc == 0:
                    tp_c += tp; fp_c += fp; fn_c += fn
                else:
                    tp_c_gs += tp; fp_c_gs += fp; fn_c_gs += fn
        # chord-change frame F1 with +/-1 frame tolerance
        pred_chg = (res["p_chg"] > theta) & (res["voicing"] > 0.35)
        # dilate target by 1 frame for tolerance
        tgt = chg_target.copy()
        if np.any(tgt):
            idxs = np.nonzero(tgt)[0]
            for j in idxs:
                if j - 1 >= 0:
                    tgt[j - 1] = True
                if j + 1 < Tn:
                    tgt[j + 1] = True
        eval_t = (times >= 0.06) & (times <= 2 * ood["seg_dur_s"])
        tp = int(np.sum(pred_chg & tgt & eval_t))
        fp = int(np.sum(pred_chg & ~tgt & eval_t))
        fn = int(np.sum(~pred_chg & tgt))
        tp_g += tp; fp_g += fp; fn_g += fn
        # event-level chord-change F1: triggers (with refractory) vs ground truth
        gt_events = [item["change_time_s"]] if item["kind"] == "transition" else []
        tr_ev = res["trigger_times"]
        tr_ev = tr_ev[tr_ev >= 0.06]
        used = set()
        matched = 0
        for te in gt_events:
            for pi, tp_ev in enumerate(tr_ev):
                if pi not in used and abs(float(tp_ev) - float(te)) <= 0.05:
                    used.add(pi); matched += 1; break
        tp_e += matched
        fn_e += len(gt_events) - matched
        fp_e += len(tr_ev) - matched
        # latency on transition
        item_lat = None
        if item["kind"] == "transition":
            c_t = item["change_time_s"]
            trig = res["trigger_times"]
            after = trig[trig >= c_t - 0.02]
            if len(after):
                item_lat = float((after[0] - c_t) * 1000.0)
                latencies.append(item_lat)
        item_f1 = None
        if np.any(act):
            tp_i = int(np.sum(pred[act] & target[act]))
            fp_i = int(np.sum(pred[act] & ~target[act]))
            fn_i = int(np.sum(~pred[act] & target[act]))
            item_f1 = 2 * tp_i / max(2 * tp_i + fp_i + fn_i, 1e-9)
        per_item.append({
            "kind": item["kind"],
            "type": item.get("type", item.get("c0", {}).get("type", "?")) if item["kind"] == "chord" else f"{item['c0']['type']}->{item['c1']['type']}",
            "chroma_f1": None if item_f1 is None else round(float(item_f1), 4),
            "latency_ms": None if item_lat is None else round(float(item_lat), 2),
            "frames_active": int(np.sum(act)),
        })
    f1_c = 2 * tp_c / max(2 * tp_c + fp_c + fn_c, 1e-9)
    f1_c_gs = 2 * tp_c_gs / max(2 * tp_c_gs + fp_c_gs + fn_c_gs, 1e-9)
    f1_g = 2 * tp_g / max(2 * tp_g + fp_g + fn_g, 1e-9)
    f1_e = 2 * tp_e / max(2 * tp_e + fp_e + fn_e, 1e-9)
    return {
        "f0_audit": ood["f0_audit"],
        "n_single_chords": len(ood["single"]),
        "n_transitions": len(ood["transitions"]),
        "chroma_f1_raw": round(float(f1_c), 4),
        "chroma_f1_g_str": round(float(f1_c_gs), 4),
        "chord_change_f1": round(float(f1_e), 4),
        "chord_change_event_f1": round(float(f1_e), 4),
        "chord_change_precision": round(float(tp_e / max(tp_e + fp_e, 1e-9)), 4),
        "chord_change_recall": round(float(tp_e / max(tp_e + fn_e, 1e-9)), 4),
        "chord_change_frame_f1": round(float(f1_g), 4),
        "chord_change_frame_precision": round(float(tp_g / max(tp_g + fp_g, 1e-9)), 4),
        "chord_change_frame_recall": round(float(tp_g / max(tp_g + fn_g, 1e-9)), 4),
        "chord_change_events_tp_fp_fn": [int(tp_e), int(fp_e), int(fn_e)],
        "latency_ms_mean": round(float(np.mean(latencies)), 2) if latencies else None,
        "latency_ms_max": round(float(np.max(latencies)), 2) if latencies else None,
        "latency_detected": len(latencies),
        "chroma_threshold": chroma_thr,
        "theta_chg": theta,
        "per_item": per_item,
        "true_pc_mean_pred_chroma": (pc_prob_sum / np.maximum(pc_prob_cnt[:, None], 1.0)).round(4).tolist(),
        "true_pc_counts": pc_prob_cnt.astype(int).tolist(),
    }


# --------------------------------------------------------------------------- #
# 3. ML gates on provided synthetic probes
# --------------------------------------------------------------------------- #
def gate_e1_nofund() -> dict[str, Any]:
    x, sr = sf.read(str(TEST_IN / "synth_baritone_E1_nofund_48k.wav"), dtype="float64")
    brain = P.HarmonyBrain(sr=sr, header_path=HEADER)
    res = brain.process(x, harmony_mode="ADAPT")
    c = res["raw_chroma"]
    g = res["g_str"]
    active = (res["voicing"] > 0.35) & (res["times"] > 0.1)
    top_raw = np.argmax(c[active], axis=1)
    top_g = np.argmax(g[active], axis=1)
    e_raw = float(np.mean(top_raw == 4))
    e_g = float(np.mean(top_g == 4))
    hist_raw = np.bincount(top_raw, minlength=12).tolist()
    ok = (e_raw >= 0.5) and (int(np.argmax(np.bincount(top_raw, minlength=12))) == 4)
    return {"status": "PASS" if ok else "FAIL", "detail": {
        "expected_pc": 4, "expected_note": "E",
        "frames_active": int(np.sum(active)),
        "e_top1_share_raw": round(e_raw, 4),
        "e_top1_share_g_str": round(e_g, 4),
        "top1_hist_raw": hist_raw,
        "mean_chroma_E": round(float(c[active, 4].mean()), 4),
        "mean_chroma_B": round(float(c[active, 11].mean()), 4),
    }}


def gate_chord_change_latency() -> dict[str, Any]:
    x, sr = sf.read(str(TEST_IN / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"),
                    dtype="float64", always_2d=True)
    if x.ndim > 1:
        x = x.mean(axis=1)
    brain = P.HarmonyBrain(sr=sr, header_path=HEADER)
    res = brain.process(x, harmony_mode="ADAPT", chord_sens=60.0)
    boundary = 2.5
    trig = res["trigger_times"]
    after = trig[trig >= boundary - 0.02]
    before = trig[trig < boundary - 0.02]
    latency_ms = float((after[0] - boundary) * 1000.0) if len(after) else None
    ok = latency_ms is not None and 0.0 <= latency_ms <= 25.0
    return {"status": "PASS" if ok else "FAIL", "detail": {
        "boundary_s": boundary,
        "theta_chg": round(float(res["theta_chg"]), 3),
        "trigger_times_s": [round(float(t), 3) for t in trig[:12]],
        "false_triggers_before_boundary": int(len(before)),
        "latency_ms": None if latency_ms is None else round(latency_ms, 2),
        "gate_le_ms": 25.0,
        "p_chg_at_boundary_window": [round(float(v), 3) for v in res["p_chg"][np.searchsorted(res["times"], boundary - 0.03):np.searchsorted(res["times"], boundary + 0.08)]],
    }}


def gate_entropy_cluster() -> dict[str, Any]:
    x, sr = sf.read(str(TEST_IN / "synth_chromatic_cluster_48k.wav"), dtype="float64")
    brain = P.HarmonyBrain(sr=sr, header_path=HEADER)
    res = brain.process(x, harmony_mode="ADAPT", entropy_guard=70.0)
    t = res["times"]
    w = res["w_key"]
    tonal = (t >= 0.20) & (t <= 1.80)
    t_change = 2.0
    after = t >= t_change
    below = np.where(after & (w < 0.15))[0]
    drop_ms = float((t[below[0]] - t_change) * 1000.0) if len(below) else None
    w_cluster_200 = float(np.mean(w[(t >= t_change + 0.0) & (t <= t_change + 0.20)])) if np.any(after) else None
    w_cluster_late = float(np.mean(w[(t >= 2.5) & (t <= 3.8)]))
    w_tonal_mean = float(np.mean(w[tonal]))
    ok = (drop_ms is not None and drop_ms < 100.0 and w_tonal_mean > 0.35)
    return {"status": "PASS" if ok else "FAIL", "detail": {
        "cluster_change_time_s": t_change,
        "w_key_tonal_mean": round(w_tonal_mean, 4),
        "w_key_tonal_max": round(float(np.max(w[tonal])), 4),
        "w_key_cluster_first_200ms": None if w_cluster_200 is None else round(w_cluster_200, 4),
        "w_key_cluster_late_mean": round(w_cluster_late, 4),
        "drop_below_0p15_ms": None if drop_ms is None else round(drop_ms, 2),
        "gate_ms": 100.0,
        "entropy_tonal_mean": round(float(np.mean(res["entropy"][tonal])), 4),
        "entropy_cluster_late": round(float(np.mean(res["entropy"][(t >= 2.5) & (t <= 3.8)])), 4),
    }}


# --------------------------------------------------------------------------- #
# 4. STRINGS gates
# --------------------------------------------------------------------------- #
def gate_bark_mask() -> dict[str, Any]:
    midi = np.arange(36, 60, dtype=np.int32)
    all_ok = True
    root_c = 0
    gains_c = P.bark_mask_string_gains(root_c, midi)
    low = {}
    for i in range(8):
        pc = int(midi[i]) % 12
        interval = (pc - root_c) % 12
        gain_db = round(20 * math.log10(max(float(gains_c[i]), 1e-12)), 3)
        low[P.NOTE_NAMES[pc]] = {"midi": int(midi[i]), "interval": interval, "gain_db": gain_db}
    forbidden = [v["gain_db"] for v in low.values() if v["interval"] in (1, 2, 3, 4, 10, 11)]
    allowed = [v["gain_db"] for v in low.values() if v["interval"] not in (1, 2, 3, 4, 10, 11)]
    upper_max = round(float(np.max(np.abs(20 * np.log10(gains_c[8:])))), 6)
    worst_forbidden = max(forbidden)
    ok = worst_forbidden <= -12.0 + 1e-9 and min(allowed) >= -1e-6 and upper_max < 1e-6
    # verify across all 12 roots
    for root in range(12):
        g = P.bark_mask_string_gains(root, midi)
        for i in range(24):
            if i >= 8:
                if abs(g[i] - 1.0) > 1e-9:
                    ok = False
    return {"status": "PASS" if ok else "FAIL", "detail": {
        "root_pc": 0, "low_octave_strings": low,
        "worst_forbidden_gain_db": round(worst_forbidden, 3),
        "allowed_low_gain_db": [round(v, 3) for v in allowed],
        "upper_G2sharp_B3_max_abs_gain_db": upper_max,
        "gate_db": -12.0,
        "all_roots_checked": 12,
    }}


def gate_lock_stability() -> dict[str, Any]:
    sr = SR
    # 0 dBFS impulse + 10 s white noise at 0 dBFS peak (deterministic seed)
    rng = np.random.Generator(np.random.PCG64(0x10CC))
    dur = 10.0 + 0.08
    n = int(round(dur * sr))
    x = np.zeros(n, dtype=np.float64)
    imp_idx = int(0.05 * sr)
    x[imp_idx] = 1.0
    n_noise = int(10.0 * sr)
    noise = rng.uniform(-1.0, 1.0, n_noise)
    x[imp_idx + 1: imp_idx + 1 + n_noise] = noise[:n - imp_idx - 1]
    # weights: static C major-ish vector (12 pcs uniform + C/G emphasis), 100 Hz frames
    w12 = np.full((int(dur * 100) + 2, 12), 1.0 / 12.0)
    # LOCK Drone, maximum stress controls
    st = P.StringsStage(sr)
    t0 = time.time()
    out = st.render(x, w12, mode="Drone", decay=8.0, brightness=8000.0, inharm=1.0,
                    detune_ct=10.0, swell_ms=150.0, chamber_send=0.0,
                    octave_span="Balanced", core_strings=100.0,
                    damper=None, drone_lock=True)
    elapsed = time.time() - t0
    y = out["stage"]
    y64 = y.astype(np.float64)
    nonfinite = int(np.count_nonzero(~np.isfinite(y64)))
    peak = float(np.max(np.abs(y64[np.isfinite(y64)]))) if np.isfinite(y64).any() else float("nan")
    peak_db = db(peak)
    dc = float(np.mean(y64[np.isfinite(y64)])) if np.isfinite(y64).any() else float("nan")
    dc_db = db(abs(dc))
    # also check after impulse tail max over first 50ms and noise region
    ok = (nonfinite == 0) and (peak_db <= 6.0) and (dc_db < -70.0)
    return {"status": "PASS" if ok else "FAIL", "detail": {
        "input": "0 dBFS impulse + 10 s uniform white noise (peak 0 dBFS, seed 0x10CC)",
        "mode": "Drone", "harmony": "LOCK", "core_strings": 100.0,
        "frames": int(len(x)), "seconds": round(len(x) / sr, 3),
        "non_finite": nonfinite,
        "peak_dbfs_pre_limiter": round(peak_db, 4),
        "dc_offset_dbfs": round(dc_db, 3),
        "render_seconds": round(elapsed, 3),
        "gate": {"non_finite": 0, "peak_le_dbfs": 6.0, "dc_lt_dbfs": -70.0},
    }}


def _make_dead_control_clip(sr: int = SR) -> np.ndarray:
    # 4.2 s: Em (1.1 s) + chromatic cluster (1.0 s) + chord change Em->F#maj7 region (1.5 s) + tail
    cc, _ = sf.read(str(TEST_IN / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"), dtype="float64", always_2d=True)
    cl, _ = sf.read(str(TEST_IN / "synth_chromatic_cluster_48k.wav"), dtype="float64", always_2d=True)
    cc_m = cc.mean(axis=1)
    cl_m = cl.mean(axis=1)
    seg_a = cc_m[: int(1.2 * sr)]
    seg_b = cl_m[int(2.0 * sr): int(3.0 * sr)]  # cluster
    seg_c = cc_m[int(2.6 * sr): int(3.8 * sr)]  # F#maj7 after change
    def fade(a, b):
        nf = int(0.01 * sr)
        a = a.copy(); b = b.copy()
        a[-nf:] *= np.linspace(1, 0, nf)
        b[:nf] *= np.linspace(0, 1, nf)
        return a + b
    y = np.zeros(int(4.2 * sr))
    y[: len(seg_a)] = seg_a
    # overlap segment transitions slightly by concatenation with fades via helper
    y = np.concatenate([seg_a, seg_b, seg_c, np.zeros(int(0.5 * sr))])[: int(4.2 * sr)]
    # apply 8 ms crossfades at join points
    for j in (len(seg_a), len(seg_a) + len(seg_b)):
        nf = int(0.008 * sr)
        w = np.linspace(0, 1, nf)
        a = y[j - nf:j].copy(); b = y[j:j + nf].copy()
        y[j - nf:j] = a * np.cos(w * np.pi / 2)
        y[j:j + nf] = b * np.sin(w * np.pi / 2)
    pk = np.max(np.abs(y)) + 1e-12
    return y / pk * 0.5


def gate_zero_and_dead_control() -> dict[str, Any]:
    sr = SR
    st = P.StringsStage(sr)
    brain = P.HarmonyBrain(sr=sr, header_path=HEADER)
    clip = _make_dead_control_clip(sr)
    T_len = len(clip)
    # zero bypass: CORE_STRINGS=0 -> strict 0.0
    res0 = brain.process(clip, harmony_mode="ADAPT")
    out0 = st.render(clip, res0["g_str"], mode="Piano", core_strings=0.0)
    zero_max = float(np.max(np.abs(out0["stage"])))
    # baseline configuration for dead-control (Piano, ADAPT, default ADV_STR/ADV_ML)
    base_str = dict(mode="Piano", decay=2.8, brightness=4500.0, inharm=0.25,
                    detune_ct=2.5, swell_ms=15.0, chamber_send=0.0,
                    octave_span="Balanced", core_strings=100.0)
    base_ml = dict(harmony_mode="ADAPT", adapt_speed=8.0, adapt_depth=0.65,
                   entropy_guard=0.70, scale_bias="Auto (ML)", chord_sens=60.0,
                   damper_hold_ms=120.0)
    def probe(params_str: dict[str, Any], params_ml: dict[str, Any]) -> np.ndarray:
        br = brain.process(clip, **params_ml)
        o = st.render(clip, br["g_str"], damper=br["damper_gate"],
                      drone_lock=(params_ml.get("harmony_mode") == "LOCK"), **params_str)
        # combined observable includes chamber-send split as in full engine
        return (o["direct"].astype(np.float64) + 0.5 * o["to_chamber"].astype(np.float64))
    base_vec = probe(base_str, base_ml)
    diffs: dict[str, float] = {}
    mods = [
        ("CORE_STRINGS", "str", "core_strings", 50.0),
        ("CORE_HARMONY", "ml", "harmony_mode", "LOCK"),
        ("ADV_STR_MODE", "str", "mode", "Cello"),
        ("ADV_STR_DECAY", "str", "decay", 6.0),
        ("ADV_STR_BRIGHTNESS", "str", "brightness", 1500.0),
        ("ADV_STR_INHARMONICITY", "str", "inharm", 1.0),
        ("ADV_STR_DETUNE", "str", "detune_ct", 8.0),
        ("ADV_STR_CHAMBER_SEND", "str", "chamber_send", 20.0),
        ("ADV_STR_SWELL_MS", "str", "swell_ms", 150.0),
        ("ADV_STR_OCTAVE_SPAN", "str", "octave_span", "Low"),
        ("ADV_ML_ADAPT_SPEED", "ml", "adapt_speed", 3.0),
        ("ADV_ML_ADAPT_DEPTH", "ml", "adapt_depth", 1.0),
        ("ADV_ML_ENTROPY_GUARD", "ml", "entropy_guard", 0.10),
        ("ADV_ML_CHORD_SENS", "ml", "chord_sens", 90.0),
        ("ADV_ML_DAMPER_HOLD_MS", "ml", "damper_hold_ms", 240.0),
        ("ADV_ML_SCALE_BIAS", "ml", "scale_bias", "Dark Modal"),
    ]
    for name, kind, key, val in mods:
        ps = dict(base_str); pm = dict(base_ml)
        if kind == "str":
            # SWELL_MS is only active in Cello mode; use Cello baseline for that param
            if key == "swell_ms":
                ps["mode"] = "Cello"
                # recompute base for this context to avoid mode confound? compare Cello base vs Cello mod
                b = probe(ps, pm)
                ps[key] = val
                v = probe(ps, pm)
                diffs[name] = float(np.max(np.abs(v - b)))
                continue
            ps[key] = val
        else:
            if name == "CORE_HARMONY":
                val = "LOCK"
            pm[key] = val
        v = probe(ps, pm)
        diffs[name] = float(np.max(np.abs(v - base_vec)))
    # add CORE_HARMONY compared to base
    n_active = sum(1 for v in diffs.values() if v > 1e-3)
    ok = zero_max == 0.0 and n_active == len(diffs)
    return {"status": "PASS" if ok else "FAIL", "detail": {
        "core_strings_zero_stage_max_abs": zero_max,
        "n_controls": len(diffs),
        "n_active_gt_1e-3": n_active,
        "min_diff": round(min(diffs.values()), 6),
        "diffs": {k: round(float(v), 6) for k, v in diffs.items()},
        "clip_seconds": round(T_len / sr, 3),
    }}



# --------------------------------------------------------------------------- #
# 5. Diagnostics on real my_di tracks
# --------------------------------------------------------------------------- #
TRACKS = [
    ("G1_20_rach", "G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav", "Rachmaninoff Prelude Op.3 No.2 (C# minor), G1"),
    ("G1_13_chords", "G1_Gretsch-G5260_Jet-Baritone_13_akkordy-s-pauzami.wav", "Gretsch chords with pauses, G1"),
    ("G2_tsvetok_melody", "G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav", "Tsvetok Pustoty melody, G2"),
]


def load_track_full(track_key: str) -> tuple[np.ndarray, int, str]:
    for k, fn, desc in TRACKS:
        if k == track_key:
            x, sr = sf.read(str(MY_DI / fn), dtype="float64", always_2d=True)
            return x, int(sr), desc
    raise KeyError(track_key)


def load_excerpt(track_key: str, dur_s: float = 12.0) -> tuple[np.ndarray, int, float]:
    x, sr, _ = load_track_full(track_key)
    mono = x.mean(axis=1)
    hop = int(0.02 * sr)
    n = len(mono) // hop
    rms = np.sqrt(np.mean(mono[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-20)
    active = np.where(rms > 10 ** (-50 / 20))[0]
    t0 = max(0.0, (active[0] * 0.02 - 0.05) if len(active) else 0.0)
    i0 = int(t0 * sr)
    i1 = min(len(x), i0 + int(dur_s * sr))
    y = x[i0:i1].copy()
    if len(y) < int(dur_s * sr):
        y = np.pad(y, ((0, int(dur_s * sr) - len(y)), (0, 0)))
    return y, sr, t0


NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def key_name(idx: int) -> str:
    root = int(idx) % 12
    mode = "major" if int(idx) < 12 else "minor"
    return f"{NOTE_NAMES[root]} {mode}"


def ml_track_diagnostics(res: dict[str, Any]) -> dict[str, Any]:
    post = res["posterior"]
    mean_post = post.mean(axis=0)
    order = np.argsort(mean_post)[::-1]
    top3 = [{"key_index": int(k), "key": key_name(int(k)),
             "mean_posterior": round(float(mean_post[k]), 4),
             "share": round(float(mean_post[k] / (mean_post.sum() + 1e-12)), 4)}
            for k in order[:3]]
    t = res["times"]
    trig = res["trigger_times"]
    c = res["raw_chroma"]
    g = res["g_str"]
    # key stability: fraction of frames where argmax key equals top key
    top_key = int(np.argmax(mean_post))
    stable = float(np.mean(res["key_index"] == top_key))
    # global chroma (sum over active frames)
    mean_c = c.mean(axis=0)
    top_pcs = np.argsort(mean_c)[::-1][:5].tolist()
    return {
        "frames": int(len(t)),
        "duration_s": round(float(len(t) / res["frame_rate"]), 2),
        "top_keys": top3,
        "key_stability_fraction": round(stable, 4),
        "entropy_mean": round(float(np.mean(res["entropy"])), 4),
        "w_key_mean": round(float(np.mean(res["w_key"])), 4),
        "w_key_median": round(float(np.median(res["w_key"])), 4),
        "p_chg_mean": round(float(np.mean(res["p_chg"])), 4),
        "chord_trigger_count": int(len(trig)),
        "chord_trigger_times_s_first10": [round(float(v), 2) for v in trig[:10]],
        "top_pitch_classes_raw": [
            {"pc": int(pc), "note": NOTE_NAMES[int(pc)],
             "mean_prob": round(float(mean_c[pc]), 4)} for pc in top_pcs
        ],
    }


def side_mid_db(y: np.ndarray) -> float:
    L = y[:, 0] if y.ndim > 1 else y
    R = y[:, 1] if y.ndim > 1 else y
    side = 0.5 * (L - R)
    mid = 0.5 * (L + R)
    rs = float(np.sqrt(np.mean(side * side) + 1e-20))
    rm = float(np.sqrt(np.mean(mid * mid) + 1e-20))
    return float(20.0 * math.log10(rs / rm + 1e-15))


def perceptual_metrics(y: np.ndarray, sr: int) -> dict[str, Any]:
    if VE is None:
        return {}
    mono = y.mean(axis=1) if y.ndim > 1 else y
    st = VE.audio_stats(mono)
    tri = VE.tristimulus(mono, sr)
    out = {
        "rms_dbfs": round(float(st.get("rms_dbfs", 0.0)), 3) if "rms_dbfs" in st else round(db(float(np.sqrt(np.mean(mono ** 2) + 1e-20))), 3),
        "peak_dbfs": round(db(float(np.max(np.abs(mono)) + 1e-20)), 3),
        "sharpness_acum": round(float(VE.sharpness_din(mono, sr)), 4),
        "roughness_asper": round(float(VE.roughness_plomp_levelt(mono, sr)), 4),
        "spectral_centroid_hz": round(float(VE.spectral_centroid(mono, sr)), 2),
        "side_mid_db": round(side_mid_db(y), 2) if y.ndim > 1 else None,
        "tristimulus": {k: (round(float(v), 4) if isinstance(v, (int, float, np.floating)) else v)
                        for k, v in tri.items()},
    }
    return out


# --------------------------------------------------------------------------- #
# 6. Audition WAV (15 files, 48 kHz float32 stereo, RMS -18 dBFS, peak <= -1 dBFS)
# --------------------------------------------------------------------------- #
def render_audition(flat: np.ndarray) -> dict[str, Any]:
    brain = P.HarmonyBrain(sr=SR, header_path=HEADER)
    st = P.StringsStage(SR)
    manifest: dict[str, Any] = {}
    percept: dict[str, Any] = {}
    plot_cache: dict[str, Any] = {}
    # remove old wavs in audition dir to avoid stale files
    for old in AUD.glob("*.wav"):
        old.unlink()
    for track_key, fn, desc in TRACKS:
        x_exc, sr, t0 = load_excerpt(track_key, 12.0)
        mono = x_exc.mean(axis=1)
        dry32, dry_stats = normalize_audition(x_exc, sr)
        p_dry = AUD / f"{track_key}_00_DRY.wav"
        sf.write(str(p_dry), dry32, sr, subtype="FLOAT", format="WAV")
        manifest[p_dry.name] = {"rms_dbfs": dry_stats["rms_dbfs"], "peak_dbfs": dry_stats["peak_dbfs"],
                                "params": "dry", "track": track_key, "excerpt_start_s": round(t0, 2)}
        br = brain.process(mono, harmony_mode="ADAPT")
        percept[track_key] = {"dry": perceptual_metrics(dry32, sr)}
        # chamber emulation helper for strings send
        def add_chamber(to_ch: np.ndarray, preset: str, tag: str) -> np.ndarray:
            y_ch, _ = cli_process(to_ch, sr, {"CORE_WARMTH": 0.0, "CORE_STRINGS": 0.0}, tag, preset=preset)
            return y_ch
        # solo Piano / Cello
        for si, mode in enumerate(["Piano", "Cello"], start=1):
            so = st.render(mono, br["g_str"], mode=mode, decay=2.8, brightness=4500.0,
                           inharm=0.25, detune_ct=2.5, swell_ms=(15.0 if mode == "Piano" else 45.0),
                           chamber_send=65.0, octave_span="Balanced", core_strings=70.0,
                           damper=br["damper_gate"], drone_lock=False)
            ch = add_chamber(so["to_chamber"], "P1", f"aud_{track_key}_solo_{mode}")
            solo = so["direct"].astype(np.float64) + ch
            y32, ystats = normalize_audition(solo, sr)
            fname = f"{track_key}_{si:02d}_STRINGS_SOLO_{mode}.wav"
            p = AUD / fname
            sf.write(str(p), y32, sr, subtype="FLOAT", format="WAV")
            manifest[fname] = {"rms_dbfs": ystats["rms_dbfs"], "peak_dbfs": ystats["peak_dbfs"],
                               "params": f"STRINGS solo mode={mode}, core=70, ADAPT", "track": track_key,
                               "excerpt_start_s": round(t0, 2)}
            if mode == "Piano":
                percept[track_key]["strings_solo_piano"] = perceptual_metrics(y32, sr)
        # full Pole A Piano ADAPT (2B via vespera_cli + STRINGS prototype)
        base_p1, base_meta = cli_process(x_exc, sr, {"CORE_STRINGS": 0.0}, f"aud_{track_key}_full_piano_base", preset="P1")
        so_p = st.render(mono, br["g_str"], mode="Piano", decay=2.8, brightness=4500.0,
                         inharm=0.25, detune_ct=2.5, swell_ms=15.0, chamber_send=65.0,
                         octave_span="Balanced", core_strings=70.0, damper=br["damper_gate"],
                         drone_lock=False)
        ch_p = add_chamber(so_p["to_chamber"], "P1", f"aud_{track_key}_full_piano_ch")
        full_p = base_p1 + so_p["direct"].astype(np.float64) + ch_p
        y32, ystats = normalize_audition(full_p, sr)
        fname = f"{track_key}_03_FULL_PoleA_Piano_ADAPT.wav"
        p = AUD / fname
        sf.write(str(p), y32, sr, subtype="FLOAT", format="WAV")
        manifest[fname] = {"rms_dbfs": ystats["rms_dbfs"], "peak_dbfs": ystats["peak_dbfs"],
                           "params": "P1 (2B WARMTH=55/CHAMBER=45) + STRINGS Piano core=70 ADAPT", "track": track_key,
                           "excerpt_start_s": round(t0, 2)}
        percept[track_key]["full_piano_adapt"] = perceptual_metrics(y32, sr)
        # 04: Cello ADAPT for two tracks; Drone LOCK for G1_13_chords
        if track_key == "G1_13_chords":
            br_lock = brain.process(mono, harmony_mode="LOCK")
            so_c = st.render(mono, br_lock["g_str"], mode="Drone", decay=5.0, brightness=4500.0,
                             inharm=0.25, detune_ct=2.5, swell_ms=15.0, chamber_send=65.0,
                             octave_span="Balanced", core_strings=70.0, damper=None,
                             drone_lock=True)
            ch_c = add_chamber(so_c["to_chamber"], "P1", f"aud_{track_key}_full_lock_ch")
            full_c = base_p1 + so_c["direct"].astype(np.float64) + ch_c
            fname = f"{track_key}_04_FULL_PoleA_Drone_LOCK.wav"
            pdesc = "P1 + STRINGS Drone core=70 LOCK (drone RMS-AGC)"
        else:
            base_p3, _ = cli_process(x_exc, sr, {"CORE_STRINGS": 0.0}, f"aud_{track_key}_full_cello_base", preset="P3")
            so_c = st.render(mono, br["g_str"], mode="Cello", decay=2.8, brightness=4500.0,
                             inharm=0.25, detune_ct=2.5, swell_ms=45.0, chamber_send=65.0,
                             octave_span="Balanced", core_strings=70.0, damper=br["damper_gate"],
                             drone_lock=False)
            ch_c = add_chamber(so_c["to_chamber"], "P3", f"aud_{track_key}_full_cello_ch")
            full_c = base_p3 + so_c["direct"].astype(np.float64) + ch_c
            fname = f"{track_key}_04_FULL_PoleA_Cello_ADAPT.wav"
            pdesc = "P3 (CELLO WARMTH=70/CHAMBER=60) + STRINGS Cello core=70 ADAPT"
        y32, ystats = normalize_audition(full_c, sr)
        p = AUD / fname
        sf.write(str(p), y32, sr, subtype="FLOAT", format="WAV")
        manifest[fname] = {"rms_dbfs": ystats["rms_dbfs"], "peak_dbfs": ystats["peak_dbfs"],
                           "params": pdesc, "track": track_key, "excerpt_start_s": round(t0, 2)}
        percept[track_key]["full_04"] = perceptual_metrics(y32, sr)
    manifest_path = AUD / "audition_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"manifest": manifest, "perceptual": percept, "manifest_path": str(manifest_path.relative_to(ROOT))}


# --------------------------------------------------------------------------- #
# 7. Scientific plots (matplotlib Agg, no vision)
# --------------------------------------------------------------------------- #
def plot_rachmaninov(res_rach: dict[str, Any], path: Path) -> dict[str, Any]:
    t = res_rach["times"]
    c = res_rach["raw_chroma"].T  # (12, T)
    fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True,
                           gridspec_kw={"height_ratios": [2.2, 1.2, 1.2]})
    im = ax[0].imshow(c, aspect="auto", origin="lower", extent=[t[0], t[-1], -0.5, 11.5],
                      cmap="magma", vmin=0.0, vmax=max(0.6, float(np.percentile(c, 99))))
    ax[0].set_yticks(range(12))
    ax[0].set_yticklabels(NOTE_NAMES)
    ax[0].set_ylabel("Chroma (VesperaHarmNet)")
    ax[0].set_title("G1_20_rach (Rachmaninoff C# minor): ML chroma, key entropy, w_key, chord triggers")
    fig.colorbar(im, ax=ax[0], fraction=0.02, pad=0.01)
    ax[1].plot(t, res_rach["entropy"], label="H_t (norm)", lw=1.0)
    ax[1].plot(t, res_rach["w_key"], label="w_key", lw=1.0)
    ax[1].axhline(0.15, color="r", ls="--", lw=0.8, label="w_key=0.15")
    ax[1].set_ylim(0, 1.02)
    ax[1].legend(loc="upper right", fontsize=7)
    ax[1].set_ylabel("Entropy / weight")
    ax[2].plot(t, res_rach["p_chg"], label="p_chg", lw=0.9)
    ax[2].plot(t, res_rach["damper_gate"], label="damper gate", lw=0.9)
    for tt in res_rach["trigger_times"]:
        ax[2].axvline(float(tt), color="g", alpha=0.25, lw=0.7)
    ax[2].set_ylim(-0.02, 1.02)
    ax[2].legend(loc="upper right", fontsize=7)
    ax[2].set_ylabel("Chord change")
    ax[2].set_xlabel("Time (s)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return {"file": str(path.relative_to(ROOT)), "size": path.stat().st_size}


def plot_probes(res_change: dict[str, Any], res_cluster: dict[str, Any], path: Path) -> dict[str, Any]:
    fig, ax = plt.subplots(2, 2, figsize=(12, 7))
    t = res_change["times"]
    c = res_change["raw_chroma"].T
    ax[0, 0].imshow(c, aspect="auto", origin="lower", extent=[t[0], t[-1], -0.5, 11.5],
                    cmap="magma", vmin=0.0, vmax=max(0.6, float(np.percentile(c, 99))))
    ax[0, 0].axvline(2.5, color="cyan", ls="--", lw=1.0)
    ax[0, 0].set_yticks(range(12)); ax[0, 0].set_yticklabels(NOTE_NAMES, fontsize=7)
    ax[0, 0].set_title("Em -> F#maj7 (change @ 2.5 s): raw chroma")
    ax[0, 0].set_xlabel("Time (s)")
    ax[0, 1].plot(t, res_change["p_chg"], lw=1.0, label="p_chg")
    ax[0, 1].axvline(2.5, color="cyan", ls="--", lw=1.0, label="boundary 2.5 s")
    for tt in res_change["trigger_times"]:
        ax[0, 1].axvline(float(tt), color="lime", lw=1.2, label=f"trigger {tt:.2f}s")
    ax[0, 1].axhline(float(res_change["theta_chg"]), color="r", ls=":", lw=0.9, label="theta_chg")
    ax[0, 1].set_xlim(2.2, 2.9)
    ax[0, 1].set_title("Chord-change detector around boundary")
    ax[0, 1].set_xlabel("Time (s)"); ax[0, 1].legend(fontsize=6)
    tc = res_cluster["times"]
    ax[1, 0].plot(tc, res_cluster["w_key"], lw=1.2, label="w_key")
    ax[1, 0].plot(tc, res_cluster["entropy"], lw=1.0, label="H_t")
    ax[1, 0].axhline(0.15, color="r", ls="--", lw=0.9, label="w_key 0.15")
    ax[1, 0].axvline(2.0, color="cyan", ls="--", lw=1.0)
    ax[1, 0].set_title("Em -> chromatic cluster (change @ 2.0 s): entropy guard")
    ax[1, 0].set_xlabel("Time (s)"); ax[1, 0].legend(fontsize=7); ax[1, 0].set_ylim(0, 1.02)
    cc = res_cluster["raw_chroma"].T
    ax[1, 1].imshow(cc, aspect="auto", origin="lower", extent=[tc[0], tc[-1], -0.5, 11.5],
                    cmap="magma", vmin=0.0, vmax=max(0.6, float(np.percentile(cc, 99))))
    ax[1, 1].axvline(2.0, color="cyan", ls="--", lw=1.0)
    ax[1, 1].set_yticks(range(12)); ax[1, 1].set_yticklabels(NOTE_NAMES, fontsize=7)
    ax[1, 1].set_title("Cluster: raw chroma")
    ax[1, 1].set_xlabel("Time (s)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return {"file": str(path.relative_to(ROOT)), "size": path.stat().st_size}


def plot_strings_bark(path: Path) -> dict[str, Any]:
    # 1) String weights for a C minor (add9)-like chord: show Bark mask effect on C2..G2
    g = np.zeros(12); g[[0, 2, 3, 7]] = [1.0, 0.45, 0.8, 0.8]  # C, D(add9), Eb, G
    g = g / np.linalg.norm(g)
    midi = np.arange(36, 60)
    pcs = midi % 12
    unmasked = g[pcs]
    masked = g[pcs] * P.bark_mask_string_gains(0, midi)  # per-string gains (root C)
    # 2) PSD of Cm(add9) strings excitation with mask vs without mask
    sr = SR
    t = np.arange(int(2.5 * sr)) / sr
    harm = np.zeros_like(t)
    for m in [36, 38, 43, 48, 51, 55, 62]:  # C2 D2 G2 C3 Eb3 G3 D4
        f0 = 440.0 * 2 ** ((m - 69) / 12)
        for h in range(1, 6):
            harm += (h ** -1.1) * np.sin(2 * np.pi * h * f0 * t) * np.exp(-t / 1.5)
    harm *= 0.4 / (np.max(np.abs(harm)) + 1e-9)
    w12 = np.tile(g, (int(2.5 * 100) + 2, 1))
    st = P.StringsStage(sr)
    o_mask = st.render(harm, w12, mode="Piano", core_strings=100.0, decay=2.8,
                       brightness=4500.0, inharm=0.25, detune_ct=2.5, swell_ms=15.0,
                       chamber_send=0.0, apply_bark_mask=True)
    o_un = st.render(harm, w12, mode="Piano", core_strings=100.0, decay=2.8,
                     brightness=4500.0, inharm=0.25, detune_ct=2.5, swell_ms=15.0,
                     chamber_send=0.0, apply_bark_mask=False)
    ym = o_mask["stage"].mean(axis=1)
    yu = o_un["stage"].mean(axis=1)
    f, Pm = signal.welch(ym, fs=sr, nperseg=16384)
    _, Pu = signal.welch(yu, fs=sr, nperseg=16384)
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.3))
    x = np.arange(24)
    ax[0].bar(x - 0.2, 20 * np.log10(np.maximum(unmasked, 1e-4)), width=0.4, label="unmasked", color="#888")
    ax[0].bar(x + 0.2, 20 * np.log10(np.maximum(masked, 1e-4)), width=0.4, label="Bark mask (C2..G2)", color="#c25")
    ax[0].axhline(-12, color="k", ls="--", lw=0.8)
    ax[0].set_xticks(x); ax[0].set_xticklabels([f"{NOTE_NAMES[p]}{m//12 - 1}" for m, p in zip(midi, pcs)], rotation=90, fontsize=6)
    ax[0].set_ylim(-80, 2)
    ax[0].set_ylabel("Weight (dB)")
    ax[0].set_title("Cm(add9): string weights, Bark mask >=12 dB on C2..G2")
    ax[0].legend(fontsize=7)
    ax[1].semilogx(f, 10 * np.log10(Pu + 1e-18), lw=0.9, label="strings, no mask", color="#888")
    ax[1].semilogx(f, 10 * np.log10(Pm + 1e-18), lw=0.9, label="strings, Bark mask", color="#c25")
    ax[1].set_xlim(50, 600); ax[1].set_ylim(-110, max(-30, float(10 * np.log10(Pm.max() + 1e-18)) + 12))
    ax[1].set_xlabel("Hz"); ax[1].set_ylabel("PSD (dB)")
    ax[1].set_title("24-string harp spectrum: masked vs unmasked excitation")
    ax[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return {"file": str(path.relative_to(ROOT)), "size": path.stat().st_size}


def plot_ood_matrix(ood: dict[str, Any], path: Path) -> dict[str, Any]:
    mat = np.asarray(ood["true_pc_mean_pred_chroma"], dtype=np.float64)
    fig, ax = plt.subplots(figsize=(6.2, 5.4))
    im = ax.imshow(mat, origin="lower", cmap="viridis", vmin=0, vmax=max(0.35, mat.max()))
    ax.set_xticks(range(12)); ax.set_xticklabels(NOTE_NAMES)
    ax.set_yticks(range(12)); ax.set_yticklabels(NOTE_NAMES)
    ax.set_xlabel("Predicted pitch-class probability (raw c_hat)")
    ax.set_ylabel("True pitch-class in Odin II OOD chord")
    ax.set_title("Odin II held-out guitar OOD: mean predicted chroma by true pc")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return {"file": str(path.relative_to(ROOT)), "size": path.stat().st_size}


# --------------------------------------------------------------------------- #
# 8. Main validation pipeline
# --------------------------------------------------------------------------- #
def main() -> int:
    t_start = time.time()
    gates: dict[str, dict[str, Any]] = {}
    diagnostics: dict[str, Any] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"status": "PASS" if passed else "FAIL", "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'}", flush=True)

    # weights + parity
    wres, flat = gate_weights()
    gates["harmnet_weights_le_60kb"] = wres
    print(f"[gate] harmnet_weights_le_60kb: {wres['status']}", flush=True)
    pres = gate_parity(flat) if flat.size else {"status": "FAIL", "detail": {"error": "no weights"}}
    gates["harmnet_numpy_vs_torch_parity"] = pres
    print(f"[gate] harmnet_numpy_vs_torch_parity: {pres['status']}", flush=True)
    chroma_thr = float(wres["detail"].get("chroma_eval_threshold", 0.5)) if wres["status"] == "PASS" else 0.5

    # ML probes
    e1 = gate_e1_nofund()
    gates["ml_baritone_E1_nofund_chroma"] = e1
    print(f"[gate] ml_baritone_E1_nofund_chroma: {e1['status']} {e1['detail'].get('e_top1_share_raw')}", flush=True)
    ccl = gate_chord_change_latency()
    gates["ml_chord_change_latency_le_25ms"] = ccl
    print(f"[gate] ml_chord_change_latency_le_25ms: {ccl['status']} {ccl['detail'].get('latency_ms')}", flush=True)
    ent = gate_entropy_cluster()
    gates["ml_entropy_guard_cluster"] = ent
    print(f"[gate] ml_entropy_guard_cluster: {ent['status']} {ent['detail'].get('drop_below_0p15_ms')}", flush=True)

    # Odin OOD
    ood = evaluate_ood(flat, chroma_thr=chroma_thr)
    ood_ok = (ood["chroma_f1_raw"] >= 0.55 and ood["chord_change_event_f1"] >= 0.80
              and ood["latency_detected"] == ood["n_transitions"]
              and ood["latency_ms_max"] is not None and ood["latency_ms_max"] <= 30.0)
    gates["ml_ood_odin2_guitar_generalization"] = {"status": "PASS" if ood_ok else "FAIL", "detail": ood}
    print(f"[gate] ml_ood_odin2_guitar_generalization: {'PASS' if ood_ok else 'FAIL'} "
          f"chromaF1={ood['chroma_f1_raw']} chgF1={ood['chord_change_f1']} lat_max={ood['latency_ms_max']}", flush=True)
    diagnostics["ood_odin2"] = {k: v for k, v in ood.items() if k not in ("true_pc_mean_pred_chroma",)}

    # STRINGS gates
    bark = gate_bark_mask()
    gates["strings_bark_mask_ge_12db"] = bark
    print(f"[gate] strings_bark_mask_ge_12db: {bark['status']} {bark['detail'].get('worst_forbidden_gain_db')}", flush=True)
    lock = gate_lock_stability()
    gates["strings_lock_stability_and_dc"] = lock
    print(f"[gate] strings_lock_stability_and_dc: {lock['status']} peak={lock['detail'].get('peak_dbfs_pre_limiter')} dc={lock['detail'].get('dc_offset_dbfs')}", flush=True)
    dead = gate_zero_and_dead_control()
    gates["strings_zero_bypass_and_dead_control_14"] = dead
    print(f"[gate] strings_zero_bypass_and_dead_control_14: {dead['status']} active={dead['detail'].get('n_active_gt_1e-3')}/{dead['detail'].get('n_controls')}", flush=True)

    # Smart Piano Damper prototype: isolate old Em tail (silence after boundary)
    # and measure extra decay over 180 ms with ML damper gate vs undamped.
    try:
        sr = SR
        x_cc, _ = sf.read(str(TEST_IN / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"), dtype="float64", always_2d=True)
        x_cc = x_cc.mean(axis=1)
        brain = P.HarmonyBrain(sr=sr, header_path=HEADER)
        br = brain.process(x_cc, harmony_mode="ADAPT")
        n_b = int(2.5 * sr)
        xt = x_cc.copy()
        xt[n_b:] = 0.0
        nf = int(0.005 * sr)
        xt[n_b - nf:n_b] *= np.linspace(1.0, 0.0, nf)
        st = P.StringsStage(sr)
        o_d = st.render(xt, br["g_str"], mode="Piano", core_strings=100.0,
                        damper=br["damper_gate"], chamber_send=0.0)
        o_n = st.render(xt, br["g_str"], mode="Piano", core_strings=100.0,
                        damper=None, chamber_send=0.0)
        y_d = o_d["stage"].mean(axis=1)
        y_n = o_n["stage"].mean(axis=1)
        trig = br["trigger_times"]
        trig = trig[trig >= 2.48]
        t_b = float(trig[0]) if len(trig) else None
        damper_diag = {"trigger_time_s": t_b, "latency_ms": None if t_b is None else round((t_b - 2.5) * 1000.0, 2)}
        win = int(0.02 * sr)
        if t_b is not None:
            i0 = int(t_b * sr)
            i1 = i0 + int(0.18 * sr)

            def _rms(seg):
                return float(np.sqrt(np.mean(seg * seg) + 1e-20))
            rms_d0 = _rms(y_d[i0:i0 + win])
            rms_d1 = _rms(y_d[i1 - win:i1])
            rms_n0 = _rms(y_n[i0:i0 + win])
            rms_n1 = _rms(y_n[i1 - win:i1])
            # click check: max |Δsample| around trigger vs previous 50 ms window
            a = max(0, i0 - int(0.002 * sr))
            b = min(len(y_d), i0 + int(0.030 * sr))
            jump_trigger = float(np.max(np.abs(np.diff(y_d[a:b])))) if b - a > 1 else 0.0
            a0 = max(0, i0 - int(0.055 * sr))
            b0 = max(a0 + 2, i0 - int(0.005 * sr))
            jump_before = float(np.max(np.abs(np.diff(y_d[a0:b0])))) if b0 - a0 > 1 else 1e-9
            damper_diag.update({
                "damped_decay_180ms_db": round(float(db(rms_d1 / rms_d0)), 2),
                "undamped_decay_180ms_db": round(float(db(rms_n1 / rms_n0)), 2),
                "extra_damping_180ms_db": round(float(db(rms_n1 / rms_n0) - db(rms_d1 / rms_d0)), 2),
                "max_sample_jump_trigger_window": round(jump_trigger, 5),
                "max_sample_jump_before_trigger": round(jump_before, 5),
                "click_ratio_vs_before": round(jump_trigger / max(jump_before, 1e-9), 3),
                "non_finite": int(np.count_nonzero(~np.isfinite(y_d))),
            })
        diagnostics["smart_piano_damper_prototype"] = damper_diag
        _ok = (damper_diag.get("extra_damping_180ms_db", 0.0) >= 20.0
               and damper_diag.get("non_finite", 1) == 0
               and damper_diag.get("click_ratio_vs_before", 99.0) <= 2.5)
        gates["ml_smart_damper_ge_20db_180ms"] = {"status": "PASS" if _ok else "FAIL", "detail": damper_diag}
        print(f"[gate] ml_smart_damper_ge_20db_180ms: {'PASS' if _ok else 'FAIL'} "
              f"extra180={damper_diag.get('extra_damping_180ms_db')}dB click_ratio={damper_diag.get('click_ratio_vs_before')}", flush=True)
    except Exception as e:
        diagnostics["smart_piano_damper_prototype"] = {"error": str(e)}

    # Diagnostics on real my_di tracks (full ML tracking + perceptual metrics)
    res_rach_cache: dict[str, Any] = {}
    for track_key, fn, desc in TRACKS:
        x_full, sr_full, _ = load_track_full(track_key)
        mono_full = x_full.mean(axis=1)
        brain = P.HarmonyBrain(sr=sr_full, header_path=HEADER)
        res_full = brain.process(mono_full, harmony_mode="ADAPT")
        diag = ml_track_diagnostics(res_full)
        diag["description"] = desc
        diag["source_file"] = fn
        diagnostics.setdefault("my_di_ml", {})[track_key] = diag
        if track_key == "G1_20_rach":
            res_rach_cache["res"] = res_full  # kept for plotting (never JSON-dumped)
        print(f"[diag] {track_key}: top key {diag['top_keys'][0]['key']} "
              f"w_key_mean={diag['w_key_mean']} triggers={diag['chord_trigger_count']}", flush=True)

    # Prototype CPU timings (Python/NumPy/Numba, for RFC 3B budget reference)
    try:
        x13, sr13, _ = load_excerpt("G1_13_chords", 8.0)
        xm = x13.mean(axis=1)
        brain13 = P.HarmonyBrain(sr=sr13, header_path=HEADER)
        t0 = time.time(); feats13 = brain13.frontend.extract(xm); t_feat = time.time() - t0
        t0 = time.time(); inf13 = brain13.net.infer_features(feats13); t_net = time.time() - t0
        t0 = time.time(); res13 = brain13.process(xm, harmony_mode="ADAPT"); t_brain = time.time() - t0
        st13 = P.StringsStage(sr13)
        _ = st13.render(xm[: sr13 * 1], res13["g_str"][:100], mode="Piano", core_strings=70.0)  # warm JIT
        t_str = {}
        for mode in ["Piano", "Cello", "Drone"]:
            t0 = time.time()
            _ = st13.render(xm, res13["g_str"], mode=mode, core_strings=70.0,
                            drone_lock=(mode == "Drone"))
            t_str[mode] = round((time.time() - t0) / (len(xm) / sr13), 4)
        diagnostics["prototype_cpu_timings"] = {
            "audio_seconds": round(len(xm) / sr13, 2),
            "frontend_extract_s": round(t_feat, 4),
            "frontend_rtf": round(t_feat / (len(xm) / sr13), 4),
            "harmnet_forward_s": round(t_net, 4),
            "harmnet_rtf": round(t_net / (len(xm) / sr13), 4),
            "brain_total_rtf": round(t_brain / (len(xm) / sr13), 4),
            "strings_render_rtf_numba": t_str,
            "note": "Python/NumPy/Numba prototype walls; C++ SSE2 budgets in RFC 3B",
        }
    except Exception as e:
        diagnostics["prototype_cpu_timings"] = {"error": str(e)}

    # Audition + perceptual metrics
    try:
        aud = render_audition(flat)
        diagnostics["audition"] = aud
    except Exception as e:
        import traceback
        traceback.print_exc()
        diagnostics["audition"] = {"error": str(e)}

    # Graphs
    try:
        res_rach = res_rach_cache.get("res")
        res_cc = P.HarmonyBrain(sr=SR, header_path=HEADER).process(
            sf.read(str(TEST_IN / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"), dtype="float64", always_2d=True)[0].mean(axis=1),
            harmony_mode="ADAPT")
        res_cl = P.HarmonyBrain(sr=SR, header_path=HEADER).process(
            sf.read(str(TEST_IN / "synth_chromatic_cluster_48k.wav"), dtype="float64")[0],
            harmony_mode="ADAPT")
        plots = {}
        if res_rach is not None:
            plots["ml_tracking_rachmaninov"] = plot_rachmaninov(res_rach, PLOTS / "ml_tracking_rachmaninov_3a.png")
        plots["ml_probes_chord_change_cluster"] = plot_probes(res_cc, res_cl, PLOTS / "ml_chord_change_cluster_3a.png")
        plots["strings_bark_mask"] = plot_strings_bark(PLOTS / "strings_bark_mask_spectrum_3a.png")
        plots["ml_ood_odin2_matrix"] = plot_ood_matrix(ood, PLOTS / "ml_ood_odin2_matrix_3a.png")
        diagnostics["plots"] = plots
    except Exception as e:
        import traceback
        traceback.print_exc()
        diagnostics["plots"] = {"error": str(e)}

    # Audition gate: >=12 files, all 48k float32 stereo, RMS -18, peak <= -1
    try:
        man = diagnostics["audition"]["manifest"]
        checks = []
        for fn, info in man.items():
            p = AUD / fn
            inf = sf.info(str(p))
            checks.append(p.exists() and inf.samplerate == SR and inf.channels == 2
                          and inf.subtype == "FLOAT"
                          and abs(info["rms_dbfs"] + 18.0) <= 0.2
                          and info["peak_dbfs"] <= -0.99)
        aud_ok = (len(man) >= 12 and all(checks))
        gate_detail = {"count": len(man), "all_valid": bool(all(checks)),
                       "min_rms_dbfs": min(i["rms_dbfs"] for i in man.values()),
                       "max_peak_dbfs": max(i["peak_dbfs"] for i in man.values()),
                       "files": sorted(man.keys())}
    except Exception as e:
        aud_ok = False
        gate_detail = {"error": str(e)}
    gate("audition_wavs_12_15_float32_rms18_peak", aud_ok, gate_detail)

    # Summarize
    passed = sum(1 for g in gates.values() if g["status"] == "PASS")
    failed = sum(1 for g in gates.values() if g["status"] == "FAIL")
    summary = {"passed": passed, "failed": failed, "total": len(gates), "all_pass": failed == 0}
    result = {
        "iteration": "3A",
        "out": str((PLOTS / "validation_iter_3a.json").relative_to(ROOT)),
        "summary": summary,
        "gates": gates,
        "diagnostics": diagnostics,
        "elapsed_s": round(time.time() - t_start, 2),
    }
    out_path = PLOTS / "validation_iter_3a.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    # print compact summary
    printable = {
        "out": result["out"],
        "summary": summary,
        "gates": {k: v["status"] for k, v in gates.items()},
        "elapsed_s": result["elapsed_s"],
    }
    print(json.dumps(printable, ensure_ascii=False, indent=2), flush=True)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
