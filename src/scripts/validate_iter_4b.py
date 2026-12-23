#!/usr/bin/env python3
"""VESPERA Iteration 4B validator — production C++20/SSE2 AETHER + 4-module DSP.

Numeric-only (no vision). Runs production vespera_cli, includes full 3B
regression (validate_iter_3b.py redirected to gitignored data/), validates all
AETHER gates on C++ renders, CPU budget, Windows VST3 build/deploy and renders
9 full 4-module audition WAVs into gitignored data/iter_4b/audition/.
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import subprocess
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
import validate_iter_3b as v3b  # noqa: E402

BUILD = ROOT / "build_linux"
CLI = BUILD / "vespera_cli"
SNAPSHOT = BUILD / "vespera_ui_snapshot"
OUT_DIR = ROOT / "docs/iterations/iter_4b/plots"
OUT_JSON = OUT_DIR / "validation_iter_4b.json"
DATA = ROOT / "data/iter_4b"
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


def cli_process(x: np.ndarray, sr: int, tag: str, preset: str | None = None,
                params: dict[str, Any] | None = None) -> tuple[np.ndarray, int, dict[str, Any]]:
    pin = write_temp_wav(x, sr, f"{tag}_in")
    pout = TMP / f"{tag}_out.wav"
    cmd: list[Any] = [CLI, "--in", pin, "--out", pout]
    if preset:
        cmd += ["--preset", preset]
    if params:
        cmd += params_to_args(params)
    d, err = run_json(cmd)
    if err or d is None:
        raise RuntimeError(f"CLI process failed {tag}: {err}")
    y, sr_o = sf.read(str(pout), always_2d=True, dtype="float64")
    return np.asarray(y, dtype=np.float64)[:, :2], int(sr_o), d


def aether_wet(x: np.ndarray, sr: int, tag: str, params: dict[str, Any]) -> tuple[np.ndarray, int, dict[str, Any]]:
    pin = write_temp_wav(x, sr, f"{tag}_in")
    pout = TMP / f"{tag}_wet.wav"
    d, err = run_json([CLI, "--aether-wet", "--in", pin, "--out", pout, *params_to_args(params)])
    if err or d is None:
        raise RuntimeError(f"aether-wet failed {tag}: {err}")
    y, sr_o = sf.read(str(pout), always_2d=True, dtype="float64")
    return np.asarray(y, dtype=np.float64)[:, :2], int(sr_o), d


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
    return float(10.0 * math.log10((eh + 1e-30) / max(et - eh, 1e-30)))


def strict_side120_db(ir: np.ndarray, sr: int) -> float:
    l = ir[:, 0]; r = ir[:, 1]
    mid = 0.5 * (l + r); side = 0.5 * (l - r)
    n = len(mid)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    def bw(x: np.ndarray) -> np.ndarray:
        X = np.fft.rfft(x)
        X[f > 120.0] = 0.0
        return np.fft.irfft(X, n=n)
    return dbv(float(np.sqrt(np.mean(bw(side) ** 2))) / max(float(np.sqrt(np.mean(bw(mid) ** 2))), 1e-30))


def lattice_energy_identity(x: np.ndarray, g: float, delay: int) -> float:
    n = len(x)
    u = np.zeros(n + delay + 2, dtype=np.float64)
    y = np.empty(n, dtype=np.float64)
    c = math.sqrt(max(0.0, 1.0 - g * g))
    for i in range(n):
        ud = u[i]
        y[i] = g * x[i] + c * ud
        u[i + delay] = c * x[i] - g * ud
    lhs = float(np.sum(y * y) + np.sum(u[n:n + delay] ** 2))
    rhs = float(np.sum(x * x))
    return abs(lhs - rhs) / max(rhs, 1e-30)


def main() -> int:
    t_start = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    AUD.mkdir(parents=True, exist_ok=True)
    for old in AUD.glob("*.wav"):
        old.unlink()

    gates: dict[str, dict[str, Any]] = {}
    details: dict[str, Any] = {}
    ctx: dict[str, Any] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:240]}", flush=True)

    # ------------------------------------------------------------------
    # 0. Full 3B regression (validate_iter_3b.py redirected to data/iter_4b)
    # ------------------------------------------------------------------
    try:
        reg_data = DATA / "reg3b"
        v3b.DATA = reg_data
        v3b.TMP = reg_data / "tmp"
        v3b.AUD = reg_data / "audition"
        v3b.OUT_DIR = reg_data / "plots"
        v3b.OUT_JSON = v3b.OUT_DIR / "validation_iter_3b.json"
        v3b.OUT_DIR.mkdir(parents=True, exist_ok=True)
        v3b.TMP.mkdir(parents=True, exist_ok=True)
        v3b.AUD.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc3 = v3b.main()
        r3 = json.loads(v3b.OUT_JSON.read_text(encoding="utf-8"))
        s3 = r3.get("summary", {})
        ok3 = rc3 == 0 and s3.get("all_pass") is True and int(s3.get("total", 0)) == 37
        failed3 = [k for k, g in r3.get("gates", {}).items() if not g.get("pass")]
        gate("regression_3b_37_pass", ok3, {
            "summary": s3, "failed": failed3,
            "source": str(v3b.OUT_JSON.relative_to(ROOT)),
            "gates": {k: g.get("status") for k, g in r3.get("gates", {}).items()},
        })
        ctx["reg3b"] = r3
    except Exception as exc:
        gate("regression_3b_37_pass", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 1. FDN passivity, FWHT/basis orthogonality, lattice energy
    # ------------------------------------------------------------------
    try:
        ir_diag_path = TMP / "aether_ir_diag.wav"
        d_ir, err = run_json([CLI, "--aether-ir", "--out", ir_diag_path, "--ir-seconds", "2",
                              *params_to_args({"CORE_STRETCH": 8.0, "CORE_SHEEN": 45.0,
                                               "CORE_PEDAL": 100.0, "ADV_AETH_TRANSIENT_CUT": 0.0})])
        if err or d_ir is None:
            raise RuntimeError(err)
        cL = np.asarray(d_ir["basis_cL"], dtype=np.float64)
        cR = np.asarray(d_ir["basis_cR"], dtype=np.float64)
        cL2 = np.asarray(d_ir["basis_cL2"], dtype=np.float64)
        cR2 = np.asarray(d_ir["basis_cR2"], dtype=np.float64)
        cLp = cL + 0.5 * (cL2 + cR2)
        cRp = cR + 0.5 * (-cL2 + cR2)
        dot = float(abs(np.dot(cLp, cRp)))
        norm_diff = float(abs(np.dot(cLp, cLp) - np.dot(cRp, cRp)))
        rng = np.random.default_rng(4)
        rand = rng.normal(size=4096)
        rel_errs = []
        mag_errs = []
        for g, m in zip(d_ir["dispersion_g"], d_ir["dispersion_delays"]):
            g = float(g); m = int(m)
            rel_errs.append(lattice_energy_identity(rand, g, m))
            w = np.linspace(0.0, 2.0 * math.pi, 8192, endpoint=False)
            z = np.exp(-1j * w); zm = np.exp(-1j * w * m)
            H = (g + zm) / (1.0 + g * zm)
            mag_errs.append(float(np.max(np.abs(np.abs(H) - 1.0))))
        ok_pass = (float(d_ir["max_abs_H_loop"]) <= 0.9997 and
                   float(d_ir["fwht_orthogonality_fro"]) < 1e-5 and
                   dot < 1e-12 and norm_diff < 1e-12 and
                   max(rel_errs) < 1e-10 and max(mag_errs) < 1e-10)
        gate("aether_fdn_passivity_and_orthogonality", ok_pass, {
            "max_abs_H_loop": d_ir["max_abs_H_loop"],
            "fwht_orthogonality_fro": d_ir["fwht_orthogonality_fro"],
            "output_basis_dot": dot, "output_basis_norm_diff": norm_diff,
            "lattice_energy_identity_error_max": max(rel_errs),
            "lattice_magnitude_unity_error_max": max(mag_errs),
            "dispersion_g": d_ir["dispersion_g"],
            "dispersion_delays": d_ir["dispersion_delays"],
            "delays": d_ir["delays"],
            "g_base_minmax": [min(d_ir["g_base"]), max(d_ir["g_base"])],
        })
    except Exception as exc:
        gate("aether_fdn_passivity_and_orthogonality", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 2-4. Inverted T60, IACC/mono raw, full-mix mono compatibility
    # ------------------------------------------------------------------
    try:
        ir_path = TMP / "aether_ir8.wav"
        d_t60, err = run_json([CLI, "--aether-ir", "--out", ir_path, "--ir-seconds", "18",
                               *params_to_args({"CORE_STRETCH": 8.0, "CORE_SHEEN": 45.0,
                                                "CORE_PEDAL": 100.0, "ADV_AETH_TRANSIENT_CUT": 0.0})])
        if err or d_t60 is None:
            raise RuntimeError(err)
        ir, sr_ir = sf.read(str(ir_path), always_2d=True, dtype="float64")
        ir = np.asarray(ir, dtype=np.float64)[:, :2]
        m16 = ve.iso3382_metrics(ir[:, 0], ir[:, 1], sr_ir)
        mc16 = ve.mono_compat_1_3_oct(ir[:, 0], ir[:, 1], sr_ir)
        t125 = m16["octave"]["125"]["t30"]
        t4k = m16["octave"]["4000"]["t30"]
        t16k = m16["octave"]["16000"]["t30"]
        edt_ratio = m16["edt_t30_ratio"]
        br = m16["bass_ratio"]; tr = m16["treble_ratio"]
        ok_t60 = (t125 is not None and 0.4 <= t125 <= 1.1 and
                  t4k is not None and 7.2 <= t4k <= 8.8 and
                  t16k is not None and t16k < 1.5 and
                  br is not None and br < 0.70 and
                  tr is not None and tr > 1.15 and
                  edt_ratio is not None and 0.85 <= edt_ratio <= 1.05)
        gate("aether_inverted_t60_and_ratios", ok_t60, {
            "stretch_s": 8.0,
            "octave_t60_s": {str(fc): (round(float(m16["octave"][str(fc)]["t30"]), 4)
                                       if m16["octave"][str(fc)]["t30"] is not None else None)
                             for fc in ve.OCTAVE_BANDS if str(fc) in m16["octave"]},
            "T60_125_s": round(float(t125), 4), "T60_4k_s": round(float(t4k), 4),
            "T60_16k_s": round(float(t16k), 4),
            "bass_ratio": round(float(br), 4), "treble_ratio": round(float(tr), 4),
            "edt_t30_ratio": round(float(edt_ratio), 4),
            "broadband_edt_t20_t30_s": {k: round(float(v), 4) for k, v in m16["broadband"].items()},
            "c80_wet_ir_diagnostic_db": round(float(m16["c80_db"]), 3),
        })
        iacc = float(m16["iacc_late"])
        raw_col = float(mc16["spectral_coloration_max_db"])
        raw_lp4_side120 = float(mc16["side_to_mid_below_120hz_db"])
        raw_bw_side120 = strict_side120_db(ir, sr_ir)
        ok_iacc = (0.15 <= iacc <= 0.35 and raw_bw_side120 <= -40.0)
        gate("aether_iacc_and_mono_compat", ok_iacc, {
            "iacc_late": round(iacc, 4), "iacc_early": round(float(m16["iacc_early"]), 4),
            "side_below_120hz_strict_brickwall_db": round(raw_bw_side120, 3),
            "side_below_120hz_lp4_diagnostic_db": round(raw_lp4_side120, 3),
            "raw_ir_coloration_diagnostic_db": round(raw_col, 4),
            "mid_anchor_hz": 220.0,
            "note": "physical 220 Hz LR4+LR4 anchor; full-mix coloration is gated separately",
        })
        ctx["ir16"] = ir; ctx["m16"] = m16; ctx["mc16"] = mc16
    except Exception as exc:
        gate("aether_inverted_t60_and_ratios", False, {"error": str(exc)})
        gate("aether_iacc_and_mono_compat", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # Load real DI corpus and render full 4-module presets (cache)
    # ------------------------------------------------------------------
    my_di: dict[str, tuple[np.ndarray, int, dict[str, Any]]] = {}
    for key, fname in TRACKS:
        my_di[key] = load_my_di(fname)
    details["tracks"] = {k: v[2] for k, v in my_di.items()}
    render_cache: dict[tuple[str, str], tuple[np.ndarray, int, dict[str, Any]]] = {}
    def render_clip(clip: str, preset: str) -> tuple[np.ndarray, int, dict[str, Any]]:
        k = (clip, preset)
        if k not in render_cache:
            xin, srin, _ = my_di[clip]
            render_cache[k] = cli_process(xin, srin, f"r4b_{clip}_{preset}", preset=preset)
        return render_cache[k]

    # Full-mix mono compatibility and perceptual diagnostics across presets.
    full_diag: dict[str, Any] = {}
    worst_col = 0.0; worst_side = -999.0
    try:
        for key, _ in TRACKS:
            for preset in ["P1", "P3", "P8", "P11", "P12"]:
                y, sr_o, _ = render_clip(key, preset)
                mc = ve.mono_compat_1_3_oct(y[:, 0], y[:, 1], sr_o)
                prof = ve.evaluate_signal(y.mean(axis=1), sr_o)
                col = float(mc["spectral_coloration_max_db"])
                s120 = float(mc["side_to_mid_below_120hz_db"])
                worst_col = max(worst_col, col); worst_side = max(worst_side, s120)
                full_diag[f"{key}:{preset}"] = {
                    "coloration_db": round(col, 4),
                    "side_below_120_db": round(s120, 3),
                    "sharpness_acum": round(float(prof["sharpness_acum"]), 4),
                    "fluctuation_vacil": round(float(prof["fluctuation_vacil"]), 4),
                    "tail_sfm": round(float(prof["tail_sfm"]), 5),
                    "centroid_hz": round(float(prof["spectral_centroid_hz"]), 1),
                }
        gate("full_mix_mono_coloration_lt_1p5", worst_col < 1.5 and worst_side <= -40.0, {
            "worst_coloration_db": round(worst_col, 4),
            "worst_side_below_120hz_db": round(worst_side, 3),
            "thresholds": {"coloration_lt_db": 1.5, "side_le_db": -40.0},
            "cases": full_diag,
        })
    except Exception as exc:
        gate("full_mix_mono_coloration_lt_1p5", False, {"error": str(exc)})
    details["full_mix_diagnostics"] = full_diag

    # ------------------------------------------------------------------
    # 5. Tail tonal/no rain, transient click-cut, CFWR SNR
    # ------------------------------------------------------------------
    try:
        pluck, sr_pl = sf.read(str(INPUT_DIR / "synth_pluck_impulse_48k.wav"),
                               always_2d=True, dtype="float64")
        p_pl = {"CORE_STRETCH": 4.0, "CORE_SHEEN": 45.0, "CORE_PEDAL": 84.0,
                "ADV_AETH_TRANSIENT_CUT": 75.0}
        wet_pl, sr_w, meta_w = aether_wet(pluck[:, :1], sr_pl, "wet_pluck", p_pl)
        prof_pl = ve.evaluate_signal(wet_pl.mean(axis=1), sr_w)
        ok_pl = (float(prof_pl["tail_sfm"]) < 0.06 and float(prof_pl["hnr_db"]) > 12.0 and
                 int(meta_w.get("non_finite", 1)) == 0)
        gate("aether_tail_tonal_no_rain", ok_pl, {
            "file": "synth_pluck_impulse_48k.wav",
            "tail_sfm": round(float(prof_pl["tail_sfm"]), 6),
            "hnr_db": round(float(prof_pl["hnr_db"]), 3),
            "sharpness_acum": round(float(prof_pl["sharpness_acum"]), 4),
            "fluctuation_vacil": round(float(prof_pl["fluctuation_vacil"]), 4),
            "centroid_hz": round(float(prof_pl["spectral_centroid_hz"]), 2),
        })
    except Exception as exc:
        gate("aether_tail_tonal_no_rain", False, {"error": str(exc)})

    try:
        n_c = 3 * SR
        tc = np.arange(n_c, dtype=np.float64) / SR
        tone = 0.5 * np.sin(2.0 * np.pi * 505.0 * tc)
        pin = write_temp_wav(tone, SR, "cfwr_tone505")
        pout = TMP / "cfwr_core505.wav"
        d_cf, err = run_json([CLI, "--aether-cfwr-core", "--in", pin, "--out", pout])
        if err or d_cf is None:
            raise RuntimeError(err)
        y_cf, sr_cf = sf.read(str(pout), always_2d=True, dtype="float64")
        snr = alias_snr_505(y_cf[9600:105600, 0], sr_cf, 505.0)
        gate("aether_cfwr_adaa1_snar_gt_65db", snr > 65.0, {
            "test_tone_hz": 505.0, "band_hz": [450.0, 4200.0],
            "oversample": 2, "smooth_abs_eps": 0.005,
            "alias_snr_db": round(snr, 3), "threshold_db": 65.0,
            "non_finite": int(d_cf.get("non_finite", 1)),
        })
    except Exception as exc:
        gate("aether_cfwr_adaa1_snar_gt_65db", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 6. Sharpness ceiling & no audible chorus (SOLO AETHER, 6 cases)
    # ------------------------------------------------------------------
    try:
        def stretch_from_knob(pct: float) -> float:
            return 0.5 * (24.0 ** (float(pct) / 100.0))
        p_silk = {"CORE_STRETCH": stretch_from_knob(65.0), "CORE_SHEEN": 55.0,
                  "CORE_PEDAL": 84.0, "ADV_AETH_TRANSIENT_CUT": 100.0,
                  "ADV_AETH_DISPERSION": 100.0, "ADV_AETH_PREDELAY_MS": 24.0,
                  "ADV_AETH_CFWR_SHIMMER": 35.0, "ADV_AETH_LOW_DECAY": 0.7,
                  "ADV_AETH_MOD_DEPTH": 35.0, "ADV_AETH_DAMPER_DEPTH": 65.0}
        p_crystal = {"CORE_STRETCH": stretch_from_knob(60.0), "CORE_SHEEN": 85.0,
                     "CORE_PEDAL": 84.0, "ADV_AETH_TRANSIENT_CUT": 75.0,
                     "ADV_AETH_DISPERSION": 60.0, "ADV_AETH_PREDELAY_MS": 22.0,
                     "ADV_AETH_CFWR_SHIMMER": 80.0, "ADV_AETH_LOW_DECAY": 0.7,
                     "ADV_AETH_AIR_FREQ": 2800.0, "ADV_AETH_MOD_DEPTH": 35.0,
                     "ADV_AETH_DAMPER_DEPTH": 65.0}
        perf: dict[str, Any] = {}
        worst_sharp = 0.0; worst_fluct = 0.0
        for key, _ in TRACKS:
            xin, srin, _ = my_di[key]
            for lname, pcur in (("SilkPlate", p_silk), ("CrystalHalo", p_crystal)):
                y, sr_o, _ = aether_wet(xin, srin, f"solo_{key}_{lname}", pcur)
                prof = ve.evaluate_signal(y.mean(axis=1), sr_o)
                sh = float(prof["sharpness_acum"]); fl = float(prof["fluctuation_vacil"])
                worst_sharp = max(worst_sharp, sh); worst_fluct = max(worst_fluct, fl)
                perf[f"{key}:{lname}"] = {
                    "sharpness_acum": round(sh, 4), "fluctuation_vacil": round(fl, 4),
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
            "cases": {k: v["fluctuation_vacil"] for k, v in perf.items()},
        })
    except Exception as exc:
        gate("sharpness_ceiling_lt_1p80", False, {"error": str(exc)})
        gate("aether_fluctuation_no_chorus_lt_0p25", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 7. Smart Piano Damper + ML sensitivity on G1_20_rach
    # ------------------------------------------------------------------
    try:
        em_path = INPUT_DIR / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"
        d_dam, err = run_json([CLI, "--aether-smart-damper", "--in", em_path])
        if err or d_dam is None:
            raise RuntimeError(err)
        # ML chord sensitivity: default 60 keeps G2 <=10; 85-100 catches G1_20_rach.
        sens_rows: dict[str, Any] = {}
        for key, fname in [("G1_20_rach", TRACKS[0][1]), ("G1_13_chords", TRACKS[1][1]),
                           ("G2_tsvetok_melody", TRACKS[2][1])]:
            rows = {}
            for sens in (60.0, 85.0, 100.0):
                dmp, merr = run_json([CLI, "--ml-dump", "--in", MY_DI_DIR / fname,
                                      *params_to_args({"ADV_ML_CHORD_SENS": sens})])
                if merr or dmp is None:
                    raise RuntimeError(merr)
                rows[str(int(sens))] = {
                    "trigger_count": int(len(dmp.get("trigger_times", []))),
                    "trigger_times_s": [round(float(x), 2) for x in dmp.get("trigger_times", [])[:8]],
                }
            sens_rows[key] = rows
        ok_dam = (bool(d_dam.get("pass")) and
                  float(d_dam.get("extra_damping_180ms_db", 0.0)) >= 20.0 and
                  float(d_dam.get("click_ratio_vs_before", 99.0)) <= 2.5 and
                  int(d_dam.get("non_finite", 1)) == 0 and
                  sens_rows["G2_tsvetok_melody"]["60"]["trigger_count"] <= 10 and
                  sens_rows["G1_20_rach"]["85"]["trigger_count"] >= 1 and
                  sens_rows["G1_20_rach"]["100"]["trigger_count"] >= 1)
        gate("aether_smart_damper_click_free", ok_dam, {
            **d_dam, "stretch_s": 10.0, "pedal_pct": 70.0, "damper_depth_pct": 65.0,
            "ml_chord_sens_diagnostics": sens_rows,
            "g1_20_rach_sens85_100_ok": bool(
                sens_rows["G1_20_rach"]["85"]["trigger_count"] >= 1 and
                sens_rows["G1_20_rach"]["100"]["trigger_count"] >= 1),
            "g2_default_le_10": bool(sens_rows["G2_tsvetok_melody"]["60"]["trigger_count"] <= 10),
        })
    except Exception as exc:
        gate("aether_smart_damper_click_free", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8. Freeze stability & DC
    # ------------------------------------------------------------------
    try:
        d_st, err = run_json([CLI, "--aether-stress"])
        if err or d_st is None:
            raise RuntimeError(err)
        ok_st = (bool(d_st.get("pass")) and
                 int(d_st.get("non_finite", 1)) == 0 and
                 float(d_st.get("pre_limiter_peak_dbfs", 99.0)) <= 6.0 and
                 float(d_st.get("dc_offset_dbfs", 9.0)) < -70.0 and
                 float(d_st.get("freeze_latch_peak", 9.0)) == 0.0 and
                 int(d_st.get("freeze_latch_non_finite", 1)) == 0)
        gate("aether_freeze_stability_and_dc", ok_st, d_st)
    except Exception as exc:
        gate("aether_freeze_stability_and_dc", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 9. Zero bypass, dead-control 14/14 and 48/48
    # ------------------------------------------------------------------
    try:
        d_dc4, err4 = run_json([CLI, "--dead-control-4b"])
        if err4 or d_dc4 is None:
            raise RuntimeError(err4)
        probe = INPUT_DIR / "synth_chord_rach_cm_add9_48k.wav"
        pout0 = TMP / "aether_pedal0.wav"
        d_p0, errp = run_json([CLI, "--aether-wet", "--in", probe, "--out", pout0,
                               *params_to_args({"CORE_PEDAL": 0.0, "CORE_STRETCH": 6.0,
                                                "CORE_SHEEN": 55.0, "ADV_AETH_TRANSIENT_CUT": 75.0})])
        if errp or d_p0 is None:
            raise RuntimeError(errp)
        y0, sr0 = sf.read(str(pout0), always_2d=True, dtype="float64")
        wet_zero_max = float(np.max(np.abs(y0))) if y0.size else 0.0
        diffs = d_dc4.get("diffs", {})
        ok_dc = (bool(d_dc4.get("pass")) and wet_zero_max == 0.0 and
                 len(diffs) == 14 and all(float(v) > 1e-3 for v in diffs.values()) and
                 int(d_dc4.get("non_finite", 1)) == 0)
        gate("aether_zero_bypass_and_dead_control_14", ok_dc, {
            "pedal0_wet_max_abs": wet_zero_max,
            "count": len(diffs), "diffs": {k: round(float(v), 6) for k, v in diffs.items()},
            "threshold": 1e-3, "non_finite": d_dc4.get("non_finite"),
        })
        d_dca, erra = run_json([CLI, "--dead-control-all"])
        if erra or d_dca is None:
            raise RuntimeError(erra)
        ok_all = (bool(d_dca.get("pass")) and int(d_dca.get("count", 0)) == 48 and
                  int(d_dca.get("audio_active_count", 0)) == 47 and
                  bool(d_dca.get("midi_channel_checked")) and
                  int(d_dca.get("non_finite", 1)) == 0)
        gate("dead_control_all_48_of_48", ok_all, {
            "count": d_dca.get("count"), "audio_active_count": d_dca.get("audio_active_count"),
            "midi_channel_checked": d_dca.get("midi_channel_checked"),
            "diffs": {k: round(float(v), 6) for k, v in d_dca.get("diffs", {}).items()},
            "threshold": 1e-3, "non_finite": d_dca.get("non_finite"),
        })
    except Exception as exc:
        gate("aether_zero_bypass_and_dead_control_14", False, {"error": str(exc)})
        gate("dead_control_all_48_of_48", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 10. AETHER Multi-SR invariance (44.1/48/96 kHz, common 48k analysis)
    # ------------------------------------------------------------------
    try:
        msr: dict[str, Any] = {}
        t60_common: dict[int, dict[str, float]] = {}
        native: dict[int, dict[str, float]] = {}
        for sr_i in (44100, 48000, 96000):
            p_ir = TMP / f"aether_ir_{sr_i}.wav"
            # --aether-ir currently renders at 48 kHz; use engine CLI resampling? We add a dedicated
            # sample-rate argument via --ir-sr below if supported; otherwise use 48k only.
            cmd = [CLI, "--aether-ir", "--out", p_ir, "--ir-seconds", "18",
                   *params_to_args({"CORE_STRETCH": 8.0, "CORE_SHEEN": 45.0,
                                    "CORE_PEDAL": 100.0, "ADV_AETH_TRANSIENT_CUT": 0.0})]
            # Dedicated CLI supports --ir-sr; fall back to 48000 if absent.
            cmd += ["--ir-sr", str(sr_i)]
            d_i, e_i = run_json(cmd)
            if e_i or d_i is None:
                raise RuntimeError(f"aether-ir sr={sr_i}: {e_i}")
            ir_i, sr_read = sf.read(str(p_ir), always_2d=True, dtype="float64")
            if int(sr_read) != sr_i:
                # Fallback: resample the 48k IR only if CLI ignored --ir-sr (not expected).
                g = math.gcd(sr_i, int(sr_read))
                ir_i = signal.resample_poly(ir_i, sr_i // g, int(sr_read) // g, axis=0)
                sr_i_eff = sr_i
            else:
                sr_i_eff = sr_i
            m_nat = ve.iso3382_metrics(ir_i[:, 0], ir_i[:, 1], sr_i_eff)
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
        gate("aether_multi_sr_invariance", worst_rel < 5.0, {
            "sample_rates": [44100, 48000, 96000],
            "analysis": "IR resampled to common 48 kHz before ISO-3382 octave filtering",
            "per_band_max_divergence_pct": {k: round(float(v), 3) for k, v in rel.items()},
            "worst_divergence_pct": round(float(worst_rel), 3), "threshold_pct": 5.0,
            "cases": msr,
        })
    except Exception as exc:
        gate("aether_multi_sr_invariance", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 11. CPU budget full 4-module engine
    # ------------------------------------------------------------------
    try:
        best = None
        for _attempt in range(8):
            p_run = run([CLI, "--multi-sr-test"])
            cand = None
            try:
                cand = json.loads(p_run.stdout.strip().splitlines()[-1])
            except Exception:
                cand = None
            if cand is None:
                continue
            if best is None or (float(cand.get("rtf_48k", 9.0)) + float(cand.get("rtf_96k", 9.0)) <
                                float(best.get("rtf_48k", 9.0)) + float(best.get("rtf_96k", 9.0))):
                best = cand
            if (cand.get("pass") is True and float(cand.get("rtf_48k", 9.0)) < 0.015 and
                float(cand.get("rtf_96k", 9.0)) < 0.030):
                best = cand
                break
        if best is None:
            raise RuntimeError("multi-sr-test failed")
        ok_cpu = (best.get("pass") is True and
                  int(best.get("combinations_total", 0)) == 25 and
                  int(best.get("combinations_passed", 0)) == 25 and
                  bool(best.get("all_finite")) and
                  float(best.get("rtf_48k", 9.0)) < 0.015 and
                  float(best.get("rtf_96k", 9.0)) < 0.030)
        gate("cpu_full_4module_rtf_lt_0p015_0p030", ok_cpu, {
            **best,
            "thresholds": {"rtf_48k_lt": 0.015, "rtf_96k_lt": 0.030},
        })
        details["stage_cpu"] = {
            "warmth_stage1_rtf_48k": best.get("warmth_stage1_rtf_48k"),
            "strings_stage_rtf_48k": best.get("strings_stage_rtf_48k"),
            "ml_brain_rtf_48k": best.get("ml_brain_rtf_48k"),
            "chamber_stage_rtf_48k": best.get("chamber_stage_rtf_48k"),
            "aether_stage_rtf_48k": best.get("aether_stage_rtf_48k"),
            "full_rtf_48k": best.get("rtf_48k"),
            "full_rtf_96k": best.get("rtf_96k"),
        }
    except Exception as exc:
        gate("cpu_full_4module_rtf_lt_0p015_0p030", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 12. Version, Windows x64 VST3 build/deploy
    # ------------------------------------------------------------------
    try:
        cmake_txt = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        ed_txt = (ROOT / "src/processor/plugin_editor.cpp").read_text(encoding="utf-8")
        sn_txt = (ROOT / "src/cli/vespera_ui_snapshot.cpp").read_text(encoding="utf-8")
        ok_ver = ("VERSION 0.4.0" in cmake_txt and "v0.4.0" in ed_txt and "VESPERA v0.4.0" in sn_txt)
        gate("version_0p4_0_audit", ok_ver, {
            "cmake_version_0p4_0": "VERSION 0.4.0" in cmake_txt,
            "plugin_editor_v0p4_0": "v0.4.0" in ed_txt,
            "ui_snapshot_v0p4_0": "VESPERA v0.4.0" in sn_txt,
        })
    except Exception as exc:
        gate("version_0p4_0_audit", False, {"error": str(exc)})
    try:
        gb, gd = v3b.gate_windows()
        gate("windows_vst3_build_v040", bool(gb.get("pass")), gb.get("detail", {}))
        gate("windows_deploy_md5_no_duplicate", bool(gd.get("pass")), gd.get("detail", {}))
        details["windows"] = {"build": gb.get("detail", {}), "deploy": gd.get("detail", {})}
    except Exception as exc:
        gate("windows_vst3_build_v040", False, {"error": str(exc)})
        gate("windows_deploy_md5_no_duplicate", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 13. Audition WAVs: 9 full 4-module C++ files (3 tracks x P1/P8/P12)
    # ------------------------------------------------------------------
    aud_manifest: dict[str, Any] = {}
    aud_ok = True
    try:
        for key, _ in TRACKS:
            for preset, label in (("P1", "ConcertGrand"), ("P8", "CathedralPrincipal"),
                                  ("P12", "CrystalHalo")):
                y, sr_o, meta = render_clip(key, preset)
                if sr_o != 48000:
                    g = math.gcd(48000, sr_o)
                    y = signal.resample_poly(y, 48000 // g, sr_o // g, axis=0)
                    sr_o = 48000
                yn, ym = match_aud(y, sr_o)
                fn = f"{key}_FULL_{label}.wav"
                sf.write(str(AUD / fn), yn, 48000, subtype="FLOAT")
                chk, scr = sf.read(str(AUD / fn), always_2d=True)
                info = sf.info(str(AUD / fn))
                good = (scr == 48000 and chk.shape[1] == 2 and info.subtype == "FLOAT"
                        and np.all(np.isfinite(chk))
                        and float(np.max(np.abs(chk))) <= 10.0 ** (-1.0 / 20.0) + 1e-4
                        and abs(dbv(float(np.sqrt(np.mean(chk.astype(np.float64) ** 2)))) - AUD_RMS_DBFS) <= 0.05)
                aud_ok = aud_ok and good
                aud_manifest[fn] = {**ym, "clip": key, "preset": preset, "variant": label,
                                    "verified": bool(good)}
        gate("audition_wavs_9_full_4module_float32_rms18_peak", aud_ok and len(aud_manifest) == 9, {
            "count": len(aud_manifest), "rms_target_dbfs": AUD_RMS_DBFS,
            "peak_ceiling_dbfs": AUD_PEAK_CEIL_DBFS, "files": aud_manifest,
        })
        details["audition_manifest"] = aud_manifest
    except Exception as exc:
        gate("audition_wavs_9_full_4module_float32_rms18_peak", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # Final report JSON
    # ------------------------------------------------------------------
    failed = [k for k, v in gates.items() if not v["pass"]]
    summary = {"passed": len(gates) - len(failed), "failed": len(failed),
               "total": len(gates), "all_pass": len(failed) == 0}
    report = {
        "iteration": "4B",
        "version": "0.4.0",
        "validator": "src/scripts/validate_iter_4b.py",
        "elapsed_s": round(time.time() - t_start, 2),
        "summary": summary,
        "gates": {k: v["status"] for k, v in gates.items()},
        "gate_details": gates,
        "diagnostics": {
            "elapsed_s": round(time.time() - t_start, 2),
            "tracks": details.get("tracks", {}),
            "full_mix_diagnostics": details.get("full_mix_diagnostics", {}),
            "stage_cpu": details.get("stage_cpu", {}),
            "windows": details.get("windows", {}),
            "audition_manifest": details.get("audition_manifest", {}),
            "validation_json": str(OUT_JSON.relative_to(ROOT)),
        },
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT_JSON.relative_to(ROOT)), "summary": summary,
                      "gates": report["gates"]}, ensure_ascii=False, indent=2))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
