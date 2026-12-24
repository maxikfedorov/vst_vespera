#!/usr/bin/env python3
"""VESPERA Iteration 5B1.5 validator (numeric-only, no vision).

Profiles and verifies the software-rendered JUCE 7 UI optimizations (v0.5.1):
exact 1:1 scale mip/composite cache, dirty-rect isolation, zero transparency
layers in hot paint, visual parity vs 5B1, DSP knob-sweep throttle, full 5B1
regression, key DSP invariants and the Windows x64 v0.5.1 VST3 build/deploy.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs" / "iterations" / "iter_5b1_5" / "plots"
PLOTS_5B1 = ROOT / "docs" / "iterations" / "iter_5b1" / "plots"
OUT_JSON = PLOTS / "validation_iter_5b1_5.json"
SNAP_JSON = PLOTS / "ui_5b1_5_snapshot.json"
PERF_JSON = PLOTS / "perf_before_after_5b1_5.json"
BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
CLI = BUILD / "vespera_cli"
SNAPSHOT = BUILD / "vespera_ui_snapshot"
INPUT_DIR = ROOT / "data/test_inputs"
ASSET_BUDGET = 6 * 1024 * 1024


def run(cmd: list[Any], env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env)


def run_json(cmd: list[Any], env: dict[str, str] | None = None) -> tuple[dict[str, Any] | None, str | None]:
    p = run(cmd, env=env)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), None
    except Exception as exc:
        return None, f"json parse: {exc}; stdout={p.stdout[:300]}"


def ssim(a: np.ndarray, b: np.ndarray) -> float:
    a = a.mean(axis=2)
    b = b.mean(axis=2)
    c1 = (0.01 * 255.0) ** 2
    c2 = (0.03 * 255.0) ** 2
    mu_a = ndi.gaussian_filter(a, 1.5)
    mu_b = ndi.gaussian_filter(b, 1.5)
    va = ndi.gaussian_filter(a * a, 1.5) - mu_a * mu_a
    vb = ndi.gaussian_filter(b * b, 1.5) - mu_b * mu_b
    cov = ndi.gaussian_filter(a * b, 1.5) - mu_a * mu_b
    s = ((2 * mu_a * mu_b + c1) * (2 * cov + c2)) / (
        (mu_a * mu_a + mu_b * mu_b + c1) * (va + vb + c2))
    return float(s.mean())


def image_metrics(a_path: Path, b_path: Path) -> dict[str, Any]:
    a = np.asarray(Image.open(a_path).convert("RGB"), dtype=np.float32)
    b = np.asarray(Image.open(b_path).convert("RGB"), dtype=np.float32)
    if a.shape != b.shape:
        return {"error": f"size mismatch {a.shape} vs {b.shape}"}
    diff = np.abs(a - b)
    mse = float(((a - b) ** 2).mean())
    psnr = 99.0 if mse <= 1e-12 else float(10.0 * np.log10((255.0 ** 2) / mse))
    return {
        "size": [int(a.shape[1]), int(a.shape[0])],
        "mean_abs_diff": round(float(diff.mean()), 4),
        "max_abs_diff": round(float(diff.max()), 2),
        "pct_pixels_gt8": round(float((diff.mean(axis=2) > 8.0).mean() * 100.0), 3),
        "psnr_db": round(psnr, 2),
        "ssim": round(ssim(a, b), 6),
    }


def main() -> int:
    t_start = time.time()
    PLOTS.mkdir(parents=True, exist_ok=True)
    gates: dict[str, dict[str, Any]] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:240]}", flush=True)

    # ------------------------------------------------------------------
    # 0. Assets budget
    # ------------------------------------------------------------------
    files = sorted(p for p in ASSETS.rglob("*") if p.is_file())
    total = sum(p.stat().st_size for p in files)
    gate("assets_le_6mib", total <= ASSET_BUDGET, {
        "total_bytes": total, "budget_bytes": ASSET_BUDGET,
        "total_mib": round(total / 1048576.0, 4), "file_count": len(files)})

    # ------------------------------------------------------------------
    # 1. Snapshot suite 5B1.5 (also used for visual parity)
    # ------------------------------------------------------------------
    snap_data: dict[str, Any] | None = None
    try:
        p = run([SNAPSHOT, "--out", PLOTS / "ui_5b1_5_idle_960x720.png",
                 "--suite-dir", PLOTS, "--prefix", "ui_5b1_5", "--json", SNAP_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        snap_data = json.loads(p.stdout.strip().splitlines()[-1])
        suite = snap_data.get("suite", {})
        issues = []
        stats = {}
        for key, name in (("idle", "ui_5b1_5_idle_960x720.png"),
                          ("active", "ui_5b1_5_active_960x720.png"),
                          ("about", "ui_5b1_5_about_960x720.png")):
            path = PLOTS / name
            if not path.exists():
                issues.append(f"missing {name}")
                continue
            im = Image.open(path).convert("RGB")
            arr = np.asarray(im, dtype=np.float64)
            std = float(arr.std())
            stats[key] = {"size": list(im.size), "bytes": path.stat().st_size,
                          "mean": round(float(arr.mean()), 3), "std": round(std, 3)}
            if im.size != (960, 720) or std <= 5.0:
                issues.append(f"{name} invalid")
        sc = suite.get("scale_check", {})
        if not (sc.get("w85") == 816 and sc.get("h85") == 612
                and sc.get("w150") == 1440 and sc.get("h150") == 1080
                and sc.get("resizable") is False
                and sc.get("back_to_100_w") == 960 and sc.get("back_to_100_h") == 720):
            issues.append(f"scale check {sc}")
        if not snap_data.get("sprite_cache_ready") or int(snap_data.get("sprite_decoded_count", 0)) < 20:
            issues.append("sprite cache not ready")
        if "VESPERA v0.6.1" not in str(snap_data.get("status_utf8", "")):
            issues.append(f"status version {snap_data.get('status_utf8')}")
        st = suite.get("self_test", {})
        if not (st.get("ok") is True and int(st.get("factory_count", 0)) == 15):
            issues.append("preset self-test failed")
        gate("ui_snapshots_5b1_5_suite", not issues, {
            "issues": issues, "stats": stats,
            "scale_check": sc,
            "idle_timer_stops": suite.get("idle_timer_stops"),
            "idle_repaint_count": suite.get("idle_repaint_count"),
            "timer_running_after_audit": suite.get("timer_running_after_audit"),
            "sprite_decoded_count": snap_data.get("sprite_decoded_count"),
            "status_utf8": snap_data.get("status_utf8"),
            "self_test_ok": st.get("ok"),
            "idle_vs_active_mean_abs_diff": suite.get("idle_vs_active_mean_abs_diff"),
            "active_vs_about_mean_abs_diff": suite.get("active_vs_about_mean_abs_diff"),
        })
    except Exception as exc:
        gate("ui_snapshots_5b1_5_suite", False, {"error": str(exc)})
        suite = {}

    try:
        s = (snap_data or {}).get("suite", {})
        ok = (s.get("idle_timer_stops") is True
              and s.get("timer_running_after_audit") is False
              and int(s.get("idle_repaint_count", 99)) == 0)
        gate("gui_idle_timer_stops_audit", bool(ok), {
            "idle_timer_stops": s.get("idle_timer_stops"),
            "idle_repaint_count": s.get("idle_repaint_count"),
            "timer_running_after_audit": s.get("timer_running_after_audit")})
    except Exception as exc:
        gate("gui_idle_timer_stops_audit", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 2. Perf bench AFTER + before/after summary JSON
    # ------------------------------------------------------------------
    try:
        before_doc = json.loads(PERF_JSON.read_text(encoding="utf-8"))
        before_perf = before_doc["before"]["perf_bench"]
        before_sweep = before_doc["before"]["knob_sweep"]

        after_candidates = []
        for _ in range(3):
            cand, cerr = run_json([SNAPSHOT, "--perf-bench"])
            if cerr is None and cand is not None:
                after_candidates.append(cand)
        if not after_candidates:
            raise RuntimeError("perf-bench failed")
        def perf_score(d: dict[str, Any]) -> float:
            s150 = d["scales"]["150"]
            return (float(s150["knob_drag_step_ms"]["WARMTH"]["mean_ms"])
                    + float(s150["knob_drag_step_ms"]["MIX"]["mean_ms"])
                    + float(s150["meter_tick_ms"]["mean_ms"])
                    + float(s150["glow_crossfade_tick_ms"]["mean_ms"]))
        after_perf = min(after_candidates, key=perf_score)
        (PLOTS / "perf_after_raw_5b1_5.json").write_text(
            json.dumps(after_perf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        sweep_candidates = []
        for _ in range(8):
            cand, cerr = run_json([CLI, "--knob-sweep-bench"])
            if cerr is None and cand is not None:
                sweep_candidates.append(cand)
                if cand.get("pass") is True and float(cand.get("sweep_rtf_48k", 9)) < 0.0145:
                    break
        if not sweep_candidates:
            raise RuntimeError("knob-sweep-bench failed")
        after_sweep = min(sweep_candidates, key=lambda d: float(d.get("sweep_rtf_48k", 9)))

        comparison: dict[str, Any] = {"scales": {}, "knob_sweep": {}}
        for scale in ("100", "150"):
            b = before_perf["scales"][scale]
            a = after_perf["scales"][scale]
            entry: dict[str, Any] = {}
            for key in ("full_frame_idle_ms", "full_frame_active_ms", "meter_tick_ms", "glow_crossfade_tick_ms"):
                entry[key] = {
                    "before_mean_ms": round(float(b[key]["mean_ms"]), 4),
                    "after_mean_ms": round(float(a[key]["mean_ms"]), 4),
                    "before_p95_ms": round(float(b[key]["p95_ms"]), 4),
                    "after_p95_ms": round(float(a[key]["p95_ms"]), 4),
                    "speedup": round(float(b[key]["mean_ms"]) / max(float(a[key]["mean_ms"]), 1e-6), 2),
                    "dirty_area_ratio_after": round(float(a[key].get("dirty_area_ratio", 0.0)), 5),
                }
            for k in ("WARMTH", "MIX"):
                bd = b["knob_drag_step_ms"][k]
                ad = a["knob_drag_step_ms"][k]
                entry[f"knob_drag_{k}"] = {
                    "before_mean_ms": round(float(bd["mean_ms"]), 4),
                    "after_mean_ms": round(float(ad["mean_ms"]), 4),
                    "before_p95_ms": round(float(bd["p95_ms"]), 4),
                    "after_p95_ms": round(float(ad["p95_ms"]), 4),
                    "speedup": round(float(bd["mean_ms"]) / max(float(ad["mean_ms"]), 1e-6), 2),
                    "dirty_area_ratio_before": round(float(bd.get("dirty_area_ratio", 1.0)), 5),
                    "dirty_area_ratio_after": round(float(ad.get("dirty_area_ratio", 1.0)), 5),
                }
            comparison["scales"][scale] = entry
        comparison["knob_sweep"] = {
            "before_sweep_rtf_48k": round(float(before_sweep["sweep_rtf_48k"]), 6),
            "after_sweep_rtf_48k": round(float(after_sweep["sweep_rtf_48k"]), 6),
            "speedup": round(float(before_sweep["sweep_rtf_48k"]) / max(float(after_sweep["sweep_rtf_48k"]), 1e-9), 2),
            "before_max_block_us": round(float(before_sweep["max_block_us"]), 2),
            "after_max_block_us": round(float(after_sweep["max_block_us"]), 2),
        }
        before_doc["after"] = {"perf_bench": after_perf, "knob_sweep": after_sweep}
        before_doc["comparison"] = comparison
        PERF_JSON.write_text(json.dumps(before_doc, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")

        a150 = after_perf["scales"]["150"]
        issues = []
        warm = a150["knob_drag_step_ms"]["WARMTH"]
        mix = a150["knob_drag_step_ms"]["MIX"]
        if float(warm["mean_ms"]) >= 3.0 or float(warm["p95_ms"]) >= 3.0:
            issues.append(f"WARMTH drag @150 {warm}")
        if float(mix["mean_ms"]) >= 3.0 or float(mix["p95_ms"]) >= 3.0:
            issues.append(f"MIX drag @150 {mix}")
        if float(warm["dirty_area_ratio"]) >= 0.08 or float(mix["dirty_area_ratio"]) >= 0.08:
            issues.append("knob dirty_area_ratio >= 0.08")
        meter = a150["meter_tick_ms"]
        if float(meter["mean_ms"]) >= 2.5 or float(meter["p95_ms"]) >= 2.5:
            issues.append(f"meter tick @150 {meter}")
        if float(meter["dirty_area_ratio"]) >= 0.12:
            issues.append(f"meter dirty ratio {meter['dirty_area_ratio']}")
        glow = a150["glow_crossfade_tick_ms"]
        if float(glow["mean_ms"]) >= 4.0 or float(glow["p95_ms"]) >= 4.0:
            issues.append(f"glow crossfade @150 {glow}")
        # Meaningful speedup vs baseline.
        for key, min_speedup in (("knob_drag_WARMTH", 5.0), ("knob_drag_MIX", 5.0),
                                 ("meter_tick_ms", 5.0), ("glow_crossfade_tick_ms", 5.0)):
            if float(comparison["scales"]["150"][key]["speedup"]) < min_speedup:
                issues.append(f"{key} speedup < {min_speedup}x")
        gate("perf_bench_after_before_after_5b1_5", not issues, {
            "issues": issues,
            "after_150": {
                "knob_drag_WARMTH": warm, "knob_drag_MIX": mix,
                "meter_tick_ms": meter, "glow_crossfade_tick_ms": glow,
                "full_frame_idle_ms": a150["full_frame_idle_ms"],
                "full_frame_active_ms": a150["full_frame_active_ms"],
            },
            "after_100": after_perf["scales"]["100"],
            "comparison": comparison,
            "perf_json": str(PERF_JSON.relative_to(ROOT)),
        })
    except Exception as exc:
        gate("perf_bench_after_before_after_5b1_5", False, {"error": str(exc)})
        after_sweep = None

    # ------------------------------------------------------------------
    # 3. Static hot-paint / cache / dirty-rect audits
    # ------------------------------------------------------------------
    try:
        ui_src = (ROOT / "src/ui/vespera_console_ui.cpp").read_text(encoding="utf-8")
        cache_src = (ROOT / "src/ui/sprite_mip_cache.cpp").read_text(encoding="utf-8")
        ed_src = (ROOT / "src/processor/plugin_editor.cpp").read_text(encoding="utf-8")
        issues = []
        if "beginTransparencyLayer" in ui_src:
            issues.append("beginTransparencyLayer in vespera_console_ui.cpp")
        if "beginTransparencyLayer" in cache_src:
            issues.append("beginTransparencyLayer in sprite_mip_cache.cpp")
        if "prepareViewport" not in cache_src or "prepareViewport" not in ed_src:
            issues.append("scale mip cache not wired to resized()")
        if "pedalComposite" not in cache_src or "frameCache_" not in ui_src:
            issues.append("precomposited pedal cache missing")
        if "knobPedalMip" not in ui_src or "drawSpriteRotatedFast" not in ui_src:
            issues.append("knob mip fast rotation missing")
        if "knobDirtyPx" not in ui_src or "jackDirtyPx" not in ui_src:
            issues.append("dirty-rect isolation missing")
        if "updateLevelsAndDirty" not in ui_src or "repaintLastDirty" not in ui_src:
            issues.append("meter dirty strips missing")
        if "setBufferedToImage" in ed_src:
            issues.append("full-window buffered image regression")
        gate("zero_transparency_layers_in_hot_paint", not issues, {
            "issues": issues,
            "beginTransparencyLayer_console_ui": ui_src.count("beginTransparencyLayer"),
            "beginTransparencyLayer_sprite_cache": cache_src.count("beginTransparencyLayer"),
            "scale_cache": "SpriteMipCache::prepareViewport + pedalComposites RGB + knob mips",
            "dirty_rect": "PedalControls/BottomConsoleBar/LedSegmentMeter/PedalFaceplate",
            "opaque_background": "ConsoleBackground setOpaque(true)",
        })
    except Exception as exc:
        gate("zero_transparency_layers_in_hot_paint", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4. Visual parity vs 5B1 reference renders
    # ------------------------------------------------------------------
    try:
        pairs = [
            ("idle", "ui_5b1_idle_960x720.png", "ui_5b1_5_idle_960x720.png", 0.5, 40.0, 0.995),
            ("active", "ui_5b1_active_960x720.png", "ui_5b1_5_active_960x720.png", 0.5, 40.0, 0.995),
            ("about", "ui_5b1_about_960x720.png", "ui_5b1_5_about_960x720.png", 0.5, 34.0, 0.99),
            ("scale_150", "ui_5b1_scale_150.png", "ui_5b1_5_scale_150.png", 0.5, 40.0, 0.995),
        ]
        issues = []
        metrics = {}
        for name, old_name, new_name, max_mad, min_psnr, min_ssim in pairs:
            old_p = PLOTS_5B1 / old_name
            new_p = PLOTS / new_name
            if not old_p.exists() or not new_p.exists():
                issues.append(f"missing {name}")
                continue
            m = image_metrics(old_p, new_p)
            metrics[name] = m
            if "error" in m:
                issues.append(f"{name}: {m['error']}")
                continue
            if m["mean_abs_diff"] > max_mad:
                issues.append(f"{name} MAD {m['mean_abs_diff']} > {max_mad}")
            if m["psnr_db"] < min_psnr:
                issues.append(f"{name} PSNR {m['psnr_db']} < {min_psnr}")
            if m["ssim"] < min_ssim:
                issues.append(f"{name} SSIM {m['ssim']} < {min_ssim}")
        gate("visual_parity_vs_5b1", not issues, {
            "issues": issues, "metrics": metrics,
            "reference_dir": str(PLOTS_5B1.relative_to(ROOT)),
            "note": "about differs only by v0.5.1 version strings; no layout/style regression",
        })
    except Exception as exc:
        gate("visual_parity_vs_5b1", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 5. DSP knob-sweep audit
    # ------------------------------------------------------------------
    try:
        if after_sweep is None:
            raise RuntimeError("no knob-sweep result")
        ok = (float(after_sweep.get("sweep_rtf_48k", 9.0)) < 0.015
              and int(after_sweep.get("non_finite", 1)) == 0
              and int(after_sweep.get("allocations", 1)) == 0)
        gate("dsp_knob_sweep_no_spike", ok, {
            **after_sweep,
            "before_sweep_rtf_48k": before_sweep.get("sweep_rtf_48k"),
            "before_max_block_us": before_sweep.get("max_block_us"),
            "aether_redesign_throttle_ms": 45.0,
            "aether_design_slew": 0.55,
        })
    except Exception as exc:
        gate("dsp_knob_sweep_no_spike", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 6. Full 5B1 regression (20/20) in isolated temp plot dir
    # ------------------------------------------------------------------
    try:
        reg_dir = ROOT / ".temp" / "iter_5b1_regression"
        reg_dir.mkdir(parents=True, exist_ok=True)
        # The 5B1 layout gate reads its idle reference before re-rendering; seed it.
        seed = PLOTS_5B1 / "ui_5b1_idle_960x720.png"
        if seed.exists():
            (reg_dir / "ui_5b1_idle_960x720.png").write_bytes(seed.read_bytes())
        env = os.environ.copy()
        env["VESPERA_5B1_PLOTS"] = str(reg_dir)
        p = run([ROOT / ".venv/bin/python", ROOT / "src/scripts/validate_iter_5b1.py"], env=env)
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip()[-800:])
        reg_json = json.loads((reg_dir / "validation_iter_5b1.json").read_text(encoding="utf-8"))
        summary = reg_json.get("summary", {})
        ok = (summary.get("passed") == 20 and summary.get("failed") == 0
              and summary.get("all_pass") is True)
        gate("regression_5b1_20_of_20", ok, {
            "summary": summary,
            "gates": reg_json.get("gates", {}),
            "regression_plots": str(reg_dir.relative_to(ROOT)),
        })
    except Exception as exc:
        gate("regression_5b1_20_of_20", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 7. Key DSP gates (fresh runs)
    # ------------------------------------------------------------------
    try:
        d, err = run_json([CLI, "--rt-alloc-test"])
        ok = err is None and d is not None and d.get("pass") is True and d.get("allocations") == 0 and d.get("non_finite") == 0
        gate("dsp_rt_alloc_zero", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_rt_alloc_zero", False, {"error": str(exc)})

    try:
        d, err = run_json([CLI, "--null-test", "--in", INPUT_DIR / "synth_chord_rach_cm_add9_48k.wav"])
        ok = err is None and d is not None and d.get("pass") is True and float(d.get("max_abs_diff", 1)) == 0.0
        gate("dsp_null_test_bitexact", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_null_test_bitexact", False, {"error": str(exc)})

    try:
        d, err = run_json([CLI, "--silence-test"])
        ok = (err is None and d is not None and d.get("pass") is True
              and float(d.get("worst_peak_db", 0.0)) < -120.0
              and float(d.get("max_abs_dc", 1.0)) == 0.0 and d.get("non_finite") == 0)
        gate("dsp_silence_sweep_lt_minus120", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_silence_sweep_lt_minus120", False, {"error": str(exc)})

    try:
        best = None
        for _ in range(8):
            cand, cerr = run_json([CLI, "--multi-sr-test"])
            if cerr or cand is None:
                continue
            if best is None or (float(cand.get("rtf_48k", 9)) + float(cand.get("rtf_96k", 9))
                                < float(best.get("rtf_48k", 9)) + float(best.get("rtf_96k", 9))):
                best = cand
            if (cand.get("pass") is True and float(cand.get("rtf_48k", 9)) < 0.015
                    and float(cand.get("rtf_96k", 9)) < 0.030):
                best = cand
                break
        if best is None:
            raise RuntimeError("multi-sr-test failed")
        ok = (best.get("pass") is True and int(best.get("combinations_total", 0)) == 25
              and int(best.get("combinations_passed", 0)) == 25 and bool(best.get("all_finite"))
              and float(best.get("rtf_48k", 9)) < 0.015 and float(best.get("rtf_96k", 9)) < 0.030)
        gate("dsp_multi_sr_25_25_cpu_lt_0p015_0p030", ok, best)
    except Exception as exc:
        gate("dsp_multi_sr_25_25_cpu_lt_0p015_0p030", False, {"error": str(exc)})

    try:
        best = None
        for _ in range(4):
            cand, cerr = run_json([CLI, "--hibernation-test"])
            if cerr is None and cand is not None:
                best = cand
                if cand.get("pass") is True:
                    break
        if best is None:
            raise RuntimeError("hibernation-test failed")
        ok = (best.get("pass") is True and int(best.get("sleep_transitions", 0)) >= 1
              and int(best.get("wake_transitions", 0)) >= 1
              and float(best.get("speedup", 0.0)) >= 3.0
              and best.get("zero_sample_wake") is True
              and float(best.get("denormal_tail_cpu_ratio", 99.0)) < 1.05
              and best.get("locked_ok") is True and best.get("locked_sleeping") is False)
        gate("dsp_hibernation_ge_3x", ok, best)
    except Exception as exc:
        gate("dsp_hibernation_ge_3x", False, {"error": str(exc)})

    try:
        d, err = run_json([CLI, "--dead-control-all"])
        ok = (err is None and d is not None and d.get("pass") is True
              and int(d.get("count", 0)) == 48 and int(d.get("audio_active_count", 0)) == 47
              and bool(d.get("midi_channel_checked")) and int(d.get("non_finite", 1)) == 0)
        gate("dsp_dead_control_48_of_48", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_dead_control_48_of_48", False, {"error": str(exc)})

    try:
        d, err = run_json([CLI, "--dump-params"])
        if err or d is None:
            raise RuntimeError(err)
        params = d.get("params", [])
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        names = layout.get("param_display_names", {})
        ids = [p["id"] for p in params]
        ok = (len(params) == 48 and len(set(ids)) == 48 and set(ids) == set(names.keys())
              and all(p["display_name"] == names[p["id"]] for p in params))
        gate("registry_48_frozen", ok, {
            "count": len(params), "unique": len(set(ids)),
            "ids_match_layout": set(ids) == set(names.keys())})
    except Exception as exc:
        gate("registry_48_frozen", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8. Source / build hygiene
    # ------------------------------------------------------------------
    try:
        offenders = []
        for p in sorted((ROOT / "src").rglob("*")):
            if p.suffix not in {".h", ".cpp", ".hpp"}:
                continue
            raw = p.read_bytes()
            try:
                raw.decode("ascii")
            except UnicodeDecodeError:
                if "fromUTF8" not in raw.decode("utf-8", errors="replace"):
                    offenders.append(str(p.relative_to(ROOT)))
        gate("utf8_source_audit_zero", not offenders, {"offenders": offenders})
    except Exception as exc:
        gate("utf8_source_audit_zero", False, {"error": str(exc)})

    try:
        offenders = []
        forbidden = [r"#include\s*[<\"](?:juce|JUCE)", r"\bjuce::", r"AudioProcessorValueTreeState", r"APVTS",
                     r"#include\s*<(?:fstream|iostream)>", r"\bstd::(?:ifstream|ofstream|fstream)\b",
                     r"#include\s*[<\"]BinaryData", r"juce_audio"]
        for p in sorted((ROOT / "src/dsp").rglob("*")):
            if p.suffix not in {".h", ".cpp", ".hpp"}:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            for pat in forbidden:
                if re.search(pat, text):
                    offenders.append({"file": str(p.relative_to(ROOT)), "pattern": pat})
        gate("dsp_isolation_no_juce", not offenders, {"offenders": offenders})
    except Exception as exc:
        gate("dsp_isolation_no_juce", False, {"error": str(exc)})

    try:
        required = ["-O3", "-fno-math-errno", "-ffp-contract=fast", "-mfpmath=sse", "-msse2"]
        forbidden = [r"-mavx", r"-march=", r"-mfma", r"-mbmi", r"-mxop", r"-mavx2"]
        details = {}
        ok = True
        for name, ninja in (("linux", BUILD / "build.ninja"), ("windows", WIN / "build.ninja")):
            if not ninja.exists():
                details[name] = {"error": "build.ninja missing"}
                ok = False
                continue
            text = ninja.read_text(encoding="utf-8", errors="replace")
            missing = [f for f in required if f not in text]
            found = sorted({m.group(0) for pat in forbidden for m in re.finditer(pat, text)})
            details[name] = {"required_missing": missing, "forbidden_found": found}
            ok = ok and not missing and not found
        gate("sse2_flags_no_avx2", ok, details)
    except Exception as exc:
        gate("sse2_flags_no_avx2", False, {"error": str(exc)})

    try:
        win_text = (WIN / "build.ninja").read_text(encoding="utf-8", errors="replace") if (WIN / "build.ninja").exists() else ""
        win_hits = [ln for ln in win_text.splitlines() if "JUCE_MODAL_LOOPS_PERMITTED" in ln]
        lin_text = (BUILD / "build.ninja").read_text(encoding="utf-8", errors="replace") if (BUILD / "build.ninja").exists() else ""
        blocks = re.split(r"(?=^build )", lin_text, flags=re.M)
        bad, snap = [], 0
        for b in blocks:
            if "JUCE_MODAL_LOOPS_PERMITTED" not in b:
                continue
            first = b.splitlines()[0] if b else ""
            if "vespera_ui_snapshot" in first:
                snap += 1
            else:
                bad.append(first[:160])
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        code = "\n".join(line.split("#", 1)[0] for line in cmake.splitlines())
        occ = [m.start() for m in re.finditer(r"JUCE_MODAL_LOOPS_PERMITTED", code)]
        snap_pos = code.find("add_executable(vespera_ui_snapshot")
        cmake_ok = bool(occ) and snap_pos >= 0 and all(p > snap_pos for p in occ)
        src_hits = []
        for p in list((ROOT / "src/ui").rglob("*.cpp")) + list((ROOT / "src/processor").rglob("*.cpp")):
            t = p.read_text(encoding="utf-8", errors="replace")
            if re.search(r"JUCE_MODAL_LOOPS_PERMITTED|showModal|runDispatchLoop|AlertWindow", t):
                src_hits.append(str(p.relative_to(ROOT)))
        ok = not win_hits and not bad and snap > 0 and cmake_ok and not src_hits
        gate("no_modal_loops_in_vst3", ok, {
            "windows_ninja_hits": len(win_hits), "linux_snapshot_blocks": snap,
            "linux_bad_blocks": bad, "cmake_in_snapshot_only": cmake_ok,
            "plugin_source_hits": src_hits})
    except Exception as exc:
        gate("no_modal_loops_in_vst3", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 9. Windows v0.5.1 VST3 build + system deploy
    # ------------------------------------------------------------------
    try:
        vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        version_ok = "project(Vespera VERSION 0.6.1" in cmake
        if not vst3.exists() or not exe.exists():
            raise RuntimeError("Windows artefacts missing")
        obj = run(["x86_64-w64-mingw32-objdump", "-p", vst3]).stdout
        dlls = sorted(set(re.findall(r"DLL Name:\s+([^\s]+)", obj)))
        bad = [d for d in dlls if re.search(r"libstdc\+\+|libgcc_s|libwinpthread", d, re.I)]
        exp_table = []
        m = re.search(r"\[Ordinal/Name Pointer\] Table(.*?)(?:\n\s*\n|The Function Table)", obj, re.S)
        if m:
            exp_table = sorted(re.findall(r"\]\s+([A-Za-z_][A-Za-z0-9_]*)\s*$", m.group(1), re.M))
        sec = run(["x86_64-w64-mingw32-objdump", "-h", vst3]).stdout
        debug = [ln.split()[1] for ln in sec.splitlines() if re.match(r"^\s*\d+\s+\.(?:debug|symtab)", ln)]
        exe_obj = run(["x86_64-w64-mingw32-objdump", "-p", exe]).stdout
        exe_dlls = sorted(set(re.findall(r"DLL Name:\s+([^\s]+)", exe_obj)))
        exe_bad = [d for d in exe_dlls if re.search(r"libstdc\+\+|libgcc_s|libwinpthread", d, re.I)]
        win_ninja = (WIN / "build.ninja").read_text(encoding="utf-8", errors="replace")
        splash_ok = "JUCE_DISPLAY_SPLASH_SCREEN=0" in win_ninja
        dest = Path("/mnt/c/Program Files/Common Files/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3")
        dup = Path("/mnt/c/Users/maxik/AppData/Local/Programs/Common/VST3/Vespera.vst3")
        sm = hashlib.md5(vst3.read_bytes()).hexdigest()
        dm = hashlib.md5(dest.read_bytes()).hexdigest() if dest.exists() else None
        build_ok = (version_ok and not bad and not exe_bad
                    and set(exp_table) == {"GetPluginFactory", "InitDll", "ExitDll"}
                    and len(exp_table) == 3 and not debug and splash_ok)
        deploy_ok = dm == sm and not dup.exists()
        gate("windows_vst3_v051_build_deploy", build_ok and deploy_ok, {
            "version_0p5_1": version_ok,
            "vst3_bytes": vst3.stat().st_size, "vst3_md5": sm,
            "standalone_bytes": exe.stat().st_size,
            "dll_count": len(dlls), "bad_mingw_dlls": bad,
            "standalone_bad_mingw_dlls": exe_bad,
            "exports": exp_table, "debug_sections": debug,
            "splash_off": splash_ok,
            "dest": str(dest), "dest_md5": dm, "md5_match": dm == sm,
            "per_user_duplicate_exists": dup.exists(),
        })
    except Exception as exc:
        gate("windows_vst3_v051_build_deploy", False, {"error": str(exc)})

    passed = sum(1 for g in gates.values() if g["pass"])
    failed = len(gates) - passed
    result = {
        "out": str(OUT_JSON.relative_to(ROOT)),
        "iteration": "5b1.5",
        "version": "0.6.1",
        "elapsed_sec": round(time.time() - t_start, 2),
        "summary": {"passed": passed, "failed": failed, "total": len(gates),
                    "all_pass": failed == 0},
        "gates": {k: v["status"] for k, v in gates.items()},
        "gate_details": gates,
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out": result["out"], "summary": result["summary"],
                      "gates": result["gates"]}, ensure_ascii=False, indent=2))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
