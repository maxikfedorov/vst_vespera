#!/usr/bin/env python3
"""Валидация «Искусственного уха» VESPERA (Итерация 1A).

Проверяет калибровку src/scripts/vespera_eval.py на аналитических эталонах,
паритет 48 параметров между docs/PARAMETER_REGISTRY.md и Мастер-RFC, а также
снимает baseline-профиль всех 7 синтетических WAV Итерации 0.

Выход: docs/iterations/iter_1a/plots/validation_iter_1a.json
       docs/iterations/iter_1a/plots/iter_1a_eval_calibration.png
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import vespera_eval as ve  # noqa: E402

OUT_DIR = ROOT / "docs/iterations/iter_1a/plots"
OUT_JSON = OUT_DIR / "validation_iter_1a.json"
OUT_PNG = OUT_DIR / "iter_1a_eval_calibration.png"
RFC_PATH = ROOT / "docs/iterations/iter_1a/iter_1a_dsp_rfc.md"
REGISTRY_PATH = ROOT / "docs/PARAMETER_REGISTRY.md"
INPUT_DIR = ROOT / "data/test_inputs"

SR = 48000
SEED = 20240101


# ---------------------------------------------------------------------------
# Парсеры реестра и RFC
# ---------------------------------------------------------------------------


def parse_registry_table(path: Path) -> dict[str, dict[str, str]]:
    """Извлечь 48 параметров из docs/PARAMETER_REGISTRY.md."""
    out: dict[str, dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) < 7 or not re.fullmatch(r"\d+", cols[0]):
            continue
        m = re.fullmatch(r"`((?:CORE|SYS|ADV)_[A-Z0-9_]+)`", cols[1])
        if not m:
            continue
        pid = m.group(1)
        # cols: # | Param ID | Display Name | Type | Range/Options | Default | Skew | Purpose
        out[pid] = {
            "num": cols[0],
            "type": cols[3],
            "range": cols[4],
            "default": cols[5],
            "skew": cols[6],
        }
    return out


def parse_rfc_param_table(path: Path) -> dict[str, dict[str, str]]:
    """Извлечь таблицу 48 полей ParameterSnapshot из Мастер-RFC."""
    out: dict[str, dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) < 6 or not re.fullmatch(r"\d+", cols[0]):
            continue
        m = re.fullmatch(r"`((?:CORE|SYS|ADV)_[A-Z0-9_]+)`", cols[1])
        if not m:
            continue
        pid = m.group(1)
        # cols: # | Param ID | Type | Range/Options | Default | Skew
        out[pid] = {
            "num": cols[0],
            "type": cols[2],
            "range": cols[3],
            "default": cols[4],
            "skew": cols[5],
        }
    return out


# ---------------------------------------------------------------------------
# Синтетические эталоны
# ---------------------------------------------------------------------------


def make_exp_ir(sr: int, t60: float, duration: float, rng: np.random.Generator) -> np.ndarray:
    n = int(round(duration * sr))
    t = np.arange(n, dtype=np.float64) / sr
    h = rng.standard_normal(n) * np.exp(-math.log(1000.0) * t / t60)
    fade = min(n, int(0.05 * sr))
    h[-fade:] *= np.linspace(1.0, 0.0, fade)
    return h


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    gates: dict[str, dict[str, Any]] = {}

    def gate(name: str, passed: bool, value: Any, detail: str = "") -> None:
        gates[name] = {"status": "PASS" if passed else "FAIL", "value": value, "detail": detail}

    calibration: dict[str, Any] = {}

    # 1. ISO 3382-1: экспоненциальный IR T60 = 4.0 s
    ir4 = make_exp_ir(SR, 4.0, 6.0, rng)
    iso_exp = ve.iso3382_metrics(ir4, ir4, SR)
    edt = iso_exp["edt"]
    t30 = iso_exp["t30"]
    ratio_edt_t30 = iso_exp["edt_t30_ratio"]
    calibration["iso_exp_ir_t60_4s"] = {
        "target_t60_s": 4.0,
        "edt_s": edt,
        "t20_s": iso_exp["t20"],
        "t30_s": t30,
        "edt_t30_ratio": ratio_edt_t30,
        "c80_db": iso_exp["c80_db"],
        "bass_ratio": iso_exp["bass_ratio"],
        "treble_ratio": iso_exp["treble_ratio"],
        "iacc_late_identical": iso_exp["iacc_late"],
        "octave_t30_s": {
            k: v["t30"] for k, v in iso_exp["octave"].items() if v["t30"] is not None
        },
    }
    gate("iso3382_exp_edt_4s_pm_0.15", abs(edt - 4.0) <= 0.15, round(edt, 4), "EDT in 4.0 +/- 0.15 s")
    gate("iso3382_exp_t30_4s_pm_0.15", abs(t30 - 4.0) <= 0.15, round(t30, 4), "T30 in 4.0 +/- 0.15 s")
    gate(
        "iso3382_exp_edt_t30_ratio_0.95_1.05",
        0.95 <= ratio_edt_t30 <= 1.05,
        round(ratio_edt_t30, 4),
        "EDT/T30 in [0.95, 1.05]",
    )

    # 2. Стерео: идентичный и некоррелированный IR
    mono_same = ve.mono_compat_1_3_oct(ir4, ir4, SR)
    calibration["stereo_identical"] = {
        "iacc_late": iso_exp["iacc_late"],
        "spectral_coloration_max_db": mono_same["spectral_coloration_max_db"],
        "folddown_mean_db": mono_same["folddown_mean_db"],
        "uncorr_norm_max_db": mono_same["uncorr_norm_max_db"],
        "side_to_mid_below_120hz_db": mono_same["side_to_mid_below_120hz_db"],
        "side_below_120hz_db": mono_same["side_below_120hz_db"],
    }
    gate("stereo_identical_iacc_late_gt_0.99", iso_exp["iacc_late"] > 0.99,
         round(iso_exp["iacc_late"], 5), "identical L==R")
    gate("stereo_identical_mono_compat_lt_0.01db",
         mono_same["spectral_coloration_max_db"] < 0.01,
         round(mono_same["spectral_coloration_max_db"], 6), "max 1/3-oct coloration")

    ir4_r = make_exp_ir(SR, 4.0, 6.0, np.random.default_rng(SEED + 1))
    iso_uncorr = ve.iso3382_metrics(ir4, ir4_r, SR)
    mono_uncorr = ve.mono_compat_1_3_oct(ir4, ir4_r, SR)
    calibration["stereo_uncorrelated"] = {
        "iacc_late": iso_uncorr["iacc_late"],
        "iacc_early": iso_uncorr["iacc_early"],
        "spectral_coloration_max_db": mono_uncorr["spectral_coloration_max_db"],
        "folddown_mean_db": mono_uncorr["folddown_mean_db"],
        "uncorr_norm_max_db": mono_uncorr["uncorr_norm_max_db"],
        "side_to_mid_below_120hz_db": mono_uncorr["side_to_mid_below_120hz_db"],
    }
    gate("stereo_uncorrelated_iacc_late_lt_0.25", iso_uncorr["iacc_late"] < 0.25,
         round(iso_uncorr["iacc_late"], 5), "independent noise tails")

    # 3. Sharpness: синус 1 kHz vs высокочастотный шум 5 kHz; Tail SFM
    dur = 1.0
    t = np.arange(int(dur * SR), dtype=np.float64) / SR
    sine_1k = 0.5 * np.sin(2.0 * math.pi * 1000.0 * t)
    wn = 0.5 * rng.standard_normal(len(t))
    sos_5k = signal.butter(4, [4000.0 / (SR / 2.0), 6000.0 / (SR / 2.0)], btype="bandpass", output="sos")
    noise_5k = signal.sosfilt(sos_5k, rng.standard_normal(len(t)))
    noise_5k *= 0.5 / max(float(np.max(np.abs(noise_5k))), 1e-12)
    sharp_sine = ve.sharpness_din(sine_1k, SR)
    sharp_5k = ve.sharpness_din(noise_5k, SR)
    sharp_ratio = sharp_5k / max(sharp_sine, 1e-12)
    sfm_sine = ve.tail_sfm(sine_1k, SR)
    sfm_noise = ve.tail_sfm(wn, SR)
    sfm_noise_5k = ve.tail_sfm(noise_5k, SR)
    calibration["sharpness_and_sfm"] = {
        "sharpness_sine_1k_acum": sharp_sine,
        "sharpness_noise_5k_acum": sharp_5k,
        "sharpness_ratio": sharp_ratio,
        "tail_sfm_sine_1k": sfm_sine,
        "tail_sfm_broadband_noise": sfm_noise,
        "tail_sfm_noise_5k_fullband": sfm_noise_5k,
        "note": "SFM(noise)>0.70 gate uses broadband white noise; band-limited 4-6 kHz noise has empty bins outside 4-6 kHz so full-band SFM is low by definition.",
    }
    gate("sharpness_noise5k_gt_2.5x_sine1k", sharp_ratio > 2.5, round(sharp_ratio, 3),
         f"sharp_5k={sharp_5k:.3f}, sharp_sine={sharp_sine:.3f}")
    gate("tail_sfm_sine_lt_0.01", sfm_sine < 0.01, float(sfm_sine), "tonal 1 kHz")
    gate("tail_sfm_noise_gt_0.70", sfm_noise > 0.70, round(float(sfm_noise), 4),
         "broadband white noise")

    # 4. Roughness: 100+119 Hz (пик Plomp–Levelt) vs 100+200 Hz (октава)
    t2 = np.arange(int(2.0 * SR), dtype=np.float64) / SR
    x_rough = 0.25 * np.sin(2.0 * math.pi * 100.0 * t2) + 0.25 * np.sin(2.0 * math.pi * 119.0 * t2)
    x_oct = 0.25 * np.sin(2.0 * math.pi * 100.0 * t2) + 0.25 * np.sin(2.0 * math.pi * 200.0 * t2)
    r_rough = ve.roughness_plomp_levelt(x_rough, SR)
    r_oct = ve.roughness_plomp_levelt(x_oct, SR)
    r_ratio = r_rough / max(r_oct, 1e-12)
    calibration["roughness"] = {
        "roughness_100_119_asper": r_rough,
        "roughness_100_200_asper": r_oct,
        "ratio": r_ratio,
    }
    gate("roughness_100_119_gt_3x_100_200", r_ratio > 3.0, round(r_ratio, 3),
         f"R(100+119)={r_rough:.4f}, R(100+200)={r_oct:.4f}")

    # 5. Тристимулус и Odd/Even
    a_even = 0.3 * np.sin(2.0 * math.pi * 100.0 * t2) + 0.3 * np.sin(2.0 * math.pi * 200.0 * t2)
    a_odd = 0.3 * np.sin(2.0 * math.pi * 100.0 * t2) + 0.3 * np.sin(2.0 * math.pi * 300.0 * t2)
    tri_even = ve.tristimulus(a_even, SR, f0=100.0)
    tri_odd = ve.tristimulus(a_odd, SR, f0=100.0)
    calibration["tristimulus"] = {
        "f0_plus_2f0": {"T1": tri_even["T1"], "T2": tri_even["T2"], "T3": tri_even["T3"],
                        "odd_to_even": tri_even["odd_to_even"]},
        "f0_plus_3f0": {"T1": tri_odd["T1"], "T2": tri_odd["T2"], "T3": tri_odd["T3"],
                        "odd_to_even": tri_odd["odd_to_even"]},
        "estimated_f0_even_hz": ve.estimate_f0(a_even, SR),
        "estimated_f0_odd_hz": ve.estimate_f0(a_odd, SR),
    }
    gate("tristimulus_2nd_T2_gt_0.4", tri_even["T2"] > 0.4, round(tri_even["T2"], 4), "f0 + 2*f0")
    gate("tristimulus_2nd_even_dominates", tri_even["odd_to_even"] < 1.0,
         tri_even["odd_to_even"], "odd/even < 1")
    gate("tristimulus_3rd_odd_dominates", tri_odd["odd_to_even"] > 1.0,
         min(tri_odd["odd_to_even"], 1e3), "odd/even > 1")

    # 6. Паритет реестра параметров (48)
    reg = parse_registry_table(REGISTRY_PATH)
    rfc = parse_rfc_param_table(RFC_PATH)
    missing_in_rfc = sorted(set(reg) - set(rfc))
    extra_in_rfc = sorted(set(rfc) - set(reg))
    mismatches = []
    for pid in sorted(set(reg) & set(rfc)):
        for field in ("num", "type", "range", "default", "skew"):
            if reg[pid][field] != rfc[pid][field]:
                mismatches.append({
                    "id": pid, "field": field,
                    "registry": reg[pid][field], "rfc": rfc[pid][field],
                })
    parity = {
        "registry_count": len(reg),
        "rfc_count": len(rfc),
        "missing_in_rfc": missing_in_rfc,
        "extra_in_rfc": extra_in_rfc,
        "mismatches": mismatches,
    }
    calibration["registry_48_parity"] = parity
    gate("registry_48_count", len(reg) == 48 and len(rfc) == 48,
         {"registry": len(reg), "rfc": len(rfc)}, "exactly 48 parameters")
    gate("registry_48_ids_complete", not missing_in_rfc and not extra_in_rfc,
         {"missing": missing_in_rfc, "extra": extra_in_rfc}, "0 missing/extra IDs")
    gate("registry_48_fields_identical", len(mismatches) == 0, len(mismatches),
         "ID/type/range/default/skew match registry")

    # 7. Baseline-профили всех 7 синтетических WAV Итерации 0
    baseline: dict[str, Any] = {}
    wav_paths = sorted(INPUT_DIR.glob("*.wav"))
    for path in wav_paths:
        data, sr = ve.load_audio(path)
        prof = ve.evaluate_signal(data, sr)
        mono = ve.to_mono(data)
        spread = ve.chromatic_180_400_spread_db(mono, sr)
        extra: dict[str, Any] = {
            "chromatic_180_400_spread_db": spread["spread_db"],
            "chromatic_180_400_note_rms_db": spread["rms_db"],
        }
        if "sweep" in path.name:
            extra["sweep_snar"] = ve.sweep_snar_db(mono, sr)
        if "cluster" in path.name or "chord" in path.name:
            # энтропийный/шероховатостный профиль по половинам файла
            half = len(mono) // 2
            extra["first_half"] = {
                "sharpness_acum": ve.sharpness_din(mono[:half], sr),
                "roughness_asper": ve.roughness_plomp_levelt(mono[:half], sr),
            }
            extra["second_half"] = {
                "sharpness_acum": ve.sharpness_din(mono[half:], sr),
                "roughness_asper": ve.roughness_plomp_levelt(mono[half:], sr),
            }
        prof["filename"] = path.name
        prof["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        prof["extra"] = extra
        baseline[path.name] = prof
    calibration["baseline_files_found"] = len(baseline)
    gate("baseline_7_synthetic_files", len(baseline) == 7, len(baseline),
         "all 7 synth WAV from Iteration 0 evaluated")

    # Сводка гейтов
    passed = sum(1 for g in gates.values() if g["status"] == "PASS")
    failed = len(gates) - passed
    result = {
        "iteration": "1A",
        "module": "src/scripts/vespera_eval.py",
        "module_sha256": hashlib.sha256((ROOT / "src/scripts/vespera_eval.py").read_bytes()).hexdigest(),
        "rfc_sha256": hashlib.sha256(RFC_PATH.read_bytes()).hexdigest(),
        "mosqito_probe": {
            "version_tested": "1.2.1",
            "numpy": np.__version__,
            "installed_in_venv": False,
            "result": "imports and computes on numpy 2.0.2 in isolated /tmp target; excluded from mandatory CI",
        },
        "calibration": calibration,
        "baseline": baseline,
        "gates": gates,
        "summary": {"passed": passed, "failed": failed, "total": passed + failed, "all_pass": failed == 0},
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------
    # Контрольный график калибровки и baseline
    # ------------------------------------------------------------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    bg = "#151311"
    fg = "#E9D8B4"
    accent = "#D9A441"
    accent2 = "#7FA6C9"
    accent3 = "#B86B5A"
    plt.rcParams.update({
        "figure.facecolor": bg, "axes.facecolor": "#1D1A17", "savefig.facecolor": bg,
        "axes.edgecolor": "#5A4A35", "axes.labelcolor": fg, "text.color": fg,
        "xtick.color": fg, "ytick.color": fg, "grid.color": "#3A3026",
    })

    fig, axes = plt.subplots(2, 3, figsize=(16, 9.5))
    fig.suptitle("VESPERA — Iteration 1A: Artificial Ear calibration & synthetic baseline",
                 fontsize=15, color=fg)

    # (1) Schroeder EDC
    ax = axes[0, 0]
    edc_data = ve.schroeder_edc(ir4, SR, bands=[500, 1000])
    times = edc_data["broadband"]["times"]
    mask = times <= 5.0
    ax.plot(times[mask], edc_data["broadband"]["edc_db"][mask], color=accent,
            label="broadband EDC")
    for fc, col in (("500", accent2), ("1000", accent3)):
        ax.plot(times[mask], edc_data["octave"][fc]["edc_db"][mask], color=col,
                alpha=0.8, label=f"octave {fc} Hz")
    ax.plot([0, 4.0], [0, -60], "--", color="#FFFFFF", alpha=0.7, label="ideal T60 = 4.0 s")
    ax.set_xlim(0, 5.0)
    ax.set_ylim(-80, 2)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("EDC (dB)")
    ax.set_title(f"ISO 3382-1: EDT={edt:.3f} s, T30={t30:.3f} s, ratio={ratio_edt_t30:.3f}")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7.5, loc="upper right")

    # (2) Stereo calibration bars
    ax = axes[0, 1]
    labels = ["IACC_late\nidentical", "IACC_late\nuncorrelated", "mono err\ndB (x10)"]
    vals = [iso_exp["iacc_late"], iso_uncorr["iacc_late"],
            mono_same["max_abs_deviation_db"] * 10.0]
    bars = ax.bar(labels, vals, color=[accent, accent2, accent3])
    ax.set_ylim(0, 1.15)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.3f}", ha="center", fontsize=9)
    ax.set_title("Stereo IR sanity: IACC & mono compatibility")
    ax.grid(axis="y", alpha=0.3)

    # (3) Sharpness & Roughness calibration
    ax = axes[0, 2]
    names = ["Sharpness\nsine 1k", "Sharpness\nnoise 5k", "Roughness\n100+119", "Roughness\n100+200"]
    vals = [sharp_sine, sharp_5k, r_rough, r_oct]
    bars = ax.bar(names, vals, color=[accent, accent2, accent3, "#8E9B6C"])
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.03, f"{v:.3f}", ha="center", fontsize=9)
    ax.set_title(f"Psychoacoustics: sharp x{sharp_ratio:.2f}, rough x{r_ratio:.2f}")
    ax.grid(axis="y", alpha=0.3)

    # (4) Baseline Tristimulus stacked bars
    ax = axes[1, 0]
    short_names = []
    t1s, t2s, t3s = [], [], []
    for name, prof in baseline.items():
        short = name.replace("synth_", "").replace("_48k.wav", "").replace(".wav", "")
        short = short[:16]
        short_names.append(short)
        tri = prof["tristimulus"]
        t1s.append(tri["T1"])
        t2s.append(tri["T2"])
        t3s.append(tri["T3"])
    xpos = np.arange(len(short_names))
    ax.bar(xpos, t1s, color=accent, label="T1")
    ax.bar(xpos, t2s, bottom=t1s, color=accent2, label="T2")
    ax.bar(xpos, t3s, bottom=np.array(t1s) + np.array(t2s), color=accent3, label="T3")
    ax.set_xticks(xpos)
    ax.set_xticklabels(short_names, rotation=35, ha="right", fontsize=7.5)
    ax.set_ylim(0, 1.05)
    ax.set_title("Baseline Tristimulus T1/T2/T3")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(axis="y", alpha=0.3)

    # (5) Baseline sharpness & roughness
    ax = axes[1, 1]
    sharp_vals = [p["sharpness_acum"] for p in baseline.values()]
    rough_vals = [p["roughness_asper"] for p in baseline.values()]
    width = 0.38
    ax.bar(xpos - width / 2, sharp_vals, width, color=accent, label="Sharpness (Acum)")
    ax.bar(xpos + width / 2, rough_vals, width, color=accent2, label="Roughness (Asper)")
    ax.set_xticks(xpos)
    ax.set_xticklabels(short_names, rotation=35, ha="right", fontsize=7.5)
    ax.set_title("Baseline Sharpness & Roughness")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)

    # (6) Baseline centroid & 180-400 spread
    ax = axes[1, 2]
    cent = [p["spectral_centroid_hz"] for p in baseline.values()]
    spread = [p["extra"]["chromatic_180_400_spread_db"] for p in baseline.values()]
    ax.bar(xpos - width / 2, cent, width, color=accent3, label="Centroid (Hz)")
    ax2 = ax.twinx()
    ax2.bar(xpos + width / 2, spread, width, color="#C7B37A", label="180-400 spread (dB)")
    ax.set_xticks(xpos)
    ax.set_xticklabels(short_names, rotation=35, ha="right", fontsize=7.5)
    ax.set_ylabel("Centroid (Hz)")
    ax2.set_ylabel("Spread (dB)")
    ax.set_title("Baseline Centroid & 180–400 Hz spread")
    ax.grid(axis="y", alpha=0.3)
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, fontsize=8, loc="upper right")

    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(OUT_PNG, dpi=130)
    plt.close(fig)

    print(json.dumps({
        "validation_json": str(OUT_JSON),
        "plot": str(OUT_PNG),
        "summary": result["summary"],
        "keys": {k: v["value"] for k, v in gates.items()},
    }, ensure_ascii=False, indent=2))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
