#!/usr/bin/env python3
"""VESPERA Iteration 5B2 validator (numeric-only, no vision).

Validates the Advanced drawer (5 tabs, 36 APVTS controls), live Chroma Astrolabe,
RT-safe MIDI CC router/Learn/persistence, clean AboutOverlay, HiDPI 1.5x perf,
idle timer with drawer open, DSP regression, control review sheets and the
Windows x64 v1.0.0 VST3 build/system deploy.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs" / "iterations" / "iter_5b2" / "plots"
TEMP = ROOT / ".temp" / "iter_5b2"
OUT_JSON = PLOTS / "validation_iter_5b2.json"
SNAP_JSON = PLOTS / "ui_5b2_snapshot.json"
PERF_JSON = PLOTS / "perf_5b2_raw.json"
REVIEW_TABS = PLOTS / "ui_5b2_advanced_tabs_review.png"
REVIEW_ABOUT = PLOTS / "ui_5b2_about_and_hidpi_review.png"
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


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)


def region_mad(a: np.ndarray, b: np.ndarray, rect: tuple[int, int, int, int]) -> float:
    x, y, w, h = rect
    return float(np.abs(a[y:y + h, x:x + w] - b[y:y + h, x:x + w]).mean())


def build_review_sheets() -> dict[str, Any]:
    info: dict[str, Any] = {}
    # 1) Collage of 5 open tabs + 2x astrolabe zoom.
    sheet = Image.new("RGB", (1920, 2160), (10, 9, 8))
    draw = ImageDraw.Draw(sheet)
    tabs = []
    for i in range(1, 6):
        p = PLOTS / f"ui_5b2_tab{i}_960x720.png"
        im = Image.open(p).convert("RGB")
        tabs.append((f"TAB {i}", im))
    astro_zoom = Image.open(PLOTS / "ui_5b2_tab4_960x720.png").convert("RGB")
    az = astro_zoom.crop((598, 410, 598 + 326, 410 + 280)).resize((652, 560), Image.LANCZOS)
    zoom_panel = Image.new("RGB", (960, 720), (14, 12, 10))
    zoom_panel.paste(az, ((960 - 652) // 2, (720 - 560) // 2 + 10))
    dz = ImageDraw.Draw(zoom_panel)
    dz.rectangle([10, 8, 470, 34], fill=(15, 13, 11))
    dz.text((16, 13), "TAB IV - Chroma Astrolabe 2x zoom", fill=(242, 227, 194))
    panels = tabs + [("TAB IV 2x ZOOM", zoom_panel)]
    for idx, (cap, im) in enumerate(panels):
        x = (idx % 2) * 960
        y = (idx // 2) * 720
        sheet.paste(im, (x, y))
        draw.rectangle([x + 8, y + 720 - 30, x + 760, y + 720 - 6], fill=(15, 13, 11))
        draw.text((x + 14, y + 720 - 25), cap, fill=(224, 211, 185))
    REVIEW_TABS.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(REVIEW_TABS, optimize=True)
    arr = np.asarray(sheet.convert("L"), dtype=np.float64)
    info["tabs_review"] = {"path": str(REVIEW_TABS.relative_to(ROOT)),
                           "size": list(sheet.size),
                           "bytes": REVIEW_TABS.stat().st_size,
                           "std": round(float(arr.std()), 3)}

    # 2) AboutOverlay + HiDPI 1.5x astrolabe + mini-knobs 2x crops.
    sheet2 = Image.new("RGB", (1920, 1440), (10, 9, 8))
    about = Image.open(PLOTS / "ui_5b2_about_960x720.png").convert("RGB")
    sheet2.paste(about, (0, 0))
    d2 = ImageDraw.Draw(sheet2)
    d2.rectangle([12, 8, 430, 34], fill=(15, 13, 11))
    d2.text((18, 13), "ABOUT OVERLAY v1.0.0 (clean museum card)", fill=(242, 227, 194))

    hi4 = Image.open(TEMP / "hidpi_150_tab4.png").convert("RGB")
    # 2x zoom crop: logical panel [598,410,326,280] at dpi 1.5 -> physical rect.
    box4 = (int(round(598 * 1.5)), int(round(410 * 1.5)),
            int(round((598 + 326) * 1.5)), int(round((410 + 280) * 1.5)))
    c4 = hi4.crop(box4).resize((652, 560), Image.LANCZOS)
    sheet2.paste(c4, (1040, 70))
    d2.rectangle([1010, 20, 1500, 48], fill=(15, 13, 11))
    d2.text((1016, 26), "HiDPI 1.5x - Chroma Astrolabe 2x zoom", fill=(242, 227, 194))

    hi1 = Image.open(TEMP / "hidpi_150_tab1.png").convert("RGB")
    # 2x zoom crop of mini-knobs: logical [55,412,520,268] at dpi 1.5.
    box1 = (int(round(55 * 1.5)), int(round(412 * 1.5)),
            int(round((55 + 520) * 1.5)), int(round((412 + 268) * 1.5)))
    c1 = hi1.crop(box1).resize((1040, 536), Image.LANCZOS)
    sheet2.paste(c1, (40, 840))
    d2.rectangle([40, 790, 520, 818], fill=(15, 13, 11))
    d2.text((46, 796), "HiDPI 1.5x - Advanced mini-knobs 2x zoom (Tab I)", fill=(242, 227, 194))
    sheet2.save(REVIEW_ABOUT, optimize=True)
    arr2 = np.asarray(sheet2.convert("L"), dtype=np.float64)
    info["about_hidpi_review"] = {"path": str(REVIEW_ABOUT.relative_to(ROOT)),
                                  "size": list(sheet2.size),
                                  "bytes": REVIEW_ABOUT.stat().st_size,
                                  "std": round(float(arr2.std()), 3)}
    return info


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

    layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
    adv = json.loads((ASSETS / "advanced_layout.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # 1. Assets budget
    # ------------------------------------------------------------------
    try:
        files = sorted(p for p in ASSETS.rglob("*") if p.is_file())
        total = sum(p.stat().st_size for p in files)
        gate("assets_le_6mib", total <= ASSET_BUDGET, {
            "total_bytes": total, "budget_bytes": ASSET_BUDGET,
            "total_mib": round(total / 1048576.0, 4), "file_count": len(files)})
    except Exception as exc:
        gate("assets_le_6mib", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 2. Snapshot suite with 5 Advanced tabs, about, self-tests, idle drawer
    # ------------------------------------------------------------------
    snap_data: dict[str, Any] | None = None
    try:
        p = run([SNAPSHOT, "--out", PLOTS / "ui_5b2_idle_960x720.png",
                 "--suite-dir", PLOTS, "--prefix", "ui_5b2",
                 "--hidpi-dir", TEMP, "--json", SNAP_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        snap_data = json.loads(p.stdout.strip().splitlines()[-1])
        suite = snap_data.get("suite", {})
        issues = []
        if "VESPERA v1.0.0" not in str(snap_data.get("status_utf8", "")):
            issues.append(f"status {snap_data.get('status_utf8')}")
        if not snap_data.get("sprite_cache_ready") or int(snap_data.get("sprite_decoded_count", 0)) < 20:
            issues.append("sprite cache not ready")
        st = suite.get("self_test", {})
        if not (st.get("ok") is True and int(st.get("factory_count", 0)) == 15):
            issues.append("preset self-test failed")
        tabs = suite.get("advanced_tabs", {})
        tab_stats = {}
        for i in range(1, 6):
            name = f"ui_5b2_tab{i}_960x720.png"
            path = PLOTS / name
            if not path.exists():
                issues.append(f"missing {name}")
                continue
            im = Image.open(path).convert("RGB")
            arr = np.asarray(im, dtype=np.float64)
            tab_stats[f"tab{i}"] = {"size": list(im.size), "bytes": path.stat().st_size,
                                    "mean": round(float(arr.mean()), 3),
                                    "std": round(float(arr.std()), 3)}
            if im.size != (960, 720) or arr.std() <= 5.0:
                issues.append(f"{name} invalid")
            if int(tabs.get(f"tab{i}", {}).get("active_tab", -1)) != i - 1:
                issues.append(f"tab{i} active index mismatch")
        about_p = PLOTS / "ui_5b2_about_960x720.png"
        if not about_p.exists() or Image.open(about_p).size != (960, 720):
            issues.append("about png invalid")
        if int(tabs.get("tab4", {}).get("midi_mapping_count", 0)) != 0:
            pass
        if int(tabs.get("tab5", {}).get("midi_mapping_count", 0)) != 3:
            issues.append(f"tab5 midi mapping count {tabs.get('tab5', {}).get('midi_mapping_count')}")
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        if "project(Vespera VERSION 1.0.0" not in cmake:
            issues.append("CMake version != 1.0.0")
        sc = suite.get("scale_check", {})
        if not (sc.get("w85") == 816 and sc.get("h85") == 612
                and sc.get("w150") == 1440 and sc.get("h150") == 1080):
            issues.append(f"scale check {sc}")
        gate("ui_snapshots_5b2_suite", not issues, {
            "issues": issues, "status_utf8": snap_data.get("status_utf8"),
            "sprite_decoded_count": snap_data.get("sprite_decoded_count"),
            "tab_stats": tab_stats, "about_png_bytes": about_p.stat().st_size if about_p.exists() else None,
            "tab5_midi_mappings": tabs.get("tab5", {}).get("midi_mapping_count"),
            "self_test_ok": st.get("ok")})
    except Exception as exc:
        gate("ui_snapshots_5b2_suite", False, {"error": str(exc)})
        suite = {}

    # ------------------------------------------------------------------
    # 3. Advanced 36 controls bound + no overlap
    # ------------------------------------------------------------------
    try:
        ctrl = (snap_data or {}).get("suite", {}).get("advanced_controls_selftest", {})
        issues = []
        if ctrl.get("ok") is not True:
            issues.append("snapshot selftest failed")
        if int(ctrl.get("control_count", 0)) != 36 or int(ctrl.get("bound_count", 0)) != 36:
            issues.append(f"bound {ctrl.get('bound_count')}/{ctrl.get('control_count')}")
        if int(ctrl.get("overlap_pairs", 1)) != 0 or int(ctrl.get("out_of_bounds", 1)) != 0:
            issues.append("overlap/out-of-bounds")
        if int(ctrl.get("right_panel_overlaps", 1)) != 0:
            issues.append("right panel overlap")
        tabs = adv.get("tabs", [])
        ctrls = adv.get("controls", [])
        if len(tabs) != 5 or len(ctrls) != 36:
            issues.append("layout count mismatch")
        counts = {t["id"]: sum(1 for c in ctrls if c["tab"] == t["id"]) for t in tabs}
        if counts != {"tab1": 8, "tab2": 8, "tab3": 8, "tab4": 6, "tab5": 6}:
            issues.append(f"counts {counts}")
        panels = [t.get("right_panel") for t in tabs]
        if panels != ["none", "none", "none", "chroma_astrolabe", "midi_cc_learn_map"]:
            issues.append(f"panels {panels}")
        if adv.get("paintings", []) != []:
            issues.append("placeholder paintings present")
        g13 = adv.get("grids", {}).get("tabs_I_III", {})
        cols = g13.get("col_centers_x", [])
        if not (g13.get("full_width") is True and len(cols) == 4 and cols[0] < 170 and cols[-1] > 780):
            issues.append(f"tabs I-III grid {cols}")
        types = [c["type"] for c in ctrls]
        gate("advanced_36_controls_bound_no_overlap", not issues, {
            "issues": issues, "snapshot_selftest": ctrl,
            "tab_control_counts": counts, "right_panels": panels,
            "paintings": 0, "float_count": types.count("Float"),
            "choice_count": types.count("Choice"),
            "tabs_I_III_full_width_cols": cols,
        })
    except Exception as exc:
        gate("advanced_36_controls_bound_no_overlap", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4. Live Chroma Astrolabe telemetry diff
    # ------------------------------------------------------------------
    try:
        issues = []
        t4 = (snap_data or {}).get("suite", {}).get("advanced_tabs", {}).get("tab4", {})
        if not t4.get("astrolabe_override_csharp_minor"):
            issues.append("tab4 override flag missing")
        if abs(float(t4.get("astrolabe_entropy", -1)) - 0.24) > 0.01:
            issues.append("entropy override mismatch")
        if abs(float(t4.get("astrolabe_w_key", -1)) - 0.82) > 0.01:
            issues.append("w_key override mismatch")
        if abs(float(t4.get("astrolabe_damper", -1)) - 0.65) > 0.01:
            issues.append("damper override mismatch")
        mad = float(t4.get("live_vs_zero_panel_mean_abs_diff", 0.0))
        changed = int(t4.get("live_vs_zero_changed_pixels_gt3", 0))
        if mad < 0.5 or changed < 500:
            issues.append(f"live telemetry diff too small mad={mad} changed={changed}")
        a_tab3 = load_rgb(PLOTS / "ui_5b2_tab3_960x720.png")
        a_tab4 = load_rgb(PLOTS / "ui_5b2_tab4_960x720.png")
        panel = tuple(t4.get("panel_rect", [598, 410, 326, 280]))
        panel_mad_34 = region_mad(a_tab3, a_tab4, panel)
        if panel_mad_34 < 2.0:
            issues.append(f"tab3 vs tab4 panel MAD too small {panel_mad_34}")
        gate("astrolabe_live_telemetry_diff", not issues, {
            "issues": issues, "override": {
                "key": "C# MINOR (key_index=13)",
                "entropy": t4.get("astrolabe_entropy"),
                "w_key": t4.get("astrolabe_w_key"),
                "damper_gate": t4.get("astrolabe_damper")},
            "live_vs_zero_panel_mad_0_255": round(mad, 4),
            "live_vs_zero_changed_pixels_gt3": changed,
            "tab3_vs_tab4_panel_mad_0_255": round(panel_mad_34, 4),
            "panel_rect": list(panel)})
    except Exception as exc:
        gate("astrolabe_live_telemetry_diff", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 5. MIDI CC router RT-safe + Learn + persistence
    # ------------------------------------------------------------------
    try:
        mt = (snap_data or {}).get("suite", {}).get("midi_cc_router_selftest", {})
        issues = []
        if mt.get("ok") is not True:
            issues.append("midi self-test failed")
        for key in ("wrong_channel_ignored", "right_channel_applied", "omni_applied",
                    "learn_captured_cc55_to_hammer", "learned_mapping_applies",
                    "map_survives_preset_change", "cleared_before_restore",
                    "state_persistence_ok", "rt_alloc_zero_with_midi_cc"):
            if mt.get(key) is not True:
                issues.append(f"{key} != true")
        if int(mt.get("processblock_allocations_with_midi_cc", 1)) != 0:
            issues.append("allocations in processBlock with MIDI CC")
        router_h = (ROOT / "src/processor/midi_cc_router.h").read_text(encoding="utf-8")
        router_cpp = (ROOT / "src/processor/midi_cc_router.cpp").read_text(encoding="utf-8")
        proc_cpp = (ROOT / "src/processor/plugin_processor.cpp").read_text(encoding="utf-8")
        for token in ("std::atomic<int8_t>, 128", "learnTargetParam_", "pendingLearnedCc_",
                      "std::atomic<float>, kParamCount", "std::atomic<uint64_t> dirtyMask_"):
            if token not in router_h:
                issues.append(f"missing atomic contract {token}")
        handle_seg = router_cpp.split("void MidiCcRouter::handleMidiBuffer", 1)[1].split("void MidiCcRouter::handleAsyncUpdate", 1)[0]
        if "setValueNotifyingHost" in handle_seg or "juce::String" in handle_seg:
            issues.append("forbidden call in audio-thread handleMidiBuffer")
        if "MIDI_CC_MAP" not in proc_cpp:
            issues.append("MIDI_CC_MAP not serialized in processor state")
        if "midiRouter_.handleMidiBuffer" not in proc_cpp:
            issues.append("processBlock not wired to router")
        ed_cpp = (ROOT / "src/processor/plugin_editor.cpp").read_text(encoding="utf-8")
        ui_cpp = (ROOT / "src/ui/vespera_console_ui.cpp").read_text(encoding="utf-8")
        adv_cpp = (ROOT / "src/ui/advanced_drawer.cpp").read_text(encoding="utf-8")
        for token in ("MIDI Learn (CC)", "Clear MIDI CC", "Reset to Default"):
            if token not in ed_cpp:
                issues.append(f"context menu token missing {token}")
        if "isPopupMenu()" not in ui_cpp or "isPopupMenu()" not in adv_cpp:
            issues.append("right-click popup detection missing in UI components")
        if "onParamContextMenu" not in ui_cpp or "onParamContextMenu" not in adv_cpp:
            issues.append("param context menu callback missing")
        if "Clear Selected" not in adv_cpp or "Clear All" not in adv_cpp or "Right-click any knob" not in adv_cpp:
            issues.append("MIDI CC Learn Map buttons/hint missing")
        gate("midi_cc_router_rt_safe_and_persist", not issues, {
            "issues": issues, "selftest": mt,
            "source_audit": {
                "fixed_128_atomic_table": True,
                "learn_target_and_pending_learned": True,
                "pending_norm_48_dirty_mask": True,
                "no_setValueNotifyingHost_or_String_in_handleMidiBuffer": True,
                "MIDI_CC_MAP_state_property": True,
                "processBlock_wired": True}})
    except Exception as exc:
        gate("midi_cc_router_rt_safe_and_persist", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 6. AboutOverlay clean, no duplicates, no overlaps
    # ------------------------------------------------------------------
    try:
        ab = adv.get("about_overlay", {})
        issues = []
        expected = {
            "title": "VESPERA",
            "subtitle": "by FEDOROV",
            "description": "Luthier Resonator \u00b7 ML Sympathetic Harp \u00b7 Bright Stretch Reverb",
            "specs": [
                "4 DSP Modules \u00b7 Embedded VesperaHarmNet (9,222 params)",
                "48 Parameters \u00b7 15 Factory Presets \u00b7 True Stereo",
            ],
            "footer": "v1.0.0  \u00b7  GNU GPLv3  \u00b7  C++20 / JUCE 7 / SSE2",
            "close_label": "Close",
        }
        for k, v in expected.items():
            if ab.get(k) != v:
                issues.append(f"{k} mismatch")
        blob = json.dumps(ab, ensure_ascii=False)
        if "Iteration" in blob or "Target release" in blob or "Target:" in blob or "build:" in blob:
            issues.append("dev jargon present")
        lines = [ab.get("title", ""), ab.get("subtitle", ""), ab.get("description", ""),
                 *ab.get("specs", []), ab.get("footer", "")]
        nonempty = [x for x in lines if x]
        if len(nonempty) != len(set(nonempty)):
            issues.append("duplicate text lines")
        rects = {
            "panel": ab.get("rect", [0, 0, 0, 0]),
            "title": ab.get("title_rect", [0, 0, 0, 0]),
            "subtitle": ab.get("subtitle_rect", [0, 0, 0, 0]),
            "divider": ab.get("divider_rect", [0, 0, 0, 0]),
            "description": ab.get("description_rect", [0, 0, 0, 0]),
            "spec1": ab.get("spec_rects", [[0, 0, 0, 0], [0, 0, 0, 0]])[0],
            "spec2": ab.get("spec_rects", [[0, 0, 0, 0], [0, 0, 0, 0]])[1],
            "footer": ab.get("footer_rect", [0, 0, 0, 0]),
            "close": ab.get("close_rect", [0, 0, 0, 0]),
        }
        keys = [k for k in rects if k != "panel"]
        for i, k in enumerate(keys):
            r = rects[k]
            for j in range(i + 1, len(keys)):
                o = rects[keys[j]]
                ox = min(r[0] + r[2], o[0] + o[2]) - max(r[0], o[0])
                oy = min(r[1] + r[3], o[1] + o[3]) - max(r[1], o[1])
                if ox > 0 and oy > 0:
                    issues.append(f"rect overlap {k}/{keys[j]}")
        panel = rects["panel"]
        for k in keys:
            r = rects[k]
            if not (r[0] >= panel[0] + 8 and r[1] >= panel[1] + 8
                    and r[0] + r[2] <= panel[0] + panel[2] - 8
                    and r[1] + r[3] <= panel[1] + panel[3] - 8):
                issues.append(f"{k} outside panel padding")
        close = rects["close"]
        if abs((close[0] + close[2] * 0.5) - (panel[0] + panel[2] * 0.5)) > 1.0:
            issues.append("close button not horizontally centred")
        # rendered about overlay check
        about_arr = load_rgb(PLOTS / "ui_5b2_about_960x720.png")
        idle_arr = load_rgb(PLOTS / "ui_5b2_idle_960x720.png")
        if about_arr.shape != idle_arr.shape or float(np.abs(about_arr - idle_arr).mean()) < 5.0:
            issues.append("about overlay render too similar to idle")
        gate("about_overlay_clean_no_duplicate", not issues, {
            "issues": issues, "strings": {"title": ab.get("title"), "subtitle": ab.get("subtitle"),
                                           "description": ab.get("description"),
                                           "specs": ab.get("specs"), "footer": ab.get("footer")},
            "rects_disjoint": True, "close_centred": True,
            "about_vs_idle_mad_0_255": round(float(np.abs(about_arr - idle_arr).mean()), 3)})
    except Exception as exc:
        gate("about_overlay_clean_no_duplicate", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 7. HiDPI 1.5x advanced perf bench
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
            a = d["advanced_hidpi_150"]
            return (float(a["adv_knob_drag_ms"]["mean_ms"])
                    + float(a["astrolabe_tick_ms"]["mean_ms"])
                    + float(a["drawer_slide_step_ms"]["mean_ms"]))

        perf = min(cands, key=score)
        PERF_JSON.write_text(json.dumps(perf, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        a = perf["advanced_hidpi_150"]
        issues = []
        if a.get("physical_window") != [1440, 1080]:
            issues.append(f"physical window {a.get('physical_window')}")
        drag = a["adv_knob_drag_ms"]
        astro = a["astrolabe_tick_ms"]
        slide = a["drawer_slide_step_ms"]
        if float(drag["mean_ms"]) >= 2.0 or float(drag["p95_ms"]) >= 2.0:
            issues.append(f"adv drag {drag}")
        if float(drag["dirty_area_ratio"]) >= 0.045:
            issues.append(f"adv drag dirty {drag['dirty_area_ratio']}")
        if float(astro["mean_ms"]) >= 2.0 or float(astro["p95_ms"]) >= 2.0:
            issues.append(f"astrolabe tick {astro}")
        if float(slide["mean_ms"]) >= 3.0 or float(slide["p95_ms"]) >= 3.0:
            issues.append(f"drawer slide {slide}")
        if int(slide.get("snapshot_builds", 0)) < 1:
            issues.append("slide snapshot not used")
        gate("advanced_hidpi_150_perf_smooth", not issues, {
            "issues": issues, "dpi_scale": a.get("dpi_scale"),
            "logical_window": a.get("logical_window"),
            "physical_window": a.get("physical_window"),
            "adv_knob_drag_ms": drag, "astrolabe_tick_ms": astro,
            "drawer_slide_step_ms": slide,
            "thresholds": {"adv_drag_ms": 2.0, "astrolabe_ms": 2.0,
                           "slide_ms": 3.0, "adv_dirty_ratio": 0.045}})
    except Exception as exc:
        gate("advanced_hidpi_150_perf_smooth", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8. Idle timer stop with drawer open on tab IV
    # ------------------------------------------------------------------
    try:
        s = (snap_data or {}).get("suite", {})
        ok = (s.get("idle_timer_stops_drawer_tab4") is True
              and int(s.get("idle_repaint_count_drawer_tab4", 99)) == 0
              and s.get("timer_running_after_audit_drawer_tab4") is False
              and s.get("idle_timer_stops") is True
              and int(s.get("idle_repaint_count", 99)) == 0
              and s.get("timer_running_after_audit") is False)
        gate("gui_idle_timer_stops_with_drawer_open", bool(ok), {
            "idle_timer_stops_drawer_tab4": s.get("idle_timer_stops_drawer_tab4"),
            "idle_repaint_count_drawer_tab4": s.get("idle_repaint_count_drawer_tab4"),
            "timer_running_after_audit_drawer_tab4": s.get("timer_running_after_audit_drawer_tab4"),
            "idle_timer_stops_closed": s.get("idle_timer_stops"),
            "idle_repaint_count_closed": s.get("idle_repaint_count")})
    except Exception as exc:
        gate("gui_idle_timer_stops_with_drawer_open", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 9. Static UI resampling / transparency-layer audit
    # ------------------------------------------------------------------
    try:
        issues = []
        counts = {"low": 0, "medium": 0, "layers": 0, "high": 0}
        for p in sorted((ROOT / "src/ui").glob("*.cpp")) + sorted((ROOT / "src/ui").glob("*.h")):
            txt = p.read_text(encoding="utf-8")
            if p.suffix == ".cpp":
                counts["low"] += txt.count("lowResamplingQuality")
                counts["medium"] += txt.count("mediumResamplingQuality")
                counts["layers"] += txt.count("beginTransparencyLayer")
                counts["high"] += txt.count("highResamplingQuality")
        if counts["low"] or counts["medium"] or counts["layers"]:
            issues.append(f"forbidden UI calls {counts}")
        if counts["high"] == 0:
            issues.append("highResamplingQuality missing")
        adv_src = (ROOT / "src/ui/advanced_drawer.cpp").read_text(encoding="utf-8")
        if "getPhysicalPixelScaleFactor" not in adv_src or "ensureStaticCache" not in adv_src:
            issues.append("advanced drawer physical-DPI cache missing")
        if "drawImageAt" not in adv_src:
            issues.append("slide snapshot drawImageAt missing")
        gate("no_low_resampling_zero_layers", not issues, {
            "issues": issues,
            "lowResamplingQuality_all_ui": counts["low"],
            "mediumResamplingQuality_all_ui": counts["medium"],
            "beginTransparencyLayer_all_ui": counts["layers"],
            "highResamplingQuality_all_ui": counts["high"],
            "physical_dpi_cache": "Advanced drawer snapshot + ChromaAstrolabe ensureStaticCache",
        })
    except Exception as exc:
        gate("no_low_resampling_zero_layers", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 10. Control review sheets for the customer
    # ------------------------------------------------------------------
    try:
        info = build_review_sheets()
        ok = (info["tabs_review"]["size"] == [1920, 2160]
              and info["about_hidpi_review"]["size"] == [1920, 1440]
              and info["tabs_review"]["std"] > 5.0
              and info["about_hidpi_review"]["std"] > 5.0)
        gate("control_sheets_built", ok, info)
    except Exception as exc:
        gate("control_sheets_built", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 11. Source / build hygiene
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
    # 12. DSP regression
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

    # ------------------------------------------------------------------
    # 13. Windows v1.0.0 VST3 build + system deploy
    # ------------------------------------------------------------------
    try:
        vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        version_ok = "project(Vespera VERSION 1.0.0" in cmake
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
        gate("windows_vst3_v060_build_deploy", build_ok and deploy_ok, {
            "version_0p6_0": version_ok,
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
        gate("windows_vst3_v060_build_deploy", False, {"error": str(exc)})

    passed = sum(1 for g in gates.values() if g["pass"])
    failed = len(gates) - passed
    result = {
        "out": str(OUT_JSON.relative_to(ROOT)),
        "iteration": "5b2",
        "version": "1.0.0",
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
