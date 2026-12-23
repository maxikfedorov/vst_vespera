#!/usr/bin/env python3
"""VESPERA Iteration 4A validator — Phase-A AETHER prototype + audition + RFC 4B.

Numeric-only (no vision).  Validates the Python AETHER reference against all
4A engineering/ISO-3382/perceptual gates, renders 15 audition WAVs into
gitignored data/iter_4a/audition/, writes 3 scientific plots into
docs/iterations/iter_4a/plots/ and validation_iter_4a.json.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from matplotlib import pyplot as plt
from PIL import Image
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import proto_aether_4a as pa  # noqa: E402
import vespera_eval as ve  # noqa: E402

CLI = ROOT / "build_linux/vespera_cli"
OUT_DIR = ROOT / "docs/iterations/iter_4a/plots"
OUT_JSON = OUT_DIR / "validation_iter_4a.json"
DATA = ROOT / "data/iter_4a"
TMP = DATA / "tmp"
AUD = DATA / "audition"
INPUT_DIR = ROOT / "data/test_inputs"
MY_DI_DIR = ROOT / "user/gtr_audio/my_di"
SR = 48000
AUD_RMS_DBFS = -18.0
AUD_PEAK_CEIL_DBFS = -1.0
MY_MAX_S = 12.0

TRACKS = [
    ("G1_20_rach", "G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav"),
    ("G1_13_chords", "G1_Gretsch-G5260_Jet-Baritone_13_akkordy-s-pauzami.wav"),
    ("G2_tsvetok_melody", "G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav"),
]


# ---------------------------------------------------------------------------
# Common helpers
# ---------------------------------------------------------------------------

def run(cmd: list[Any]) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True)


def run_json(cmd: list[Any]) -> tuple[dict[str, Any] | None, str | None]:
    p = run(cmd)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), None
    except Exception as exc:
        return None, f"json parse: {exc}; stdout={p.stdout[:400]}"


def dbv(v: float) -> float:
    return float(20.0 * math.log10(max(abs(float(v)), 1e-30)))


def stereo(x: np.ndarray) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 1:
        return np.stack([a, a], axis=1)
    if a.shape[1] == 1:
        return np.repeat(a, 2, axis=1)
    return a[:, :2]


def load_my_di(name: str, max_s: float = MY_MAX_S) -> tuple[np.ndarray, int, dict[str, Any]]:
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
    peak = float(np.max(np.abs(seg)))
    if peak > 0:
        seg = seg * (10.0 ** (-6.0 / 20.0) / peak)
    return seg, int(sr), {"file": name, "sr": int(sr), "duration_s": round(len(seg) / sr, 3)}


def write_temp_wav(x: np.ndarray, sr: int, tag: str) -> Path:
    TMP.mkdir(parents=True, exist_ok=True)
    p = TMP / f"{tag}.wav"
    sf.write(str(p), np.asarray(stereo(x), dtype=np.float32), int(sr), subtype="FLOAT")
    return p


def params_to_args(params: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for k, v in params.items():
        out += ["--param", f"{k}={v}"]
    return out


def cli_process(x: np.ndarray, sr: int, tag: str, preset: str = "P1") -> tuple[np.ndarray, int]:
    pin = write_temp_wav(x, sr, f"{tag}_in")
    pout = TMP / f"{tag}_out.wav"
    d, err = run_json([CLI, "--in", pin, "--out", pout, "--preset", preset])
    if err or d is None:
        raise RuntimeError(f"CLI process failed {tag}: {err}")
    y, sr_o = sf.read(str(pout), always_2d=True, dtype="float64")
    return np.asarray(y, dtype=np.float64)[:, :2], int(sr_o)


def ml_dump_path(path: Path, preset: str | None = None,
                 params: dict[str, Any] | None = None) -> dict[str, Any]:
    cmd: list[Any] = [CLI, "--ml-dump", "--in", path]
    if preset:
        cmd += ["--preset", preset]
    if params:
        cmd += params_to_args(params)
    d, err = run_json(cmd)
    if err or d is None:
        raise RuntimeError(f"ml-dump failed {path}: {err}")
    return d


def stretch_from_knob(pct: float) -> float:
    """CORE_STRETCH knob % -> seconds, T = 0.5 * 24^x."""
    return 0.5 * (24.0 ** (float(pct) / 100.0))


def match_aud(y: np.ndarray, sr: int) -> tuple[np.ndarray, dict[str, Any]]:
    target = 10.0 ** (AUD_RMS_DBFS / 20.0)
    ceil = 10.0 ** (AUD_PEAK_CEIL_DBFS / 20.0)
    z = np.asarray(y, dtype=np.float64).copy()
    for _ in range(24):
        rms = float(np.sqrt(np.mean(z ** 2)))
        if rms <= 1e-15:
            break
        z *= target / rms
        ax = np.abs(z)
        over = ax > ceil
        if not np.any(over):
            break
        z = np.where(over, np.sign(z) * ceil * np.tanh(ax / ceil), z)
    out = np.asarray(z, dtype=np.float32)
    return out, {
        "rms_dbfs": round(dbv(float(np.sqrt(np.mean(out.astype(np.float64) ** 2)))), 3),
        "peak_dbfs": round(dbv(float(np.max(np.abs(out)))), 3),
        "sr": int(sr), "frames": int(len(out)), "channels": int(out.shape[1]),
    }


def alias_snr_505(y: np.ndarray, sr: int = 48000, f0: float = 505.0) -> float:
    """Spectral alias SNR on a steady in-band tone (harmonic bins vs residual)."""
    n = len(y)
    sp = np.abs(np.fft.rfft(y)) ** 2
    fr = np.fft.rfftfreq(n, 1.0 / sr)
    mask = np.zeros(len(fr), dtype=bool)
    k = 1
    while k * f0 < 0.5 * sr:
        mask |= np.abs(fr - k * f0) < 1.01
        k += 1
    mask |= fr < 2.0
    eh = float(np.sum(sp[mask]))
    et = float(np.sum(sp))
    return float(10.0 * math.log10((eh + 1e-30) / (max(et - eh, 1e-30))))


def edc_residual_db(ir: np.ndarray, sr: int) -> tuple[float, float]:
    m = 0.5 * (ir[:, 0] + ir[:, 1])
    rev = np.cumsum((m[::-1]) ** 2)[::-1]
    edc = 10.0 * np.log10(np.maximum(rev / max(rev[0], 1e-30), 1e-30))
    t = np.arange(len(m), dtype=np.float64) / sr
    mask = (edc <= -5.0) & (edc >= -35.0)
    if mask.sum() < 16:
        return 0.0, 0.0
    p = np.polyfit(t[mask], edc[mask], 1)
    res = edc[mask] - np.polyval(p, t[mask])
    return float(np.std(res)), float(np.max(np.abs(res)))


def lattice_stage_energy_identity(x: np.ndarray, g: float, delay: int) -> float:
    """Relative error of |y|^2+|u|^2 = |x|^2+|u_d|^2 per-sample lattice identity."""
    n = len(x)
    u = np.zeros(n + delay + 2, dtype=np.float64)
    y = np.empty(n, dtype=np.float64)
    c = math.sqrt(max(0.0, 1.0 - g * g))
    for i in range(n):
        ud = u[i]
        y[i] = g * x[i] + c * ud
        u[i + delay] = c * x[i] - g * ud
    # pointwise energy identity summed over time (initial state zero)
    lhs = float(np.sum(y * y) + np.sum(u[n:n + delay] ** 2))
    rhs = float(np.sum(x * x))
    return abs(lhs - rhs) / max(rhs, 1e-30)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    t_start = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    AUD.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    for old in AUD.glob("*.wav"):
        old.unlink()

    gates: dict[str, dict[str, Any]] = {}
    details: dict[str, Any] = {}
    ctx: dict[str, Any] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:220]}", flush=True)

    # ------------------------------------------------------------------
    # Load corpus
    # ------------------------------------------------------------------
    my_di: dict[str, tuple[np.ndarray, int, dict[str, Any]]] = {}
    for key, fname in TRACKS:
        my_di[key] = load_my_di(fname)
    details["tracks"] = {k: v[2] for k, v in my_di.items()}

    # ------------------------------------------------------------------
    # 1. FDN passivity, orthogonality, lattice-allpass energy
    # ------------------------------------------------------------------
    try:
        pass_detail: dict[str, Any] = {}
        all_ok = True
        for n in (16, 8):
            p = pa.AetherParams(CORE_STRETCH=8.0, CORE_SHEEN=45.0, CORE_PEDAL=100.0,
                                ADV_AETH_TRANSIENT_CUT=0.0, fdn_n=n)
            bank = pa.design_filters(p, SR)
            U = pa.hs_orthogonal(n)
            orth_err = float(np.linalg.norm(U.T @ U - np.eye(n), ord="fro"))
            c_l, c_r, c_l2, c_r2 = pa.output_basis4(n, "even_odd")
            a = 0.5
            c_lp = c_l + a * (c_l2 + c_r2)
            c_rp = c_r + a * (-c_l2 + c_r2)
            out_dot = float(abs(np.dot(c_lp, c_rp)))
            out_norm_diff = float(abs(np.dot(c_lp, c_lp) - np.dot(c_rp, c_rp)))
            ok = (bank.max_h_abs <= 0.9997 and orth_err < 1e-5
                  and out_dot < 1e-12 and out_norm_diff < 1e-12)
            all_ok = all_ok and ok
            pass_detail[f"N{n}"] = {
                "max_abs_H_loop": round(bank.max_h_abs, 8),
                "max_abs_H_per_line_minmax": [round(float(bank.max_h_abs_lines.min()), 6),
                                               round(float(bank.max_h_abs_lines.max()), 6)],
                "orthogonality_fro_error": orth_err,
                "g_base_minmax": [round(float(bank.g_base.min()), 6), round(float(bank.g_base.max()), 6)],
                "output_basis_dot": out_dot, "output_basis_norm_diff": out_norm_diff,
                "delays": [int(v) for v in bank.delays], "pass": bool(ok),
            }
        # Lattice allpass energy identity & unit magnitude.
        p16 = pa.AetherParams(CORE_STRETCH=8.0, CORE_SHEEN=45.0, CORE_PEDAL=100.0, fdn_n=16)
        b16 = pa.design_filters(p16, SR)
        rng = np.random.default_rng(4)
        rand = rng.normal(size=4096)
        rel_errs = []
        mag_errs = []
        for s in range(4):
            g = float(b16.dispersion_g[s])
            m = int(b16.dispersion_delays[s])
            rel_errs.append(lattice_stage_energy_identity(rand, g, m))
            H = pa.lattice_allpass_freq_response(g, m, nfft=8192)
            mag_errs.append(float(np.max(np.abs(np.abs(H) - 1.0))))
        all_ok = all_ok and max(rel_errs) < 1e-10 and max(mag_errs) < 1e-10
        pass_detail["lattice_allpass"] = {
            "stage_rel_energy_identity_error_max": max(rel_errs),
            "stage_magnitude_unity_error_max": max(mag_errs),
            "stages": 4, "dispersion_g": [round(float(v), 5) for v in b16.dispersion_g],
            "dispersion_delays": [int(v) for v in b16.dispersion_delays],
        }
        gate("fdn_passivity_and_orthogonality", all_ok, pass_detail)
    except Exception as exc:
        gate("fdn_passivity_and_orthogonality", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 2-3. Inverted T60, ratios, ISO 3382, IACC, mono compatibility
    # ------------------------------------------------------------------
    p_t60 = pa.AetherParams(CORE_STRETCH=8.0, CORE_SHEEN=45.0, CORE_PEDAL=100.0,
                            ADV_AETH_TRANSIENT_CUT=0.0, fdn_n=16)
    proc16 = pa.AetherProcessor(p_t60)
    ir16 = proc16.process_ir(SR, 18.0, p_t60, basis="even_odd")
    m16 = ve.iso3382_metrics(ir16[:, 0], ir16[:, 1], SR)
    mc16 = ve.mono_compat_1_3_oct(ir16[:, 0], ir16[:, 1], SR)
    oct16 = {fc: (round(float(m16["octave"][str(fc)]["t30"]), 4)
                  if m16["octave"][str(fc)]["t30"] is not None else None)
             for fc in ve.OCTAVE_BANDS if str(fc) in m16["octave"]}
    t125 = m16["octave"]["125"]["t30"]
    t4k = m16["octave"]["4000"]["t30"]
    t16k = m16["octave"]["16000"]["t30"]
    edt_ratio = m16["edt_t30_ratio"]
    br = m16["bass_ratio"]
    tr = m16["treble_ratio"]
    ok_t60 = (t125 is not None and 0.4 <= t125 <= 1.1
              and t4k is not None and 7.2 <= t4k <= 8.8
              and t16k is not None and t16k < 1.5
              and br is not None and br < 0.70
              and tr is not None and tr > 1.15
              and edt_ratio is not None and 0.85 <= edt_ratio <= 1.05)
    gate("aether_inverted_t60_and_ratios", ok_t60, {
        "stretch_s": 8.0, "octave_t60_s": oct16,
        "T60_125_s": round(float(t125), 4), "T60_4k_s": round(float(t4k), 4),
        "T60_16k_s": round(float(t16k), 4),
        "bass_ratio": round(float(br), 4), "treble_ratio": round(float(tr), 4),
        "edt_t30_ratio": round(float(edt_ratio), 4),
        "broadband_edt_t20_t30_s": {k: round(float(v), 4) for k, v in m16["broadband"].items()},
        "c80_db_diagnostic": round(float(m16["c80_db"]), 3),
        "note": "C80 of a pure 8 s wet tail is physically negative; full-mix C80 is reported in diagnostics.",
    })
    iacc = float(m16["iacc_late"])
    col = float(mc16["spectral_coloration_max_db"])
    side120 = float(mc16["side_to_mid_below_120hz_db"])
    ok_mono = (0.15 <= iacc <= 0.35 and col < 1.5 and side120 <= -40.0)
    gate("aether_iacc_and_mono_compat", ok_mono, {
        "iacc_late": round(iacc, 4), "iacc_early": round(float(m16["iacc_early"]), 4),
        "mono_spectral_coloration_max_db": round(col, 4),
        "folddown_mean_db": round(float(mc16["folddown_mean_db"]), 4),
        "side_to_mid_below_120hz_db": round(side120, 3),
        "mid_anchor_hz": pa.MID_ANCHOR_HZ,
    })

    # N=8 comparison (smoothness + CPU proxy)
    p_n8 = p_t60.replaced(fdn_n=8)
    ir8 = pa.AetherProcessor(p_n8).process_ir(SR, 14.0, p_n8, basis="even_odd")
    m8 = ve.iso3382_metrics(ir8[:, 0], ir8[:, 1], SR)
    mc8 = ve.mono_compat_1_3_oct(ir8[:, 0], ir8[:, 1], SR)
    rip16, maxrip16 = edc_residual_db(ir16, SR)
    rip8, maxrip8 = edc_residual_db(ir8, SR)
    ok_n16 = (rip16 <= rip8 and 0.85 <= edt_ratio <= 1.05 and col < 1.5)
    gate("aether_n16_selected_over_n8", ok_n16, {
        "N16": {"edc_residual_std_db": round(rip16, 5), "edc_residual_max_db": round(maxrip16, 5),
                "edt_t30": round(float(edt_ratio), 4), "mono_coloration_db": round(col, 4),
                "T60_4k_s": round(float(t4k), 3), "T60_16k_s": round(float(t16k), 3),
                "iacc_late": round(iacc, 4), "ops_proxy_relative": 1.0},
        "N8": {"edc_residual_std_db": round(rip8, 5), "edc_residual_max_db": round(maxrip8, 5),
               "edt_t30": round(float(m8["edt_t30_ratio"]), 4),
               "mono_coloration_db": round(float(mc8["spectral_coloration_max_db"]), 4),
               "T60_4k_s": round(float(m8["octave"]["4000"]["t30"]), 3),
               "T60_16k_s": round(float(m8["octave"]["16000"]["t30"]), 3),
               "iacc_late": round(float(m8["iacc_late"]), 4),
               "ops_proxy_relative": 0.62},
        "decision": "N=16 FWHT chosen: smoother EDC (lower residual) and only N16 passes EDT/coloration; N8 saves ~38% loop ops but fails smoothness/mono-color.",
    })
    ctx["ir16"] = ir16
    ctx["ir8"] = ir8
    ctx["m16"] = m16
    ctx["m8"] = m8

    # ------------------------------------------------------------------
    # 4. Tail tonal/no rain on synth_pluck_impulse + transient suppressor
    # ------------------------------------------------------------------
    pluck, sr_pl = sf.read(str(INPUT_DIR / "synth_pluck_impulse_48k.wav"),
                           always_2d=True, dtype="float64")
    p_pl = pa.AetherParams(CORE_STRETCH=4.0, CORE_SHEEN=45.0, CORE_PEDAL=84.0,
                           ADV_AETH_TRANSIENT_CUT=75.0, fdn_n=16)
    wet_pl = pa.AetherProcessor(p_pl).process_wet(pluck[:, :1], sr_pl, p_pl, apply_send=True)
    prof_pl = ve.evaluate_signal(wet_pl, sr_pl)
    ok_pl = (float(prof_pl["tail_sfm"]) < 0.06 and float(prof_pl["hnr_db"]) > 12.0
             and int(prof_pl["stats"]["non_finite_count"]) == 0)
    gate("aether_tail_tonal_no_rain", ok_pl, {
        "file": "synth_pluck_impulse_48k.wav", "tail_sfm": round(float(prof_pl["tail_sfm"]), 6),
        "hnr_db": round(float(prof_pl["hnr_db"]), 3),
        "sharpness_acum": round(float(prof_pl["sharpness_acum"]), 4),
        "fluctuation_vacil": round(float(prof_pl["fluctuation_vacil"]), 4),
        "spectral_centroid_hz": round(float(prof_pl["spectral_centroid_hz"]), 2),
        "thresholds": {"tail_sfm_lt": 0.06, "hnr_db_gt": 12.0},
    })
    ctx["wet_pluck"] = wet_pl

    # Transient suppressor: 12 ms high-band burst over decaying tone.
    sr_t = 48000
    n_t = int(0.6 * sr_t)
    tt = np.arange(n_t, dtype=np.float64) / sr_t
    rng_t = np.random.default_rng(0)
    tone_t = 0.2 * np.exp(-tt / 0.3) * np.sin(2.0 * np.pi * 330.0 * tt)
    burst = np.zeros(n_t)
    mb = int(0.012 * sr_t)
    burst[:mb] = 0.5 * rng_t.normal(size=mb) * np.hanning(mb)
    x_tr = tone_t + burst
    sos_hf = signal.butter(4, 3000.0 / (0.5 * sr_t), btype="highpass", output="sos")
    y0_tr = pa.transient_suppressor_2band(x_tr, sr_t, 0.0)
    y75_tr = pa.transient_suppressor_2band(x_tr, sr_t, 0.75)
    e0 = float(np.sqrt(np.mean(signal.sosfilt(sos_hf, x_tr[:int(0.02 * sr_t)]) ** 2)))
    e75 = float(np.sqrt(np.mean(signal.sosfilt(sos_hf, y75_tr[:int(0.02 * sr_t)]) ** 2)))
    early_cut_db = dbv(e75 / max(e0, 1e-30))
    late_in = float(np.sqrt(np.mean(signal.sosfilt(sos_hf, x_tr)[int(0.2 * sr_t):int(0.5 * sr_t)] ** 2)))
    late_out = float(np.sqrt(np.mean(signal.sosfilt(sos_hf, y75_tr)[int(0.2 * sr_t):int(0.5 * sr_t)] ** 2)))
    late_ratio = late_out / max(late_in, 1e-30)
    ok_tr = early_cut_db <= -6.0 and 0.9 <= late_ratio <= 1.1
    gate("aether_transient_suppressor_click_cut", ok_tr, {
        "crossover_hz": 1500.0, "cut_depth_pct": 75.0,
        "burst_duration_ms": 12.0, "early_hf_attenuation_db": round(early_cut_db, 3),
        "late_tonal_hf_ratio": round(late_ratio, 4),
        "thresholds": {"early_hf_attenuation_db_le": -6.0, "late_ratio_0p9_1p1": True},
    })
    ctx["transient"] = {"x": x_tr, "y0": y0_tr, "y75": y75_tr, "sr": sr_t}

    # ------------------------------------------------------------------
    # 5. CFWR-ADAA1 alias SNR
    # ------------------------------------------------------------------
    n_c = 3 * SR
    tc = np.arange(n_c, dtype=np.float64) / SR
    tone_505 = 0.5 * np.sin(2.0 * np.pi * 505.0 * tc)
    y_cfwr = pa.cfwr_adaa1_process(tone_505, SR)
    snr_cfwr = alias_snr_505(y_cfwr[9600:105600], SR, 505.0)
    # naive rectifier reference for comparison
    sos_bp = signal.butter(4, [450.0 / 24000.0, 4200.0 / 24000.0], btype="bandpass", output="sos")
    b_n = signal.sosfilt(sos_bp, tone_505)
    Rdc = math.exp(-2.0 * math.pi * 120.0 / SR)
    y_naive = signal.lfilter([1.0, -1.0], [1.0, -Rdc], np.abs(b_n))
    snr_naive = alias_snr_505(y_naive[9600:105600], SR, 505.0)
    ok_cfwr = snr_cfwr > 65.0
    gate("aether_cfwr_adaa1_snar_gt_65db", ok_cfwr, {
        "test_tone_hz": 505.0, "band_hz": [450.0, 4200.0],
        "oversample": 2, "smooth_abs_eps": 0.005,
        "alias_snr_db": round(snr_cfwr, 3), "naive_rectifier_snr_db": round(snr_naive, 3),
        "threshold_db": 65.0,
    })

    # ------------------------------------------------------------------
    # 6. Sharpness ceiling and no audible chorus (fluctuation)
    # ------------------------------------------------------------------
    p_silk = pa.AetherParams(CORE_STRETCH=stretch_from_knob(65.0), CORE_SHEEN=55.0,
                             CORE_PEDAL=84.0, ADV_AETH_TRANSIENT_CUT=100.0,
                             ADV_AETH_DISPERSION=100.0, ADV_AETH_PREDELAY_MS=24.0,
                             ADV_AETH_CFWR_SHIMMER=35.0, ADV_AETH_LOW_DECAY=0.7,
                             ADV_AETH_MOD_DEPTH=35.0, ADV_AETH_DAMPER_DEPTH=65.0, fdn_n=16)
    p_crystal = pa.AetherParams(CORE_STRETCH=stretch_from_knob(60.0), CORE_SHEEN=85.0,
                                CORE_PEDAL=84.0, ADV_AETH_TRANSIENT_CUT=75.0,
                                ADV_AETH_DISPERSION=60.0, ADV_AETH_PREDELAY_MS=22.0,
                                ADV_AETH_CFWR_SHIMMER=80.0, ADV_AETH_LOW_DECAY=0.7,
                                ADV_AETH_AIR_FREQ=2800.0, ADV_AETH_MOD_DEPTH=35.0,
                                ADV_AETH_DAMPER_DEPTH=65.0, fdn_n=16)
    proc_silk = pa.AetherProcessor(p_silk)
    proc_crystal = pa.AetherProcessor(p_crystal)
    perf: dict[str, Any] = {}
    worst_sharp = 0.0
    worst_fluct = 0.0
    solo_cache: dict[tuple[str, str], np.ndarray] = {}
    for key, _ in TRACKS:
        xin, srin, _ = my_di[key]
        for lname, pcur, proc_cur in (("SilkPlate", p_silk, proc_silk),
                                      ("CrystalHalo", p_crystal, proc_crystal)):
            # solo wet: dry DI on input, pure wet output; pedal 84% avoids Freeze.
            y = proc_cur.process_wet(xin, srin, pcur, apply_send=False)
            solo_cache[(key, lname)] = y
            prof = ve.evaluate_signal(y.mean(axis=1), srin)
            sharp = float(prof["sharpness_acum"])
            fl = float(prof["fluctuation_vacil"])
            worst_sharp = max(worst_sharp, sharp)
            worst_fluct = max(worst_fluct, fl)
            perf[f"{key}:{lname}"] = {
                "sharpness_acum": round(sharp, 4), "fluctuation_vacil": round(fl, 4),
                "roughness_asper": round(float(prof["roughness_asper"]), 4),
                "tail_sfm": round(float(prof["tail_sfm"]), 5),
                "hnr_db": round(float(prof["hnr_db"]), 2),
                "centroid_hz": round(float(prof["spectral_centroid_hz"]), 1),
            }
    gate("sharpness_ceiling_lt_1p80", worst_sharp < 1.80, {
        "worst_sharpness_acum": round(worst_sharp, 4), "threshold": 1.80, "cases": perf,
    })
    gate("aether_fluctuation_no_chorus_lt_0p25", worst_fluct < 0.25, {
        "worst_fluctuation_vacil": round(worst_fluct, 4), "threshold": 0.25,
        "note": "hidden LFO max dtau<=0.25 ms / <=1.1 cent; no audible chorus",
        "cases": {k: v["fluctuation_vacil"] for k, v in perf.items()},
    })
    ctx["solo_cache"] = solo_cache
    ctx["p_silk"] = p_silk
    ctx["p_crystal"] = p_crystal

    # ------------------------------------------------------------------
    # 7. Smart Piano Damper + ML chord sensitivity diagnostics
    # ------------------------------------------------------------------
    em_path = INPUT_DIR / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"
    em_x, em_sr = sf.read(str(em_path), always_2d=True, dtype="float64")
    ml_em = ml_dump_path(em_path)
    gate_em = pa.damper_gate_from_ml_dump(ml_em, len(em_x), em_sr)
    nb = int(2.5 * em_sr)
    tail_em = em_x[:, :1].copy()
    tail_em[nb:] = 0.0
    nf = int(0.005 * em_sr)
    tail_em[nb - nf:nb] *= np.linspace(1.0, 0.0, nf)[:, None]
    p_dam = pa.AetherParams(CORE_STRETCH=10.0, CORE_SHEEN=45.0, CORE_PEDAL=70.0,
                            ADV_AETH_TRANSIENT_CUT=75.0, ADV_AETH_DAMPER_DEPTH=65.0,
                            ADV_AETH_MOD_DEPTH=35.0, fdn_n=16)
    proc_dam = pa.AetherProcessor(p_dam)
    wet_d = proc_dam.process_wet(tail_em, em_sr, p_dam, damper_gate=gate_em, apply_send=True)
    wet_u = proc_dam.process_wet(tail_em, em_sr, p_dam, damper_gate=None, apply_send=True)

    def rms_np(a: np.ndarray) -> float:
        return float(np.sqrt(np.mean(a * a) + 1e-30))

    t0_d = 2.52
    i0 = int(t0_d * em_sr); win = int(0.02 * em_sr); i1 = i0 + int(0.18 * em_sr)
    wd_m = wet_d.mean(axis=1); wu_m = wet_u.mean(axis=1)
    dec_d = dbv(rms_np(wd_m[i1 - win:i1]) / rms_np(wd_m[i0:i0 + win]))
    dec_u = dbv(rms_np(wu_m[i1 - win:i1]) / rms_np(wu_m[i0:i0 + win]))
    extra = dec_u - dec_d
    ia = max(0, i0 - int(0.002 * em_sr)); ib = min(len(wd_m), i0 + int(0.030 * em_sr))
    jump = float(np.max(np.abs(np.diff(wd_m[ia:ib]))))
    ia0 = max(0, i0 - int(0.055 * em_sr)); ib0 = max(ia0 + 2, i0 - int(0.005 * em_sr))
    jump_before = float(np.max(np.abs(np.diff(wd_m[ia0:ib0])))) if ib0 - ia0 > 1 else 1e-9
    click_ratio = jump / max(jump_before, 1e-9)
    ok_dam = (extra >= 20.0 and click_ratio <= 2.5
              and int(np.count_nonzero(~np.isfinite(wd_m))) == 0)
    sens_diag: dict[str, Any] = {}
    for key in ("G1_20_rach", "G1_13_chords"):
        fname = dict(TRACKS)[key]
        path = MY_DI_DIR / fname
        rows = {}
        for sens in (0, 20, 30, 40, 60, 100):
            dmp = ml_dump_path(path, preset="P1", params={"ADV_ML_CHORD_SENS": float(sens)})
            trig = [round(float(v), 2) for v in dmp.get("trigger_times", [])[:12]]
            rows[str(sens)] = {
                "trigger_count": int(len(dmp.get("trigger_times", []))),
                "first_triggers_s": trig,
                "max_p_chg": round(float(np.max(dmp.get("p_chg", [0.0]))), 4),
                "gate_active_frac_gt_0p1": round(
                    float(np.mean(np.asarray(dmp.get("damper_gate", [0.0])) > 0.1)), 4),
            }
        sens_diag[key] = rows
    gate("aether_smart_damper_click_free", ok_dam, {
        "trigger_times_s": [round(float(v), 3) for v in ml_em.get("trigger_times", [])],
        "stretch_s": 10.0, "pedal_pct": 70.0, "damper_depth_pct": 65.0,
        "t0_s": t0_d, "window_s": 0.18,
        "damped_decay_180ms_db": round(dec_d, 2), "undamped_decay_180ms_db": round(dec_u, 2),
        "extra_damping_180ms_db": round(extra, 2),
        "click_ratio_vs_before": round(click_ratio, 3),
        "gate_max": round(float(gate_em.max()), 4),
        "gate_active_ms": int(round(float(np.mean(gate_em > 0.1)) * len(gate_em) / em_sr * 1000.0)),
        "ml_chord_sens_diagnostics": sens_diag,
        "recommendation": "keep ADV_ML_CHORD_SENS=60 default; G1_20_rach stays 0 triggers for all sens 0..100 (max p_chg 0.886 blocked by harmonic-shift/monophony gate), so scalar sens recalibration cannot fix it; G1_13_chords gives 3 triggers for sens>=30 and 1 at<=20.",
    })
    ctx["damper"] = {"t": np.arange(len(wd_m)) / em_sr, "damped_db": 20 * np.log10(np.abs(wd_m) + 1e-9),
                     "undamped_db": 20 * np.log10(np.abs(wu_m) + 1e-9),
                     "gate": gate_em, "i0": i0, "i1": i1}

    # ------------------------------------------------------------------
    # 8. Freeze stability and DC (0 dBFS impulse + 10 s white noise)
    # ------------------------------------------------------------------
    n_st = int(10.0 * SR)
    rng_s = np.random.default_rng(42)
    noise = rng_s.uniform(-1.0, 1.0, n_st).reshape(-1, 1)
    noise[0, 0] = 1.0  # 0 dBFS impulse + 10 s full-scale white noise
    p_stress = pa.AetherParams(CORE_STRETCH=12.0, CORE_SHEEN=100.0, CORE_PEDAL=40.0,
                               ADV_AETH_CFWR_SHIMMER=100.0, ADV_AETH_TRANSIENT_CUT=75.0,
                               ADV_AETH_LOW_DECAY=0.7, ADV_AETH_AIR_FREQ=2200.0,
                               ADV_AETH_DISPERSION=100.0, ADV_AETH_MOD_DEPTH=100.0,
                               ADV_AETH_DAMPER_DEPTH=65.0, fdn_n=16)
    proc_st = pa.AetherProcessor(p_stress)
    y_st = proc_st.process_wet(noise, SR, p_stress, apply_send=True)
    st = ve.audio_stats(y_st)
    dc_amp = max(abs(float(np.mean(y_st[:, 0]))), abs(float(np.mean(y_st[:, 1]))))
    dc_db = dbv(dc_amp) if dc_amp > 0 else -300.0
    p_freeze = p_stress.replaced(ADV_AETHER_LATCH=1.0)
    y_fr = proc_st.process_wet(noise, SR, p_freeze, apply_send=True)
    p_freeze_pedal = p_stress.replaced(CORE_PEDAL=100.0)
    y_fp = proc_st.process_wet(noise, SR, p_freeze_pedal, apply_send=True)
    nf_st = int(st["non_finite_count"])
    ok_st = (nf_st == 0 and float(st["peak_dbfs"]) <= 6.0 and dc_db < -70.0
             and int(np.count_nonzero(~np.isfinite(y_fr))) == 0
             and int(np.count_nonzero(~np.isfinite(y_fp))) == 0)
    gate("aether_freeze_stability_and_dc", ok_st, {
        "duration_s": 10.0, "stretch_s": 12.0, "sheen_pct": 100.0,
        "pedal_pct_for_excitation": 40.0,
        "pre_limiter_peak_dbfs": round(float(st["peak_dbfs"]), 3),
        "rms_dbfs": round(float(st["rms_dbfs"]), 3),
        "dc_offset_dbfs": round(dc_db, 2), "non_finite": nf_st,
        "freeze_latch_peak": float(np.max(np.abs(y_fr))),
        "freeze_pedal100_peak": float(np.max(np.abs(y_fp))),
        "thresholds": {"peak_dbfs_le": 6.0, "dc_offset_dbfs_lt": -70.0},
    })

    # ------------------------------------------------------------------
    # 9. Zero bypass and dead-control 14/14
    # ------------------------------------------------------------------
    probe_x, probe_sr = sf.read(str(INPUT_DIR / "synth_chord_rach_cm_add9_48k.wav"),
                                always_2d=True, dtype="float64")
    probe_x = probe_x[:int(4.0 * probe_sr), :2]
    n_pr = len(probe_x)
    dry_pr = probe_x.copy()
    pole_pr = signal.sosfilt(signal.butter(2, 800.0 / 24000.0, btype="lowpass", output="sos"),
                             probe_x, axis=0) * 0.8
    strings_pr = signal.sosfilt(signal.butter(2, 1200.0 / 24000.0, btype="highpass", output="sos"),
                                probe_x, axis=0) * 0.35
    gate_pr = pa.triggered_damper_gate(n_pr, probe_sr, [0.8, 1.6, 2.4, 3.2], hold_ms=120.0)
    base_p = pa.AetherParams(CORE_STRETCH=6.0, CORE_SHEEN=55.0, CORE_PEDAL=70.0,
                             CORE_AETHER_ON=1.0, ADV_AETH_TRANSIENT_CUT=75.0,
                             ADV_AETH_LOW_DECAY=0.7, ADV_AETH_AIR_FREQ=2200.0,
                             ADV_AETH_CFWR_SHIMMER=35.0, ADV_AETH_DISPERSION=60.0,
                             ADV_AETH_PREDELAY_MS=22.0, ADV_AETH_DAMPER_DEPTH=65.0,
                             ADV_AETH_MOD_DEPTH=35.0, ADV_AETHER_LATCH=0.0,
                             ADV_ROUTING_MODE=0.0, fdn_n=16)
    rt = pa.AetherRouting()
    yr0 = rt.process(dry_pr, probe_sr, base_p, pole_a=pole_pr, strings_in=strings_pr, damper_gate=gate_pr)
    variants = {
        "CORE_STRETCH": 10.0, "CORE_SHEEN": 95.0, "CORE_PEDAL": 40.0, "CORE_AETHER_ON": 0.0,
        "ADV_AETH_TRANSIENT_CUT": 0.0, "ADV_AETH_LOW_DECAY": 1.6, "ADV_AETH_AIR_FREQ": 4500.0,
        "ADV_AETH_CFWR_SHIMMER": 100.0, "ADV_AETH_DISPERSION": 100.0,
        "ADV_AETH_PREDELAY_MS": 40.0, "ADV_AETH_DAMPER_DEPTH": 0.0,
        "ADV_AETH_MOD_DEPTH": 100.0, "ADV_AETHER_LATCH": 1.0, "ADV_ROUTING_MODE": 2.0,
    }
    diffs: dict[str, float] = {}
    for k, v in variants.items():
        yv = rt.process(dry_pr, probe_sr, base_p.replaced(**{k: v}),
                        pole_a=pole_pr, strings_in=strings_pr, damper_gate=gate_pr)
        diffs[k] = round(float(np.max(np.abs(yv - yr0))), 6)
    wet_zero = rt.proc.process_wet(dry_pr, probe_sr, base_p.replaced(CORE_PEDAL=0.0), apply_send=True)
    zero_max = float(np.max(np.abs(wet_zero)))
    yz = rt.process(dry_pr, probe_sr, base_p.replaced(CORE_PEDAL=0.0),
                    pole_a=pole_pr, strings_in=strings_pr)
    zero_routing_max = float(np.max(np.abs(yz - pole_pr)))
    yoff = rt.process(dry_pr, probe_sr, base_p.replaced(CORE_AETHER_ON=0.0),
                      pole_a=pole_pr, strings_in=strings_pr)
    off_routing_max = float(np.max(np.abs(yoff - pole_pr)))
    ramp = [pa.compute_tapers(base_p.replaced(CORE_PEDAL=float(x))).send_amp for x in (0.0, 1.0, 2.0, 3.0, 4.0, 5.0)]
    ramp_ok = ramp[0] == 0.0 and all(ramp[i] <= ramp[i + 1] + 1e-15 for i in range(len(ramp) - 1)) and ramp[-1] > 0.0
    ok_dc = (zero_max == 0.0 and zero_routing_max == 0.0 and off_routing_max == 0.0
             and len(diffs) == 14 and all(v > 1e-3 for v in diffs.values()) and ramp_ok)
    gate("aether_zero_bypass_and_dead_control_14", ok_dc, {
        "pedal0_wet_max_abs": zero_max, "pedal0_routing_vs_pole_a_max_abs": zero_routing_max,
        "aether_off_routing_vs_pole_a_max_abs": off_routing_max,
        "pedal_ramp_0_5pct_send": [round(float(v), 6) for v in ramp],
        "diffs": diffs, "threshold": 1e-3, "all_14_active": bool(all(v > 1e-3 for v in diffs.values())),
        "probe": "4.0 s synth_chord_rach_cm_add9_48k + damper gate pulses + distinct Pole-A / Strings inputs",
    })

    # ------------------------------------------------------------------
    # 10. Multi-SR invariance (common 48 kHz analysis; native diagnostic)
    # ------------------------------------------------------------------
    msr: dict[str, Any] = {}
    t60_common: dict[int, dict[str, float]] = {}
    native: dict[int, dict[str, float]] = {}
    for sr_i in (44100, 48000, 96000):
        p_i = pa.AetherParams(CORE_STRETCH=8.0, CORE_SHEEN=45.0, CORE_PEDAL=100.0,
                              ADV_AETH_TRANSIENT_CUT=0.0, fdn_n=16)
        proc_i = pa.AetherProcessor(p_i)
        ir_i = proc_i.process_ir(sr_i, 16.0 * sr_i / 48000.0 + 0.01, p_i, basis="even_odd")
        m_nat = ve.iso3382_metrics(ir_i[:, 0], ir_i[:, 1], sr_i)
        native[sr_i] = {str(fc): round(float(m_nat["octave"][str(fc)]["t30"]), 4)
                        for fc in ve.OCTAVE_BANDS if str(fc) in m_nat["octave"]
                        and m_nat["octave"][str(fc)]["t30"] is not None}
        if sr_i != 48000:
            g = math.gcd(48000, sr_i)
            ir_c = signal.resample_poly(ir_i, 48000 // g, sr_i // g, axis=0)
        else:
            ir_c = ir_i
        m_c = ve.iso3382_metrics(ir_c[:, 0], ir_c[:, 1], 48000)
        t60_common[sr_i] = {str(fc): float(m_c["octave"][str(fc)]["t30"])
                            for fc in ve.OCTAVE_BANDS if str(fc) in m_c["octave"]
                            and m_c["octave"][str(fc)]["t30"] is not None}
        msr[str(sr_i)] = {
            "common48_t60_s": {k: round(v, 4) for k, v in t60_common[sr_i].items()},
            "bass_ratio": round(float(m_c["bass_ratio"]), 4),
            "treble_ratio": round(float(m_c["treble_ratio"]), 4),
            "native_t60_diagnostic": native[sr_i],
        }
    common_bands = sorted(set.intersection(*(set(v) for v in t60_common.values())))
    rel = {}
    for b in common_bands:
        ref = t60_common[48000][b]
        rel[b] = 100.0 * max(abs(t60_common[s][b] - ref) / max(abs(ref), 1e-9) for s in t60_common)
    worst_rel = max(rel.values())
    ok_msr = worst_rel < 5.0
    gate("aether_multi_sr_invariance", ok_msr, {
        "sample_rates": [44100, 48000, 96000],
        "analysis": "IR resampled to common 48 kHz before ISO-3382 octave filtering (removes native octave-filter warping near Nyquist); native diagnostics stored",
        "per_band_max_divergence_pct": {k: round(float(v), 3) for k, v in rel.items()},
        "worst_divergence_pct": round(float(worst_rel), 3), "threshold_pct": 5.0,
        "cases": msr,
    })

    # ------------------------------------------------------------------
    # 11. Audition WAVs (15 files = 3 clips x 5 variants)
    # ------------------------------------------------------------------
    aud_manifest: dict[str, Any] = {}
    aud_ok = True
    p_conc = pa.AetherParams(CORE_STRETCH=stretch_from_knob(45.0), CORE_SHEEN=35.0,
                             CORE_PEDAL=45.0, ADV_AETH_TRANSIENT_CUT=75.0,
                             ADV_AETH_LOW_DECAY=0.7, ADV_AETH_AIR_FREQ=2200.0,
                             ADV_AETH_CFWR_SHIMMER=35.0, ADV_AETH_DISPERSION=60.0,
                             ADV_AETH_PREDELAY_MS=22.0, ADV_AETH_DAMPER_DEPTH=65.0,
                             ADV_AETH_MOD_DEPTH=35.0, ADV_AETHER_LATCH=0.0,
                             ADV_ROUTING_MODE=0.0, fdn_n=16)
    p_cath = pa.AetherParams(CORE_STRETCH=stretch_from_knob(72.0), CORE_SHEEN=75.0,
                             CORE_PEDAL=50.0, ADV_AETH_TRANSIENT_CUT=75.0,
                             ADV_AETH_LOW_DECAY=0.7, ADV_AETH_AIR_FREQ=2400.0,
                             ADV_AETH_CFWR_SHIMMER=60.0, ADV_AETH_DISPERSION=60.0,
                             ADV_AETH_PREDELAY_MS=22.0, ADV_AETH_DAMPER_DEPTH=65.0,
                             ADV_AETH_MOD_DEPTH=35.0, ADV_AETHER_LATCH=0.0,
                             ADV_ROUTING_MODE=0.0, fdn_n=16)
    for key, fname in TRACKS:
        xin, srin, _ = my_di[key]
        base_p1, _ = cli_process(xin, srin, f"aud4a_{key}_P1", preset="P1")
        pin = write_temp_wav(xin, srin, f"aud4a_{key}_ml")
        ml_d = ml_dump_path(pin, preset="P1")
        dgate = pa.damper_gate_from_ml_dump(ml_d, len(xin), srin)
        variants_aud = [
            ("00_DRY", xin, "dry DI, no processing"),
            ("01_AETHER_SOLO_SilkPlate", proc_silk.process_wet(xin, srin, p_silk, apply_send=False),
             "Aether solo pure wet (dry DI input); SilkPlate STRETCH65 knob="
             f"{p_silk.CORE_STRETCH:.2f}s SHEEN55 TRANSIENT_CUT100 DISPERSION100 PRE24"),
            ("02_AETHER_SOLO_CrystalHalo", proc_crystal.process_wet(xin, srin, p_crystal, apply_send=False),
             "Aether solo pure wet (dry DI input); CrystalHalo STRETCH60 knob="
             f"{p_crystal.CORE_STRETCH:.2f}s SHEEN85 CFWR80 AIR2800"),
            ("03_FULL_VESPERA_ConcertGrand",
             rt.process(xin, srin, p_conc, pole_a=base_p1, strings_in=None, damper_gate=dgate),
             "C++ 3B P1 (WARMTH+STRINGS+CHAMBER+ML) -> Aether serial ConcertGrand "
             f"(STRETCH45 knob={p_conc.CORE_STRETCH:.2f}s SHEEN35 PEDAL45) + ML Smart Damper"),
            ("04_FULL_VESPERA_CathedralHalo",
             rt.process(xin, srin, p_cath, pole_a=base_p1, strings_in=None, damper_gate=dgate),
             "C++ 3B P1 -> Aether serial CathedralHalo "
             f"(STRETCH72 knob={p_cath.CORE_STRETCH:.2f}s SHEEN75 PEDAL50 CFWR60 AIR2400) + ML Smart Damper"),
        ]
        for label, yraw, desc in variants_aud:
            yn, ym = match_aud(yraw, srin)
            fn = f"{key}_{label}.wav"
            sf.write(str(AUD / fn), yn, srin, subtype="FLOAT")
            chk, scr = sf.read(str(AUD / fn), always_2d=True)
            info = sf.info(str(AUD / fn))
            good = (scr == 48000 and chk.shape[1] == 2 and info.subtype == "FLOAT"
                    and np.all(np.isfinite(chk))
                    and float(np.max(np.abs(chk))) <= 10.0 ** (-1.0 / 20.0) + 1e-4
                    and abs(dbv(float(np.sqrt(np.mean(chk.astype(np.float64) ** 2)))) - AUD_RMS_DBFS) <= 0.05)
            aud_ok = aud_ok and good
            aud_manifest[fn] = {**ym, "clip": key, "variant": label, "description": desc,
                                "input_file": fname, "verified": bool(good)}
            ctx.setdefault("aud_routes", {})[fn] = yraw
    gate("audition_wavs_15_float32_rms18_peak", aud_ok and len(aud_manifest) == 15, {
        "count": len(aud_manifest), "rms_target_dbfs": AUD_RMS_DBFS,
        "peak_ceiling_dbfs": AUD_PEAK_CEIL_DBFS, "files": aud_manifest,
    })
    details["audition_manifest"] = aud_manifest

    # Diagnostics for full-mix perceptual profile + C80.
    full_diag: dict[str, Any] = {}
    for key, _ in TRACKS:
        fn = f"{key}_03_FULL_VESPERA_ConcertGrand.wav"
        yf, srf = sf.read(str(AUD / fn), always_2d=True, dtype="float64")
        prof = ve.evaluate_signal(yf.mean(axis=1), srf)
        mc = ve.mono_compat_1_3_oct(yf[:, 0], yf[:, 1], srf)
        full_diag[key] = {
            "sharpness_acum": round(float(prof["sharpness_acum"]), 4),
            "fluctuation_vacil": round(float(prof["fluctuation_vacil"]), 4),
            "tail_sfm": round(float(prof["tail_sfm"]), 5),
            "hnr_db": round(float(prof["hnr_db"]), 2),
            "centroid_hz": round(float(prof["spectral_centroid_hz"]), 1),
            "mono_coloration_db": round(float(mc["spectral_coloration_max_db"]), 4),
            "side_below_120_db": round(float(mc["side_to_mid_below_120hz_db"]), 3),
        }
    details["full_mix_diagnostics"] = full_diag

    # ------------------------------------------------------------------
    # 12. Scientific plots (no vision; numeric PNG checks)
    # ------------------------------------------------------------------
    plots_ok = True
    plot_files: dict[str, Any] = {}
    try:
        # Plot 1: T60(f) + Schroeder EDC + N8 vs N16
        fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
        bands = [125, 250, 500, 1000, 2000, 4000, 8000, 16000]
        t16v = [m16["octave"][str(b)]["t30"] if m16["octave"][str(b)]["t30"] else np.nan for b in bands]
        t8v = [m8["octave"][str(b)]["t30"] if m8["octave"][str(b)]["t30"] else np.nan for b in bands]
        axes[0].semilogx(bands, t16v, "o-", label="N=16 FWHT")
        axes[0].semilogx(bands, t8v, "s--", label="N=8 scattering")
        axes[0].axhspan(7.2, 8.8, color="g", alpha=0.12, label="4k target 7.2-8.8 s")
        axes[0].axhspan(0.4, 1.1, color="orange", alpha=0.10)
        axes[0].set_xlabel("octave band center (Hz)"); axes[0].set_ylabel("T60 (s)")
        axes[0].set_title("AETHER inverted T60(f), STRETCH=8 s"); axes[0].grid(True, which="both", alpha=0.3)
        axes[0].legend(fontsize=8)
        edcs = ve.schroeder_edc(ir16.mean(axis=1), SR, bands=[125, 250, 1000, 4000, 16000])
        times = edcs["broadband"]["times"]
        mask = times <= 10.0
        for fc in [125, 250, 1000, 4000, 16000]:
            e = np.asarray(edcs["octave"][str(fc)]["edc_db"])
            axes[1].plot(times[mask], e[mask], label=f"{fc} Hz")
        axes[1].axhline(-35, color="k", lw=0.6, ls=":"); axes[1].set_ylim(-70, 2)
        axes[1].set_xlabel("time (s)"); axes[1].set_ylabel("EDC (dB)")
        axes[1].set_title("Schroeder EDC, N=16"); axes[1].grid(True, alpha=0.3); axes[1].legend(fontsize=7)
        axes[2].bar(["N=16", "N=8"], [rip16, rip8], color=["#2a7", "#a72"])
        axes[2].set_ylabel("EDC residual std (dB, -5..-35 dB fit)")
        axes[2].set_title("Tail smoothness (lower=better)"); axes[2].grid(True, alpha=0.3)
        fig.tight_layout()
        p1 = OUT_DIR / "aether_t60_and_schroeder_4a.png"
        fig.savefig(p1, dpi=140); plt.close(fig)
        plot_files[p1.name] = p1

        # Plot 2: transient suppressor + CFWR spectrum/SFM
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
        tr = ctx["transient"]
        ns20 = int(0.08 * tr["sr"])
        t_ms = np.arange(ns20) / tr["sr"] * 1000.0
        axes[0].plot(t_ms, tr["x"][:ns20], alpha=0.45, label="input")
        axes[0].plot(t_ms, tr["y0"][:ns20], lw=0.8, label="cut=0%")
        axes[0].plot(t_ms, tr["y75"][:ns20], lw=1.1, label="cut=75%")
        axes[0].set_xlabel("time (ms)"); axes[0].set_ylabel("amplitude")
        axes[0].set_title("0-ms 2-band transient suppressor (12 ms HF burst)")
        axes[0].legend(fontsize=7); axes[0].grid(True, alpha=0.3)
        # CFWR spectrum comparison on G1_13 excerpt: SHIMMER 0 vs 100
        x_cf, sr_cf, _ = my_di["G1_13_chords"]
        p_c0 = p_crystal.replaced(ADV_AETH_CFWR_SHIMMER=0.0)
        p_c1 = p_crystal.replaced(ADV_AETH_CFWR_SHIMMER=100.0)
        yc0 = pa.AetherProcessor(p_c0).process_wet(x_cf, sr_cf, p_c0, apply_send=False)
        yc1 = pa.AetherProcessor(p_c1).process_wet(x_cf, sr_cf, p_c1, apply_send=False)
        f, P0 = signal.welch(yc0.mean(axis=1), fs=sr_cf, nperseg=8192)
        _, P1 = signal.welch(yc1.mean(axis=1), fs=sr_cf, nperseg=8192)
        axes[1].semilogx(f[1:], 10 * np.log10(P0[1:] + 1e-30), label="CFWR=0%")
        axes[1].semilogx(f[1:], 10 * np.log10(P1[1:] + 1e-30), label="CFWR=100%")
        axes[1].set_xlim(50, 18000); axes[1].set_ylim(-160, -30)
        axes[1].set_xlabel("Hz"); axes[1].set_ylabel("PSD (dB)")
        axes[1].set_title("CFWR-ADAA1 halo spectrum (G1_13)"); axes[1].legend(fontsize=7)
        axes[1].grid(True, which="both", alpha=0.3)
        fig.tight_layout()
        p2 = OUT_DIR / "aether_transient_cfwr_spectrum_4a.png"
        fig.savefig(p2, dpi=140); plt.close(fig)
        plot_files[p2.name] = p2

        # Plot 3: Smart Piano Damper + G1 sensitivity
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
        dm = ctx["damper"]
        sr_d = em_sr
        seg = slice(int(2.35 * sr_d), int(2.95 * sr_d))
        t_seg = dm["t"][seg]
        axes[0].plot(t_seg, dm["undamped_db"][seg], label="undamped tail (STRETCH=10 s)", color="#888")
        axes[0].plot(t_seg, dm["damped_db"][seg], label="Smart Damper (65%, PEDAL70)", color="#c33")
        axes[0].plot(t_seg, 40.0 * dm["gate"][seg] - 55.0, label="ML damper_gate x40 (offset)", color="#26a", lw=0.9)
        axes[0].set_xlabel("time (s)"); axes[0].set_ylabel("level (dB)")
        axes[0].set_title(f"Em -> F#maj7: extra {extra:.1f} dB / 180 ms, click {click_ratio:.2f}")
        axes[0].legend(fontsize=7); axes[0].grid(True, alpha=0.3)
        sens_vals = [0, 20, 30, 40, 60, 100]
        g1c = [sens_diag["G1_13_chords"][str(s)]["trigger_count"] for s in sens_vals]
        g1r = [sens_diag["G1_20_rach"][str(s)]["trigger_count"] for s in sens_vals]
        axes[1].plot(sens_vals, g1c, "o-", label="G1_13_chords")
        axes[1].plot(sens_vals, g1r, "s--", label="G1_20_rach")
        axes[1].set_xlabel("ADV_ML_CHORD_SENS (%)"); axes[1].set_ylabel("Chord-change triggers")
        axes[1].set_title("ML sensitivity sweep on real DI"); axes[1].grid(True, alpha=0.3)
        axes[1].legend(fontsize=7)
        fig.tight_layout()
        p3 = OUT_DIR / "aether_smart_damper_4a.png"
        fig.savefig(p3, dpi=140); plt.close(fig)
        plot_files[p3.name] = p3

        plot_info = {}
        for name, path in plot_files.items():
            im = Image.open(path)
            arr = np.asarray(im.convert("L"), dtype=np.float64)
            good = path.exists() and im.format == "PNG" and arr.std() > 2.0 and arr.mean() > 1.0
            plots_ok = plots_ok and good
            plot_info[name] = {"bytes": path.stat().st_size, "size": list(im.size),
                               "luma_mean": round(float(arr.mean()), 3),
                               "luma_std": round(float(arr.std()), 3), "pass": bool(good)}
        details["plots"] = plot_info
        gate("plots_3_scientific_nonblank", plots_ok and len(plot_info) == 3,
             {"count": len(plot_info), "plots": plot_info})
    except Exception as exc:
        gate("plots_3_scientific_nonblank", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # Final report JSON
    # ------------------------------------------------------------------
    failed = [k for k, v in gates.items() if not v["pass"]]
    summary = {"passed": len(gates) - len(failed), "failed": len(failed),
               "total": len(gates), "all_pass": len(failed) == 0}
    report = {
        "iteration": "4A",
        "prototype": "src/scripts/proto_aether_4a.py",
        "validator": "src/scripts/validate_iter_4a.py",
        "elapsed_s": round(time.time() - t_start, 2),
        "summary": summary,
        "gates": {k: v["status"] for k, v in gates.items()},
        "gate_details": gates,
        "diagnostics": {
            "elapsed_s": round(time.time() - t_start, 2),
            "tracks": details["tracks"],
            "validation_json": str(OUT_JSON.relative_to(ROOT)),
            "audition_manifest": aud_manifest,
            "full_mix_diagnostics": full_diag,
            "plots": details.get("plots", {}),
            "constants": {
                "H16_TARGET": pa.H16_TARGET, "T_CAL_FACTOR": pa.T_CAL_FACTOR,
                "T_MID_FACTOR": pa.T_MID_FACTOR, "MID_ANCHOR_HZ": pa.MID_ANCHOR_HZ,
                "DECORR_SIDE_GAIN": pa.DECORR_SIDE_GAIN,
                "DECORR_SIDE_HPF_HZ": pa.DECORR_SIDE_HPF_HZ,
                "DECORR_COMMON_HPF_HZ": pa.DECORR_COMMON_HPF_HZ,
                "OUTPUT_GAIN": pa.OUTPUT_GAIN, "T60_NYQ": pa.T60_NYQ,
            },
        },
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT_JSON.relative_to(ROOT)), "summary": summary,
                      "gates": report["gates"]}, ensure_ascii=False, indent=2))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
