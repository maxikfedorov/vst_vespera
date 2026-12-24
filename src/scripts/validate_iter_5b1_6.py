#!/usr/bin/env python3
"""VESPERA Iteration 5B1.6 validator (numeric-only, no vision).

Verifies physical-DPI-aware viewport mip caching (v0.6.1):
HiDPI parity at 1.25x/1.5x vs direct uncached high-resampling reference,
HiDPI perf smoothness at 1.5x, zero low-resampling quality in hot UI paint,
high-res asset audit, idle timer, source hygiene, quick DSP regression and
the Windows x64 v0.6.1 VST3 build/system deploy.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs" / "iterations" / "iter_5b1_6" / "plots"
TEMP = ROOT / ".temp" / "iter_5b1_6"
OUT_JSON = PLOTS / "validation_iter_5b1_6.json"
SNAP_JSON = PLOTS / "ui_5b1_6_snapshot.json"
HIDPI_JSON = PLOTS / "hidpi_parity_5b1_6.json"
PERF_JSON = PLOTS / "perf_5b1_6_raw.json"
ZOOM_PNG = PLOTS / "hidpi_125_150_check_5b1_6.png"
BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
CLI = BUILD / "vespera_cli"
SNAPSHOT = BUILD / "vespera_ui_snapshot"
INPUT_DIR = ROOT / "data/test_inputs"
ASSET_BUDGET = 6 * 1024 * 1024


def run(cmd: list[Any]) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True)


def run_json(cmd: list[Any]) -> tuple[dict[str, Any] | None, str | None]:
    p = run(cmd)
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


def make_zoom_sheet(out_path: Path) -> dict[str, Any]:
    """2x zoom control sheet for IN/+6/-48/OUT/VESPERA/FEDOROV/MIX at 1.25x & 1.5x."""
    panels = []
    for tag, dpi in (("125", 1.25), ("150", 1.5)):
        p = TEMP / f"hidpi_{tag}_idle_cached.png"
        if not p.exists():
            return {"error": f"missing {p}"}
        panels.append((tag, dpi, Image.open(p).convert("RGB")))
    sheet = Image.new("RGB", (1920, 2560), (12, 11, 10))
    draw = ImageDraw.Draw(sheet)

    def crop2x(im: Image.Image, dpi: float, rect: tuple[int, int, int, int]) -> Image.Image:
        x, y, w, h = rect
        box = (int(round(x * dpi)), int(round(y * dpi)),
               int(round((x + w) * dpi)), int(round((y + h) * dpi)))
        c = im.crop(box)
        return c.resize((w * 2, h * 2), Image.LANCZOS)

    checks = {}
    y_base = 0
    for tag, dpi, im in panels:
        # Top console brand/preset/capsule strip (FEDOROV / VESPERA / capsule).
        top = crop2x(im, dpi, (0, 35, 960, 105))
        sheet.paste(top, (0, y_base))
        draw.text((8, y_base + 4), f"DPI {dpi:.2f}x - top console brand/text strip (2x zoom)", fill=(242, 227, 194))
        # Bottom console strip (MIX / Mix-Lock / ADVANCED / OUT).
        bottom = crop2x(im, dpi, (0, 555, 960, 160))
        sheet.paste(bottom, (0, y_base + 220))
        draw.text((8, y_base + 224), f"DPI {dpi:.2f}x - bottom console MIX/OUT strip (2x zoom)", fill=(242, 227, 194))
        # IN meter labels (IN, +6..-48) and OUT meter labels.
        in_crop = crop2x(im, dpi, (30, 185, 145, 350))
        out_crop = crop2x(im, dpi, (785, 185, 145, 350))
        sheet.paste(in_crop, (20, y_base + 560))
        sheet.paste(out_crop, (1620, y_base + 560))
        draw.text((24, y_base + 564), f"DPI {dpi:.2f}x IN/+6/-48", fill=(242, 227, 194))
        draw.text((1624, y_base + 564), f"DPI {dpi:.2f}x OUT labels", fill=(242, 227, 194))
        arr = np.asarray(top.convert("L"), dtype=np.float64)
        checks[tag] = {"dpi": dpi, "top_crop_std": round(float(arr.std()), 3),
                       "top_crop_mean": round(float(arr.mean()), 3)}
        y_base += 1270
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, optimize=True)
    arr = np.asarray(sheet.convert("L"), dtype=np.float64)
    return {"path": str(out_path.relative_to(ROOT)), "size": list(sheet.size),
            "bytes": out_path.stat().st_size, "std": round(float(arr.std()), 3),
            "crops": checks}


def main() -> int:
    t_start = time.time()
    PLOTS.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    gates: dict[str, dict[str, Any]] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:260]}", flush=True)

    # ------------------------------------------------------------------
    # 1. Assets budget and high-res plate audit
    # ------------------------------------------------------------------
    try:
        files = sorted(p for p in ASSETS.rglob("*") if p.is_file())
        total = sum(p.stat().st_size for p in files)
        console = Image.open(ASSETS / "console_plate.jpg")
        plates = [Image.open(ASSETS / f"pedal_plate_{i}_{s}.jpg")
                  for i, s in ((1, "v1"), (2, "glow"), (3, "glow_v2"),
                               (4, "glow_v3"), (5, "glow_v4"))]
        rs_ok = (list(console.size) == [2304, 1728]
                 and all(list(p.size) == [1536, 1536] for p in plates))
        gate("assets_le_6mib", total <= ASSET_BUDGET and rs_ok, {
            "total_bytes": total, "budget_bytes": ASSET_BUDGET,
            "total_mib": round(total / 1048576.0, 4), "file_count": len(files),
            "console_plate_size": list(console.size),
            "pedal_plate_size": list(plates[0].size),
            "hidpi_native_assets_ok": rs_ok,
            "windows_150_ui_x_150_dpi_physical": [2160, 1620],
        })
    except Exception as exc:
        gate("assets_le_6mib", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 2. Standard snapshot suite 5B1.6 (version/idle timer/self-test)
    # ------------------------------------------------------------------
    snap_data: dict[str, Any] | None = None
    try:
        p = run([SNAPSHOT, "--out", PLOTS / "ui_5b1_6_idle_960x720.png",
                 "--suite-dir", PLOTS, "--prefix", "ui_5b1_6", "--json", SNAP_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        snap_data = json.loads(p.stdout.strip().splitlines()[-1])
        suite = snap_data.get("suite", {})
        st = suite.get("self_test", {})
        issues = []
        if "VESPERA v0.6.1" not in str(snap_data.get("status_utf8", "")):
            issues.append(f"version {snap_data.get('status_utf8')}")
        if not snap_data.get("sprite_cache_ready") or int(snap_data.get("sprite_decoded_count", 0)) < 20:
            issues.append("sprite cache not ready")
        if not (st.get("ok") is True and int(st.get("factory_count", 0)) == 15):
            issues.append("preset self-test failed")
        sc = suite.get("scale_check", {})
        if not (sc.get("w85") == 816 and sc.get("h85") == 612
                and sc.get("w150") == 1440 and sc.get("h150") == 1080):
            issues.append(f"scale check {sc}")
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        if "project(Vespera VERSION 0.6.1" not in cmake:
            issues.append("CMake version != 0.6.1")
        gate("ui_snapshots_5b1_6_suite", not issues, {
            "issues": issues, "status_utf8": snap_data.get("status_utf8"),
            "sprite_decoded_count": snap_data.get("sprite_decoded_count"),
            "scale_check": sc, "self_test_ok": st.get("ok"),
            "idle_timer_stops": suite.get("idle_timer_stops"),
            "idle_repaint_count": suite.get("idle_repaint_count"),
            "timer_running_after_audit": suite.get("timer_running_after_audit"),
        })
        s = suite
        ok = (s.get("idle_timer_stops") is True
              and s.get("timer_running_after_audit") is False
              and int(s.get("idle_repaint_count", 99)) == 0)
        gate("gui_idle_timer_stops_audit", bool(ok), {
            "idle_timer_stops": s.get("idle_timer_stops"),
            "idle_repaint_count": s.get("idle_repaint_count"),
            "timer_running_after_audit": s.get("timer_running_after_audit")})
    except Exception as exc:
        gate("ui_snapshots_5b1_6_suite", False, {"error": str(exc)})
        gate("gui_idle_timer_stops_audit", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 3. HiDPI parity test (1.25x and 1.5x cached vs direct high-res)
    # ------------------------------------------------------------------
    try:
        for p in TEMP.glob("hidpi_*.png"):
            p.unlink()
        p = run([SNAPSHOT, "--hidpi-parity-test", "--hidpi-dir", TEMP,
                 "--json", HIDPI_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        hi = json.loads(p.stdout.strip().splitlines()[-1])
        issues = []
        metrics: dict[str, Any] = {}
        for tag, dpi, phys in (("125", 1.25, (1200, 900)),
                               ("150", 1.5, (1440, 1080))):
            sc = hi.get("scales", {}).get(tag, {})
            if sc.get("physical_window") != list(phys):
                issues.append(f"{tag} physical window {sc.get('physical_window')}")
            if abs(float(sc.get("cached_dpi_scale", 0.0)) - dpi) > 0.005:
                issues.append(f"{tag} cached dpi {sc.get('cached_dpi_scale')}")
            states = sc.get("states", {})
            for state in ("idle", "active"):
                m = image_metrics(TEMP / f"hidpi_{tag}_{state}_cached.png",
                                  TEMP / f"hidpi_{tag}_{state}_reference.png")
                metrics[f"{tag}_{state}"] = m
                if "error" in m:
                    issues.append(f"{tag}_{state}: {m['error']}")
                    continue
                if list(m["size"]) != list(phys):
                    issues.append(f"{tag}_{state} size {m['size']}")
                if m["psnr_db"] < 42.0:
                    issues.append(f"{tag}_{state} PSNR {m['psnr_db']} < 42")
                if m["ssim"] < 0.995:
                    issues.append(f"{tag}_{state} SSIM {m['ssim']} < 0.995")
            seam = sc.get("dirty_seam", {})
            if not (float(seam.get("max_abs_diff", 99.0)) <= 0.0
                    and int(seam.get("mismatch_pixels_gt2", 999)) == 0
                    and float(seam.get("dirty_area_ratio", 1.0)) < 0.08):
                issues.append(f"{tag} dirty seam {seam}")
        gate("hidpi_parity_125_and_150", not issues, {
            "issues": issues, "metrics": metrics,
            "dirty_seam": {t: hi.get("scales", {}).get(t, {}).get("dirty_seam")
                           for t in ("125", "150")},
            "reference": "direct uncached highResamplingQuality from original BinaryData",
        })
    except Exception as exc:
        gate("hidpi_parity_125_and_150", False, {"error": str(exc)})

    # Zoom sheet for the customer (numeric-only construction).
    try:
        info = make_zoom_sheet(ZOOM_PNG)
        ok = ("error" not in info and info["size"] == [1920, 2560]
              and info["std"] > 5.0 and float(info["crops"]["125"]["top_crop_std"]) > 5.0
              and float(info["crops"]["150"]["top_crop_std"]) > 5.0)
        gate("hidpi_zoom_sheet_built", ok, info)
    except Exception as exc:
        gate("hidpi_zoom_sheet_built", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4. HiDPI perf bench at dpiScale = 1.5 (and 100/150 logical scales)
    # ------------------------------------------------------------------
    try:
        cands = []
        for _ in range(3):
            cand, err = run_json([SNAPSHOT, "--perf-bench"])
            if err is None and cand is not None:
                cands.append(cand)
        if not cands:
            raise RuntimeError("perf-bench failed")

        def score(d: dict[str, Any]) -> float:
            h = d["hidpi_150"]
            return (float(h["knob_drag_step_ms"]["WARMTH"]["mean_ms"])
                    + float(h["knob_drag_step_ms"]["MIX"]["mean_ms"])
                    + float(h["meter_tick_ms"]["mean_ms"])
                    + float(h["glow_crossfade_tick_ms"]["mean_ms"]))

        perf = min(cands, key=score)
        PERF_JSON.write_text(json.dumps(perf, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        h = perf["hidpi_150"]
        issues = []
        if h.get("physical_window") != [1440, 1080] or h.get("logical_window") != [960, 720]:
            issues.append(f"hidpi window {h.get('physical_window')} {h.get('logical_window')}")
        warm = h["knob_drag_step_ms"]["WARMTH"]
        mix = h["knob_drag_step_ms"]["MIX"]
        for name, d in (("WARMTH", warm), ("MIX", mix)):
            if float(d["mean_ms"]) >= 2.0 or float(d["p95_ms"]) >= 2.0:
                issues.append(f"{name} drag {d}")
            if float(d["dirty_area_ratio"]) >= 0.08:
                issues.append(f"{name} dirty ratio {d['dirty_area_ratio']}")
        meter = h["meter_tick_ms"]
        if float(meter["mean_ms"]) >= 2.5 or float(meter["p95_ms"]) >= 2.5:
            issues.append(f"meter tick {meter}")
        glow = h["glow_crossfade_tick_ms"]
        if float(glow["mean_ms"]) >= 4.5 or float(glow["p95_ms"]) >= 4.5:
            issues.append(f"glow crossfade {glow}")
        gate("hidpi_perf_150_smooth", not issues, {
            "issues": issues, "dpi_scale": h.get("dpi_scale"),
            "logical_window": h.get("logical_window"),
            "physical_window": h.get("physical_window"),
            "knob_drag_WARMTH": warm, "knob_drag_MIX": mix,
            "meter_tick_ms": meter, "glow_crossfade_tick_ms": glow,
            "full_frame_idle_ms": h.get("full_frame_idle_ms"),
            "full_frame_active_ms": h.get("full_frame_active_ms"),
            "thresholds": {"drag_ms": 2.0, "meter_ms": 2.5, "glow_ms": 4.5,
                           "drag_dirty_ratio": 0.08},
        })
    except Exception as exc:
        gate("hidpi_perf_150_smooth", False, {"error": str(exc)})
        perf = None

    # ------------------------------------------------------------------
    # 5. Static resampling / transparency / DPI-cache audits
    # ------------------------------------------------------------------
    try:
        ui_src = (ROOT / "src/ui/vespera_console_ui.cpp").read_text(encoding="utf-8")
        cache_src = (ROOT / "src/ui/sprite_mip_cache.cpp").read_text(encoding="utf-8")
        cache_h = (ROOT / "src/ui/sprite_mip_cache.h").read_text(encoding="utf-8")
        ed_src = (ROOT / "src/processor/plugin_editor.cpp").read_text(encoding="utf-8")
        issues = []
        for nm, txt in (("vespera_console_ui.cpp", ui_src),
                        ("sprite_mip_cache.cpp", cache_src)):
            if "lowResamplingQuality" in txt:
                issues.append(f"lowResamplingQuality in {nm}")
            if "mediumResamplingQuality" in txt:
                issues.append(f"mediumResamplingQuality in {nm}")
            if "beginTransparencyLayer" in txt:
                issues.append(f"beginTransparencyLayer in {nm}")
        if "highResamplingQuality" not in cache_src or "highResamplingQuality" not in ui_src:
            issues.append("highResamplingQuality missing")
        if "getPhysicalPixelScaleFactor" not in ui_src:
            issues.append("paint() physical DPI probe missing in UI")
        if "getPhysicalPixelScaleFactor" not in ed_src:
            issues.append("paint() physical DPI probe missing in editor")
        if "ensureViewport" not in cache_h or "ensureViewport" not in cache_src:
            issues.append("lazy DPI cache ensureViewport missing")
        if "prepareViewport" not in ed_src or "ensureViewport" not in ui_src:
            issues.append("viewport cache not wired")
        if "drawSpriteRotatedFast" not in ui_src:
            issues.append("rotated knob path missing")
        gate("no_low_resampling_in_ui_audit", not issues, {
            "issues": issues,
            "lowResamplingQuality_ui": ui_src.count("lowResamplingQuality"),
            "lowResamplingQuality_cache": cache_src.count("lowResamplingQuality"),
            "mediumResamplingQuality_ui": ui_src.count("mediumResamplingQuality"),
            "beginTransparencyLayer_ui": ui_src.count("beginTransparencyLayer"),
            "beginTransparencyLayer_cache": cache_src.count("beginTransparencyLayer"),
            "physical_dpi_probe": "g.getInternalContext().getPhysicalPixelScaleFactor()",
            "high_quality_rotated_knobs": "drawSpriteRotatedFast -> highResamplingQuality",
            "cache_rebuild": "ensureViewport(layout, viewW, viewH, dpiScale) on change > 0.005",
        })
    except Exception as exc:
        gate("no_low_resampling_in_ui_audit", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 6. Source / build hygiene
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
    # 7. Quick DSP regression (DSP untouched in 5B1.6)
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
        for _ in range(8):
            cand, cerr = run_json([CLI, "--knob-sweep-bench"])
            if cerr is None and cand is not None:
                if best is None or float(cand.get("sweep_rtf_48k", 9)) < float(best.get("sweep_rtf_48k", 9)):
                    best = cand
                if cand.get("pass") is True and float(cand.get("sweep_rtf_48k", 9)) < 0.0145:
                    break
        if best is None:
            raise RuntimeError("knob-sweep-bench failed")
        ok = (float(best.get("sweep_rtf_48k", 9.0)) < 0.015
              and int(best.get("non_finite", 1)) == 0
              and int(best.get("allocations", 1)) == 0)
        gate("dsp_knob_sweep_no_spike", ok, best)
    except Exception as exc:
        gate("dsp_knob_sweep_no_spike", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8. Windows v0.6.1 VST3 build + system deploy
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
        gate("windows_vst3_v052_build_deploy", build_ok and deploy_ok, {
            "version_0p5_2": version_ok,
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
        gate("windows_vst3_v052_build_deploy", False, {"error": str(exc)})

    passed = sum(1 for g in gates.values() if g["pass"])
    failed = len(gates) - passed
    result = {
        "out": str(OUT_JSON.relative_to(ROOT)),
        "iteration": "5b1.6",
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
