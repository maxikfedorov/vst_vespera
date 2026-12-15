#!/usr/bin/env python3
"""VESPERA Iteration 2A validator — Pole A part 1 (WARMTH + CHAMBER), Phase A.

Runs all numerical DSP and perceptual gates on the synthetic corpus and on
real Gretsch Baritone DI fragments (Kasper, user/ read-only, in-memory only),
renders audition WAVs in data/iter_2a/audition/ (gitignored) and 3 scientific
plots in docs/iterations/iter_2a/plots/.

Output: docs/iterations/iter_2a/plots/validation_iter_2a.json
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

OUT_DIR = ROOT / "docs/iterations/iter_2a/plots"
OUT_JSON = OUT_DIR / "validation_iter_2a.json"
AUD_DIR = ROOT / "data/iter_2a/audition"
INPUT_DIR = ROOT / "data/test_inputs"
KASPER_DIR = ROOT / "user/gtr_audio/BaritoneGuitar_DI_Kasper"
RFC_PATH = ROOT / "docs/iterations/iter_2a/iter_2a_rfc_2b.md"

SR = 48000
PEAK_TARGET_DBFS = -6.0
AUDITION_RMS_DBFS = -20.0
AUDITION_PEAK_CEIL_DBFS = -1.0


# ---------------------------------------------------------------------------
# Audio helpers (user/ is strictly read-only; all processing in memory)
# ---------------------------------------------------------------------------
def db(val: float) -> float:
    return float(20.0 * math.log10(max(abs(float(val)), 1e-30)))


def normalize_peak(x: np.ndarray, peak_dbfs: float) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    peak = float(np.max(np.abs(arr)))
    if peak <= 0.0:
        return arr.copy()
    return arr * (10.0 ** (peak_dbfs / 20.0) / peak)


def stereo(x: np.ndarray) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 1:
        return np.stack([arr, arr], axis=1)
    if arr.shape[1] == 1:
        return np.repeat(arr, 2, axis=1)
    return arr[:, :2]


def load_synth(name: str) -> tuple[np.ndarray, int]:
    data, sr = sf.read(str(INPUT_DIR / name), always_2d=False, dtype="float64")
    return np.asarray(data, dtype=np.float64), int(sr)


def load_kasper(name: str, seconds: float = 10.0, start_s: float = 1.0) -> tuple[np.ndarray, int]:
    """Load L channel of a dual-mono Kasper DI fragment, normalized to -6 dBFS."""
    path = KASPER_DIR / f"Kasper - Baritone guitar samples - {name}"
    data, sr = sf.read(str(path), always_2d=True, dtype="float64")
    mono = np.asarray(data, dtype=np.float64)[:, 0]
    i0 = int(round(start_s * sr))
    n = int(round(seconds * sr))
    if i0 + n > len(mono):
        i0 = max(0, len(mono) - n)
    frag = mono[i0:i0 + n]
    return normalize_peak(frag, PEAK_TARGET_DBFS), int(sr)


def normalize_audition(x: np.ndarray, sr: int) -> tuple[np.ndarray, dict[str, Any]]:
    """Loudness-normalize to -20 dBFS RMS with a -1 dBFS peak ceiling."""
    arr = np.asarray(x, dtype=np.float64)
    rms = float(np.sqrt(np.mean(arr * arr)))
    peak = float(np.max(np.abs(arr)))
    target_rms = 10.0 ** (AUDITION_RMS_DBFS / 20.0)
    peak_lim = 10.0 ** (AUDITION_PEAK_CEIL_DBFS / 20.0)
    scale = min(target_rms / max(rms, 1e-12), peak_lim / max(peak, 1e-12))
    out = arr * scale
    return out.astype(np.float32), {
        "sr": int(sr),
        "rms_dbfs": round(db(float(np.sqrt(np.mean(out.astype(np.float64) ** 2)))), 3),
        "peak_dbfs": round(db(float(np.max(np.abs(out)))), 3),
        "rms_target_dbfs": AUDITION_RMS_DBFS,
        "peak_limited": bool((peak_lim / max(peak, 1e-12)) < (target_rms / max(rms, 1e-12))),
        "frames": int(len(out)),
        "channels": int(out.shape[1]) if out.ndim > 1 else 1,
    }


# ---------------------------------------------------------------------------
# Harmonic-subspace alias SNAR (separates intended H2/H3 from aliasing)
# ---------------------------------------------------------------------------
_N_RESP = 4096
_IMP = np.zeros(_N_RESP, dtype=np.float64)
_IMP[0] = 1.0
_H_UP = np.fft.rfft(proto.hiir_upsample2x(_IMP))
_IMP2 = np.zeros(2 * _N_RESP, dtype=np.float64)
_IMP2[0] = 1.0
_H_DN = np.fft.rfft(proto.hiir_downsample2x(_IMP2))


def _resp(h: np.ndarray, freq: float | np.ndarray, sr: int) -> np.ndarray:
    idx = np.asarray(freq, dtype=np.float64) / (sr / _N_RESP)
    i0 = np.clip(idx.astype(int), 0, len(h) - 2)
    frac = idx - i0
    return h[i0] * (1.0 - frac) + h[i0 + 1] * frac


def sweep_alias_snar_db(y: np.ndarray, x_ref: np.ndarray, sr: int,
                        use_hiir: bool = True, max_harm: int = 8,
                        win: int = 128, hop: int = 64) -> float:
    """Aliasing/non-harmonic SNR: after subtracting a time-varying harmonic
    subspace model of the sweep (fundamental + harmonics 2..K, with the known
    2x HIIR phase dispersion and ADAA 0.5-sample delay), the remaining energy
    is pure aliasing / non-harmonic residual."""
    y = np.asarray(y, dtype=np.float64)
    x_ref = np.asarray(x_ref, dtype=np.float64)
    n = len(y)
    z = signal.hilbert(x_ref)
    phi = np.unwrap(np.angle(z))
    f_inst = np.clip(np.gradient(phi) / (2.0 * math.pi / sr), 20.0, 20000.0)
    cols = [np.ones(n)]
    for k in range(1, max_harm + 1):
        if use_hiir:
            fk = np.minimum(k * f_inst, 23000.0)
            hu = _resp(_H_UP, f_inst, sr)
            hd = _resp(_H_DN, fk, sr)
            phase = (k * phi + k * np.angle(hu) + np.angle(hd)
                     - math.pi * k * f_inst / (2.0 * sr))
        else:
            phase = k * phi
        cols.append(np.cos(phase))
        cols.append(np.sin(phase))
    basis = np.stack(cols, axis=1)
    w = np.hanning(win)
    e_sig = 0.0
    e_res = 0.0
    margin = 4000
    for s in range(margin, n - win - margin, hop):
        sl = slice(s, s + win)
        bw = basis[sl] * w[:, None]
        yw = y[sl] * w
        coef, _, _, _ = np.linalg.lstsq(bw, yw, rcond=None)
        res = yw - bw @ coef
        e_sig += float(np.sum(yw * yw))
        e_res += float(np.sum(res * res))
    return float(10.0 * math.log10((e_sig + 1e-30) / (e_res + 1e-30)))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    t_start = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    AUD_DIR.mkdir(parents=True, exist_ok=True)
    for old in AUD_DIR.glob("*.wav"):
        old.unlink()

    gates: dict[str, dict[str, Any]] = {}
    details: dict[str, Any] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"status": "PASS" if passed else "FAIL", "pass": bool(passed), "detail": detail}

    # ------------------------------------------------------------------
    # Load corpus
    # ------------------------------------------------------------------
    synth_names = [
        "synth_baritone_E1_nofund_48k.wav",
        "synth_chromatic_Csharp1_to_E2_48k.wav",
        "synth_chord_rach_cm_add9_48k.wav",
        "synth_chord_change_Em_to_Fsharpmaj7_48k.wav",
        "synth_chromatic_cluster_48k.wav",
        "synth_pluck_impulse_48k.wav",
        "synth_sine_sweep_100_18k_48k.wav",
    ]
    synth: dict[str, tuple[np.ndarray, int]] = {}
    for nm in synth_names:
        synth[nm] = load_synth(nm)
    details["synth_files_loaded"] = sorted(synth.keys())

    kasper_specs = [
        ("02 Tones.wav", "K02_Tones"), ("03 Triads.wav", "K03_Triads"),
        ("04 Scale.wav", "K04_Scale"), ("05 Doodle #1.wav", "K05_Doodle1"),
        ("06 Doodle #2.wav", "K06_Doodle2"), ("07 Doodle #3.wav", "K07_Doodle3"),
    ]
    kasper_mono: dict[str, tuple[np.ndarray, int]] = {}
    kasper_stereo: dict[str, tuple[np.ndarray, int]] = {}
    kasper_meta: dict[str, Any] = {}
    for fname, key in kasper_specs:
        frag, srk = load_kasper(fname)
        kasper_mono[key] = (frag, srk)
        st = np.stack([frag, frag], axis=1)
        kasper_stereo[key] = (st, srk)
        kasper_meta[key] = {
            "source_file": f"Kasper - Baritone guitar samples - {fname}",
            "sr": srk, "duration_s": round(len(frag) / srk, 3),
            "peak_dbfs": round(db(float(np.max(np.abs(frag)))), 3),
        }
    details["kasper_corpus"] = kasper_meta

    # ------------------------------------------------------------------
    # 1. WARMTH ADAA1 alias SNAR + harmonic calibration
    # ------------------------------------------------------------------
    sweep_m, sr_sw = synth["synth_sine_sweep_100_18k_48k.wav"]
    sweep_m = np.asarray(sweep_m, dtype=np.float64)
    snap_adaa = proto.snapshot(CORE_WARMTH=35.0, CORE_CHAMBER=0.0,
                               ADV_HAMMER_ATTACK=40.0, ADV_TRIODE_BIAS=45.0)
    y_adaa = proto.warmth_adaa_core(sweep_m, SR, snap_adaa)
    legacy_snar = ve.sweep_snar_db(y_adaa, SR)
    alias_adaa = sweep_alias_snar_db(y_adaa, sweep_m, SR, use_hiir=True)
    # Naive tanh without ADAA and without 2x oversampling comparison
    w01 = 0.35
    g_test = 1.0 + 1.8 * (w01 ** 1.5)
    b_test = proto.triode_bias_b(0.45)
    comp_test = proto.triode_gain_comp(g_test, b_test)
    y_naive1 = (np.tanh(g_test * sweep_m + b_test) - math.tanh(b_test)) * comp_test
    y_naive1 = signal.lfilter([1.0, -1.0],
                              [1.0, -math.exp(-2.0 * math.pi * 15.0 / SR)], y_naive1)
    legacy_naive1 = ve.sweep_snar_db(y_naive1, SR)
    # Naive tanh at 2x (same HIIR OS, without ADAA1)
    up_sw = proto.hiir_upsample2x(sweep_m)
    y_naive2 = proto.hiir_downsample2x(
        (np.tanh(g_test * up_sw + b_test) - math.tanh(b_test)) * comp_test)
    y_naive2 = signal.lfilter([1.0, -1.0],
                              [1.0, -math.exp(-2.0 * math.pi * 15.0 / SR)], y_naive2)
    alias_naive2 = sweep_alias_snar_db(y_naive2, sweep_m, SR, use_hiir=True)

    # Harmonic calibration at full drive (CORE_WARMTH=100, 220 Hz, -12 dBFS)
    snap_full = proto.snapshot(CORE_WARMTH=100.0, CORE_CHAMBER=0.0, ADV_TRIODE_BIAS=45.0)
    t_cal = np.arange(SR, dtype=np.float64) / SR
    tone = 0.25 * np.sin(2.0 * math.pi * 220.0 * t_cal)
    y_tone = proto.warmth_adaa_core(tone, SR, snap_full)
    nfft = len(y_tone)
    spec = np.abs(np.fft.rfft(y_tone * np.hanning(nfft)))
    fr = np.fft.rfftfreq(nfft, 1.0 / SR)
    def _harm_db(k: int) -> float:
        idx = int(np.argmin(np.abs(fr - 220.0 * k)))
        return float(20.0 * math.log10(
            (np.max(spec[max(0, idx - 4):idx + 5]) + 1e-30)
            / (np.max(spec[int(np.argmin(np.abs(fr - 220.0))) - 4:
                            int(np.argmin(np.abs(fr - 220.0))) + 5]) + 1e-30)))
    h2 = _harm_db(2)
    h3 = _harm_db(3)
    details["warmth_calibration"] = {
        "g_at_w35": g_test, "b_at_w35": b_test, "comp_at_w35": comp_test,
        "h2_db_full_drive_220hz_minus12dbfs": round(h2, 3),
        "h3_db_full_drive_220hz_minus12dbfs": round(h3, 3),
        "legacy_sweep_snar_db": round(legacy_snar["snar_db"], 3),
        "alias_snar_adaa1_2xhiir_db": round(alias_adaa, 3),
        "alias_snar_naive2x_db": round(alias_naive2, 3),
        "legacy_sweep_snar_adaa1_db": round(legacy_snar["snar_db"], 3),
        "legacy_sweep_snar_naive1x_db": round(legacy_naive1["snar_db"], 3),
        "note": "Legacy sweep_snar_db fits only the fundamental and therefore includes intended H2/H3; alias SNR subtracts the harmonic subspace (H1..H8) using known 2x HIIR phase dispersion.",
    }
    gate("warmth_adaa1_snar_gt_70db",
         alias_adaa > 70.0 and alias_adaa > alias_naive2
         and -24.0 <= h2 <= -14.0 and -32.0 <= h3 <= -20.0,
         {"alias_snar_db": round(alias_adaa, 3),
          "legacy_sweep_snar_db": round(legacy_snar["snar_db"], 3),
          "alias_snar_naive2x_db": round(alias_naive2, 3),
          "legacy_sweep_snar_naive1x_db": round(legacy_naive1["snar_db"], 3),
          "h2_db": round(h2, 3), "h3_db": round(h3, 3),
          "threshold_db": 70.0})

    # ------------------------------------------------------------------
    # 2. CHAMBER chromatic waveguard spread for all 3 voicings
    # ------------------------------------------------------------------
    chrom, sr_ch = synth["synth_chromatic_Csharp1_to_E2_48k.wav"]
    chrom = np.asarray(chrom, dtype=np.float64)
    chrom_spreads: dict[str, float] = {}
    for v_idx, v_name in enumerate(["PIANO", "CELLO", "ORGAN"]):
        sn = proto.snapshot(CORE_WARMTH=0.0, CORE_CHAMBER=100.0,
                            CORE_VOICING=v_name, ADV_FEEDBACK_BLOOM=0.0)
        yy = proto.process(chrom, sr_ch, sn).mean(axis=1)
        chrom_spreads[f"chamber100_{v_name}"] = round(
            float(ve.chromatic_180_400_spread_db(yy, sr_ch)["spread_db"]), 3)
        sn_def = proto.snapshot(CORE_VOICING=v_name)
        yy = proto.process(chrom, sr_ch, sn_def).mean(axis=1)
        chrom_spreads[f"default_{v_name}"] = round(
            float(ve.chromatic_180_400_spread_db(yy, sr_ch)["spread_db"]), 3)
    for p_name in ["P1_Concert_Grand", "P3_Solo_Cello", "P5_Cathedral_Organ",
                   "P2_Intimate_Felt", "P4_Opera_Baritone", "P6_Monolith_Bloom"]:
        yy = proto.process(chrom, sr_ch, proto.preset_snapshot(p_name)).mean(axis=1)
        chrom_spreads[p_name] = round(
            float(ve.chromatic_180_400_spread_db(yy, sr_ch)["spread_db"]), 3)
    worst_spread = max(chrom_spreads.values())
    details["chromatic_spread_db"] = chrom_spreads
    gate("chamber_chromatic_spread_le_4p5db", worst_spread <= 4.5,
         {"worst_spread_db": worst_spread, "cases": chrom_spreads, "threshold_db": 4.5})

    # ------------------------------------------------------------------
    # 3. Feedback stability, limiter ceiling and residual DC
    # ------------------------------------------------------------------
    rng = np.random.default_rng(20260215)
    n_fb = 10 * SR
    noise = rng.uniform(-1.0, 1.0, n_fb)
    stab = noise.copy()
    stab[0] += 1.0  # 0 dBFS impulse + 10 s white noise
    stab_st = np.stack([stab, stab], axis=1)
    sn_fb = proto.snapshot(CORE_WARMTH=100.0, CORE_CHAMBER=100.0,
                           ADV_FEEDBACK_BLOOM=100.0, ADV_OPTO_SUSTAIN=35.0)
    y_fb, dbg_fb = proto.process(stab_st, SR, sn_fb, return_debug=True)
    pre_fb = dbg_fb["pre_limiter"]
    pre_peak_db = db(float(np.max(np.abs(pre_fb))))
    post_peak_db = db(float(np.max(np.abs(y_fb))))
    nonfinite = int(np.count_nonzero(~np.isfinite(y_fb)) + np.count_nonzero(~np.isfinite(pre_fb)))
    dc_val = float(np.max(np.abs(np.mean(y_fb, axis=0))))
    dc_dbfs = db(dc_val) if dc_val > 0 else -300.0
    fb_detail = {
        "pre_limiter_peak_dbfs": round(pre_peak_db, 3),
        "post_limiter_peak_dbfs": round(post_peak_db, 3),
        "pre_limiter_max_dbfs_allowed": 6.0,
        "post_limiter_max_dbfs_allowed": -0.09,
        "non_finite": nonfinite,
        "dc_offset_dbfs": round(dc_dbfs, 3),
        "dc_max_allowed_dbfs": -70.0,
        "g_fb_nominal": round(float(dbg_fb["chamber"].get("g_fb", 0.0)), 4),
    }
    gate("feedback_stability_and_dc",
         nonfinite == 0 and pre_peak_db <= 6.0 and post_peak_db <= -0.09 and dc_dbfs < -70.0,
         fb_detail)

    # ------------------------------------------------------------------
    # Pre-render helper for synthetic Cm(add9) and Kasper clips
    # ------------------------------------------------------------------
    cm, sr_cm = synth["synth_chord_rach_cm_add9_48k.wav"]
    cm_st = stereo(cm)

    render_cache: dict[tuple[str, str], tuple[np.ndarray, int, dict[str, Any] | None]] = {}

    def render(clip_key: str, preset_key: str) -> tuple[np.ndarray, int]:
        k = (clip_key, preset_key)
        if k not in render_cache:
            if clip_key == "Cm9":
                xin, sr_in = cm_st, sr_cm
            elif clip_key in kasper_stereo:
                xin, sr_in = kasper_stereo[clip_key]
            elif clip_key == "K03_short":
                xin, sr_in = kasper_stereo["K03_Triads"][0][:int(1.5 * SR)], SR
            else:
                raise KeyError(clip_key)
            if clip_key == "K03_short":
                # keep native SR 44100 for realistic short excerpt
                xin, sr_in = kasper_stereo["K03_Triads"][0][:int(1.5 * 44100)], 44100
            sn = proto.preset_snapshot(preset_key)
            out, dbg = proto.process(xin, sr_in, sn, return_debug=True)
            render_cache[k] = (out, sr_in, dbg)
        out, sr_in, _ = render_cache[k]
        return out, sr_in

    # ------------------------------------------------------------------
    # 4. Mono compatibility and sub-anchor on all P1..P6
    # ------------------------------------------------------------------
    mono_cases: dict[str, Any] = {}
    worst_col = 0.0
    worst_side = -999.0
    for p_name in proto.PRESETS_2A:
        y_cm, sr_p = render("Cm9", p_name)
        mc_cm = ve.mono_compat_1_3_oct(y_cm[:, 0], y_cm[:, 1], sr_p)
        y_k, sr_k = render("K03_Triads", p_name)
        mc_k = ve.mono_compat_1_3_oct(y_k[:, 0], y_k[:, 1], sr_k)
        mono_cases[p_name] = {
            "cm_add9_coloration_db": round(mc_cm["spectral_coloration_max_db"], 4),
            "cm_add9_side_below_120hz_db": round(mc_cm["side_to_mid_below_120hz_db"], 3),
            "kasper03_coloration_db": round(mc_k["spectral_coloration_max_db"], 4),
            "kasper03_side_below_120hz_db": round(mc_k["side_to_mid_below_120hz_db"], 3),
        }
        worst_col = max(worst_col, mc_cm["spectral_coloration_max_db"],
                        mc_k["spectral_coloration_max_db"])
        worst_side = max(worst_side, mc_cm["side_to_mid_below_120hz_db"],
                         mc_k["side_to_mid_below_120hz_db"])
    gate("mono_compat_and_sub_anchor",
         worst_col < 1.5 and worst_side <= -40.0,
         {"worst_spectral_coloration_db": round(worst_col, 4),
          "worst_side_below_120hz_db": round(worst_side, 3),
          "cases": mono_cases})

    # ------------------------------------------------------------------
    # 5. Zero-percent clean bypass + strict zero chamber contribution
    # ------------------------------------------------------------------
    y_zero = proto.process(cm_st, sr_cm, proto.snapshot(CORE_WARMTH=0.0, CORE_CHAMBER=0.0))
    zero_diff_cm = float(np.max(np.abs(y_zero - cm_st)))
    k03_x, k03_sr = kasper_stereo["K03_Triads"]
    y_zero_k = proto.process(k03_x, k03_sr, proto.snapshot(CORE_WARMTH=0.0, CORE_CHAMBER=0.0))
    zero_diff_k = float(np.max(np.abs(y_zero_k - k03_x)))
    # chamber contribution strictly zero when CORE_CHAMBER=0
    base_ch0 = dict(CORE_WARMTH=50.0, CORE_CHAMBER=0.0)
    y_ch0_ref = proto.process(k03_x[:int(1.0 * k03_sr)], k03_sr, proto.snapshot(**base_ch0))
    ch0_diffs: dict[str, float] = {}
    for k, v in [("CORE_VOICING", "ORGAN"), ("ADV_BODY_SIZE", 1.25),
                 ("ADV_FHOLE_AIR", 100.0), ("ADV_FEEDBACK_BLOOM", 100.0),
                 ("ADV_SOUNDBOARD_WIDTH", 0.0), ("ADV_SUB_ANCHOR_HZ", 60.0)]:
        kw = dict(base_ch0)
        kw[k] = v
        yv = proto.process(k03_x[:int(1.0 * k03_sr)], k03_sr, proto.snapshot(**kw))
        ch0_diffs[k] = float(np.max(np.abs(yv - y_ch0_ref)))
    gate("zero_percent_clean_bypass",
         zero_diff_cm < 1e-5 and zero_diff_k < 1e-5 and max(ch0_diffs.values()) == 0.0,
         {"unity_max_abs_diff_cm_add9": zero_diff_cm,
          "unity_max_abs_diff_kasper03": zero_diff_k,
          "chamber_zero_control_diffs": ch0_diffs,
          "threshold": 1e-5})

    # ------------------------------------------------------------------
    # 6. Multi-SR invariance (44.1 / 48 / 96 kHz -> compare at 48 kHz)
    # ------------------------------------------------------------------
    centers = [40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
               1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500]
    def _band_db(y48: np.ndarray) -> np.ndarray:
        f, pxx = signal.welch(y48, fs=48000, nperseg=8192, noverlap=4096)
        vals = []
        for fc in centers:
            m = (f >= fc / 2 ** (1 / 6)) & (f <= fc * 2 ** (1 / 6))
            vals.append(10.0 * math.log10(float(np.mean(pxx[m])) + 1e-30))
        return np.asarray(vals)

    def multi_sr_case(x48: np.ndarray, preset_key: str) -> dict[str, Any]:
        x44 = signal.resample_poly(x48, 147, 160)
        x96 = signal.resample_poly(x48, 2, 1)
        sn = proto.preset_snapshot(preset_key)
        outs: dict[int, np.ndarray] = {}
        for sr_t, xin in [(44100, x44), (48000, x48), (96000, x96)]:
            y = proto.process(np.stack([xin, xin], axis=1), sr_t, sn)[:, 0]
            if sr_t == 44100:
                y = signal.resample_poly(y, 160, 147)
            elif sr_t == 96000:
                y = signal.resample_poly(y, 1, 2)
            outs[sr_t] = y[:min(len(y), len(x48))]
        b48 = _band_db(outs[48000])
        res = {}
        for sr_t in (44100, 96000):
            d = _band_db(outs[sr_t]) - b48
            res[str(sr_t)] = {
                "max_abs_db": round(float(np.max(np.abs(d))), 3),
                "worst_band_hz": centers[int(np.argmax(np.abs(d)))],
                "rms_db": round(float(np.sqrt(np.mean(d * d))), 3),
            }
        return res

    ms_sweep = multi_sr_case(sweep_m, "P1_Concert_Grand")
    # Kasper native 44.1 kHz fragment (transfer-function band check)
    k04_m, k04_sr = kasper_mono["K04_Scale"]
    k04_x48 = signal.resample_poly(k04_m, 160, 147)
    def _kasper_transfer_case(x48: np.ndarray, preset_key: str) -> dict[str, Any]:
        x44 = signal.resample_poly(x48, 147, 160)
        x96 = signal.resample_poly(x48, 2, 1)
        sn = proto.preset_snapshot(preset_key)
        ref_x = x48
        f, pd = signal.welch(ref_x, fs=48000, nperseg=8192, noverlap=4096)
        tf: dict[int, np.ndarray] = {}
        for sr_t, xin in [(44100, x44), (48000, x48), (96000, x96)]:
            y = proto.process(np.stack([xin, xin], axis=1), sr_t, sn)[:, 0]
            if sr_t == 44100:
                y = signal.resample_poly(y, 160, 147)
            elif sr_t == 96000:
                y = signal.resample_poly(y, 1, 2)
            y = y[:min(len(y), len(x48))]
            _, py = signal.welch(y, fs=48000, nperseg=8192, noverlap=4096)
            tf[sr_t] = 10.0 * np.log10((py + 1e-30) / (pd + 1e-30))
        def band_smooth(h: np.ndarray) -> np.ndarray:
            vals = []
            for fc in centers:
                m = (f >= fc / 2 ** (1 / 6)) & (f <= fc * 2 ** (1 / 6))
                vals.append(10.0 * math.log10(float(np.mean(10.0 ** (h[m] / 10.0))) + 1e-30))
            return np.asarray(vals)
        # dry band levels -> exclude bands with negligible source energy
        dry_bands = np.asarray([10.0 * math.log10(float(np.mean(pd[(f >= fc / 2 ** (1 / 6)) & (f <= fc * 2 ** (1 / 6))])) + 1e-30)
                                for fc in centers])
        active = dry_bands >= (float(np.max(dry_bands)) - 45.0)
        s48 = band_smooth(tf[48000])
        res: dict[str, Any] = {"active_band_count": int(np.sum(active))}
        worst_active = 0.0
        for sr_t in (44100, 96000):
            d = band_smooth(tf[sr_t]) - s48
            act_d = d[active]
            worst_active = max(worst_active, float(np.max(np.abs(act_d))))
            res[str(sr_t)] = {
                "max_abs_db": round(float(np.max(np.abs(d))), 3),
                "worst_band_hz": centers[int(np.argmax(np.abs(d)))],
                "max_abs_active_db": round(float(np.max(np.abs(act_d))), 3),
                "worst_active_band_hz": int(np.asarray(centers)[active][int(np.argmax(np.abs(act_d)))]),
                "rms_db": round(float(np.sqrt(np.mean(d * d))), 3),
            }
        res["worst_active_max_abs_db"] = round(worst_active, 3)
        return res
    ms_kasper = _kasper_transfer_case(k04_x48, "P1_Concert_Grand")
    worst_ms = max([ms_sweep["44100"]["max_abs_db"], ms_sweep["96000"]["max_abs_db"],
                    ms_kasper["worst_active_max_abs_db"]])
    gate("multi_sr_invariance", worst_ms < 1.0,
         {"sweep_p1": ms_sweep, "kasper04_scale_p1": ms_kasper,
          "worst_max_abs_db": worst_ms, "threshold_db": 1.0,
          "note": "sweep checks full 40 Hz - 14 kHz band; Kasper 04 active bands (dry within -45 dB of max) also checked; weak high bands of dark DI are recorded but not used for decision."})

    # ------------------------------------------------------------------
    # 7. Dead control audit: all 14 active parameters must change output
    # ------------------------------------------------------------------
    base_kw = dict(CORE_WARMTH=60.0, CORE_CHAMBER=60.0, CORE_VOICING="PIANO",
                   ADV_INPUT_TRIM=0.0, ADV_HAMMER_ATTACK=40.0, ADV_TRIODE_BIAS=45.0,
                   ADV_OPTO_SUSTAIN=50.0, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=45.0,
                   ADV_FHOLE_AIR=50.0, ADV_FEEDBACK_BLOOM=30.0,
                   ADV_SOUNDBOARD_WIDTH=70.0, ADV_SUB_ANCHOR_HZ=110.0,
                   ADV_OPTO_POSITION="Post-Chamber")
    short = cm_st[:int(1.5 * sr_cm)]
    y_base = proto.process(short, sr_cm, proto.snapshot(**base_kw))
    variants = [
        ("CORE_WARMTH", 85.0), ("CORE_CHAMBER", 25.0), ("CORE_VOICING", "CELLO"),
        ("ADV_INPUT_TRIM", 3.0), ("ADV_HAMMER_ATTACK", 90.0), ("ADV_TRIODE_BIAS", 90.0),
        ("ADV_OPTO_SUSTAIN", 90.0), ("ADV_BODY_SIZE", 1.15), ("ADV_BODY_DAMPING", 85.0),
        ("ADV_FHOLE_AIR", 95.0), ("ADV_FEEDBACK_BLOOM", 90.0),
        ("ADV_SOUNDBOARD_WIDTH", 20.0), ("ADV_SUB_ANCHOR_HZ", 160.0),
        ("ADV_OPTO_POSITION", "Pre-Chamber"),
    ]
    dead_diffs: dict[str, float] = {}
    for k, v in variants:
        kw = dict(base_kw)
        kw[k] = v
        yv = proto.process(short, sr_cm, proto.snapshot(**kw))
        dead_diffs[k] = float(np.max(np.abs(yv - y_base)))
    gate("dead_control_14_of_14",
         len(dead_diffs) == 14 and all(d > 1e-3 for d in dead_diffs.values()),
         {"diffs": {k: round(v, 6) for k, v in dead_diffs.items()},
          "threshold": 1e-3, "count": len(dead_diffs)})

    # ------------------------------------------------------------------
    # Perceptual profiles (dry vs P1..P6) on Kasper and Cm(add9)
    # ------------------------------------------------------------------
    perceptual_clips: list[tuple[str, str, np.ndarray, int]] = [
        ("Cm9", "Cm9", cm_st, sr_cm),
        ("K02_Tones", "K02_Tones", kasper_stereo["K02_Tones"][0], kasper_stereo["K02_Tones"][1]),
        ("K03_Triads", "K03_Triads", kasper_stereo["K03_Triads"][0], kasper_stereo["K03_Triads"][1]),
        ("K04_Scale", "K04_Scale", kasper_stereo["K04_Scale"][0], kasper_stereo["K04_Scale"][1]),
    ]
    perceptual: dict[str, Any] = {}
    for clip_key, _, xin, sr_in in perceptual_clips:
        mono_dry = xin.mean(axis=1)
        dry_prof = ve.evaluate_signal(mono_dry, sr_in)
        f0_dry = float(dry_prof["tristimulus"]["f0_hz"])
        clip_entry: dict[str, Any] = {
            "dry": {
                "f0_hz": round(f0_dry, 3),
                "sharpness_acum": round(dry_prof["sharpness_acum"], 4),
                "roughness_asper": round(dry_prof["roughness_asper"], 4),
                "fluctuation_vacil": round(dry_prof["fluctuation_vacil"], 4),
                "spectral_centroid_hz": round(dry_prof["spectral_centroid_hz"], 2),
                "T1": round(dry_prof["tristimulus"]["T1"], 4),
                "T2": round(dry_prof["tristimulus"]["T2"], 4),
                "T3": round(dry_prof["tristimulus"]["T3"], 4),
            },
            "presets": {},
        }
        for p_name in proto.PRESETS_2A:
            if clip_key == "Cm9":
                y, sr_in2 = render("Cm9", p_name)
            else:
                y, sr_in2 = render(clip_key, p_name)
            prof = ve.evaluate_signal(y.mean(axis=1), sr_in2, f0=f0_dry)
            mc = ve.mono_compat_1_3_oct(y[:, 0], y[:, 1], sr_in2)
            clip_entry["presets"][p_name] = {
                "sharpness_acum": round(prof["sharpness_acum"], 4),
                "roughness_asper": round(prof["roughness_asper"], 4),
                "fluctuation_vacil": round(prof["fluctuation_vacil"], 4),
                "spectral_centroid_hz": round(prof["spectral_centroid_hz"], 2),
                "T1": round(prof["tristimulus"]["T1"], 4),
                "T2": round(prof["tristimulus"]["T2"], 4),
                "T3": round(prof["tristimulus"]["T3"], 4),
                "mono_coloration_db": round(mc["spectral_coloration_max_db"], 4),
                "side_below_120hz_db": round(mc["side_to_mid_below_120hz_db"], 3),
            }
        perceptual[clip_key] = clip_entry
    details["perceptual_dry_vs_wet"] = perceptual

    # 8. Tristimulus body shift (T2 growth and bridge T3 reduction)
    tris_detail: dict[str, Any] = {}
    t2_growth_ok = True
    t3_bridge_ok = True
    for clip_key in ("Cm9", "K02_Tones", "K04_Scale"):
        dry = perceptual[clip_key]["dry"]
        t2_deltas = []
        for p_name, pv in perceptual[clip_key]["presets"].items():
            t2_deltas.append(pv["T2"] - dry["T2"])
        t3_delta_k02 = None
        if clip_key == "K02_Tones":
            t3_delta_k02 = max(pv["T3"] - dry["T3"] for pv in perceptual[clip_key]["presets"].values())
            t3_bridge_ok = t3_delta_k02 < 0.0
        min_t2_delta = min(t2_deltas)
        t2_growth_ok = t2_growth_ok and (min_t2_delta > 0.005)
        tris_detail[clip_key] = {
            "dry_T2": dry["T2"], "dry_T3": dry["T3"],
            "min_T2_delta": round(min_t2_delta, 4),
            "max_T2_delta": round(max(t2_deltas), 4),
            "T3_delta_k02_max": None if t3_delta_k02 is None else round(t3_delta_k02, 4),
        }
    gate("tristimulus_body_shift", t2_growth_ok and t3_bridge_ok,
         {"criteria": "T2_wet - T2_dry > 0.005 on Cm(add9), Kasper 02 Tones, Kasper 04 Scale for all P1..P6; K02 bridge T3 strictly decreases",
          "cases": tris_detail})

    # 9. Sharpness no sand: < 1.80 Acum on all P1..P6 for Cm9 and Kasper 03
    sharp_vals = []
    for clip_key in ("Cm9", "K03_Triads"):
        for p_name, pv in perceptual[clip_key]["presets"].items():
            sharp_vals.append((clip_key, p_name, pv["sharpness_acum"]))
    worst_sharp = max(sharp_vals, key=lambda x: x[2])
    gate("sharpness_no_sand", worst_sharp[2] < 1.80,
         {"worst_sharpness_acum": worst_sharp[2],
          "worst_case": [worst_sharp[0], worst_sharp[1]],
          "dry_sharpness": {k: perceptual[k]["dry"]["sharpness_acum"] for k in ("Cm9", "K03_Triads")},
          "threshold_acum": 1.80})

    # 10. Roughness controlled: <= 0.45 Asper on Cm9 and Kasper 03
    rough_vals = []
    for clip_key in ("Cm9", "K03_Triads"):
        for p_name, pv in perceptual[clip_key]["presets"].items():
            rough_vals.append((clip_key, p_name, pv["roughness_asper"]))
    worst_rough = max(rough_vals, key=lambda x: x[2])
    gate("roughness_controlled", worst_rough[2] <= 0.45,
         {"worst_roughness_asper": worst_rough[2],
          "worst_case": [worst_rough[0], worst_rough[1]],
          "dry_roughness": {k: perceptual[k]["dry"]["roughness_asper"] for k in ("Cm9", "K03_Triads")},
          "threshold_asper": 0.45})

    # 11. Fluctuation strength no pumping: < 0.25 Vacil
    fluct_vals = []
    for clip_key in ("Cm9", "K03_Triads"):
        for p_name, pv in perceptual[clip_key]["presets"].items():
            fluct_vals.append((clip_key, p_name, pv["fluctuation_vacil"]))
    worst_fluct = max(fluct_vals, key=lambda x: x[2])
    gate("fluctuation_no_pumping", worst_fluct[2] < 0.25,
         {"worst_fluctuation_vacil": worst_fluct[2],
          "worst_case": [worst_fluct[0], worst_fluct[1]],
          "dry_fluctuation": {k: perceptual[k]["dry"]["fluctuation_vacil"] for k in ("Cm9", "K03_Triads")},
          "threshold_vacil": 0.25})

    # 12. Voicing distinctness (PIANO / CELLO / ORGAN)
    voicing_outs: dict[str, np.ndarray] = {}
    voicing_centroids: dict[str, float] = {}
    for v_name in ("PIANO", "CELLO", "ORGAN"):
        sn = proto.snapshot(CORE_WARMTH=50.0, CORE_CHAMBER=65.0, CORE_VOICING=v_name,
                            ADV_FEEDBACK_BLOOM=10.0)
        yy = proto.process(cm_st, sr_cm, sn)
        voicing_outs[v_name] = yy
        voicing_centroids[v_name] = round(float(ve.spectral_centroid(yy.mean(axis=1), sr_cm)), 2)
    f_v, _ = signal.welch(voicing_outs["PIANO"].mean(axis=1), fs=sr_cm, nperseg=4096, noverlap=2048)
    mask_v = (f_v >= 80.0) & (f_v <= 4000.0)
    voicing_pairs: dict[str, Any] = {}
    v_ok = True
    for a, b in (("PIANO", "CELLO"), ("PIANO", "ORGAN"), ("CELLO", "ORGAN")):
        _, pa = signal.welch(voicing_outs[a].mean(axis=1), fs=sr_cm, nperseg=4096, noverlap=2048)
        _, pb = signal.welch(voicing_outs[b].mean(axis=1), fs=sr_cm, nperseg=4096, noverlap=2048)
        diff = 10.0 * np.log10((pa + 1e-30) / (pb + 1e-30))
        med = float(np.median(np.abs(diff[mask_v])))
        rms = float(np.sqrt(np.mean(diff[mask_v] ** 2)))
        mx = float(np.max(np.abs(diff[mask_v])))
        voicing_pairs[f"{a}_vs_{b}"] = {
            "median_abs_db": round(med, 3), "rms_db": round(rms, 3), "max_abs_db": round(mx, 3)}
        v_ok = v_ok and (med > 1.5 and rms > 1.5)
    gate("voicing_distinct", v_ok,
         {"centroids_hz": voicing_centroids, "pairs_80_4000hz": voicing_pairs,
          "threshold_db": 1.5})

    # ------------------------------------------------------------------
    # SYS_MIX comparison at 50% on active WARMTH+CHAMBER
    # ------------------------------------------------------------------
    snap_mix = proto.preset_snapshot("P1_Concert_Grand")
    snap_mix[proto.PARAM_INDEX["SYS_MIX"]] = 50.0
    y_lin = proto.process(cm_st, sr_cm, snap_mix, mix_law="linear")
    y_cos = proto.process(cm_st, sr_cm, snap_mix, mix_law="cos")
    rms_lin = float(np.sqrt(np.mean(y_lin * y_lin)))
    rms_cos = float(np.sqrt(np.mean(y_cos * y_cos)))
    snap_dry_wet = proto.preset_snapshot("P1_Concert_Grand")
    y_dry100 = proto.process(cm_st, sr_cm,
                             proto.snapshot(SYS_MIX=0.0, CORE_WARMTH=0.0, CORE_CHAMBER=0.0))
    y_wet100 = proto.process(cm_st, sr_cm, snap_dry_wet)
    # correlation dry/wet for context
    corr_dw = float(np.corrcoef(cm_st[:, 0], y_wet100[:, 0])[0, 1])
    details["sys_mix_comparison"] = {
        "SYS_MIX_percent": 50.0,
        "preset": "P1_Concert_Grand",
        "linear_crossfade_rms_dbfs": round(db(rms_lin), 3),
        "cos_sin_equal_power_rms_dbfs": round(db(rms_cos), 3),
        "cos_minus_linear_db": round(db(rms_cos) - db(rms_lin), 3),
        "dry_wet_correlation": round(corr_dw, 4),
        "decision": "linear coherent crossfade (1-m)*dry + m*wet eliminates the +3.01 dB correlated hump at 50%",
    }

    # ------------------------------------------------------------------
    # Audition WAVs (24 files, float32, loudness-normalized)
    # ------------------------------------------------------------------
    audition_manifest: dict[str, Any] = {}
    # Clip mapping: Kasper K03/K04/K05 10 s excerpts (native 44.1 kHz)
    for key, prefix in [("K03_Triads", "K03_Triads"), ("K04_Scale", "K04_Scale"),
                        ("K05_Doodle1", "K05_Doodle1")]:
        xin, sr_in = kasper_stereo[key]
        dry_norm, dry_meta = normalize_audition(np.stack([xin[:, 0], xin[:, 0]], axis=1), sr_in)
        fname = f"{prefix}_dry.wav"
        sf.write(str(AUD_DIR / fname), dry_norm, sr_in, subtype="FLOAT")
        audition_manifest[fname] = {"clip": key, "preset": "dry", **dry_meta}
        for p_name in proto.PRESETS_2A:
            y, sr_p = render(key, p_name)
            y_norm, meta = normalize_audition(y, sr_p)
            fname = f"{prefix}_{p_name}.wav"
            sf.write(str(AUD_DIR / fname), y_norm, sr_p, subtype="FLOAT")
            audition_manifest[fname] = {"clip": key, "preset": p_name, **meta}
    # Cm(add9): dry + P1 (keeps total at 24 including Feedback Bloom)
    cm_dry_norm, meta_dry = normalize_audition(cm_st, sr_cm)
    sf.write(str(AUD_DIR / "Cm9_dry.wav"), cm_dry_norm, sr_cm, subtype="FLOAT")
    audition_manifest["Cm9_dry.wav"] = {"clip": "Cm9", "preset": "dry", **meta_dry}
    y_cm_p1, sr_cm_p1 = render("Cm9", "P1_Concert_Grand")
    cm_wet_norm, meta_wet = normalize_audition(y_cm_p1, sr_cm_p1)
    sf.write(str(AUD_DIR / "Cm9_P1_Concert_Grand.wav"), cm_wet_norm, sr_cm_p1, subtype="FLOAT")
    audition_manifest["Cm9_P1_Concert_Grand.wav"] = {"clip": "Cm9", "preset": "P1_Concert_Grand", **meta_wet}
    # Feedback Bloom on a sustained note (baritone E2 pluck sustain from 1.0 s)
    pluck_m, sr_pl = synth["synth_pluck_impulse_48k.wav"]
    pluck_m = np.asarray(pluck_m, dtype=np.float64)
    sus = pluck_m[int(1.0 * sr_pl):int(7.0 * sr_pl)]
    sus = normalize_peak(sus, -6.0)
    sn_fb_aud = proto.snapshot(
        CORE_WARMTH=65.0, CORE_CHAMBER=70.0, CORE_VOICING="CELLO",
        ADV_FEEDBACK_BLOOM=100.0, ADV_OPTO_SUSTAIN=45.0,
        ADV_SOUNDBOARD_WIDTH=90.0, ADV_BODY_DAMPING=40.0,
    )
    y_fb_aud = proto.process(sus, sr_pl, sn_fb_aud)
    fb_norm, meta_fb = normalize_audition(y_fb_aud, sr_pl)
    sf.write(str(AUD_DIR / "FeedbackBloom_sustain_E2.wav"), fb_norm, sr_pl, subtype="FLOAT")
    audition_manifest["FeedbackBloom_sustain_E2.wav"] = {
        "clip": "synth_pluck_impulse sustain E2 (1-7 s)",
        "preset": "Feedback Bloom 100%", **meta_fb}

    # Verify all audition files on disk
    aud_files = sorted(AUD_DIR.glob("*.wav"))
    aud_check_ok = 18 <= len(aud_files) <= 24
    aud_subtypes_ok = True
    aud_finite_ok = True
    for fp in aud_files:
        info = sf.info(str(fp))
        if info.subtype != "FLOAT":
            aud_subtypes_ok = False
        dd, _ = sf.read(str(fp), always_2d=True, dtype="float64")
        if not np.isfinite(dd).all():
            aud_finite_ok = False
    details["audition"] = {
        "dir": "data/iter_2a/audition",
        "count": len(aud_files),
        "subtype": "FLOAT",
        "files": audition_manifest,
    }
    gate("audition_wavs_18_24_float32", aud_check_ok and aud_subtypes_ok and aud_finite_ok,
         {"count": len(aud_files), "all_float32": aud_subtypes_ok,
          "all_finite": aud_finite_ok, "dir": "data/iter_2a/audition"})

    # ------------------------------------------------------------------
    # 3 Scientific plots (numeric-only; no vision)
    # ------------------------------------------------------------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    bg = "#151311"
    fg = "#E9D8B4"
    accent = "#D9A441"
    accent2 = "#7FA6C9"
    accent3 = "#B86B5A"
    accent4 = "#8E9B6C"
    plt.rcParams.update({
        "figure.facecolor": bg, "axes.facecolor": "#1D1A17", "savefig.facecolor": bg,
        "axes.edgecolor": "#5A4A35", "axes.labelcolor": fg, "text.color": fg,
        "xtick.color": fg, "ytick.color": fg, "grid.color": "#3A3026",
    })

    # Plot 1: chamber modal FR and voicings
    plot1 = OUT_DIR / "chamber_modal_fr_and_voicings_2a.png"
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.5))
    fig.suptitle("VESPERA Iteration 2A — CHAMBER: 16-mode SVF voicings, F-Hole/Size sweep, baritone spread", fontsize=14, color=fg)
    freqs_plot = np.linspace(40.0, 2600.0, 900)
    ax = axes[0, 0]
    colors = {"PIANO": accent, "CELLO": accent2, "ORGAN": accent3}
    for v_name in ("PIANO", "CELLO", "ORGAN"):
        snv = proto.snapshot(CORE_CHAMBER=100.0, CORE_VOICING=v_name, ADV_FEEDBACK_BLOOM=0.0)
        H = proto.modal_response(snv, SR, freqs_plot)
        mag_db = 20.0 * np.log10(np.abs(H) + 1e-12)
        ax.plot(freqs_plot, mag_db, color=colors[v_name], label=v_name, lw=1.6)
    ax.set_title("Modal bank magnitude |H_modal(f)| (analytic 16-mode SVF)")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Magnitude (dB)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    ax.set_xlim(40, 2600)
    ax.set_ylim(-60, 25)

    ax = axes[0, 1]
    for fh in (0.0, 50.0, 100.0):
        snf = proto.snapshot(CORE_CHAMBER=100.0, CORE_VOICING="CELLO", ADV_FHOLE_AIR=fh)
        H = proto.modal_response(snf, SR, freqs_plot)
        ax.plot(freqs_plot, 20.0 * np.log10(np.abs(H) + 1e-12),
                label=f"F-Hole Air {int(fh)}%", lw=1.4)
    ax.set_title("ADV_FHOLE_AIR sweep (CELLO, A0 weight)")
    ax.set_xlim(60, 1800)
    ax.set_ylim(-45, 22)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Magnitude (dB)")

    ax = axes[1, 0]
    # nested plot body_size and chromatic spread bars can go here
    for bs in (0.80, 1.00, 1.25):
        snb = proto.snapshot(CORE_CHAMBER=100.0, CORE_VOICING="ORGAN", ADV_BODY_SIZE=bs)
        H = proto.modal_response(snb, SR, freqs_plot)
        ax.plot(freqs_plot, 20.0 * np.log10(np.abs(H) + 1e-12),
                label=f"Body Size K={bs:.2f}", lw=1.4)
    ax.set_title("ADV_BODY_SIZE sweep (ORGAN, f_k / K)")
    ax.set_xlim(60, 2600)
    ax.set_ylim(-45, 22)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Magnitude (dB)")

    ax = axes[1, 1]
    labels = []
    vals = []
    for k in ("chamber100_PIANO", "chamber100_CELLO", "chamber100_ORGAN",
              "default_PIANO", "default_CELLO", "default_ORGAN",
              "P1_Concert_Grand", "P3_Solo_Cello", "P5_Cathedral_Organ"):
        labels.append(k.replace("chamber100_", "Ch100\n").replace("default_", "Def\n"))
        vals.append(chrom_spreads[k])
    bars = ax.bar(range(len(vals)), vals, color=[accent, accent2, accent3] * 3)
    ax.axhline(4.5, color=accent3, ls="--", lw=1.4, label="gate 4.5 dB")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.08, f"{v:.2f}", ha="center", fontsize=7.5)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=7.5)
    ax.set_ylabel("180–400 Hz per-note spread (dB)")
    ax.set_title("Chromatic C#1..E2 180–400 Hz spread (gate ≤ 4.5 dB)")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(plot1, dpi=130)
    plt.close(fig)

    # Plot 2: WARMTH ADAA1 SNAR + harmonics + T4B release
    plot2 = OUT_DIR / "warmth_adaa1_snar_and_opto_2a.png"
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2))
    fig.suptitle("VESPERA Iteration 2A — WARMTH: ADAA1 alias SNR, harmonic calibration and T4B two-stage release", fontsize=13, color=fg)
    ax = axes[0]
    names = ["ADAA1+2x", "Naive tanh 2x", "Legacy SNAR\nADAA1"]
    vals = [alias_adaa, alias_naive2, float(legacy_snar["snar_db"])]
    bars = ax.bar(names, vals, color=[accent, accent2, accent3])
    ax.axhline(70.0, color="#FFFFFF", ls="--", lw=1.2, label="70 dB gate")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f} dB", ha="center", fontsize=8.5)
    ax.set_ylabel("Alias SNR (dB)")
    ax.set_ylim(0, max(95.0, max(vals) + 12.0))
    ax.set_title("Sweep 100 Hz–18 kHz @48k aliasing SNR")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1]
    # harmonic spectrum of 220 Hz tone (full drive)
    spec_db = 20.0 * np.log10(np.abs(np.fft.rfft(y_tone * np.hanning(len(y_tone)))) / max(len(y_tone) / 4.0, 1.0) + 1e-12)
    m_sp = (fr >= 100.0) & (fr <= 1300.0)
    ax.plot(fr[m_sp], spec_db[m_sp], color=accent, lw=1.0)
    for k in range(1, 6):
        ax.axvline(220.0 * k, color="#5A4A35", ls=":", lw=0.8)
    ax.set_xlim(100, 1300)
    ax.set_ylim(-95, 0)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Level (dB rel. fundamental)")
    ax.set_title(f"Harmonics @ full drive: H2={h2:.1f} dB, H3={h3:.1f} dB")
    ax.grid(alpha=0.25)

    ax = axes[2]
    # T4B release curve: 200 ms loud burst then release
    t_rel = np.arange(int(2.5 * SR), dtype=np.float64) / SR
    burst = np.zeros_like(t_rel)
    burst[:int(0.30 * SR)] = 0.5 * np.sin(2.0 * math.pi * 180.0 * t_rel[:int(0.30 * SR)])
    snap_opto = proto.snapshot(CORE_WARMTH=100.0, ADV_OPTO_SUSTAIN=100.0)
    y_opt = proto.opto_t4b(np.stack([burst, burst], axis=1), SR, snap_opto)[:, 0]
    # decode approximate gain envelope via compare with unprocessed input
    ratio_db = 20.0 * np.log10((np.abs(y_opt) + 1e-6) / (np.abs(burst) + 1e-6))
    ax.plot(t_rel, np.clip(ratio_db, -8, 4), color=accent2, lw=0.8, label="GR + makeup envelope (dB)")
    ax.axvline(0.30, color="#FFFFFF", ls="--", lw=0.8, alpha=0.6)
    ax.set_xlim(0, 2.5)
    ax.set_ylim(-8, 4)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Gain change (dB)")
    ax.set_title("Opto T4B: 10 ms attack, 60 ms + 800 ms release")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(plot2, dpi=130)
    plt.close(fig)

    # Plot 3: perceptual dry vs wet on Kasper DI
    plot3 = OUT_DIR / "perceptual_dry_vs_wet_2a.png"
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.5))
    fig.suptitle("VESPERA Iteration 2A — Perceptual profile Dry vs P1..P6 (Kasper baritone DI & Cm(add9))", fontsize=14, color=fg)
    clip_key = "K03_Triads"
    preset_names = list(proto.PRESETS_2A.keys())
    short_labels = ["Dry"] + [p.split("_")[0] for p in preset_names]
    ax = axes[0, 0]
    t1s = [perceptual[clip_key]["dry"]["T1"]] + [perceptual[clip_key]["presets"][p]["T1"] for p in preset_names]
    t2s = [perceptual[clip_key]["dry"]["T2"]] + [perceptual[clip_key]["presets"][p]["T2"] for p in preset_names]
    t3s = [perceptual[clip_key]["dry"]["T3"]] + [perceptual[clip_key]["presets"][p]["T3"] for p in preset_names]
    xpos = np.arange(len(short_labels))
    ax.bar(xpos, t1s, color=accent, label="T1")
    ax.bar(xpos, t2s, bottom=t1s, color=accent2, label="T2")
    ax.bar(xpos, t3s, bottom=np.array(t1s) + np.array(t2s), color=accent3, label="T3")
    ax.set_xticks(xpos)
    ax.set_xticklabels(short_labels, rotation=25, ha="right", fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_title("Kasper 03 Triads: Tristimulus T1/T2/T3")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(axis="y", alpha=0.3)

    ax = axes[0, 1]
    sharp = [perceptual[clip_key]["dry"]["sharpness_acum"]] + [perceptual[clip_key]["presets"][p]["sharpness_acum"] for p in preset_names]
    rough = [perceptual[clip_key]["dry"]["roughness_asper"]] + [perceptual[clip_key]["presets"][p]["roughness_asper"] for p in preset_names]
    fluct = [perceptual[clip_key]["dry"]["fluctuation_vacil"]] + [perceptual[clip_key]["presets"][p]["fluctuation_vacil"] for p in preset_names]
    ax.plot(xpos, sharp, "o-", color=accent, label="Sharpness (Acum)")
    ax.plot(xpos, rough, "s-", color=accent2, label="Roughness (Asper)")
    ax.plot(xpos, fluct, "^-", color=accent4, label="Fluctuation (Vacil)")
    ax.axhline(1.8, color=accent, ls=":", lw=0.8)
    ax.axhline(0.45, color=accent2, ls=":", lw=0.8)
    ax.axhline(0.25, color=accent4, ls=":", lw=0.8)
    ax.set_xticks(xpos)
    ax.set_xticklabels(short_labels, rotation=25, ha="right", fontsize=8)
    ax.set_title("Kasper 03 Triads: perceptual controls")
    ax.legend(fontsize=7.5)
    ax.grid(alpha=0.3)

    ax = axes[1, 0]
    col = [perceptual[clip_key]["dry"]["mono_coloration_db"] if "mono_coloration_db" in perceptual[clip_key]["dry"] else 0.0]
    # dry coloration from mono compat on dry signal
    # compute dry mono compatibility quickly for plot only (not gate)
    mc_dry = ve.mono_compat_1_3_oct(kasper_stereo[clip_key][0][:, 0],
                                    kasper_stereo[clip_key][0][:, 1], kasper_stereo[clip_key][1])
    col = [mc_dry["spectral_coloration_max_db"]] + [
        perceptual[clip_key]["presets"][p]["mono_coloration_db"] for p in preset_names]
    side = [mc_dry["side_to_mid_below_120hz_db"]] + [
        perceptual[clip_key]["presets"][p]["side_below_120hz_db"] for p in preset_names]
    ax.bar(xpos - 0.18, col, 0.36, color=accent, label="Coloration (dB, <1.5)")
    ax2 = ax.twinx()
    ax2.bar(xpos + 0.18, [-s for s in side], 0.36, color=accent2, label="Side <120Hz (dB, >40)")
    ax.set_xticks(xpos)
    ax.set_xticklabels(short_labels, rotation=25, ha="right", fontsize=8)
    ax.set_ylabel("1/3-oct coloration (dB)")
    ax2.set_ylabel("-Side/Mid < 120 Hz (dB)")
    ax.set_title("Mono compatibility & sub anchor (Kasper 03)")
    ax.grid(axis="y", alpha=0.3)
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, fontsize=7.5, loc="upper right")

    ax = axes[1, 1]
    clips_plot = ("Cm9", "K02_Tones", "K04_Scale")
    for ck, color in zip(clips_plot, (accent, accent2, accent4)):
        dry_t2 = perceptual[ck]["dry"]["T2"]
        vals = [perceptual[ck]["presets"][p]["T2"] - dry_t2 for p in preset_names]
        ax.plot(xpos[1:], vals, "o-", color=color, label=f"{ck} ΔT2")
    ax.axhline(0.0, color="#FFFFFF", lw=0.8, ls="--")
    ax.set_xticks(xpos[1:])
    ax.set_xticklabels(short_labels[1:], rotation=25, ha="right", fontsize=8)
    ax.set_ylabel("T2(wet) - T2(dry)")
    ax.set_title("Tristimulus body shift (T2 growth) across presets")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(plot3, dpi=130)
    plt.close(fig)

    plot_paths = [plot1, plot2, plot3]
    from PIL import Image
    plot_meta = {}
    plots_ok = True
    for pp in plot_paths:
        if not pp.exists() or pp.stat().st_size < 10000:
            plots_ok = False
            continue
        with Image.open(pp) as im:
            w, h = im.size
            arr = np.asarray(im.convert("L"), dtype=np.float64)
            std = float(np.std(arr))
        plot_meta[pp.name] = {"width": w, "height": h, "luma_std": round(std, 3),
                              "size_bytes": pp.stat().st_size}
        if w < 800 or h < 500 or std < 5.0:
            plots_ok = False
    details["plots"] = plot_meta
    gate("plots_3_scientific_png", plots_ok and len(plot_meta) == 3,
         {"count": len(plot_meta), "files": plot_meta})

    # ------------------------------------------------------------------
    # Summary JSON
    # ------------------------------------------------------------------
    passed = sum(1 for g in gates.values() if g["pass"])
    failed = len(gates) - passed
    result = {
        "iteration": "2A",
        "phase": "A (Python prototype, no C++ changes)",
        "module": "src/scripts/proto_warmth_chamber_2a.py",
        "module_sha256": hashlib.sha256(
            (ROOT / "src/scripts/proto_warmth_chamber_2a.py").read_bytes()).hexdigest(),
        "validator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "rfc_2b_sha256": hashlib.sha256(RFC_PATH.read_bytes()).hexdigest() if RFC_PATH.exists() else None,
        "elapsed_s": round(time.time() - t_start, 2),
        "summary": {"passed": passed, "failed": failed, "total": passed + failed,
                    "all_pass": failed == 0},
        "gates": gates,
        "details": details,
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(OUT_JSON),
        "summary": result["summary"],
        "gates": {k: v["status"] for k, v in gates.items()},
    }, ensure_ascii=False, indent=2))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
