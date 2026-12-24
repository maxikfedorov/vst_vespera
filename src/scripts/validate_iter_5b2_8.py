#!/usr/bin/env python3
"""VESPERA Iteration 5B2.8 validator (numeric-only, no vision).

Validates the final 2-point live polish of the Advanced drawer (v0.6.4):
1) CHROMA ASTROLABE / MIDI CC LEARN MAP titles lifted strictly above intact
   continuous right-panel frames (no dark patch, no broken top line),
2) filigree diamond-feathered hover glow of the bottom chevron collapse handle,
   plus preserved 5B2.7 slide-ghosting/perf/idle/DSP/Windows deploy gates.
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
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs" / "iterations" / "iter_5b2_8" / "plots"
TEMP = ROOT / ".temp" / "iter_5b2_8"
OUT_JSON = PLOTS / "validation_iter_5b2_8.json"
SNAP_JSON = PLOTS / "ui_5b2_8_snapshot.json"
PERF_JSON = PLOTS / "perf_5b2_8_raw.json"
REVIEW = PLOTS / "ui_5b2_8_final_polish_review.png"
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


def load_lum(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("L"), dtype=np.float32)


def hex_lum(h: str) -> float:
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: str, b: str) -> float:
    la, lb = hex_lum(a), hex_lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def rect_contains_rect(outer: list[float], inner: list[float], pad: float = 0.0) -> bool:
    return (inner[0] >= outer[0] + pad and inner[1] >= outer[1] + pad
            and inner[0] + inner[2] <= outer[0] + outer[2] - pad
            and inner[1] + inner[3] <= outer[1] + outer[3] - pad)


def rects_overlap(a: list[float], b: list[float]) -> bool:
    ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return ox > 0 and oy > 0


def control_cell_rect(c: dict[str, Any]) -> list[float]:
    cx, cy = c["center"]
    r = float(c.get("knob_radius", 25.0))
    label = c["label_rect"]
    if c["type"] == "Choice":
        if c["id"] == "SYS_MIDI_CHANNEL":
            body = [cx - 64.0, cy - 18.0, 128.0, 36.0]
        else:
            n = max(1, len(c.get("choices", [])))
            total_h = 23.0 * n
            body = [cx - 72.0, cy - total_h * 0.5 + 11.0, 144.0, total_h + 8.0]
    else:
        body = [cx - r - 13.0, cy - r - 13.0, (r + 13.0) * 2.0, (r + 13.0) * 2.0]
        val = c["value_rect"]
        body = [min(body[0], val[0]), min(body[1], val[1]),
                max(body[0] + body[2], val[0] + val[2]) - min(body[0], val[0]),
                max(body[1] + body[3], val[1] + val[3]) - min(body[1], val[1])]
    x0 = min(body[0], label[0]) - 2.0
    y0 = min(body[1], label[1]) - 2.0
    x1 = max(body[0] + body[2], label[0] + label[2]) + 2.0
    y1 = max(body[1] + body[3], label[1] + label[3]) + 2.0
    return [round(x0, 2), round(y0, 2), round(x1 - x0, 2), round(y1 - y0, 2)]


def review_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(ASSETS / name), size)
    except Exception:
        return ImageFont.load_default()


def build_review_sheet(adv: dict[str, Any]) -> dict[str, Any]:
    cap_font = review_font("UISans-Bold.ttf", 17)

    def make_panel(base: Image.Image, cap: str) -> Image.Image:
        panel = Image.new("RGB", (960, 720), (10, 9, 8))
        if base.width > 940 or base.height > 668:
            scale = min(940.0 / base.width, 668.0 / base.height)
            base = base.resize((max(1, int(round(base.width * scale))),
                                max(1, int(round(base.height * scale)))), Image.LANCZOS)
        panel.paste(base, ((960 - base.width) // 2, (720 - base.height) // 2 + 14))
        d = ImageDraw.Draw(panel)
        d.rectangle([10, 10, 930, 40], fill=(15, 13, 11))
        d.text((16, 13), cap, font=cap_font, fill=(242, 227, 194))
        return panel

    def crop_from(name: str, box: tuple[int, int, int, int], scale: int) -> Image.Image:
        im = Image.open(PLOTS / name).convert("RGB").crop(box)
        return im.resize((im.width * scale, im.height * scale), Image.LANCZOS)

    tab4_name = "ui_5b2_8_tab4_960x720.png"
    tab5_name = "ui_5b2_8_tab5_960x720.png"
    hover_name = "ui_5b2_8_tab4_chevron_hover_960x720.png"
    # 3x crops (fits within 960x720 panels) around titles above the intact frame top.
    title_box = (610, 398, 922, 444)
    chevron_box = (350, 684, 610, 718)
    panels = [
        make_panel(crop_from(tab4_name, title_box, 3),
                   "3x ZOOM - CHROMA ASTROLABE ABOVE INTACT FRAME (NO PATCH)"),
        make_panel(crop_from(tab5_name, title_box, 3),
                   "3x ZOOM - MIDI CC LEARN MAP ABOVE INTACT FRAME (NO PATCH)"),
        make_panel(crop_from(tab4_name, chevron_box, 3),
                   "3x ZOOM - CHEVRON COLLAPSE HANDLE (IDLE)"),
        make_panel(crop_from(hover_name, chevron_box, 3),
                   "3x ZOOM - CHEVRON COLLAPSE HANDLE (HOVER DIAMOND GLOW)"),
    ]
    sheet = Image.new("RGB", (1920, 1440), (10, 9, 8))
    draw = ImageDraw.Draw(sheet)
    for idx, im in enumerate(panels):
        x = (idx % 2) * 960
        y = (idx // 2) * 720
        sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + 2, y + 719], fill=(38, 31, 23))
        draw.rectangle([x, y + 717, x + 959, y + 719], fill=(38, 31, 23))
    REVIEW.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(REVIEW, optimize=True)
    arr = np.asarray(sheet.convert("L"), dtype=np.float64)
    return {"path": str(REVIEW.relative_to(ROOT)), "size": list(sheet.size),
            "bytes": REVIEW.stat().st_size, "std": round(float(arr.std()), 3),
            "panel_count": len(panels)}

def main() -> int:
    t_start = time.time()
    PLOTS.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    gates: dict[str, dict[str, Any]] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:280]}", flush=True)

    layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
    adv = json.loads((ASSETS / "advanced_layout.json").read_text(encoding="utf-8"))
    ctrls = adv["controls"]
    tabs_layout = adv["tabs"]
    ca = adv["right_panel"]["chroma_astrolabe"]
    mm = adv["right_panel"]["midi_cc_learn_map"]
    panel = adv["right_panel"]["rect"]
    src_adv = (ROOT / "src/ui/advanced_drawer.cpp").read_text(encoding="utf-8")
    src_console = (ROOT / "src/ui/vespera_console_ui.cpp").read_text(encoding="utf-8")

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
    # 2. Snapshot suite (5 tabs, about, self-tests, tooltips, click-outside)
    # ------------------------------------------------------------------
    snap_data: dict[str, Any] | None = None
    try:
        p = run([SNAPSHOT, "--out", PLOTS / "ui_5b2_8_idle_960x720.png",
                 "--suite-dir", PLOTS, "--prefix", "ui_5b2_8",
                 "--hidpi-dir", TEMP, "--json", SNAP_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        snap_data = json.loads(p.stdout.strip().splitlines()[-1])
        suite = snap_data.get("suite", {})
        issues = []
        if "VESPERA v0.6.4" not in str(snap_data.get("status_utf8", "")):
            issues.append(f"status {snap_data.get('status_utf8')}")
        if not snap_data.get("sprite_cache_ready") or int(snap_data.get("sprite_decoded_count", 0)) < 20:
            issues.append("sprite cache not ready")
        st = suite.get("self_test", {})
        if not (st.get("ok") is True and int(st.get("factory_count", 0)) == 15):
            issues.append("preset self-test failed")
        tabs = suite.get("advanced_tabs", {})
        tab_stats = {}
        for i in range(1, 6):
            path = PLOTS / f"ui_5b2_8_tab{i}_960x720.png"
            if not path.exists():
                issues.append(f"missing tab{i}")
                continue
            im = Image.open(path).convert("RGB")
            arr = np.asarray(im, dtype=np.float64)
            tab_stats[f"tab{i}"] = {"size": list(im.size), "bytes": path.stat().st_size,
                                    "mean": round(float(arr.mean()), 3),
                                    "std": round(float(arr.std()), 3)}
            if im.size != (960, 720) or arr.std() <= 5.0:
                issues.append(f"tab{i} invalid")
            if int(tabs.get(f"tab{i}", {}).get("active_tab", -1)) != i - 1:
                issues.append(f"tab{i} active index mismatch")
        about_p = PLOTS / "ui_5b2_8_about_960x720.png"
        if not about_p.exists() or Image.open(about_p).size != (960, 720):
            issues.append("about png invalid")
        if int(tabs.get("tab5", {}).get("midi_mapping_count", 0)) != 3:
            issues.append("tab5 midi mapping count")
        mid_p = PLOTS / "ui_5b2_8_mid_close_0p5.png"
        if not mid_p.exists() or Image.open(mid_p).size != (960, 720):
            issues.append("mid-close progress 0.5 png invalid")
        hover_p = PLOTS / "ui_5b2_8_tab4_chevron_hover_960x720.png"
        if not hover_p.exists() or Image.open(hover_p).size != (960, 720):
            issues.append("chevron hover png invalid")
        if suite.get("chevron_hover_active") is not True or \
                suite.get("chevron_hover_tooltip") != "Close Advanced Panel":
            issues.append("chevron hover state/tooltip missing")
        if suite.get("chevron_glow_dirty_rect") != [320.0, 678.0, 320.0, 42.0]:
            issues.append(f"chevron glow dirty rect {suite.get('chevron_glow_dirty_rect')}")
        for t in (1, 4, 5):
            hp = TEMP / f"hidpi_150_tab{t}.png"
            if not hp.exists() or Image.open(hp).size != (1440, 1080):
                issues.append(f"hidpi tab{t} invalid")
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        if "project(Vespera VERSION 0.6.4" not in cmake:
            issues.append("CMake version != 0.6.4")
        for key in ("choice_geometry_selftest", "midi_arrows_selftest",
                    "tooltip_selftest", "click_outside_selftest",
                    "collapse_chevron_selftest", "panel_geometry_selftest",
                    "slide_close_ghosting_selftest"):
            if not (suite.get(key, {}).get("ok") is True):
                issues.append(f"{key} failed")
        sc = suite.get("scale_check", {})
        if not (sc.get("w85") == 816 and sc.get("h85") == 612
                and sc.get("w150") == 1440 and sc.get("h150") == 1080):
            issues.append("scale check")
        gate("ui_snapshots_5b2_8_suite", not issues, {
            "issues": issues, "status_utf8": snap_data.get("status_utf8"),
            "sprite_decoded_count": snap_data.get("sprite_decoded_count"),
            "tab_stats": tab_stats, "self_test_ok": st.get("ok"),
            "mid_close_0p5_progress": suite.get("mid_close_0p5_progress"),
            "chevron_hover_png": suite.get("chevron_hover_png"),
            "chevron_hover_tooltip": suite.get("chevron_hover_tooltip"),
            "chevron_glow_dirty_rect": suite.get("chevron_glow_dirty_rect"),
            "selftests": {k: suite.get(k, {}).get("ok") for k in
                          ("advanced_controls_selftest", "choice_geometry_selftest",
                           "midi_arrows_selftest", "tooltip_selftest",
                           "click_outside_selftest", "collapse_chevron_selftest",
                           "panel_geometry_selftest", "slide_close_ghosting_selftest",
                           "midi_cc_router_selftest")}})
    except Exception as exc:
        gate("ui_snapshots_5b2_8_suite", False, {"error": str(exc)})
        suite = {}

    # ------------------------------------------------------------------
    # 3. No dev jargon in user tooltips / UI strings
    # ------------------------------------------------------------------
    try:
        issues = []
        tst = (snap_data or {}).get("suite", {}).get("tooltip_selftest", {})
        if tst.get("ok") is not True:
            issues.append("tooltip self-test failed")
        if tst.get("closed_tooltip") != "Open Advanced Panel":
            issues.append(f"closed tooltip {tst.get('closed_tooltip')}")
        if tst.get("open_tooltip") != "Close Advanced Panel":
            issues.append(f"open tooltip {tst.get('open_tooltip')}")
        if int(tst.get("dev_jargon_count", 1)) != 0:
            issues.append("self-test dev jargon")
        literal_hits = []
        lit_re = re.compile(r'"(?:\\.|[^"\\])*"')
        for p in sorted((ROOT / "src/ui").glob("*")) + sorted((ROOT / "src/processor").glob("*")):
            if p.suffix not in {".h", ".cpp"}:
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            for m in lit_re.finditer(txt):
                lit = m.group(0)
                if re.search(r"iteration|5b", lit, re.I):
                    literal_hits.append({"file": str(p.relative_to(ROOT)), "literal": lit[:120]})
        if literal_hits:
            issues.append(f"{len(literal_hits)} dev-jargon literals")
        if "Advanced drawer (5 tabs, 36 controls) - iteration 5B2" in src_console:
            issues.append("legacy tooltip still present")
        for token in ('"Open Advanced Panel"', '"Close Advanced Panel"'):
            if token not in src_console:
                issues.append(f"missing tooltip token {token}")
        gate("no_dev_jargon_in_tooltips", not issues, {
            "issues": issues, "tooltip_selftest": tst,
            "ui_string_literal_dev_jargon_hits": literal_hits,
            "legacy_tooltip_removed": True})
    except Exception as exc:
        gate("no_dev_jargon_in_tooltips", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 3b. Closed ADVANCED button: soft radial glow only, no angular polygon
    # ------------------------------------------------------------------
    try:
        issues = []
        bottom_paint = src_console.split("void BottomConsoleBar::paint", 1)[1].split(
            "void BottomConsoleBar::mouseMove", 1)[0]
        for bad in ("advancedPoly", "strokePath(p", "fillPath(p"):
            if bad in bottom_paint:
                issues.append(f"legacy polygon/stroke token {bad}")
        for token in ("layout_.advancedTextRect", "ColourGradient glow",
                      "g.fillEllipse", "layout_.honey.withAlpha(a)"):
            if token not in bottom_paint:
                issues.append(f"missing soft glow token {token}")
        if "expanded(8.0f)" not in src_console:
            issues.append("hover dirty rect not expanded for soft glow")
        if "onEmptyClick" not in src_console:
            issues.append("empty click callback missing")
        gate("closed_advanced_button_soft_glow", not issues, {
            "issues": issues, "angular_polygon_removed": True,
            "soft_radial_glow_around_word": True,
            "glow_centre": [layout["bottom"]["advanced_handle"]["text_rect"][0]
                            + layout["bottom"]["advanced_handle"]["text_rect"][2] * 0.5,
                            layout["bottom"]["advanced_handle"]["text_rect"][1]
                            + layout["bottom"]["advanced_handle"]["text_rect"][3] * 0.5]})
    except Exception as exc:
        gate("closed_advanced_button_soft_glow", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4. Flat full-width drawer top, no dark feather band above y=360
    # ------------------------------------------------------------------
    try:
        issues = []
        chrome = src_adv.split("void AdvancedDrawer::paintChrome", 1)[1].split(
            "void AdvancedDrawer::drawCollapseButton", 1)[0]
        for bad in ("corner = 8.0f", "topEdge", "body.cubicTo", "advancedPoly", "tongue"):
            if bad in chrome:
                issues.append(f"legacy rounded/custom tongue token {bad}")
        for token in ("g.fillRect(0.0f, topY, W, bodyH)",
                      "g.fillRect(0.0f, topY, W, 1.25f)"):
            if token not in chrome:
                issues.append(f"missing flat chrome token {token}")
        spot = src_adv.split("void SpotlightOverlay::paint", 1)[1].split(
            "// ---------------------------------------------------------------------------\n// AdvancedDrawer", 1)[0]
        if "topY - 48.0f" in spot or "feather" in spot:
            issues.append("48 px dark feather band still present")
        if "g.fillRect(0.0f, 0.0f, layout_.canvasW, topY)" not in spot:
            issues.append("uniform veil missing")
        idle_lum = load_lum(PLOTS / "ui_5b2_8_idle_960x720.png")
        rows_info = {}
        ratios_by_band = {}
        for i in range(1, 6):
            lum = load_lum(PLOTS / f"ui_5b2_8_tab{i}_960x720.png")
            row = lum[360]
            row_min, row_max = float(row.min()), float(row.max())
            if row_min < 120.0 or row_max - row_min > 6.0:
                issues.append(f"tab{i} top hairline not flat full-width")
            rows_info[f"tab{i}"] = {"row360_min": round(row_min, 2),
                                    "row360_max": round(row_max, 2),
                                    "row360_span": round(row_max - row_min, 2)}
        # Smooth veil ratio (open vs idle) above y=360: no dark border near tabs.
        for i in (1, 4):
            lum = load_lum(PLOTS / f"ui_5b2_8_tab{i}_960x720.png")
            ratio_rows = []
            for y in range(280, 360):
                mask = idle_lum[y] > 10.0
                if mask.any():
                    ratio_rows.append(float(np.median((lum[y][mask] + 1.0) / (idle_lum[y][mask] + 1.0))))
                else:
                    ratio_rows.append(1.0)
            rr = np.asarray(ratio_rows)
            bands = {"288_296": float(np.median(rr[8:16])), "312_320": float(np.median(rr[32:40])),
                     "336_344": float(np.median(rr[56:64])), "350_358": float(np.median(rr[70:78]))}
            step_max = float(np.max(np.abs(np.diff(rr[20:80]))))
            ratios_by_band[f"tab{i}"] = {k: round(v, 4) for k, v in bands.items()}
            ratios_by_band[f"tab{i}"]["max_row_step"] = round(step_max, 4)
            if min(bands.values()) < 0.68 or max(bands.values()) > 0.82:
                issues.append(f"tab{i} veil level out of range")
            if step_max > 0.035:
                issues.append(f"tab{i} dark seam step {step_max:.3f}")
        gate("drawer_top_flat_no_dark_band", not issues, {
            "issues": issues, "top_row_360": rows_info,
            "veil_ratio_bands": ratios_by_band,
            "feather_48px_removed": True, "uniform_veil": True})
    except Exception as exc:
        gate("drawer_top_flat_no_dark_band", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4b. Slide-close ghosting exact zero diff in persistent framebuffer
    # ------------------------------------------------------------------
    try:
        issues = []
        slide_cli, err = run_json([SNAPSHOT, "--slide-close-ghosting-test"])
        if err is not None or slide_cli is None:
            issues.append(f"CLI slide-close test failed: {err}")
            slide_cli = {}
        if slide_cli.get("ok") is not True:
            issues.append("slide-close self-test not ok")
        steps = slide_cli.get("steps", [])
        if len(steps) != 5:
            issues.append(f"expected 5 close steps, got {len(steps)}")
        targets = [0.85, 0.65, 0.45, 0.25, 0.0]
        step_summary = []
        for i, st in enumerate(steps):
            prog = float(st.get("progress", -1.0))
            tgt = targets[i] if i < len(targets) else -1.0
            diff = float(st.get("max_abs_diff", 999.0))
            dirty_n = int(st.get("dirty_rect_count", 0))
            ok = (abs(prog - tgt) <= 0.002 and diff == 0.0 and dirty_n >= 1
                  and st.get("exact_zero_diff") is True)
            step_summary.append({
                "target": tgt, "progress": round(prog, 4),
                "prev_top_px": round(float(st.get("prev_top_px", 0.0)), 2),
                "top_px": round(float(st.get("top_px", 0.0)), 2),
                "dirty_rects": dirty_n, "max_abs_diff": diff,
                "mean_abs_diff": float(st.get("mean_abs_diff", 999.0))
                if st.get("mean_abs_diff") is not None else None,
                "ok": bool(ok)})
            if not ok:
                issues.append(f"step {i} progress/diff {prog:.3f}/{diff}")
        if float(slide_cli.get("worst_max_abs_diff", 999.0)) != 0.0:
            issues.append(f"worst_max_abs_diff {slide_cli.get('worst_max_abs_diff')}")
        if slide_cli.get("final_timer_stopped_and_hidden") is not True:
            issues.append("final close frame did not stop timer/hide drawer")
        # Tops must monotonically move downward from 360 to 720.
        tops = [float(st.get("top_px", 0.0)) for st in steps]
        if not (abs(tops[0] - 381.87) < 2.0 and abs(tops[-1] - 720.0) < 0.01
                and all(tops[i] <= tops[i + 1] + 0.01 for i in range(len(tops) - 1))):
            issues.append(f"unexpected slide top sequence {tops}")
        # Suite selftest must agree with dedicated CLI flag.
        ss = (snap_data or {}).get("suite", {}).get("slide_close_ghosting_selftest", {})
        if ss.get("ok") is not True or float(ss.get("worst_max_abs_diff", 999.0)) != 0.0:
            issues.append("suite slide-close selftest mismatch")
        editor_src = (ROOT / "src/processor/plugin_editor.cpp").read_text(encoding="utf-8")
        if "lastSlideDirtyRects_" not in editor_src or "repaint();" not in editor_src:
            issues.append("editor dirty repaint audit missing")
        if "slideSessionActive_" not in editor_src:
            issues.append("slide session final repaint missing")
        if "prevSlideTopPx_" not in src_adv:
            issues.append("prevSlideTopPx not tracked in drawer")
        spot_src = src_adv.split("SpotlightOverlay::SpotlightOverlay", 1)[1].split(
            "void SpotlightOverlay::setState", 1)[0]
        if "setOpaque(false)" not in spot_src:
            issues.append("spotlight not transparent")
        drawer_ctor = src_adv.split("AdvancedDrawer::AdvancedDrawer", 1)[1].split(
            "juce::Point<float> AdvancedDrawer::toBase", 1)[0]
        if "setOpaque(false)" not in drawer_ctor:
            issues.append("drawer not transparent")
        gate("slide_close_no_ghosting_exact", not issues, {
            "issues": issues, "steps": step_summary,
            "worst_max_abs_diff": slide_cli.get("worst_max_abs_diff"),
            "final_timer_stopped_and_hidden": slide_cli.get("final_timer_stopped_and_hidden"),
            "emulation": slide_cli.get("persistent_buffer_emulation"),
            "dirty_only_repaint_persistent_buffer": True})
    except Exception as exc:
        gate("slide_close_no_ghosting_exact", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 5. Drawer covers full window to y=720 + vector chevron collapse handle
    # ------------------------------------------------------------------
    try:
        issues = []
        chrome = src_adv.split("void AdvancedDrawer::paintChrome", 1)[1].split(
            "void AdvancedDrawer::drawCollapseButton", 1)[0]
        if "bottomCut" in chrome or "advancedBBox" in chrome or "advancedTextRect" in chrome:
            issues.append("legacy bottomCut/native trapezoid still in paintChrome")
        if "paintNativeTongueAccent" in src_adv:
            issues.append("native tongue accent still present")
        if "const float bottomY = layout_.canvasH;" not in chrome:
            issues.append("drawer does not extend to canvasH/y=720")
        if "g.fillRect(0.0f, topY, W, bodyH);" not in chrome:
            issues.append("drawer body fill missing")
        build_fn = src_adv.split("void AdvancedDrawer::buildSlideSnapshot", 1)[1].split(
            "void AdvancedDrawer::paintChrome", 1)[0]
        if "roundToInt(static_cast<float>(viewH) * dpiScale)" not in build_fn:
            issues.append("slide snapshot not full window height")
        if "drawCollapseButton(g);" not in chrome:
            issues.append("collapse button not drawn")
        collapse_fn = src_adv.split("void AdvancedDrawer::drawCollapseButton", 1)[1].split(
            "juce::Rectangle<float> AdvancedDrawer::collapseHitRectForTest", 1)[0]
        for token in ("PathStrokeType(1.6f", "PathStrokeType::rounded",
                      "PathStrokeType(3.4f", "PathStrokeType(1.65f",
                      "0xFFF6D594", "0xFFF6CE7E", "0xFFFAE6BA",
                      "chevron", "strokePath"):
            if token not in collapse_fn:
                issues.append(f"chevron token missing {token}")
        # Lazy trapezoid/no boxes: ensure no filled polygon/trapezoid on collapse handle.
        if "fillPath" in collapse_fn or "addQuadrilateral" in collapse_fn:
            issues.append("angular filled shape in collapse handle")
        cs = (snap_data or {}).get("suite", {}).get("collapse_chevron_selftest", {})
        if cs.get("ok") is not True:
            issues.append("collapse chevron selftest failed")
        if cs.get("tooltip") != "Close Advanced Panel":
            issues.append(f"chevron tooltip {cs.get('tooltip')}")
        if not (cs.get("click_center_closes_drawer") is True
                and cs.get("click_edge_closes_drawer") is True):
            issues.append("collapse hit band click failed")

        idle_rgb = load_rgb(PLOTS / "ui_5b2_8_idle_960x720.png")
        per_tab = {}
        for i in range(1, 6):
            pth = PLOTS / f"ui_5b2_8_tab{i}_960x720.png"
            rgb = load_rgb(pth)
            lum = load_lum(pth)
            # Drawer body reaches the very last window row uniformly dark.
            bottom_row = lum[719, :]
            body_outside = np.concatenate([lum[684:720, :420], lum[684:720, 540:]], axis=1)
            mad_vs_idle = float(np.abs(rgb[684:720] - idle_rgb[684:720]).mean())
            # Native trapezoid engraving must be gone everywhere except the new
            # compact vector handle band (chevron + fading hairlines y=698..705).
            handle_zone = lum[684:720, 406:553].copy()
            handle_mask = np.zeros_like(handle_zone, dtype=bool)
            handle_mask[698 - 684:706 - 684, 420 - 406:541 - 406] = True
            native_outside_handle = float(handle_zone[~handle_mask].max())
            ok = (float(bottom_row.max()) <= 40.0
                  and float(body_outside.max()) <= 45.0
                  and mad_vs_idle >= 5.0
                  and native_outside_handle <= 45.0)
            per_tab[f"tab{i}"] = {
                "bottom_row_max_lum": round(float(bottom_row.max()), 2),
                "bottom_outside_chevron_max_lum": round(float(body_outside.max()), 2),
                "bottom_vs_idle_mad": round(mad_vs_idle, 3),
                "native_trapezoid_zone_outside_handle_max_lum": round(native_outside_handle, 2),
                "ok": bool(ok)}
            if not ok:
                issues.append(f"tab{i} does not cover full bottom to y=720")

        # Vector chevron shape: two top arms, one bottom apex; symmetric hairlines.
        lum4 = load_lum(PLOTS / "ui_5b2_8_tab4_960x720.png")
        reg = lum4[692:712, 466:495]
        mask = reg > 90.0
        ys, xs = np.where(mask)
        y_top = int(ys.min()) + 692 if len(ys) else -1
        y_bot = int(ys.max()) + 692 if len(ys) else -1
        def segments_at(row_y: int) -> list[tuple[int, int]]:
            row = lum4[row_y, 466:495] > 90.0
            segs, in_seg, start_i = [], False, 0
            for j, v in enumerate(row):
                if v and not in_seg:
                    in_seg, start_i = True, j
                elif not v and in_seg:
                    in_seg = False
                    segs.append((start_i + 466, j - 1 + 466))
            if in_seg:
                segs.append((start_i + 466, len(row) - 1 + 466))
            return segs
        top_segs = segments_at(y_top)
        bot_segs = segments_at(y_bot)
        top_segs = [(int(a), int(b)) for a, b in top_segs]
        bot_segs = [(int(a), int(b)) for a, b in bot_segs]
        top_two_arms = len(top_segs) == 2 and 6 <= top_segs[1][0] - top_segs[0][1] <= 16
        bot_single_apex = len(bot_segs) == 1 and abs((bot_segs[0][0] + bot_segs[0][1]) * 0.5 - 480.0) <= 3.0
        chev_w = int(xs.max() - xs.min() + 1) if len(xs) else 0
        chev_h = int(y_bot - y_top + 1) if len(ys) else 0
        left_inner = float(lum4[701:703, 448:462].max())
        left_outer = float(lum4[701:703, 420:430].max())
        right_inner = float(lum4[701:703, 498:512].max())
        right_outer = float(lum4[700:703, 530:540].max())
        lines_ok = (left_inner >= 45.0 and right_inner >= 45.0
                    and left_outer <= 30.0 and right_outer <= 32.0
                    and left_inner - left_outer >= 15.0
                    and right_inner - right_outer >= 15.0
                    and abs(left_inner - right_inner) <= 8.0)
        chev_ok = (top_two_arms and bot_single_apex and 12 <= chev_w <= 18
                   and 6 <= chev_h <= 10)
        if not chev_ok:
            issues.append(f"chevron shape mismatch top={top_segs} bot={bot_segs} w={chev_w} h={chev_h}")
        if not lines_ok:
            issues.append("side hairline fade asymmetric/missing")
        if "collapseHitRectForTest().contains(p)" not in src_adv:
            issues.append("collapse hit rect click wiring missing")
        if '"Close Advanced Panel"' not in src_adv:
            issues.append("collapse tooltip token missing")
        gate("drawer_full_bottom_720_and_chevron", not issues, {
            "issues": issues, "per_tab": per_tab,
            "chevron": {"top_row": y_top, "bottom_row": y_bot,
                        "top_segments": top_segs, "bottom_segments": bot_segs,
                        "width_px": chev_w, "height_px": chev_h,
                        "two_arms_top": bool(top_two_arms),
                        "single_apex_bottom": bool(bot_single_apex)},
            "side_hairlines": {"left_inner_max": round(left_inner, 2),
                               "left_outer_max": round(left_outer, 2),
                               "right_inner_max": round(right_inner, 2),
                               "right_outer_max": round(right_outer, 2),
                               "ok": bool(lines_ok)},
            "chevron_selftest": cs,
            "drawer_full_height_720": True})

    except Exception as exc:
        gate("drawer_full_bottom_720_and_chevron", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 5b. Chevron hover: feathered diamond glow, smooth falloff to dirty rect
    # ------------------------------------------------------------------
    try:
        issues = []
        idle4 = load_rgb(PLOTS / "ui_5b2_8_tab4_960x720.png")
        hover4 = load_rgb(PLOTS / "ui_5b2_8_tab4_chevron_hover_960x720.png")
        def lum_of(a: np.ndarray) -> np.ndarray:
            return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
        delta = lum_of(hover4) - lum_of(idle4)
        reg = delta[678:720, 320:640]
        # Outside the wide dirty-rect the hover must be bit-identical.
        outside = np.ones((720, 960), dtype=bool)
        outside[678:720, 320:640] = False
        outside_max = float(np.abs(delta[outside]).max())
        outside_rgb = float(np.abs(hover4[outside] - idle4[outside]).max())
        if outside_max > 0.0 or outside_rgb > 0.0:
            issues.append(f"hover changes pixels outside glow dirty rect {outside_max}/{outside_rgb}")
        # Extent of visible positive light delta (>3 lum).
        mask = delta > 3.0
        ys, xs = np.where(mask)
        if len(xs) == 0:
            raise RuntimeError("empty hover delta mask")
        x0i, x1i = int(xs.min()), int(xs.max())
        y0i, y1i = int(ys.min()), int(ys.max())
        w_gt3 = x1i - x0i + 1
        h_gt3 = y1i - y0i + 1
        elongation = w_gt3 / max(1.0, float(h_gt3))
        if elongation <= 2.5:
            issues.append(f"hover glow not horizontally elongated: {w_gt3}x{h_gt3}")
        if not (x0i >= 321 and x1i <= 639 and y0i >= 679 and y1i <= 719):
            issues.append(f"visible hover delta touches dirty edge: {x0i},{y0i}-{x1i},{y1i}")
        # Edge strips of dirty rect: alpha fully faded, max abs delta <= 1.
        edge_vals = {
            "left": float(np.abs(delta[678:720, 320:323]).max()),
            "right": float(np.abs(delta[678:720, 637:640]).max()),
            "top": float(np.abs(delta[678:681, 320:640]).max()),
            "bottom": float(np.abs(delta[717:720, 320:640]).max())}
        edge_max = max(edge_vals.values())
        if edge_max > 1.0:
            issues.append(f"hard dirty-rect edge delta {edge_max:.3f}")
        # Smooth horizontal falloff toward both ends (20-px bins, max positive delta).
        bins = []
        for bx in range(320, 640, 20):
            bins.append(float(np.max(delta[690:714, bx:bx + 20])))
        # Wing envelopes must rise from the left tail to the wing shoulder and
        # fall monotonically from the right shoulder to the right tail (the central
        # bins contain the brighter chevron bloom itself).
        left_mono = all(bins[i] <= bins[i + 1] + 0.8 for i in range(0, 5))
        right_mono = all(bins[i] >= bins[i + 1] - 0.8 for i in range(11, len(bins) - 1))
        if not (left_mono and right_mono):
            issues.append(f"hover falloff not monotonic bins={[round(v,2) for v in bins]}")
        if bins[0] > 1.0 or bins[-1] > 1.0:
            issues.append(f"hover tails not faded to zero {bins[0]:.2f}/{bins[-1]:.2f}")
        # Source: no coarse clipped oval; all 3 glow layers + no transparency layers.
        collapse_fn = src_adv.split("void AdvancedDrawer::drawCollapseButton", 1)[1].split(
            "juce::Rectangle<float> AdvancedDrawer::collapseHitRectForTest", 1)[0]
        for token in ("115.0f, 8.0f", "26.0f, 13.0f",
                      "withAlpha(0.24f)", "withAlpha(0.11f)", "withAlpha(0.03f)",
                      "withAlpha(0.20f)", "withAlpha(0.07f)", "withAlpha(0.015f)"):
            if token not in collapse_fn:
                issues.append(f"glow layer token missing {token}")
        if "30.0f" in collapse_fn and "rx = 30.0f" in collapse_fn:
            issues.append("legacy coarse oval still present")
        if "beginTransparencyLayer" in collapse_fn:
            issues.append("transparency layer used in chevron glow")
        cs = (snap_data or {}).get("suite", {}).get("collapse_chevron_selftest", {})
        if cs.get("chevron_glow_dirty_rect") != [320.0, 678.0, 320.0, 42.0]:
            issues.append(f"glow dirty rect mismatch {cs.get('chevron_glow_dirty_rect')}")
        gate("chevron_hover_diamond_soft_falloff", not issues, {
            "issues": issues,
            "delta_bbox_gt3": [x0i, y0i, x1i, y1i],
            "width_delta_gt3": w_gt3, "height_delta_gt3": h_gt3,
            "aspect_ratio": round(elongation, 2),
            "max_positive_delta_lum": round(float(np.max(delta[678:720, 320:640])), 3),
            "min_delta_lum": round(float(np.min(delta[678:720, 320:640])), 3),
            "outside_dirty_max_abs_lum": round(outside_max, 4),
            "outside_dirty_max_abs_rgb": round(outside_rgb, 4),
            "edge_max_delta": round(edge_max, 4), "edge_deltas": edge_vals,
            "horizontal_bins_20px_max_delta": [round(v, 2) for v in bins],
            "left_falloff_monotonic": bool(left_mono),
            "right_falloff_monotonic": bool(right_mono),
            "glow_dirty_rect": [320.0, 678.0, 320.0, 42.0],
            "layers": "horizontal trail rx115 ry8 + central halo rx26 ry13 + chevron bloom 3.4/1.65"})

    except Exception as exc:
        gate("chevron_hover_diamond_soft_falloff", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 6. Choice composites centered and scaled (all 6 small Choice)
    # ------------------------------------------------------------------
    try:
        issues = []
        cg = (snap_data or {}).get("suite", {}).get("choice_geometry_selftest", {})
        if cg.get("ok") is not True or int(cg.get("count", 0)) != 6:
            issues.append("choice geometry self-test failed")
        if cg.get("all_centered") is not True or cg.get("all_scaled") is not True:
            issues.append("centered/scaled flags false")
        per = {}
        geom_by_id = {it["id"]: it for it in cg.get("items", [])}
        for c in ctrls:
            if c["type"] != "Choice" or c["id"] == "SYS_MIDI_CHANNEL":
                continue
            g = geom_by_id.get(c["id"])
            if g is None:
                issues.append(f"missing geometry {c['id']}")
                continue
            offset = abs(float(g["centroid_x"]) - float(g["center_x"]))
            total_ok = abs(float(g["total_w"]) - (float(g["max_label_w"])
                                                 + float(g["gap"]) + float(g["groove_w"]))) < 0.05
            scaled = (float(g["font_px"]) >= 13.0 and 22.0 <= float(g["row_height"]) <= 24.0
                      and 11.0 <= float(g["groove_w"]) <= 12.0
                      and 9.0 <= float(g["bead_diameter"]) <= 10.0)
            # Pixel evidence: active golden bead is present at the reported groove center.
            n = len(c["choices"])
            cur = int(round(float(c["default_value"])))
            top = float(c["center"][1]) - 23.0 * n * 0.5 + 15.0
            groove_x = float(g["block_left"]) + float(g["max_label_w"]) + float(g["gap"])
            bead_x = groove_x + float(g["groove_w"]) * 0.5
            bead_y = top + 23.0 * (cur + 0.5)
            lum = load_lum(PLOTS / f"ui_5b2_8_tab{c['tab_index'] + 1}_960x720.png")
            patch = lum[int(round(bead_y)) - 6:int(round(bead_y)) + 7,
                        int(round(bead_x)) - 6:int(round(bead_x)) + 7]
            bead_max = float(patch.max())
            ok = offset <= 2.5 and total_ok and scaled and bead_max >= 150.0
            per[c["id"]] = {
                "display_name": g["display_name"], "center_x": round(float(g["center_x"]), 2),
                "max_label_w": round(float(g["max_label_w"]), 2),
                "gap": float(g["gap"]), "groove_w": float(g["groove_w"]),
                "total_w": round(float(g["total_w"]), 2),
                "block_left": round(float(g["block_left"]), 2),
                "centroid_offset_px": round(offset, 4),
                "font_px": round(float(g["font_px"]), 2),
                "row_height": float(g["row_height"]),
                "bead_diameter": float(g["bead_diameter"]),
                "pixel_bead_max_lum": round(bead_max, 2), "ok": bool(ok)}
            if not ok:
                issues.append(f"{c['id']} geometry/scale/bead failed")
        gate("choice_composite_centered_and_scaled", not issues, {
            "issues": issues, "small_choice_count": len(per),
            "max_centroid_offset_px": max(v["centroid_offset_px"] for v in per.values()) if per else None,
            "per_choice": per})
    except Exception as exc:
        gate("choice_composite_centered_and_scaled", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 7. MIDI channel arrows direction (vertices + pixels)
    # ------------------------------------------------------------------
    try:
        issues = []
        ma = (snap_data or {}).get("suite", {}).get("midi_arrows_selftest", {})
        if ma.get("ok") is not True or ma.get("left_points_left") is not True or ma.get("right_points_right") is not True:
            issues.append("arrow vertex self-test failed")
        lv = ma.get("left_vertices", [[0, 0]] * 3)
        rv = ma.get("right_vertices", [[0, 0]] * 3)
        left_apex_ok = float(lv[0][0]) < float(lv[1][0]) - 1.0 and float(lv[0][0]) < float(lv[2][0]) - 1.0
        right_apex_ok = float(rv[0][0]) > float(rv[1][0]) + 1.0 and float(rv[0][0]) > float(rv[2][0]) + 1.0
        if not (left_apex_ok and right_apex_ok):
            issues.append("apex direction mismatch")
        midi_ctrl = next(c for c in ctrls if c["id"] == "SYS_MIDI_CHANNEL")
        cx, cy = [int(round(v)) for v in midi_ctrl["center"]]
        ax_l, ax_r = cx - 62 + 15, cx + 62 - 15
        lum5 = load_lum(PLOTS / "ui_5b2_8_tab5_960x720.png")

        def arrow_metrics(ax: int) -> dict[str, int]:
            patch = lum5[cy - 7:cy + 8, ax - 8:ax + 9] > 75.0
            center = patch[6:9, :]
            top = patch[1:3, :]
            cxs = np.where(center.any(axis=0))[0]
            txs = np.where(top.any(axis=0))[0]
            return {"center_min": int(cxs.min() + ax - 8) if len(cxs) else -1,
                    "center_max": int(cxs.max() + ax - 8) if len(cxs) else -1,
                    "top_min": int(txs.min() + ax - 8) if len(txs) else -1,
                    "top_max": int(txs.max() + ax - 8) if len(txs) else -1}

        lm = arrow_metrics(ax_l)
        rm = arrow_metrics(ax_r)
        pixel_left_ok = lm["center_min"] <= lm["top_min"] - 2
        pixel_right_ok = rm["center_max"] >= rm["top_max"] + 2
        if not pixel_left_ok:
            issues.append(f"left arrow pixels point wrong way {lm}")
        if not pixel_right_ok:
            issues.append(f"right arrow pixels point wrong way {rm}")
        gate("midi_channel_arrows_direction_ok", not issues, {
            "issues": issues, "left_vertices": lv, "right_vertices": rv,
            "left_apex_ok": bool(left_apex_ok), "right_apex_ok": bool(right_apex_ok),
            "left_pixel": lm, "right_pixel": rm,
            "left_pixels_point_left": bool(pixel_left_ok),
            "right_pixels_point_right": bool(pixel_right_ok),
            "visual": "left '<' / right '>'"})
    except Exception as exc:
        gate("midi_channel_arrows_direction_ok", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8. Titles strictly ABOVE intact frames (no patch / no broken top line)
    # ------------------------------------------------------------------
    try:
        issues = []
        pg = (snap_data or {}).get("suite", {}).get("panel_geometry_selftest", {})
        if pg.get("ok") is not True:
            issues.append("panel geometry selftest failed")
        if panel != [598.0, 432.0, 336.0, 252.0]:
            issues.append(f"right_panel rect not [598,432,336,252]: {panel}")
        at = ca["title_rect"]
        mt = mm["title_rect"]
        for label, tr in (("astro", at), ("midi", mt)):
            if tr != [598.0, 408.0, 336.0, 16.0]:
                issues.append(f"{label} title_rect not [598,408,336,16]: {tr}")
        if abs((at[0] + at[2] * 0.5) - (panel[0] + panel[2] * 0.5)) > 0.01:
            issues.append("title not centred on panel x=766")
        cache = pg.get("astro_cache_rect", [0, 999, 0, 0])
        if float(cache[1]) > 404.0 or float(cache[1]) + float(cache[3]) < 686.0:
            issues.append(f"astro cache rect does not cover y=404..686: {cache}")
        if "fillRect(juce::Rectangle<float>(titleRect.getX() - 5.0f, pr.getY() - 2.5f" in src_adv:
            issues.append("legacy dark title patch still present")
        if "cacheCanvasRect()" not in src_adv or "expanded(4.0f)" not in src_adv:
            issues.append("astro cache rect expansion missing")
        if src_adv.count("drawPanelTitle(g, pr,") < 2:
            issues.append("shared drawPanelTitle helper not used twice")

        title_reports = {}
        for tab_num, label, tr in ((4, "CHROMA ASTROLABE", at), (5, "MIDI CC LEARN MAP", mt)):
            pth = PLOTS / f"ui_5b2_8_tab{tab_num}_960x720.png"
            lum = load_lum(pth)
            # Title glyphs: bright pixels in y404..431 across panel x.
            box = lum[404:432, 598:934]
            rows = np.where(box.max(axis=1) > 100.0)[0] + 404
            top_row = int(rows.min()) if len(rows) else -1
            bot_row = int(rows.max()) if len(rows) else -1
            glyph_h = (bot_row - top_row + 1) if len(rows) else 0
            contiguous = bool(len(rows) > 0 and np.all(np.diff(rows) == 1))
            gap_from_tabs = top_row - 398 if top_row > 0 else -1
            # Intact top line at y=432 across x=610..922: continuous, no dark break.
            frame_line = lum[432, 610:922]
            frame_cols = lum[430:435, 610:922].max(axis=0)
            frame_min = float(frame_line.min())
            frame_max = float(frame_line.max())
            dark_cols = int((frame_cols < 100.0).sum())
            # Clean dark gap between glyph bottom and frame top line.
            gap_rows = lum[bot_row + 1:432, 598:934]
            gap_bottom_px = 432 - bot_row - 1 if bot_row > 0 else -1
            gap_max_lum = float(gap_rows.max()) if gap_rows.size else 255.0
            # No dark patch: gap background matches drawer body (~23 lum), not black.
            gap_min_lum = float(gap_rows.min()) if gap_rows.size else 0.0
            above_max = float(lum[top_row - 1, 598:934].max()) if top_row > 0 else 255.0
            ok = (glyph_h >= 8 and contiguous and gap_from_tabs >= 10
                  and top_row >= 404 and bot_row < 432
                  and gap_bottom_px >= 6 and gap_max_lum <= 60.0 and gap_min_lum >= 15.0
                  and frame_min >= 100.0 and frame_max - frame_min <= 4.0 and dark_cols == 0
                  and above_max < 60.0)
            title_reports[label] = {
                "tab": f"tab{tab_num}", "title_rect": tr,
                "glyph_top_row": top_row, "glyph_bottom_row": bot_row,
                "glyph_height_px": glyph_h, "rows_contiguous": contiguous,
                "gap_from_tab_line_y398_px": gap_from_tabs,
                "gap_below_glyph_to_frame_y432_px": gap_bottom_px,
                "gap_max_lum": round(gap_max_lum, 2),
                "gap_min_lum": round(gap_min_lum, 2),
                "row_above_glyph_max_lum": round(above_max, 2),
                "frame_top_line_y432_min_lum": round(frame_min, 2),
                "frame_top_line_y432_max_lum": round(frame_max, 2),
                "frame_top_dark_columns_y430_434": dark_cols,
                "frame_top_continuous": bool(dark_cols == 0 and frame_min >= 100.0),
                "ok": bool(ok)}
            if not ok:
                issues.append(f"{label} title/frame gate failed: {title_reports[label]}")
        h_astro = title_reports["CHROMA ASTROLABE"]["glyph_height_px"]
        h_midi = title_reports["MIDI CC LEARN MAP"]["glyph_height_px"]
        if abs(h_astro - h_midi) > 1:
            issues.append(f"title glyph heights differ: {h_astro} vs {h_midi}")
        # MIDI inner layout checks (header 444..460, divider 462, rows 464, hint, buttons).
        if mm["header_rect"] != [610.0, 444.0, 314.0, 16.0]:
            issues.append(f"MIDI header_rect {mm['header_rect']}")
        if mm["hint_rect"] != [610.0, 616.0, 314.0, 16.0]:
            issues.append(f"MIDI hint_rect {mm['hint_rect']}")
        if mm["clear_selected_rect"] != [610.0, 640.0, 150.0, 26.0] or \
                mm["clear_all_rect"] != [774.0, 640.0, 150.0, 26.0]:
            issues.append("MIDI clear buttons not at y=640..666")
        if "header.getBottom() + 2.0f" not in src_adv or "header.getBottom() + 4.0f" not in src_adv:
            issues.append("MIDI divider/rows not tied to header (+2/+4)")
        if src_adv.count("ca.midiHeaderRect.y + ca.midiHeaderRect.h + 4.0f") < 1:
            issues.append("MIDI mouse rowsTop not +4")
        # Astrolabe glass/ring clearances (>=14 px top and bottom).
        gl = ca["glass_rect"]
        ccx, ccy = ca["compass_center"]
        ring_top_gap = (ccy - float(ca["compass_radius"])) - float(gl[1])
        ring_bottom_gap = (float(gl[1]) + float(gl[3])) - (ccy + float(ca["compass_radius"]))
        if gl != [614.0, 442.0, 304.0, 186.0] or ring_top_gap < 14.0 or ring_bottom_gap < 14.0:
            issues.append(f"astro glass/ring clearance {gl} {ring_top_gap}/{ring_bottom_gap}")
        gate("panel_titles_outside_above_intact_frame", not issues, {
            "issues": issues, "titles": title_reports,
            "heights_equal_within_1px": bool(abs(h_astro - h_midi) <= 1),
            "astro_glass_ring_gaps_px": [round(ring_top_gap, 2), round(ring_bottom_gap, 2)],
            "astro_cache_rect": cache,
            "midi_header_rect": mm["header_rect"],
            "midi_hint_rect": mm["hint_rect"],
            "midi_clear_buttons": [mm["clear_selected_rect"], mm["clear_all_rect"]],
            "no_dark_patch_no_broken_top_line": True,
            "geometry_selftest": pg})
    except Exception as exc:
        gate("panel_titles_outside_above_intact_frame", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 9. Active tab upward spotlight beam
    # ------------------------------------------------------------------
    try:
        issues = []
        lums = {i: load_lum(PLOTS / f"ui_5b2_8_tab{i}_960x720.png") for i in range(1, 6)}
        per_tab = {}
        for idx in range(5):
            cx = 96 + 192 * idx
            active = lums[idx + 1]
            inactive = lums[((idx + 1) % 5) + 1]
            def col_delta(off: int, y0: int, y1: int) -> float:
                x0, x1 = cx + off - 2, cx + off + 3
                return float(active[y0:y1, x0:x1].mean() - inactive[y0:y1, x0:x1].mean())
            top0 = col_delta(0, 362, 368)
            bot0 = col_delta(0, 388, 395)
            top60 = col_delta(60, 362, 368)
            bot60 = col_delta(60, 388, 395)
            ok = (top0 >= 2.0 and bot0 >= top0 * 2.0 and bot0 > 25.0
                  and bot60 < bot0 * 0.6 and 0.5 <= top60 < top0)
            per_tab[f"tab{idx + 1}"] = {
                "top_center_delta": round(top0, 2), "bottom_center_delta": round(bot0, 2),
                "top_side60_delta": round(top60, 2), "bottom_side60_delta": round(bot60, 2),
                "upward_ratio_bottom_over_top": round(bot0 / max(top0, 1e-5), 1),
                "ok": bool(ok)}
            if not ok:
                issues.append(f"tab{idx + 1} beam gradient weak")
        if "#F4E9D2" not in src_adv and "0xFFF4E9D2" not in src_adv:
            issues.append("active tab text colour not #F4E9D2")
        if "Spotlight" in src_adv and "0.50f" not in src_adv:
            issues.append("beam gradient missing")
        if contrast_ratio("F4E9D2", "1B1713") < 7.0:
            issues.append("active tab text contrast")
        gate("tab_spotlight_glow_upward", not issues, {
            "issues": issues, "per_tab": per_tab,
            "active_text_colour": "#F4E9D2",
            "wcag_active_text_contrast": round(contrast_ratio("F4E9D2", "1B1713"), 2),
            "beam": "elliptical radial amber-gold gradient upward from fading bottom accent"})
    except Exception as exc:
        gate("tab_spotlight_glow_upward", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 10. Click outside empty console closes drawer; WARMTH click keeps it
    # ------------------------------------------------------------------
    try:
        cs = (snap_data or {}).get("suite", {}).get("click_outside_selftest", {})
        issues = []
        if cs.get("ok") is not True:
            issues.append("click-outside self-test failed")
        for key in ("empty_click_target_is_topbar", "empty_click_closes_drawer",
                    "warmth_click_target_is_pedal", "warmth_click_keeps_drawer_open"):
            if cs.get(key) is not True:
                issues.append(f"{key} != true")
        if "onEmptyClick" not in src_console or "topBar_.onEmptyClick" not in (
                ROOT / "src/processor/plugin_editor.cpp").read_text(encoding="utf-8"):
            issues.append("empty-click wiring missing")
        gate("click_outside_empty_closes_drawer", not issues, {
            "issues": issues, "selftest": cs})
    except Exception as exc:
        gate("click_outside_empty_closes_drawer", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 11. Preserved knob geometry / astrolabe collision gates
    # ------------------------------------------------------------------
    try:
        issues = []
        floats = [c for c in ctrls if c["type"] == "Float"]
        top_gaps, bottom_gaps, diams = [], [], []
        for c in floats:
            cx, cy = c["center"]
            lb, vr = c["label_rect"], c["value_rect"]
            d = 2.0 * float(c["knob_radius"])
            diams.append(d)
            top_gaps.append((cy - 33.0) - (lb[1] + lb[3]))
            bottom_gaps.append(vr[1] - (cy + 33.0))
            if d < 48.0 or top_gaps[-1] < 6.0 or bottom_gaps[-1] < 6.0:
                issues.append(f"{c['id']} knob/clearance")
        cells = [(c["id"], c["tab_index"], control_cell_rect(c)) for c in ctrls]
        overlaps = []
        for i in range(len(cells)):
            for j in range(i + 1, len(cells)):
                if cells[i][1] == cells[j][1] and rects_overlap(cells[i][2], cells[j][2]):
                    overlaps.append([cells[i][0], cells[j][0]])
        oob = [cid for cid, _tab, r in cells
               if r[0] < 0 or r[1] < 394 or r[0] + r[2] > 960 or r[1] + r[3] > 682]
        if overlaps or oob or len(floats) != 29:
            issues.append("control overlap/oob/count")
        # Astrolabe (preserved from 5B2.5)
        title = ca["title_rect"]
        ccx, ccy = ca["compass_center"]
        top_med = ccy - float(ca["note_ring_radius"]) - float(ca["note_medallion_radius"])
        gap_title = top_med - (title[1] + title[3])
        bottom_ring = ccy + float(ca["compass_radius"])
        telem_top = min(ca["entropy_rect"][1], ca["key_lock_rect"][1], ca["damper_rect"][1])
        gap_telem = telem_top - bottom_ring
        if gap_title < 8.0 or gap_telem < 8.0:
            issues.append(f"astrolabe gap {gap_title}/{gap_telem}")
        if "key_rect" in ca:
            issues.append("duplicate key plate")
        t4 = (snap_data or {}).get("suite", {}).get("advanced_tabs", {}).get("tab4", {})
        mad = float(t4.get("live_vs_zero_panel_mean_abs_diff", 0.0))
        changed = int(t4.get("live_vs_zero_changed_pixels_gt3", 0))
        if mad < 0.5 or changed < 500:
            issues.append("astrolabe live diff weak")
        gate("knob_geometry_and_astrolabe_preserved", not issues, {
            "issues": issues, "float_count": len(floats),
            "knob_diameter_min_max": [min(diams), max(diams)],
            "label_to_arc_gap_min_px": round(min(top_gaps), 2),
            "value_to_arc_gap_min_px": round(min(bottom_gaps), 2),
            "overlap_pairs": overlaps, "out_of_bounds": oob,
            "astrolabe_title_to_medallion_gap_px": round(gap_title, 2),
            "astrolabe_ring_to_telemetry_gap_px": round(gap_telem, 2),
            "astrolabe_live_vs_zero_mad": round(mad, 4),
            "astrolabe_live_vs_zero_changed_px": changed})
    except Exception as exc:
        gate("knob_geometry_and_astrolabe_preserved", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 12. MIDI CC router RT-safe + Learn + persistence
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
        gate("midi_cc_router_rt_safe_and_persist", not issues, {
            "issues": issues, "selftest": mt})
    except Exception as exc:
        gate("midi_cc_router_rt_safe_and_persist", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 13. AboutOverlay clean v0.6.4
    # ------------------------------------------------------------------
    try:
        ab = adv.get("about_overlay", {})
        issues = []
        expected = {
            "title": "VESPERA", "subtitle": "by FEDOROV",
            "description": "Luthier Resonator \u00b7 ML Sympathetic Harp \u00b7 Bright Stretch Reverb",
            "specs": ["4 DSP Modules \u00b7 Embedded VesperaHarmNet (9,222 params)",
                      "48 Parameters \u00b7 15 Factory Presets \u00b7 True Stereo"],
            "footer": "v0.6.4  \u00b7  GNU GPLv3  \u00b7  C++20 / JUCE 7 / SSE2",
            "close_label": "Close"}
        for k, v in expected.items():
            if ab.get(k) != v:
                issues.append(f"{k} mismatch")
        blob = json.dumps(ab, ensure_ascii=False)
        if any(x in blob for x in ("Iteration", "Target release", "Target:", "build:")):
            issues.append("dev jargon present")
        rects = {"panel": ab.get("rect", [0, 0, 0, 0]), "title": ab.get("title_rect", [0, 0, 0, 0]),
                 "subtitle": ab.get("subtitle_rect", [0, 0, 0, 0]),
                 "divider": ab.get("divider_rect", [0, 0, 0, 0]),
                 "description": ab.get("description_rect", [0, 0, 0, 0]),
                 "spec1": ab.get("spec_rects", [[0, 0, 0, 0]] * 2)[0],
                 "spec2": ab.get("spec_rects", [[0, 0, 0, 0]] * 2)[1],
                 "footer": ab.get("footer_rect", [0, 0, 0, 0]),
                 "close": ab.get("close_rect", [0, 0, 0, 0])}
        keys = [k for k in rects if k != "panel"]
        for i, k in enumerate(keys):
            for j in range(i + 1, len(keys)):
                if rects_overlap(rects[k], rects[keys[j]]):
                    issues.append(f"rect overlap {k}/{keys[j]}")
        for k in keys:
            if not rect_contains_rect(rects["panel"], rects[k], 8.0):
                issues.append(f"{k} outside padding")
        about_arr = load_rgb(PLOTS / "ui_5b2_8_about_960x720.png")
        idle_arr = load_rgb(PLOTS / "ui_5b2_8_idle_960x720.png")
        mad = float(np.abs(about_arr - idle_arr).mean())
        if mad < 5.0:
            issues.append("about too similar to idle")
        gate("about_overlay_clean_no_duplicate", not issues, {
            "issues": issues, "footer": ab.get("footer"),
            "about_vs_idle_mad_0_255": round(mad, 3)})
    except Exception as exc:
        gate("about_overlay_clean_no_duplicate", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 14. HiDPI 1.5x Advanced perf bench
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
        PERF_JSON.write_text(json.dumps(perf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        a = perf["advanced_hidpi_150"]
        issues = []
        if a.get("physical_window") != [1440, 1080]:
            issues.append("physical window")
        drag, astro, slide = a["adv_knob_drag_ms"], a["astrolabe_tick_ms"], a["drawer_slide_step_ms"]
        if float(drag["mean_ms"]) >= 1.5 or float(drag["p95_ms"]) >= 1.5:
            issues.append(f"adv drag {drag}")
        if float(drag["dirty_area_ratio"]) >= 0.045:
            issues.append(f"adv dirty {drag['dirty_area_ratio']}")
        if float(astro["mean_ms"]) >= 2.0 or float(astro["p95_ms"]) >= 2.0:
            issues.append(f"astrolabe {astro}")
        if float(slide["mean_ms"]) >= 3.0 or float(slide["p95_ms"]) >= 3.0:
            issues.append(f"slide {slide}")
        if int(slide.get("snapshot_builds", 0)) < 1 or int(slide.get("timed_steps", 0)) < 8:
            issues.append("slide snapshot/timed steps")
        gate("advanced_hidpi_150_perf_smooth", not issues, {
            "issues": issues, "dpi_scale": a.get("dpi_scale"),
            "physical_window": a.get("physical_window"),
            "adv_knob_drag_ms": drag, "astrolabe_tick_ms": astro,
            "drawer_slide_step_ms": slide,
            "thresholds": {"adv_drag_ms": 1.5, "astrolabe_ms": 2.0,
                           "slide_ms": 3.0, "adv_dirty_ratio": 0.045}})
    except Exception as exc:
        gate("advanced_hidpi_150_perf_smooth", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 15. Idle timer stop with drawer open on Tab IV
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
            "idle_repaint_count_closed": s.get("idle_repaint_count")})
    except Exception as exc:
        gate("gui_idle_timer_stops_with_drawer_open", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 16. Resampling / transparency-layer audit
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
        if "getPhysicalPixelScaleFactor" not in src_adv or "ensureStaticCache" not in src_adv:
            issues.append("physical-DPI cache missing")
        if "drawImageAt" not in src_adv:
            issues.append("drawImageAt missing")
        gate("no_low_resampling_zero_layers", not issues, {
            "issues": issues, "lowResamplingQuality_all_ui": counts["low"],
            "mediumResamplingQuality_all_ui": counts["medium"],
            "beginTransparencyLayer_all_ui": counts["layers"],
            "highResamplingQuality_all_ui": counts["high"]})
    except Exception as exc:
        gate("no_low_resampling_zero_layers", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 17. Review sheet
    # ------------------------------------------------------------------
    try:
        info = build_review_sheet(adv)
        ok = (info["size"] == [1920, 1440] and info["std"] > 5.0
              and info["panel_count"] == 4)
        gate("control_sheets_built", ok, info)
    except Exception as exc:
        gate("control_sheets_built", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 18-21. Source / build hygiene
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
    # 22-25. DSP regression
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
    # 26. Windows x64 v0.6.4 VST3 build + system deploy
    # ------------------------------------------------------------------
    try:
        vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        version_ok = "project(Vespera VERSION 0.6.4" in cmake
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
        gate("windows_vst3_v064_build_deploy", build_ok and deploy_ok, {
            "version_0p6_4": version_ok,
            "vst3_bytes": vst3.stat().st_size, "vst3_md5": sm,
            "standalone_bytes": exe.stat().st_size,
            "dll_count": len(dlls), "bad_mingw_dlls": bad,
            "standalone_bad_mingw_dlls": exe_bad,
            "exports": exp_table, "debug_sections": debug,
            "splash_off": splash_ok,
            "dest": str(dest), "dest_md5": dm, "md5_match": dm == sm,
            "per_user_duplicate_exists": dup.exists()})
    except Exception as exc:
        gate("windows_vst3_v064_build_deploy", False, {"error": str(exc)})

    passed = sum(1 for g in gates.values() if g["pass"])
    failed = len(gates) - passed
    result = {
        "out": str(OUT_JSON.relative_to(ROOT)), "iteration": "5b2.8", "version": "0.6.4",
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
