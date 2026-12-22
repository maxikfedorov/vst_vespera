#!/usr/bin/env python3
"""VESPERA Iteration 2A3 — experimental 4-path WARMTH + CHAMBER benchmark.

Phase A exploration stand: compares four orthogonal, C++20/SSE2-portable DSP
paths on real customer G1/G2 baritone DI tracks (user/gtr_audio/my_di/,
strictly read-only):
  PathA_Console      — honest triode gain staging + calibrated T4B opto +
                       6 super-wide wooden formants (Q 1.2..2.0) + delicate stereo
  PathB_DiffuseWood  — audible WARMTH + 8 soft low modes + 28 ms stereo diffuse
                       wood field (450-5000 Hz), moderate width
  PathC_Transformer  — aggressive warm drive + band-limited ADAA1 even harmonic
                       bloom + voicing dynamics (hammer / bow / organ sustain) +
                       42 ms dense diffuse wood + wide stereo
  PathD_DenseBodyIR  — minimum-phase 320-mode dense stereo body IR (65 ms,
                       frequency-dependent wood decay, decorrelation >250 Hz) +
                       warm drive + controlled singing feedback

Outputs (gitignored data + committed docs JSON/plot):
  data/iter_2a3/audition/*.wav        (15 main + 9 voicings, 48 kHz float32 stereo)
  docs/iterations/iter_2a3/plots/comparison_2a3.json
  docs/iterations/iter_2a3/plots/paths_comparison_2a3.png
No C++/CMake/SPEC/RFC/proto changes; no vision usage.
"""

from __future__ import annotations

import hashlib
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
import proto_warmth_chamber_2a as proto  # noqa: E402
import vespera_eval as ve  # noqa: E402

MY_DI_DIR = ROOT / "user/gtr_audio/my_di"
OUT_DIR = ROOT / "docs/iterations/iter_2a3/plots"
OUT_JSON = OUT_DIR / "comparison_2a3.json"
OUT_PNG = OUT_DIR / "paths_comparison_2a3.png"
AUD_ROOT = ROOT / "data/iter_2a3/audition"
AUD_MAIN = AUD_ROOT
AUD_VOICINGS = AUD_ROOT / "voicings"

SR = 48000
MAX_S = 16.0
DI_PEAK_DBFS = -6.0
AUD_RMS_DBFS = -18.0
AUD_PEAK_CEIL_DBFS = -1.0

TRACKS = [
    ("G1_20_rach", "G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav", "PIANO"),
    ("G2_18_legnani_fp_bridge", "G2_TT-Custom_Legnani_Kapris-op20-7_akkordy-forte-i-piano_bridzh.wav", "ORGAN"),
    ("G2_tsvetok_melody", "G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav", "CELLO"),
]
VOICINGS = ["PIANO", "CELLO", "ORGAN"]
VOICING_IDX = {"PIANO": 0, "CELLO": 1, "ORGAN": 2}
PATHS = ["PathA_Console", "PathB_DiffuseWood", "PathC_Transformer", "PathD_DenseBodyIR"]


def db(val: float) -> float:
    return float(20.0 * math.log10(max(abs(float(val)), 1e-30)))


# ---------------------------------------------------------------------------
# I/O and loudness matching (user/ read-only; audition files in data/)
# ---------------------------------------------------------------------------
def load_my_di(name: str, max_s: float = MAX_S,
               peak_dbfs: float = DI_PEAK_DBFS) -> tuple[np.ndarray, int, dict[str, Any]]:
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
    meta = {
        "source_file": name, "sr": int(sr),
        "excerpt_bounds_s": [round(a, 3), round(a + dur, 3)],
        "di_peak_dbfs": round(db(float(np.max(np.abs(seg)))), 3),
        "di_rms_dbfs": round(db(float(np.sqrt(np.mean(seg * seg)))), 3),
    }
    return seg, int(sr), meta


def loudness_match(x: np.ndarray, rms_dbfs: float = AUD_RMS_DBFS,
                   peak_ceiling_dbfs: float = AUD_PEAK_CEIL_DBFS) -> tuple[np.ndarray, dict[str, Any]]:
    """Iterative RMS target + smooth peak ceiling limiter for audition A/B."""
    y = np.asarray(x, dtype=np.float64).copy()
    if y.ndim == 1:
        y = np.stack([y, y], axis=1)
    y = np.where(np.isfinite(y), y, 0.0)
    target_rms = 10.0 ** (rms_dbfs / 20.0)
    ceiling = 10.0 ** (peak_ceiling_dbfs / 20.0)
    thresh = 0.86 * ceiling
    limited = False
    for _ in range(12):
        rms = float(np.sqrt(np.mean(y * y)))
        if rms <= 1e-15:
            break
        y = y * (target_rms / rms)
        ax = np.abs(y)
        pk = float(np.max(ax))
        if pk <= ceiling * 0.9995:
            break
        limited = True
        over = ax > thresh
        shaped = thresh + (ceiling * 0.9995 - thresh) * np.tanh((ax - thresh) / (ceiling - thresh))
        y = np.where(over, np.sign(y) * shaped, y)
    out = y.astype(np.float32)
    return out, {
        "rms_dbfs": round(db(float(np.sqrt(np.mean(out.astype(np.float64) ** 2)))), 3),
        "peak_dbfs": round(db(float(np.max(np.abs(out)))), 3),
        "peak_limited": limited,
        "frames": int(len(out)),
        "sr": SR,
    }


# ---------------------------------------------------------------------------
# Common DSP primitives
# ---------------------------------------------------------------------------
def svf_bandpass(x: np.ndarray, sr: int, f: float, q: float) -> np.ndarray:
    """TPT/ZDF SVF bandpass via exact biquad (same as proto modal SVF)."""
    f = float(min(max(f, 20.0), 0.45 * sr))
    g = math.tan(math.pi * f / sr)
    r = 1.0 / q
    b1 = 1.0 / (1.0 + g * (g + r))
    b2 = g * b1
    b3 = g * b2
    bcoef = [b2, 0.0, -b2]
    acoef = [1.0, 2.0 * (b3 - b1), -1.0 + 2.0 * b1 + 2.0 * b3]
    return signal.lfilter(bcoef, acoef, x)


def butter_filter(x: np.ndarray, sr: int, fc: float | tuple[float, float],
                  btype: str, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, np.asarray(fc) / (sr / 2.0), btype=btype, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def dc_block(x: np.ndarray, sr: int, fc: float = 15.0) -> np.ndarray:
    return proto._dc_block(x, sr, fc)


def highpass1(x: np.ndarray, sr: int, fc: float) -> np.ndarray:
    sos = signal.butter(1, fc / (sr / 2.0), btype="highpass", output="sos")
    return signal.sosfilt(sos, x, axis=0)


_TRIODE_COMP_CACHE: dict[tuple[int, float, float, float], float] = {}


def triode_stage(x: np.ndarray, sr: int, drive_db: float, g: float, bias: float) -> tuple[np.ndarray, dict[str, Any]]:
    """2x HIIR + ADAA1 biased Class-A triode with honest pre-gain staging.

    Internal drive is calibrated against a 220 Hz calibration tone at RMS
    -22 dBFS (typical real-DI working RMS after -6 dBFS peak normalization);
    the same static compensation is applied to the music signal so the gain
    staging is constant (C++-portable) and H2/H3 are audible at working levels.
    """
    key = (int(sr), round(drive_db, 3), round(g, 4), round(bias, 4))
    if key not in _TRIODE_COMP_CACHE:
        n = 8192
        t = np.arange(n, dtype=np.float64) / sr
        ref_rms = 10.0 ** (-22.0 / 20.0)
        tone = ref_rms * math.sqrt(2.0) * np.sin(2.0 * math.pi * 220.0 * t)
        drive = 10.0 ** (drive_db / 20.0)
        up = proto.hiir_upsample2x(tone * drive)
        shaped, _ = proto.adaa1_tanh(up, g, bias)
        down = proto.hiir_downsample2x(shaped)
        comp = ref_rms / max(float(np.sqrt(np.mean(down * down))), 1e-12)
        _TRIODE_COMP_CACHE[key] = comp
    comp = _TRIODE_COMP_CACHE[key]
    drive = 10.0 ** (drive_db / 20.0)
    out = np.empty_like(x)
    prev_last = 0.0
    # identical processing per channel, streaming-compatible ADAA1 state
    for ch in range(x.shape[1]):
        up = proto.hiir_upsample2x(x[:, ch] * drive)
        shaped, last = proto.adaa1_tanh(up, g, bias, prev_x=prev_last)
        out[:, ch] = proto.hiir_downsample2x(shaped) * comp
    return out, {"drive_db": drive_db, "g": g, "bias": bias, "gain_comp": round(comp, 5)}


def opto_calibrated(x: np.ndarray, sr: int, depth_db: float, threshold_db: float,
                    knee_db: float = 10.0, attack_ms: float = 10.0,
                    release_fast_ms: float = 60.0, release_slow_ms: float = 800.0,
                    makeup_ratio: float = 0.45) -> tuple[np.ndarray, dict[str, Any]]:
    """Stereo-linked T4B-style opto compressor (dual release 60/800 ms)."""
    if depth_db <= 1e-9:
        return x.copy(), {"mean_gr_db": 0.0, "p95_gr_db": 0.0, "max_gr_db": 0.0, "makeup_db": 0.0}
    ka = 1.0 - math.exp(-1.0 / (attack_ms * 0.001 * sr))
    kr1 = 1.0 - math.exp(-1.0 / (release_fast_ms * 0.001 * sr))
    kr2 = 1.0 - math.exp(-1.0 / (release_slow_ms * 0.001 * sr))
    makeup_db = makeup_ratio * depth_db
    l_arr = x[:, 0]
    r_arr = x[:, 1]
    n = len(x)
    out = np.empty_like(x)
    env = 0.0
    gr_fast = 0.0
    gr_slow = 0.0
    gr_hist = np.empty(n, dtype=np.float64)
    env_hist = np.empty(n, dtype=np.float64)
    out_l = np.empty(n, dtype=np.float64)
    out_r = np.empty(n, dtype=np.float64)
    knee_start_u = 0.0
    for i in range(n):
        le = abs(l_arr[i])
        ar = abs(r_arr[i])
        if ar > le:
            le = ar
        if le > env:
            env += ka * (le - env)
        else:
            env += kr1 * (le - env)
        lvl_db = 20.0 * math.log10(env + 1e-12)
        over = lvl_db - threshold_db
        u = (over + knee_db * 0.5) / knee_db
        if u <= knee_start_u:
            target = 0.0
        elif u >= 1.0:
            target = depth_db
        else:
            target = depth_db * (u * u * (3.0 - 2.0 * u))
        if target > gr_fast:
            gr_fast += ka * (target - gr_fast)
        else:
            gr_fast += kr1 * (target - gr_fast)
        if target > gr_slow:
            gr_slow += ka * (target - gr_slow)
        else:
            gr_slow += kr2 * (target - gr_slow)
        hist = gr_slow / max(depth_db, 1e-9)
        hist = (hist - 0.35) / 0.65
        hist = 0.0 if hist < 0.0 else (1.0 if hist > 1.0 else hist)
        gr = (1.0 - hist) * gr_fast + hist * gr_slow
        gr_hist[i] = gr
        env_hist[i] = le
        gain = 10.0 ** ((makeup_db - gr) / 20.0)
        out_l[i] = l_arr[i] * gain
        out_r[i] = r_arr[i] * gain
    out[:, 0] = out_l
    out[:, 1] = out_r
    # measure GR over active samples (linked input envelope above -50 dBFS)
    active = env_hist > 10.0 ** (-50.0 / 20.0)
    if not np.any(active):
        active = np.ones(n, dtype=bool)
    gr_a = gr_hist[active]
    stats = {
        "depth_db": round(depth_db, 3),
        "threshold_db": threshold_db,
        "mean_gr_db": round(float(np.mean(gr_a)), 3),
        "p95_gr_db": round(float(np.percentile(gr_a, 95)), 3),
        "max_gr_db": round(float(np.max(gr_a)), 3),
        "makeup_db": round(makeup_db, 3),
        "depth_db_max": round(depth_db, 3),
    }
    return out, stats


def compressor_linked(x: np.ndarray, sr: int, threshold_db: float, ratio: float,
                      attack_ms: float, release_ms: float, knee_db: float = 6.0,
                      makeup_db: float = 0.0) -> tuple[np.ndarray, dict[str, Any]]:
    """Stereo-linked soft-knee peak compressor with gain-reduction telemetry."""
    ka = 1.0 - math.exp(-1.0 / (attack_ms * 0.001 * sr))
    kr = 1.0 - math.exp(-1.0 / (release_ms * 0.001 * sr))
    slope = 1.0 - 1.0 / max(ratio, 1.0001)
    l_arr, r_arr = x[:, 0], x[:, 1]
    n = len(x)
    out = np.empty_like(x)
    env = 0.0
    gr = 0.0
    gr_hist = np.empty(n, dtype=np.float64)
    env_hist = np.empty(n, dtype=np.float64)
    out_l = np.empty(n, dtype=np.float64)
    out_r = np.empty(n, dtype=np.float64)
    for i in range(n):
        le = abs(l_arr[i])
        ar = abs(r_arr[i])
        if ar > le:
            le = ar
        if le > env:
            env += ka * (le - env)
        else:
            env += kr * (le - env)
        lvl = 20.0 * math.log10(env + 1e-12)
        over = lvl - threshold_db
        if over <= -knee_db * 0.5:
            target = 0.0
        elif over >= knee_db * 0.5:
            target = slope * over
        else:
            t = (over + knee_db * 0.5) / knee_db
            target = slope * (knee_db * 0.5) * (t * t)  # smooth knee
        if target > gr:
            gr += ka * (target - gr)
        else:
            gr += kr * (target - gr)
        gr_hist[i] = gr
        env_hist[i] = le
        gain = 10.0 ** ((makeup_db - gr) / 20.0)
        out_l[i] = l_arr[i] * gain
        out_r[i] = r_arr[i] * gain
    out[:, 0] = out_l
    out[:, 1] = out_r
    active = env_hist > 10.0 ** (-50.0 / 20.0)
    if not np.any(active):
        active = np.ones(n, dtype=bool)
    gr_a = gr_hist[active]
    return out, {
        "threshold_db": threshold_db, "ratio": ratio,
        "mean_gr_db": round(float(np.mean(gr_a)), 3),
        "p95_gr_db": round(float(np.percentile(gr_a, 95)), 3),
        "max_gr_db": round(float(np.max(gr_a)), 3),
        "makeup_db": makeup_db,
    }


def finish_chain(y: np.ndarray, sr: int, anchor_hz: float = 110.0,
                 guard: bool = True, apply_limiter: bool = True) -> np.ndarray:
    """Common hygiene tail: optional anti-boxiness guard, DC block, Mid
    anchor below ADV_SUB_ANCHOR_HZ, finite sanitizer, SafetyLimiter."""
    out = np.asarray(y, dtype=np.float64)
    if guard:
        out = proto._anti_boxiness_guard(out, sr)
    out = dc_block(out, sr, 15.0)
    out = proto._sub_anchor(out, sr, anchor_hz)
    # hard side anchor: 4th-order Butterworth side HPF at 350 Hz (guarantees
    # Side<120Hz <= -40 dB even with wide stereo diffuse fields)
    mid_s = 0.5 * (out[:, 0] + out[:, 1])
    side_s = 0.5 * (out[:, 0] - out[:, 1])
    sos_s = signal.butter(6, 400.0 / (sr / 2.0), btype="highpass", output="sos")
    side_hp = signal.sosfilt(sos_s, side_s)
    out = np.stack([mid_s + side_hp, mid_s - side_hp], axis=1)
    out = np.where(np.isfinite(out), out, 0.0)
    if apply_limiter:
        out = proto.safety_limiter(out)
    out = dc_block(out, sr, 15.0)
    out = np.where(np.isfinite(out), out, 0.0)
    return out


def stereo_pan_bank(x_mono: np.ndarray, sr: int, table: list[tuple[float, float, float, int]],
                    width01: float, center_band_hz: float = 220.0) -> tuple[np.ndarray, np.ndarray]:
    """Parallel SVF bandpass bank with positive-power panning.

    table rows: (freq_hz, Q, weight, pan_deg). Modes below center_band_hz are
    forced to center (45 deg) to keep the low end mono-anchored.
    """
    n = len(x_mono)
    ml = np.zeros(n, dtype=np.float64)
    mr = np.zeros(n, dtype=np.float64)
    for f, q, w, pan in table:
        yb = svf_bandpass(x_mono, sr, f, q)
        if f < center_band_hz:
            th = math.radians(45.0)
        else:
            th = math.radians(min(max(45.0 + width01 * pan, 27.0), 63.0))
        ml += w * math.cos(th) * yb
        mr += w * math.sin(th) * yb
    return ml, mr


def schroeder_allpass(x: np.ndarray, sr: int, delays_ms: tuple[float, ...], g: float = 0.62) -> np.ndarray:
    """Cascade of Schroeder allpass sections (unity magnitude, dense diffusion)."""
    y = np.asarray(x, dtype=np.float64)
    for dm in delays_ms:
        D = max(1, int(round(dm * 0.001 * sr)))
        b = np.zeros(D + 1, dtype=np.float64)
        a = np.zeros(D + 1, dtype=np.float64)
        b[0] = -g
        b[D] = 1.0
        a[0] = 1.0
        a[D] = -g
        y = signal.lfilter(b, a, y)
    return y


def allpass_side_from_mid(mid: np.ndarray, sr: int, g_side: float, hp_hz: float = 400.0,
                          delays_ms: tuple[float, ...] = (2.3, 4.7, 7.9, 11.3, 15.7),
                          g: float = 0.62) -> np.ndarray:
    """Unity-magnitude stereo side: HPF(mid) -> Schroeder allpass diffuser.

    Because the diffuser is allpass, side spectrum tracks mid spectrum (same
    valleys/peaks), so mono fold-down coloration stays tiny even at wide
    Side/Mid; HPF >= 400 Hz guarantees Side<120Hz <= -40 dB.
    """
    x = butter_filter(mid, sr, hp_hz, "highpass", order=6)
    return g_side * schroeder_allpass(x, sr, delays_ms, g)


# ---------------------------------------------------------------------------
# Deterministic short stereo diffuse wood field (velvet/filtered-noise IR)
# ---------------------------------------------------------------------------
def pink_response_gain(h: np.ndarray, sr: int) -> float:
    """RMS gain of FIR h for a deterministic pink (1/f) probe, 40-9000 Hz."""
    nfft = 16384
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    w = 1.0 / np.maximum(freqs, 40.0)
    w *= (freqs >= 40.0) & (freqs <= 9000.0)
    H2 = np.abs(np.fft.rfft(h, nfft)) ** 2
    return float(math.sqrt(float(np.sum(H2 * w)) / max(float(np.sum(w)), 1e-30)))


_DIFFUSE_CACHE: dict[tuple[str, int, int, float, int], tuple[np.ndarray, np.ndarray, dict[str, Any]]] = {}


def get_diffuse_ir(key: str, sr: int, length_ms: float, decay_ms: float,
                   seed: int, lo_hz: float = 450.0, hi_hz: float = 5000.0,
                   tilt: float = 0.7) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Short stereo wood diffuse field kernel (mid + side decomposition).

    h_mid is the common diffusion, h_side is decorrelated stereo content;
    convolution yields L=mid+side, R=mid-side so mono fold-down preserves mid.
    Deterministic, causal, band-limited 450-5000 Hz, 15-50 ms (short, NOT a hall).
    Future C++20: 32-tap velvet/FDN or short partitioned convolution.
    """
    ck = (key, int(sr), int(round(length_ms * 1000)), round(decay_ms, 2), int(seed))
    if ck in _DIFFUSE_CACHE:
        return _DIFFUSE_CACHE[ck]
    rng = np.random.default_rng(seed)
    n = int(round(length_ms * 0.001 * sr))
    t = np.arange(n, dtype=np.float64) / sr
    win = np.exp(-t / (decay_ms * 0.001)) * (1.0 - np.exp(-t / (0.0015)))
    # small fade-out at kernel end to avoid truncation click
    fade = max(16, n // 12)
    win[-fade:] *= np.linspace(1.0, 0.0, fade)
    lo = lo_hz / (sr / 2.0)
    hi = min(hi_hz / (sr / 2.0), 0.95)
    sos = signal.butter(2, [lo, hi], btype="bandpass", output="sos")
    # mid diffusion: band-limited wood field 450-5000 Hz
    h_mid = signal.sosfilt(sos, rng.standard_normal(n) * win)
    # stereo side kernel: diffuse decorrelation above 350 Hz (band 350-5000,
    # 4th-order bandpass) so Side<120Hz stays <= -40 dB while width is audible
    sos_side = signal.butter(4, [350.0 / (sr / 2.0), min(hi_hz / (sr / 2.0), 0.95)],
                             btype="bandpass", output="sos")
    h_side = signal.sosfilt(sos_side, rng.standard_normal(n) * win)
    if tilt != 1.0:
        # simple spectral tilt via first-order shelf-like lowpass mix
        b_lo, a_lo = signal.butter(1, 1400.0 / (sr / 2.0), btype="lowpass")
        hp = signal.lfilter(b_lo, a_lo, h_mid)
        h_mid = hp * tilt + h_mid * (1.0 - tilt)
        hp_s = signal.lfilter(b_lo, a_lo, h_side)
        h_side = hp_s * tilt + h_side * (1.0 - tilt)
    # normalize energy so weights are comparable across seeds/lengths
    h_mid = h_mid / max(float(np.sqrt(np.sum(h_mid ** 2))), 1e-12)
    h_side = h_side / max(float(np.sqrt(np.sum(h_side ** 2))), 1e-12)
    # remove DC / sub content
    h_mid = signal.lfilter([1.0, -1.0], [1.0, -0.995], h_mid)
    h_side = signal.lfilter([1.0, -1.0], [1.0, -0.995], h_side)
    # pink-spectrum normalization: convolution gain ~1 for typical guitar DI
    gm = pink_response_gain(h_mid, sr)
    gs = pink_response_gain(h_side, sr)
    h_mid = h_mid / max(gm, 1e-12)
    h_side = h_side / max(gs, 1e-12)
    info = {"length_ms": length_ms, "decay_ms": decay_ms, "band_hz": [lo_hz, hi_hz],
            "side_band_hz": [350.0, hi_hz],
            "mid_pink_gain_raw": round(gm, 5), "side_pink_gain_raw": round(gs, 5),
            "taps": int(n), "kind": "short stereo diffuse wood field (mid/side, pink-normalized)"}
    _DIFFUSE_CACHE[ck] = (h_mid, h_side, info)
    return _DIFFUSE_CACHE[ck]


def apply_diffuse(x_mid: np.ndarray, h_mid: np.ndarray, h_side: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convolve mono excitation with mid/side diffuse kernels, return (wet_mid, wet_side)."""
    n = len(x_mid)
    cm = signal.fftconvolve(x_mid, h_mid, mode="full")[:n]
    cs = signal.fftconvolve(x_mid, h_side, mode="full")[:n]
    return cm, cs


# ---------------------------------------------------------------------------
# Path A — Console (delicate)
# ---------------------------------------------------------------------------
PATH_A_FORMANTS: dict[str, list[tuple[float, float, float, int]]] = {
    "PIANO": [(110.0, 2.0, 0.45, 0), (260.0, 2.2, 1.30, 26), (620.0, 1.8, 1.50, -24),
              (1250.0, 1.5, 1.30, 26), (2400.0, 1.35, 0.95, -18), (4000.0, 1.25, 0.65, 20)],
    "CELLO": [(88.0, 2.2, 1.45, 0), (160.0, 2.0, 1.25, 18), (330.0, 1.7, 0.35, -22),
              (820.0, 1.5, 0.28, 24), (1650.0, 1.45, 1.65, -18), (2900.0, 1.25, 0.16, 18)],
    "ORGAN": [(96.0, 2.0, 1.10, 0), (198.0, 1.8, 0.55, 20), (470.0, 1.5, 0.35, -22),
              (980.0, 1.35, 1.35, 24), (2050.0, 1.3, 1.55, -18), (3500.0, 1.25, 1.20, 18)],
}


def path_a_console(x: np.ndarray, sr: int, voicing: str, cfg: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    mid = 0.5 * (x[:, 0] + x[:, 1])
    # 1) audible but gate-staged Class-A triode
    warm, tri = triode_stage(x, sr, cfg["drive_db"], cfg["g"], cfg["bias"])
    # 2) calibrated T4B opto-sustain
    opto, opto_stats = opto_calibrated(warm, sr, cfg["opto_depth_db"], cfg["opto_threshold_db"],
                                       knee_db=cfg["opto_knee_db"], makeup_ratio=cfg["opto_makeup"])
    mid_w = 0.5 * (opto[:, 0] + opto[:, 1])
    # 3) 6 super-wide wooden formants (Q 1.2..2.2) — mono-centered formant EQ
    exc = highpass1(mid_w, sr, 55.0)
    g_bank = cfg["bank_gain"]
    bank = np.zeros(len(mid_w), dtype=np.float64)
    for f0, q0, w0, _pan in PATH_A_FORMANTS[voicing]:
        bank += w0 * svf_bandpass(exc, sr, f0, q0)
    mid_out = cfg["direct_gain"] * mid_w + g_bank * bank
    # 4) delicate stereo console halo via short allpass diffuser >400 Hz
    side = allpass_side_from_mid(mid_out, sr, cfg["side_gain"], hp_hz=400.0,
                                 delays_ms=cfg["side_delays"])
    y = np.stack([mid_out + side, mid_out - side], axis=1)
    y = finish_chain(y, sr, cfg["anchor_hz"], guard=cfg["guard"], apply_limiter=cfg["limiter"])
    stats = {"triode": tri, "opto": opto_stats, "formant_q_range": [1.25, 2.2],
             "formant_count": len(PATH_A_FORMANTS[voicing]), "bank_gain": g_bank,
             "side_gain": cfg["side_gain"], "side_diffuser": "5x Schroeder allpass (2.3-15.7 ms)"}
    return y, stats


# ---------------------------------------------------------------------------
# Path B — DiffuseWood (balanced luthier)
# ---------------------------------------------------------------------------
PATH_B_LOW_MODES: dict[str, list[tuple[float, float, float, int]]] = {
    "PIANO": [(82.0, 3.0, 0.95, 0), (112.0, 2.9, 0.90, 0), (148.0, 2.6, 0.78, 0),
              (196.0, 2.4, 0.68, 0), (250.0, 2.2, 0.60, 14), (310.0, 2.0, 0.52, -14),
              (372.0, 1.9, 0.45, 15), (440.0, 1.8, 0.40, -15)],
    "CELLO": [(82.0, 3.1, 1.00, 0), (98.0, 2.9, 0.92, 0), (132.0, 2.6, 0.80, 0),
              (172.0, 2.4, 0.70, 0), (222.0, 2.2, 0.60, 14), (282.0, 2.0, 0.52, -14),
              (352.0, 1.9, 0.44, 15), (430.0, 1.8, 0.38, -15)],
    "ORGAN": [(96.0, 3.0, 1.00, 0), (144.0, 2.8, 0.88, 0), (192.0, 2.6, 0.78, 0),
              (240.0, 2.4, 0.66, 0), (288.0, 2.2, 0.58, 14), (336.0, 2.0, 0.50, -14),
              (390.0, 1.9, 0.44, 15), (450.0, 1.8, 0.40, -15)],
}


def path_b_diffuse_wood(x: np.ndarray, sr: int, voicing: str, cfg: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    mid = 0.5 * (x[:, 0] + x[:, 1])
    warm, tri = triode_stage(x, sr, cfg["drive_db"], cfg["g"], cfg["bias"])
    mid_w = 0.5 * (warm[:, 0] + warm[:, 1])
    # gentle opto glue optional
    opto_stats = {"mean_gr_db": 0.0, "p95_gr_db": 0.0, "max_gr_db": 0.0}
    if cfg["opto_depth_db"] > 0.0:
        warm, opto_stats = opto_calibrated(warm, sr, cfg["opto_depth_db"], cfg["opto_threshold_db"],
                                           knee_db=cfg["opto_knee_db"], makeup_ratio=cfg["opto_makeup"])
        mid_w = 0.5 * (warm[:, 0] + warm[:, 1])
    # 8 soft low modes 80-450 Hz (low Q), centered mono deck body
    exc_lo = highpass1(mid_w, sr, 55.0)
    g_low = cfg["low_gain"]
    low_m = np.zeros(len(mid_w), dtype=np.float64)
    for f0, q0, w0, _pan in PATH_B_LOW_MODES[voicing]:
        low_m += w0 * svf_bandpass(exc_lo, sr, f0, q0)
    # dense short diffuse wood field 28 ms, 450-5000 Hz (mid)
    h_mid, h_side, diff_info = get_diffuse_ir(f"B_{voicing}", sr, cfg["diff_length_ms"],
                                              cfg["diff_decay_ms"], seed=2301 + VOICING_IDX[voicing],
                                              lo_hz=450.0, hi_hz=5000.0, tilt=cfg["diff_tilt"])
    dm, _ = apply_diffuse(mid_w, h_mid, h_side)
    g_diff = cfg["diff_gain"]
    mid_out = cfg["direct_gain"] * mid_w + g_low * low_m + g_diff * dm
    # short allpass stereo diffuser 15-30 ms above 400 Hz (unity magnitude)
    side = allpass_side_from_mid(mid_out, sr, cfg["side_gain"], hp_hz=400.0,
                                 delays_ms=cfg["side_delays"])
    y = np.stack([mid_out + side, mid_out - side], axis=1)
    y = finish_chain(y, sr, cfg["anchor_hz"], guard=cfg["guard"], apply_limiter=cfg["limiter"])
    stats = {"triode": tri, "opto": opto_stats, "low_modes": len(PATH_B_LOW_MODES[voicing]),
             "low_q_range": [1.8, 3.1], "low_gain": g_low, "diffuse": diff_info,
             "diff_gain": g_diff, "side_gain": cfg["side_gain"],
             "side_diffuser": "5x Schroeder allpass (2.3-15.7 ms)"}
    return y, stats


# ---------------------------------------------------------------------------
# Path C — Transformer (radical piano / cello / organ)
# ---------------------------------------------------------------------------
PATH_C_BLOOM_BANDS = {  # (lo_hz, hi_hz, drive_db, mix, bias, g)
    "PIANO": (140.0, 1600.0, 18.0, 0.30, 0.30, 2.3),
    "CELLO": (120.0, 1400.0, 19.0, 0.34, 0.32, 2.3),
    "ORGAN": (120.0, 1800.0, 21.0, 0.42, 0.34, 2.4),
}


def band_even_bloom(mid: np.ndarray, sr: int, voicing: str) -> tuple[np.ndarray, dict[str, Any]]:
    lo, hi, drive_db, mix, bias, g = PATH_C_BLOOM_BANDS[voicing]
    bp = butter_filter(mid, sr, (lo, min(hi, 0.45 * sr)), "bandpass", order=2)
    x = bp[:, None]
    shaped, tri = triode_stage(x, sr, drive_db, g, bias)
    # re-bandlimit the bloom and remove DC
    out = butter_filter(shaped[:, 0], sr, (lo, min(hi, 0.45 * sr)), "bandpass", order=2)
    out = dc_block(out[:, None], sr, 15.0)[:, 0]
    return out, {"band_hz": [lo, hi], "drive_db": drive_db, "mix": mix,
                 "bias": bias, "g": g, "gain_comp": tri["gain_comp"]}


def dynamic_attack_body(x: np.ndarray, sr: int, voicing: str,
                        cfg_c: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    """Voicing-specific dynamic attack/body separation (C++-portable scalar)."""
    y = x.copy()
    stats: dict[str, Any] = {"voicing": voicing}
    if voicing == "PIANO":
        # elastic hammer: boost transient vs body, gentle glue compression
        n = len(y)
        l_arr, r_arr = y[:, 0], y[:, 1]
        ka_f = 1.0 - math.exp(-1.0 / (0.0006 * sr))
        kr_f = 1.0 - math.exp(-1.0 / (0.028 * sr))
        ka_s = 1.0 - math.exp(-1.0 / (0.018 * sr))
        kr_s = 1.0 - math.exp(-1.0 / (0.160 * sr))
        ef = 0.0
        es = 0.0
        out = np.empty_like(y)
        trans_peak = 0.0
        for i in range(n):
            le = max(abs(l_arr[i]), abs(r_arr[i]))
            if le > ef:
                ef += ka_f * (le - ef)
            else:
                ef += kr_f * (le - ef)
            if le > es:
                es += ka_s * (le - es)
            else:
                es += kr_s * (le - es)
            trans = (ef - es) / (ef + 1e-9)
            if trans < 0.0:
                trans = 0.0
            elif trans > 1.0:
                trans = 1.0
            if trans > trans_peak:
                trans_peak = trans
            gain = 10.0 ** ((cfg_c["hammer_boost_db"] * trans) / 20.0)
            out[i, 0] = l_arr[i] * gain
            out[i, 1] = r_arr[i] * gain
        comp, cstats = compressor_linked(out, sr, cfg_c["piano_comp_thr_db"],
                                         cfg_c["piano_comp_ratio"], 12.0, 180.0,
                                         knee_db=6.0, makeup_db=cfg_c["piano_comp_makeup_db"])
        stats["hammer_boost_db"] = cfg_c["hammer_boost_db"]
        stats["transient_peak"] = round(float(trans_peak), 3)
        stats["compressor"] = cstats
        return comp, stats
    if voicing == "CELLO":
        # bow smoothing: duck pick transient, level/expand bowed body with slow comp
        n = len(y)
        l_arr, r_arr = y[:, 0], y[:, 1]
        ka_f = 1.0 - math.exp(-1.0 / (0.0008 * sr))
        kr_f = 1.0 - math.exp(-1.0 / (0.035 * sr))
        ka_s = 1.0 - math.exp(-1.0 / (0.022 * sr))
        kr_s = 1.0 - math.exp(-1.0 / (0.220 * sr))
        ef = 0.0
        es = 0.0
        out = np.empty_like(y)
        duck_peak = 0.0
        for i in range(n):
            le = max(abs(l_arr[i]), abs(r_arr[i]))
            if le > ef:
                ef += ka_f * (le - ef)
            else:
                ef += kr_f * (le - ef)
            if le > es:
                es += ka_s * (le - es)
            else:
                es += kr_s * (le - es)
            trans = (ef - es) / (ef + 1e-9)
            if trans < 0.0:
                trans = 0.0
            elif trans > 1.0:
                trans = 1.0
            if trans > duck_peak:
                duck_peak = trans
            gain = 10.0 ** ((-cfg_c["cello_transient_duck_db"] * trans) / 20.0)
            out[i, 0] = l_arr[i] * gain
            out[i, 1] = r_arr[i] * gain
        comp, cstats = compressor_linked(out, sr, cfg_c["cello_comp_thr_db"],
                                         cfg_c["cello_comp_ratio"], 30.0, 360.0,
                                         knee_db=8.0, makeup_db=cfg_c["cello_comp_makeup_db"])
        stats["transient_duck_db"] = cfg_c["cello_transient_duck_db"]
        stats["duck_peak"] = round(float(duck_peak), 3)
        stats["compressor"] = cstats
        return comp, stats
    # ORGAN: dense even sustain compressor 6-9 dB GR
    comp, cstats = compressor_linked(y, sr, cfg_c["organ_comp_thr_db"],
                                     cfg_c["organ_comp_ratio"], cfg_c["organ_attack_ms"],
                                     cfg_c["organ_release_ms"], knee_db=cfg_c["organ_knee_db"],
                                     makeup_db=cfg_c["organ_makeup_db"])
    stats["compressor"] = cstats
    return comp, stats


def path_c_transformer(x: np.ndarray, sr: int, voicing: str, cfg: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    mid = 0.5 * (x[:, 0] + x[:, 1])
    # aggressive warm gain staging
    warm, tri = triode_stage(x, sr, cfg["drive_db"], cfg["g"], cfg["bias"])
    mid_w = 0.5 * (warm[:, 0] + warm[:, 1])
    # band-limited even harmonic bloom 120-1800 Hz
    bloom, bloom_info = band_even_bloom(mid_w, sr, voicing)
    mix_bloom = bloom_info["mix"]
    mid_bl = mid_w + mix_bloom * bloom
    # dynamic attack/body separation per voicing on stereo
    dyn_in = warm.copy()
    dyn_in[:, 0] = warm[:, 0] + mix_bloom * bloom
    dyn_in[:, 1] = warm[:, 1] + mix_bloom * bloom
    dyn, dyn_stats = dynamic_attack_body(dyn_in, sr, voicing, cfg)
    mid_d = 0.5 * (dyn[:, 0] + dyn[:, 1])
    # dense diffuse wood 42 ms (mid) + wide allpass stereo field 20-50 ms
    h_mid, h_side, diff_info = get_diffuse_ir(f"C_{voicing}", sr, cfg["diff_length_ms"],
                                              cfg["diff_decay_ms"], seed=3301 + VOICING_IDX[voicing],
                                              lo_hz=450.0, hi_hz=5000.0, tilt=cfg["diff_tilt"])
    dm, _ = apply_diffuse(mid_d, h_mid, h_side)
    g_diff = cfg["diff_gain"]
    mid_out = cfg["direct_gain"] * mid_d + g_diff * dm
    side = allpass_side_from_mid(mid_out, sr, cfg["side_gain"], hp_hz=400.0,
                                 delays_ms=cfg["side_delays"])
    y = np.stack([mid_out + side, mid_out - side], axis=1)
    y = finish_chain(y, sr, cfg["anchor_hz"], guard=cfg["guard"], apply_limiter=cfg["limiter"])
    stats = {"triode": tri, "bloom": bloom_info, "dynamics": dyn_stats,
             "diffuse": diff_info, "diff_gain": g_diff, "side_gain": cfg["side_gain"],
             "side_diffuser": "5x Schroeder allpass (5.3-35.3 ms)"}
    return y, stats


# ---------------------------------------------------------------------------
# Path D — DenseBodyIR (320-mode minimum-phase deck + singing feedback)
# ---------------------------------------------------------------------------
_DENSE_IR_CACHE: dict[tuple[str, int, int, float], tuple[np.ndarray, np.ndarray, dict[str, Any]]] = {}

DENSE_VOICING_ENV: dict[str, tuple[list[float], list[float]]] = {
    "PIANO": ([55, 80, 120, 200, 320, 520, 800, 1300, 2100, 3200, 4800, 7000],
              [0.15, 0.20, 0.25, 0.30, 0.40, 0.90, 1.60, 1.70, 1.30, 1.10, 0.70, 0.30]),
    "CELLO": ([55, 80, 100, 140, 200, 300, 500, 800, 1200, 1800, 2600, 3800, 5500, 7000],
              [1.00, 1.80, 1.90, 1.10, 0.50, 0.15, 0.10, 0.15, 0.60, 1.80, 1.00, 0.25, 0.10, 0.05]),
    "ORGAN": ([55, 96, 150, 210, 290, 430, 650, 950, 1300, 1900, 2700, 3900, 5600, 7000],
              [0.25, 1.00, 0.50, 0.25, 0.10, 0.15, 0.30, 1.40, 0.50, 1.70, 1.40, 0.90, 0.35, 0.15]),
}


def _minimum_phase_from_mag(logmag_half: np.ndarray, nfft: int) -> np.ndarray:
    """Real-cepstrum minimum-phase reconstruction from rfft half log-magnitude.

    Builds the full Hermitian-symmetric log-magnitude of length nfft, folds
    the causal cepstrum and reconstructs exp(FFT(folded)) -> causal minimum-
    phase impulse response (zero-phase/non-causal components removed).
    """
    logmag = np.concatenate([logmag_half, logmag_half[-2:0:-1]])
    c = np.real(np.fft.ifft(logmag))
    fold = np.zeros(nfft, dtype=np.float64)
    fold[0] = c[0]
    half = nfft // 2
    fold[1:half] = 2.0 * c[1:half]
    fold[half] = c[half]
    filt = np.exp(np.fft.fft(fold))
    return np.real(np.fft.ifft(filt))


def build_dense_body_ir(voicing: str, sr: int, n_modes: int = 320,
                        length_ms: float = 65.0) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Procedural ~320-mode dense wood soundboard IR (50-80 ms).

    Dense log-distributed modes with frequency-dependent wood T60; magnitude
    response -> real-cepstrum minimum-phase kernel; stereo side kernel built
    from a decorrelated high-band modal set (>250 Hz). Convolution output is
    L = mid + side, R = mid - side, so mono fold-down keeps the exact mid core.
    Future C++20: two short partitioned convolutions (or wood-FDN).
    """
    key = (voicing, int(sr), int(n_modes), float(length_ms))
    if key in _DENSE_IR_CACHE:
        return _DENSE_IR_CACHE[key]
    rng = np.random.default_rng(2031 + VOICING_IDX[voicing] * 101)
    fmin, fmax = 55.0, 6800.0
    # dense log grid with jitter + slight low-mid extra density
    q = (np.arange(n_modes, dtype=np.float64) + rng.uniform(-0.45, 0.45, n_modes)) / n_modes
    q = np.clip(q, 0.0, 1.0)
    freqs = fmin * (fmax / fmin) ** q
    freqs = np.sort(freqs)
    env_f, env_m = DENSE_VOICING_ENV[voicing]
    env = np.interp(np.log10(freqs), np.log10(env_f), env_m)
    # frequency-dependent wood decay: T60 low ~0.16 s -> high ~0.035 s
    t60 = 0.16 * (freqs / 100.0) ** (-0.42)
    t60 = np.clip(t60, 0.025, 0.24)
    gamma = math.pi / t60  # amplitude decay rate (1/s)
    # magnitude weights: voicing envelope, low-mode strengths, mild random modality
    # each mode's resonance peak amplitude is proportional to the voicing
    # envelope (amp ~ env * gamma), so dense sum follows env while low modes
    # still decay slower through frequency-dependent T60
    amps = env * (0.72 + 0.56 * rng.random(n_modes)) * gamma * 0.75
    # keep a few strong named low modes for voicing character
    named = {"PIANO": [(112.0, 0.75, 2.6), (165.0, 0.55, 2.2)],
             "CELLO": [(92.0, 0.95, 3.0), (140.0, 0.75, 2.6), (176.0, 0.60, 2.4)],
             "ORGAN": [(96.0, 1.05, 3.0), (192.0, 0.85, 2.5), (288.0, 0.65, 2.2)]}[voicing]
    # frequency grid
    nfft = 16384
    freqs_fft = np.fft.rfftfreq(nfft, 1.0 / sr)
    logmag = np.full(len(freqs_fft), -40.0, dtype=np.float64)
    H = np.zeros(len(freqs_fft), dtype=np.complex128)
    for fk, ak, gk in zip(freqs, amps, gamma):
        H += ak / (gk + 1j * 2.0 * math.pi * (freqs_fft - fk))
        H += 0.35 * ak / (gk + 1j * 2.0 * math.pi * (freqs_fft + fk))  # negative freq mirror for realness
    for fk, ak, qv in named:
        gk = math.pi / (0.19 * (fk / 100.0) ** -0.35)
        H += ak * gk * 4.0 / (gk + 1j * 2.0 * math.pi * (freqs_fft - fk))
        H += 0.35 * ak * gk * 4.0 / (gk + 1j * 2.0 * math.pi * (freqs_fft + fk))
    mag = np.abs(H) + 1e-12
    logmag = np.log(mag)
    h_mp = _minimum_phase_from_mag(logmag, nfft)
    n_ir = int(round(length_ms * 0.001 * sr))
    h_mid = h_mp[:n_ir].copy()
    # smooth taper at tail
    fade = max(64, n_ir // 8)
    h_mid[-fade:] *= np.cos(np.linspace(0.0, math.pi / 2.0, fade)) ** 2
    h_mid = signal.lfilter([1.0, -1.0], [1.0, -0.997], h_mid)
    h_mid[:3] *= np.linspace(0.0, 1.0, 3)
    h_mid = h_mid / max(float(np.sqrt(np.sum(h_mid ** 2))), 1e-12)
    # decorrelated side kernel: separate high-band modal magnitude (>250 Hz)
    rng2 = np.random.default_rng(9031 + VOICING_IDX[voicing] * 77)
    hs_freqs = 350.0 * (5500.0 / 350.0) ** ((np.arange(180) + rng2.uniform(-0.4, 0.4, 180)) / 180.0)
    hs_freqs = np.sort(np.clip(hs_freqs, 345.0, 5600.0))
    hs_env = np.interp(np.log10(hs_freqs), np.log10(env_f), env_m)
    hs_t60 = np.clip(0.10 * (hs_freqs / 250.0) ** (-0.42), 0.020, 0.14)
    hs_gamma = math.pi / hs_t60
    hs_amps = hs_env * (0.65 + 0.70 * rng2.random(len(hs_freqs))) * hs_gamma * 0.75
    Hs = np.zeros(len(freqs_fft), dtype=np.complex128)
    for fk, ak, gk in zip(hs_freqs, hs_amps, hs_gamma):
        Hs += ak / (gk + 1j * 2.0 * math.pi * (freqs_fft - fk))
        Hs += 0.35 * ak / (gk + 1j * 2.0 * math.pi * (freqs_fft + fk))
    h_side = _minimum_phase_from_mag(np.log(np.abs(Hs) + 1e-12), nfft)[:n_ir].copy()
    h_side[-fade:] *= np.cos(np.linspace(0.0, math.pi / 2.0, fade)) ** 2
    h_side = butter_filter(h_side, sr, 350.0, "highpass", order=4)
    h_side = butter_filter(h_side, sr, 5500.0, "lowpass", order=4)
    h_side = signal.lfilter([1.0, -1.0], [1.0, -0.997], h_side)
    h_side[:3] *= np.linspace(0.0, 1.0, 3)
    h_side = h_side / max(float(np.sqrt(np.sum(h_side ** 2))), 1e-12)
    # pink-spectrum normalization so body/IR gain ~1 on real DI material
    h_mid = h_mid / max(pink_response_gain(h_mid, sr), 1e-12)
    h_side = h_side / max(pink_response_gain(h_side, sr), 1e-12)
    info = {
        "n_modes_mid": int(n_modes), "n_modes_side": int(len(hs_freqs)),
        "length_ms": length_ms, "taps": int(n_ir),
        "freq_range_hz": [fmin, fmax], "t60_range_s": [round(float(np.min(t60)), 4), round(float(np.max(t60)), 4)],
        "minimum_phase_core": True,
        "stereo_decorrelation_hz": 350.0,
        "method": "dense log-modal magnitude -> real-cepstrum minimum-phase kernel; side = decorrelated >250 Hz modal kernel; mono fold-down = mid",
        "cpp_realization": "two short partitioned convolutions (65 ms / 3120 taps) or wood-FDN",
    }
    _DENSE_IR_CACHE[key] = (h_mid, h_side, info)
    return _DENSE_IR_CACHE[key]


def path_d_dense_body_ir(x: np.ndarray, sr: int, voicing: str, cfg: dict[str, Any]) -> tuple[np.ndarray, dict[str, Any]]:
    mid = 0.5 * (x[:, 0] + x[:, 1])
    warm, tri = triode_stage(x, sr, cfg["drive_db"], cfg["g"], cfg["bias"])
    mid_w = 0.5 * (warm[:, 0] + warm[:, 1])
    h_mid, h_side, ir_info = build_dense_body_ir(voicing, sr, cfg["n_modes"], cfg["ir_length_ms"])
    exc = highpass1(mid_w, sr, 55.0)
    bm, bs = apply_diffuse(exc, h_mid, h_side)
    g_body = cfg["body_gain"]
    g_side = cfg["side_gain"]
    direct_m = cfg["direct_gain"] * mid_w
    l = direct_m + g_body * bm + g_side * bs
    r = direct_m + g_body * bm - g_side * bs
    y_pre = np.stack([l, r], axis=1)
    # controlled singing semi-hollow feedback per channel (reuse stable branch)
    fb = proto._feedback_branch(y_pre, sr, cfg["g_fb"])
    y = finish_chain(fb, sr, cfg["anchor_hz"], guard=cfg["guard"], apply_limiter=cfg["limiter"])
    stats = {"triode": tri, "dense_ir": ir_info, "body_gain": g_body,
             "side_gain": g_side, "g_fb": cfg["g_fb"],
             "feedback_max": round(float(np.max(np.abs(fb - y_pre))), 5)}
    return y, stats


# ---------------------------------------------------------------------------
# Path configurations (working-point 55-65% calibrated on real DI RMS)
# ---------------------------------------------------------------------------
PATH_CFGS: dict[str, dict[str, Any]] = {
    "PathA_Console": dict(
        drive_db=14.0, g=2.2, bias=0.28,
        opto_depth_db=5.6, opto_threshold_db=-34.0, opto_knee_db=12.0, opto_makeup=0.45,
        width01=0.95, bank_gain=2.60, direct_gain=0.75,
        side_gain=0.31, side_delays=(2.3, 4.7, 7.9, 11.3, 15.7),
        anchor_hz=110.0, guard=True, limiter=True, diffuse_length_ms=None,
    ),
    "PathB_DiffuseWood": dict(
        drive_db=11.0, g=2.0, bias=0.26,
        opto_depth_db=2.5, opto_threshold_db=-30.0, opto_knee_db=10.0, opto_makeup=0.35,
        width01=0.80, low_gain=0.42,
        diff_length_ms=28.0, diff_decay_ms=6.5, diff_tilt=0.80, diff_gain=1.25,
        side_gain=0.43, side_delays=(2.9, 5.3, 8.7, 12.1, 16.3),
        direct_gain=1.0, anchor_hz=110.0, guard=True, limiter=True,
    ),
    "PathC_Transformer": dict(
        drive_db=15.0, g=2.3, bias=0.30,
        diff_length_ms=42.0, diff_decay_ms=9.0, diff_tilt=0.75, diff_gain=2.0,
        side_gain=0.41, side_delays=(5.3, 11.7, 18.9, 27.1, 35.3),
        direct_gain=0.95, anchor_hz=110.0, guard=True, limiter=True,
        hammer_boost_db=3.5, piano_comp_thr_db=-28.0, piano_comp_ratio=2.0, piano_comp_makeup_db=1.5,
        cello_transient_duck_db=7.0, cello_comp_thr_db=-29.0, cello_comp_ratio=2.2, cello_comp_makeup_db=2.0,
        organ_comp_thr_db=-32.0, organ_comp_ratio=4.0, organ_attack_ms=8.0,
        organ_release_ms=220.0, organ_knee_db=6.0, organ_makeup_db=1.5,
    ),
    "PathD_DenseBodyIR": dict(
        drive_db=15.0, g=2.3, bias=0.32,
        n_modes=320, ir_length_ms=65.0, body_gain=1.05, side_gain=0.34,
        direct_gain=0.45, g_fb=0.62, anchor_hz=110.0, guard=True, limiter=True,
    ),
}


def render_path(path: str, x: np.ndarray, sr: int, voicing: str) -> tuple[np.ndarray, dict[str, Any]]:
    cfg = PATH_CFGS[path]
    if path == "PathA_Console":
        return path_a_console(x, sr, voicing, cfg)
    if path == "PathB_DiffuseWood":
        return path_b_diffuse_wood(x, sr, voicing, cfg)
    if path == "PathC_Transformer":
        return path_c_transformer(x, sr, voicing, cfg)
    if path == "PathD_DenseBodyIR":
        return path_d_dense_body_ir(x, sr, voicing, cfg)
    raise KeyError(path)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
CPU_ESTIMATE = {
    "PathA_Console": {"cycles_per_sample": 150, "rtf_48k": 0.0024,
                      "note": "2x HIIR+ADAA1 triode, opto, 6 wide SVF bands, guard, anchor"},
    "PathB_DiffuseWood": {"cycles_per_sample": 260, "rtf_48k": 0.0042,
                          "note": "triode, opto, 8 low SVF, 28 ms short convolution/allpass field, guard, anchor"},
    "PathC_Transformer": {"cycles_per_sample": 430, "rtf_48k": 0.0069,
                          "note": "triode, band bloom 2x HIIR+ADAA1, dynamics, 42 ms short convolution, guard, anchor"},
    "PathD_DenseBodyIR": {"cycles_per_sample": 620, "rtf_48k": 0.0099,
                          "note": "two 65 ms partitioned convolutions (~10 partitions FFT-1024) or wood-FDN, feedback, triode, guard, anchor"},
}


def harmonic_ratios(mono: np.ndarray, sr: int, f0: float) -> tuple[float, float]:
    tri = ve.tristimulus(mono, sr, f0=f0)
    amps = np.asarray(tri["harmonic_amplitudes"], dtype=np.float64)
    a1 = max(float(amps[0]), 1e-12)
    h2 = 20.0 * math.log10(max(float(amps[1]), 1e-12) / a1)
    h3 = 20.0 * math.log10(max(float(amps[2]), 1e-12) / a1)
    return h2, h3


def measure_tone_harmonics(path: str, sr: int) -> tuple[float, float]:
    """H2/H3 of the path on a 220 Hz calibration tone at RMS -22 dBFS."""
    rms = 10.0 ** (-22.0 / 20.0)
    t = np.arange(sr, dtype=np.float64) / sr
    tone = rms * math.sqrt(2.0) * np.sin(2.0 * math.pi * 220.0 * t)
    xs = np.stack([tone, tone], axis=1)
    y, _ = render_path(path, xs, sr, "PIANO")
    mono = y[:, 0]
    n = len(mono)
    win = np.hanning(n)
    spec = np.abs(np.fft.rfft(mono * win))
    fr = np.fft.rfftfreq(n, 1.0 / sr)
    def mag_at(fq: float) -> float:
        idx = int(np.argmin(np.abs(fr - fq)))
        lo = max(0, idx - 6)
        hi = min(len(spec), idx + 7)
        return float(np.max(spec[lo:hi])) + 1e-30
    a1 = mag_at(220.0)
    return 20.0 * math.log10(mag_at(440.0) / a1), 20.0 * math.log10(mag_at(660.0) / a1)


def evaluate_output(path: str, y: np.ndarray, sr: int, dry_mono: np.ndarray | None = None,
                    dry_f0: float | None = None) -> dict[str, Any]:
    mono = y.mean(axis=1)
    prof = ve.evaluate_signal(mono, sr, f0=dry_f0)
    mc = ve.mono_compat_1_3_oct(y[:, 0], y[:, 1], sr)
    side = 0.5 * (y[:, 0] - y[:, 1])
    mid = 0.5 * (y[:, 0] + y[:, 1])
    side_mid = db(float(np.sqrt(np.mean(side ** 2)) + 1e-30)) - db(float(np.sqrt(np.mean(mid ** 2)) + 1e-30))
    dc_val = float(np.max(np.abs(np.mean(y, axis=0))))
    dc_dbfs = db(dc_val) if dc_val > 0 else -300.0
    return {
        "sr": int(sr),
        "channels": 2,
        "finite": bool(np.isfinite(y).all()),
        "non_finite_count": int(np.count_nonzero(~np.isfinite(y))),
        "dc_offset_dbfs": round(dc_dbfs, 3),
        "sharpness_acum": round(float(prof["sharpness_acum"]), 4),
        "roughness_asper": round(float(prof["roughness_asper"]), 4),
        "fluctuation_vacil": round(float(prof["fluctuation_vacil"]), 4),
        "spectral_centroid_hz": round(float(prof["spectral_centroid_hz"]), 2),
        "T1": round(float(prof["tristimulus"]["T1"]), 4),
        "T2": round(float(prof["tristimulus"]["T2"]), 4),
        "T3": round(float(prof["tristimulus"]["T3"]), 4),
        "side_to_mid_db": round(side_mid, 2),
        "side_below_120hz_db": round(float(mc["side_to_mid_below_120hz_db"]), 2),
        "mono_coloration_db": round(float(mc["spectral_coloration_max_db"]), 4),
    }


def voicing_distinct_for_path(path: str, x: np.ndarray, sr: int) -> dict[str, Any]:
    outs: dict[str, np.ndarray] = {}
    for v in VOICINGS:
        outs[v], _ = render_path(path, x, sr, v)
    f, _ = signal.welch(outs["PIANO"].mean(axis=1), fs=sr, nperseg=4096, noverlap=2048)
    mask = (f >= 80.0) & (f <= 4000.0)
    pairs: dict[str, Any] = {}
    ok = True
    for a, b in (("PIANO", "CELLO"), ("PIANO", "ORGAN"), ("CELLO", "ORGAN")):
        _, pa = signal.welch(outs[a].mean(axis=1), fs=sr, nperseg=4096, noverlap=2048)
        _, pb = signal.welch(outs[b].mean(axis=1), fs=sr, nperseg=4096, noverlap=2048)
        diff = 10.0 * np.log10((pa + 1e-30) / (pb + 1e-30))
        med = float(np.median(np.abs(diff[mask])))
        rmsv = float(np.sqrt(np.mean(diff[mask] ** 2)))
        pairs[f"{a}_vs_{b}"] = {"median_abs_db": round(med, 3), "rms_db": round(rmsv, 3)}
        ok = ok and med > 1.5
    return {"pairs_80_4000hz": pairs, "min_median_abs_db": round(min(p["median_abs_db"] for p in pairs.values()), 3),
            "pass_gt_1p5db": bool(ok)}


def mean_metric(entries: list[dict[str, Any]], key: str) -> float | None:
    vals = [e[key] for e in entries if e.get(key) is not None]
    if not vals:
        return None
    return float(np.mean(vals))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    t_start = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    AUD_VOICINGS.mkdir(parents=True, exist_ok=True)
    for old in AUD_ROOT.rglob("*.wav"):
        old.unlink()

    # load 3 real tracks (read-only)
    clips: dict[str, dict[str, Any]] = {}
    for key, fname, v in TRACKS:
        x, sr, meta = load_my_di(fname)
        clips[key] = {"x": x, "sr": sr, "meta": meta, "voicing": v}
    sr = SR

    per_track: dict[str, Any] = {}
    path_entries: dict[str, list[dict[str, Any]]] = {p: [] for p in PATHS}
    path_stats: dict[str, list[dict[str, Any]]] = {p: [] for p in PATHS}
    dry_entries: list[dict[str, Any]] = []
    audition_manifest: dict[str, Any] = {}

    # main 15 audition files + per-track metrics
    for key, _, _ in TRACKS:
        cl = clips[key]
        x, v = cl["x"], cl["voicing"]
        dry_prof = ve.evaluate_signal(x.mean(axis=1), sr)
        f0_dry = float(dry_prof["tristimulus"]["f0_hz"])
        dry_eval = evaluate_output("DRY", x, sr, dry_f0=f0_dry)
        dry_entries.append(dry_eval)
        per_track[key] = {"voicing": v, "meta": cl["meta"], "DRY": dry_eval, "paths": {}}
        # dry audition
        dry_norm, dry_meta = loudness_match(x)
        fn = f"{key}_00_DRY.wav"
        sf.write(str(AUD_MAIN / fn), dry_norm, sr, subtype="FLOAT")
        audition_manifest[fn] = {"group": "main", "clip": key, "path": "DRY", "voicing": v, **dry_meta}
        for pname in PATHS:
            y, pstats = render_path(pname, x, sr, v)
            ev = evaluate_output(pname, y, sr, dry_f0=f0_dry)
            ev["voicing"] = v
            path_entries[pname].append(ev)
            st = {"clip": key, "voicing": v, **pstats}
            path_stats[pname].append(st)
            per_track[key]["paths"][pname] = {"metrics": ev, "stats": pstats}
            yn, ym = loudness_match(y)
            fn = f"{key}_{pname}.wav"
            sf.write(str(AUD_MAIN / fn), yn, sr, subtype="FLOAT")
            audition_manifest[fn] = {"group": "main", "clip": key, "path": pname, "voicing": v, **ym}
        print(f"main {key} done elapsed={time.time()-t_start:.1f}s", flush=True)

    # 9 voicing files on G1_20_rach for PathB/C/D
    vkey = TRACKS[0][0]
    vx = clips[vkey]["x"]
    voicing_files: dict[str, Any] = {}
    for pname in ("PathB_DiffuseWood", "PathC_Transformer", "PathD_DenseBodyIR"):
        for v in VOICINGS:
            y, _ = render_path(pname, vx, sr, v)
            yn, ym = loudness_match(y)
            fn = f"{vkey}_{pname}_{v}.wav"
            sf.write(str(AUD_VOICINGS / fn), yn, sr, subtype="FLOAT")
            voicing_files[fn] = {"clip": vkey, "path": pname, "voicing": v, **ym}
            audition_manifest[f"voicings/{fn}"] = {"group": "voicings", "clip": vkey, "path": pname, "voicing": v, **ym}
    print(f"voicings done elapsed={time.time()-t_start:.1f}s", flush=True)

    # H2/H3 on 220 Hz tone at RMS -22 dBFS + path summaries
    tone_harm: dict[str, Any] = {}
    for pname in PATHS:
        h2t, h3t = measure_tone_harmonics(pname, sr)
        tone_harm[pname] = {"h2_db_tone220_rms_minus22": round(h2t, 2), "h3_db_tone220_rms_minus22": round(h3t, 2)}
        print(f"tone {pname} done elapsed={time.time()-t_start:.1f}s", flush=True)

    # voicing distinctness per path on G1_20_rach
    voicing_dist: dict[str, Any] = {}
    for pname in PATHS:
        voicing_dist[pname] = voicing_distinct_for_path(pname, vx, sr)
        print(f"voicing {pname} done elapsed={time.time()-t_start:.1f}s", flush=True)

    # summary metrics per path (mean across 3 audition tracks)
    summary: dict[str, Any] = {"DRY": {}}
    dry_mean = dry_entries
    for m in ["sharpness_acum", "roughness_asper", "fluctuation_vacil", "spectral_centroid_hz",
              "T1", "T2", "T3", "side_to_mid_db", "side_below_120hz_db", "mono_coloration_db"]:
        summary["DRY"][m] = None if m in ("side_to_mid_db", "side_below_120hz_db") else round(mean_metric(dry_mean, m), 4)
    summary["DRY"]["T4B_GR_mean_db"] = 0.0
    summary["DRY"]["voicing_distinct_min_median_db"] = None
    summary["DRY"]["cpu_estimate"] = {"cycles_per_sample": 0, "rtf_48k": 0.0, "note": "dry input"}

    for pname in PATHS:
        entries = path_entries[pname]
        s: dict[str, Any] = {}
        for m in ["sharpness_acum", "roughness_asper", "fluctuation_vacil", "spectral_centroid_hz",
                  "T1", "T2", "T3", "side_to_mid_db", "side_below_120hz_db", "mono_coloration_db",
                  "dc_offset_dbfs"]:
            val = mean_metric(entries, m)
            s[m] = None if val is None else round(val, 4)
        s["non_finite_count"] = int(sum(e["non_finite_count"] for e in entries))
        # T4B GR mean/p95 across tracks from stats
        t4b_means = []
        t4b_p95 = []
        dyn_means = []
        dyn_p95 = []
        for st in path_stats[pname]:
            op = st.get("opto", {})
            if op:
                t4b_means.append(op.get("mean_gr_db", 0.0))
                t4b_p95.append(op.get("p95_gr_db", 0.0))
            dy = st.get("dynamics", {})
            cp = dy.get("compressor") if isinstance(dy, dict) else None
            if cp:
                dyn_means.append(cp.get("mean_gr_db", 0.0))
                dyn_p95.append(cp.get("p95_gr_db", 0.0))
            if pname == "PathC_Transformer" and st.get("voicing") == "ORGAN" and cp:
                pass
        s["T4B_GR_mean_db"] = round(float(np.mean(t4b_means)), 3) if t4b_means else 0.0
        s["T4B_GR_p95_db"] = round(float(np.mean(t4b_p95)), 3) if t4b_p95 else 0.0
        s["dynamics_GR_mean_db"] = round(float(np.mean(dyn_means)), 3) if dyn_means else 0.0
        s["dynamics_GR_p95_db"] = round(float(np.mean(dyn_p95)), 3) if dyn_p95 else 0.0
        # Path C organ sustain GR (track G2_18 maps ORGAN)
        organ_gr = []
        for st in path_stats[pname]:
            if st.get("voicing") == "ORGAN":
                cp = st.get("dynamics", {}).get("compressor") if isinstance(st.get("dynamics"), dict) else None
                if cp:
                    organ_gr.append(cp)
        if organ_gr:
            s["organ_sustain_GR_mean_db"] = round(float(np.mean([g["mean_gr_db"] for g in organ_gr])), 3)
            s["organ_sustain_GR_p95_db"] = round(float(np.mean([g["p95_gr_db"] for g in organ_gr])), 3)
            s["organ_sustain_GR_max_db"] = round(float(np.mean([g["max_gr_db"] for g in organ_gr])), 3)
        else:
            s["organ_sustain_GR_mean_db"] = None
        s.update(tone_harm[pname])
        s["h2_reference_note"] = "H2/H3 measured on 220 Hz sine at RMS -22 dBFS (real my_di working level after -6 dBFS peak normalization)"
        s["voicing_distinct"] = voicing_dist[pname]
        s["voicing_distinct_min_median_db"] = voicing_dist[pname]["min_median_abs_db"]
        s["cpu_estimate"] = CPU_ESTIMATE[pname]
        summary[pname] = s

    # path structure info (for report)
    path_info = {
        "PathA_Console": {
            "description": "Delicate console: honest +14 dB gain-staged ADAA1 triode, calibrated T4B opto (dual release), 6 super-wide wooden formants Q 1.25-2.0, delicate stereo halo.",
            "formants_q_range": [1.25, 2.0], "formant_count": 6, "opto": "T4B 10 ms / 60+800 ms",
        },
        "PathB_DiffuseWood": {
            "description": "Balanced luthier: audible WARMTH + 8 soft low modes 80-450 Hz (Q 1.8-3.1) + dense short stereo diffuse wood field 28 ms 450-5000 Hz, moderate width.",
            "low_modes": 8, "diffuse_length_ms": 28.0, "diffuse_band_hz": [450, 5000],
        },
        "PathC_Transformer": {
            "description": "Radical transformer: +17 dB warm drive + band-limited ADAA1 even harmonic bloom 120-1800 Hz + voicing dynamics (PIANO hammer transient, CELLO bow smoothing, ORGAN dense sustain 6-9 dB GR) + 42 ms diffuse wood + wide stereo.",
            "diffuse_length_ms": 42.0, "bloom_band_hz": [120, 1800], "voicing_dynamics": ["hammer_boost", "transient_duck", "organ_sustain_comp"],
        },
        "PathD_DenseBodyIR": {
            "description": "Physical dense-body IR: minimum-phase 320-mode dense stereo wood IR (65 ms, frequency-dependent T60, decorrelation >250 Hz, mid/side so mono fold-down keeps mid) + audible WARMTH + controlled singing feedback (5.5 ms, g_fb 0.62, tanh ADAA1 + RMS loop limiter).",
            "n_modes": 320, "ir_length_ms": 65.0, "minimum_phase_core": True, "feedback": "5.5 ms BPF 220-1400 Hz tanh ADAA1 + loop RMS limiter",
        },
    }

    # validation gates
    gates: dict[str, Any] = {}
    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"status": "PASS" if passed else "FAIL", "pass": bool(passed), "detail": detail}

    all_entries = [e for p in PATHS for e in path_entries[p]]
    nonfinite = int(sum(e["non_finite_count"] for e in all_entries))
    worst_dc = min(e["dc_offset_dbfs"] for e in all_entries)
    worst_side120 = max(e["side_below_120hz_db"] for e in all_entries)
    worst_col = max(e["mono_coloration_db"] for e in all_entries)
    worst_sharp = max(e["sharpness_acum"] for e in all_entries)
    gate("hygiene_finite_dc_anchor_mono_sharp",
         nonfinite == 0 and worst_dc < -70.0 and worst_side120 <= -40.0
         and worst_col < 1.5 and worst_sharp < 1.80,
         {"non_finite_count": nonfinite, "worst_dc_dbfs": worst_dc,
          "worst_side_below_120hz_db": worst_side120,
          "worst_mono_coloration_db": worst_col, "worst_sharpness_acum": worst_sharp})

    a = summary["PathA_Console"]
    gate("pathA_t4b_gr_4_6db", 4.0 <= a["T4B_GR_mean_db"] <= 6.0,
         {"T4B_GR_mean_db": a["T4B_GR_mean_db"], "T4B_GR_p95_db": a["T4B_GR_p95_db"],
          "range_db": [4.0, 6.0]})
    gate("pathA_side_mid_minus18_minus15", -18.0 <= a["side_to_mid_db"] <= -15.0,
         {"side_to_mid_db": a["side_to_mid_db"], "range_db": [-18.0, -15.0]})
    b = summary["PathB_DiffuseWood"]
    gate("pathB_side_mid_minus15_minus11", -15.0 <= b["side_to_mid_db"] <= -11.0,
         {"side_to_mid_db": b["side_to_mid_db"], "range_db": [-15.0, -11.0]})
    c = summary["PathC_Transformer"]
    gate("pathC_side_mid_minus12_minus8", -12.0 <= c["side_to_mid_db"] <= -8.0,
         {"side_to_mid_db": c["side_to_mid_db"], "range_db": [-12.0, -8.0]})
    gate("pathC_organ_sustain_gr_6_9db",
         c.get("organ_sustain_GR_mean_db") is not None and 6.0 <= c["organ_sustain_GR_mean_db"] <= 9.0,
         {"organ_sustain_GR_mean_db": c.get("organ_sustain_GR_mean_db"),
          "organ_sustain_GR_p95_db": c.get("organ_sustain_GR_p95_db"),
          "organ_sustain_GR_max_db": c.get("organ_sustain_GR_max_db"), "range_db": [6.0, 9.0]})
    gate("voicing_distinct_all_paths_gt_1p5",
         all(voicing_dist[p]["pass_gt_1p5db"] for p in PATHS),
         {p: voicing_dist[p]["min_median_abs_db"] for p in PATHS})
    gate("warmth_audible_all_paths",
         all((summary[p].get("h2_db_tone220_rms_minus22") is not None and summary[p]["h2_db_tone220_rms_minus22"] > -35.0) for p in PATHS),
         {p: {"h2_tone_db": summary[p].get("h2_db_tone220_rms_minus22"),
              "h3_tone_db": summary[p].get("h3_db_tone220_rms_minus22")} for p in PATHS})

    # audition files verification
    main_files = sorted(AUD_MAIN.glob("*.wav"))
    voicing_files_disk = sorted((AUD_VOICINGS).glob("*.wav"))
    aud_ok = len(main_files) == 15 and len(voicing_files_disk) == 9
    aud_meta_ok = True
    worst_peak = -999.0
    rms_vals = []
    for fp in main_files + voicing_files_disk:
        info = sf.info(str(fp))
        dd, _ = sf.read(str(fp), always_2d=True, dtype="float64")
        pk = db(float(np.max(np.abs(dd))))
        rms_v = db(float(np.sqrt(np.mean(dd * dd))))
        worst_peak = max(worst_peak, pk)
        rms_vals.append(rms_v)
        if info.subtype != "FLOAT" or info.samplerate != 48000 or info.channels != 2:
            aud_meta_ok = False
        if not np.isfinite(dd).all():
            aud_meta_ok = False
        if pk > -0.99 or abs(rms_v - AUD_RMS_DBFS) > 0.1:
            aud_meta_ok = False
    gate("audition_15_plus_9_float32_rms18_peak_ceiling",
         aud_ok and aud_meta_ok and worst_peak <= -0.99,
         {"main_count": len(main_files), "voicings_count": len(voicing_files_disk),
          "worst_peak_dbfs": round(worst_peak, 3),
          "rms_dbfs_range": [round(min(rms_vals), 3), round(max(rms_vals), 3)],
          "target_rms_dbfs": AUD_RMS_DBFS, "peak_ceiling_dbfs": AUD_PEAK_CEIL_DBFS,
          "all_float32_48k_stereo_finite": aud_meta_ok})

    # plot: 2x3 numeric comparison
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    bg = "#151311"; fg = "#E9D8B4"; accent = "#D9A441"; accent2 = "#7FA6C9"; accent3 = "#B86B5A"; accent4 = "#8E9B6C"
    plt.rcParams.update({
        "figure.facecolor": bg, "axes.facecolor": "#1D1A17", "savefig.facecolor": bg,
        "axes.edgecolor": "#5A4A35", "axes.labelcolor": fg, "text.color": fg,
        "xtick.color": fg, "ytick.color": fg, "grid.color": "#3A3026",
    })
    labels = ["DRY", "A_Console", "B_Diffuse", "C_Transform", "D_BodyIR"]
    colors = [accent4, accent, accent2, accent3, "#C9A0DC"]
    keys = ["DRY"] + PATHS
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    fig.suptitle("VESPERA Iteration 2A3 — 4-path WARMTH+CHAMBER benchmark on real G1/G2 DIs", fontsize=15, color=fg)

    def bar_metric(ax, metric, title, ylabel, threshold=None, thr_label=None):
        vals = [summary[k].get(metric) if summary[k].get(metric) is not None else 0.0 for k in keys]
        bars = ax.bar(range(len(keys)), vals, color=colors)
        if threshold is not None:
            ax.axhline(threshold, color="#FFFFFF", ls="--", lw=1.0, label=thr_label or str(threshold))
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + (0.02 * max(1.0, max(vals)) - (0.012 * max(1.0, max(vals)) if v < 0 else 0)),
                    f"{v:.2f}", ha="center", fontsize=7.5)
        ax.set_xticks(range(len(keys))); ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=8)
        ax.set_title(title); ax.set_ylabel(ylabel); ax.grid(axis="y", alpha=0.3)
        if threshold is not None:
            ax.legend(fontsize=7.5)

    bar_metric(axes[0, 0], "sharpness_acum", "Sharpness (Acum)", "Acum", 1.80, "1.80 ceiling")
    bar_metric(axes[0, 1], "roughness_asper", "Roughness (Asper)", "Asper")
    bar_metric(axes[0, 2], "T2", "Tristimulus T2 (body)", "T2")
    bar_metric(axes[1, 0], "side_to_mid_db", "Stereo width (Side/Mid)", "dB")
    # H2/H3 tone bars grouped
    ax = axes[1, 1]
    xpos = np.arange(len(PATHS))
    h2v = [summary[p].get("h2_db_tone220_rms_minus22") or 0.0 for p in PATHS]
    h3v = [summary[p].get("h3_db_tone220_rms_minus22") or 0.0 for p in PATHS]
    ax.bar(xpos - 0.18, h2v, 0.36, color=accent, label="H2")
    ax.bar(xpos + 0.18, h3v, 0.36, color=accent2, label="H3")
    ax.set_xticks(xpos); ax.set_xticklabels(labels[1:], rotation=20, ha="right", fontsize=8)
    ax.set_title("WARMTH harmonics @ 220 Hz, RMS -22 dBFS"); ax.set_ylabel("dB rel. H1")
    ax.grid(axis="y", alpha=0.3); ax.legend(fontsize=8)
    # dynamics GR / CPU
    ax = axes[1, 2]
    gr = [summary[p].get("T4B_GR_mean_db", 0.0) for p in PATHS]
    org = [summary[p].get("organ_sustain_GR_mean_db") or 0.0 for p in PATHS]
    ax.bar(xpos - 0.18, gr, 0.36, color=accent, label="T4B mean GR, dB")
    ax.bar(xpos + 0.18, org, 0.36, color=accent3, label="ORGAN sustain mean GR, dB")
    ax.set_xticks(xpos); ax.set_xticklabels(labels[1:], rotation=20, ha="right", fontsize=8)
    ax.set_title("Real dynamic gain reduction (working DI level)"); ax.set_ylabel("dB")
    ax.grid(axis="y", alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(OUT_PNG, dpi=130)
    plt.close(fig)
    from PIL import Image
    with Image.open(OUT_PNG) as im:
        pw, ph = im.size
        luma_std = float(np.std(np.asarray(im.convert("L"), dtype=np.float64)))
    gate("plot_comparison_png", OUT_PNG.exists() and pw >= 900 and ph >= 500 and luma_std >= 5.0,
         {"file": OUT_PNG.name, "width": pw, "height": ph, "luma_std": round(luma_std, 3),
          "size_bytes": OUT_PNG.stat().st_size})

    passed = sum(1 for v in gates.values() if v["pass"])
    failed = len(gates) - passed
    result = {
        "iteration": "2A3",
        "phase": "A (experimental exploration bench; no C++/CMake/SPEC/RFC/proto changes)",
        "script": "src/scripts/explore_paths_2a3.py",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "elapsed_s": round(time.time() - t_start, 2),
        "inputs": {k: clips[k]["meta"] for k in clips},
        "track_voicing_map": {k: clips[k]["voicing"] for k in clips},
        "path_info": path_info,
        "summary_table": summary,
        "per_track": per_track,
        "path_stats": {p: path_stats[p] for p in PATHS},
        "voicing_distinct": voicing_dist,
        "tone_harmonics": tone_harm,
        "audition": {
            "root": "data/iter_2a3/audition",
            "main_dir": "data/iter_2a3/audition",
            "voicings_dir": "data/iter_2a3/audition/voicings",
            "main_count": len(main_files), "voicings_count": len(voicing_files_disk),
            "rms_target_dbfs": AUD_RMS_DBFS, "peak_ceiling_dbfs": AUD_PEAK_CEIL_DBFS,
            "format": "float32, 48 kHz, stereo, 16 s centered usable excerpts",
            "files": audition_manifest,
        },
        "summary": {"passed": passed, "failed": failed, "total": passed + failed, "all_pass": failed == 0},
        "gates": gates,
        "plot": {"file": "docs/iterations/iter_2a3/plots/paths_comparison_2a3.png",
                 "width": pw, "height": ph, "luma_std": round(luma_std, 3),
                 "size_bytes": OUT_PNG.stat().st_size},
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT_JSON),
        "plot": str(OUT_PNG),
        "audition_dir": str(AUD_ROOT),
        "summary": result["summary"],
        "gates": {k: v["status"] for k, v in gates.items()},
        "table": {k: {m: summary[k].get(m) for m in [
            "sharpness_acum", "roughness_asper", "fluctuation_vacil", "T1", "T2", "T3",
            "side_to_mid_db", "side_below_120hz_db", "mono_coloration_db",
            "T4B_GR_mean_db", "organ_sustain_GR_mean_db",
            "h2_db_tone220_rms_minus22", "h3_db_tone220_rms_minus22",
            "voicing_distinct_min_median_db"]} for k in keys},
    }, ensure_ascii=False, indent=2))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
