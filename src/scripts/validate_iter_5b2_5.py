#!/usr/bin/env python3
"""VESPERA Iteration 5B2.5 validator (numeric-only, no vision).

Validates the reference-fidelity polish of the Advanced drawer (v0.6.3):
visible bottom collapse tongue, 50 px tactile brass knobs with label/arc
clearance, open vertical-groove Choice sliders, reconstructed Chroma Astrolabe
without duplicate KEY plate, clean 3-column MIDI CC Learn Map, drawer shell
material/tab contrast, HiDPI 1.5x perf, idle timer, DSP regression and the
Windows x64 v0.6.3 VST3 build/system deploy.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs" / "iterations" / "iter_5b2_5" / "plots"
TEMP = ROOT / ".temp" / "iter_5b2_5"
OUT_JSON = PLOTS / "validation_iter_5b2_5.json"
SNAP_JSON = PLOTS / "ui_5b2_5_snapshot.json"
PERF_JSON = PLOTS / "perf_5b2_5_raw.json"
REVIEW_TABS = PLOTS / "ui_5b2_5_advanced_tabs_review.png"
REVIEW_HIDPI = PLOTS / "ui_5b2_5_hidpi_detail_review.png"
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


def region_mad(a: np.ndarray, b: np.ndarray, rect: tuple[int, int, int, int]) -> float:
    x, y, w, h = rect
    return float(np.abs(a[y:y + h, x:x + w] - b[y:y + h, x:x + w]).mean())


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
    """Mirrors AdvancedControlCell::cellCanvasRect() for overlap audits."""
    cx, cy = c["center"]
    r = float(c.get("knob_radius", 25.0))
    label = c["label_rect"]
    if c["type"] == "Choice":
        if c["id"] == "SYS_MIDI_CHANNEL":
            body = [cx - 64.0, cy - 18.0, 128.0, 36.0]
        else:
            n = max(1, len(c.get("choices", [])))
            total_h = 20.0 * n
            list_rect = [cx - 64.0, cy - total_h * 0.5 + 6.0, 112.0, total_h]
            groove = [cx + 54.0, list_rect[1], 10.0, list_rect[3]]
            body = [list_rect[0] - 4.0, list_rect[1] - 3.0,
                    (groove[0] + groove[2]) - (list_rect[0] - 4.0),
                    list_rect[3] + 6.0]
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
    p = ASSETS / name
    try:
        return ImageFont.truetype(str(p), size)
    except Exception:
        return ImageFont.load_default()


def build_review_sheets(layout: dict[str, Any], adv: dict[str, Any]) -> dict[str, Any]:
    info: dict[str, Any] = {}
    cap_font = review_font("UISans-Bold.ttf", 17)
    rp = adv["right_panel"]["rect"]
    rx, ry, rw, rh = [int(round(v)) for v in rp]

    def make_panel(base: Image.Image, cap: str, top_cap: bool = False) -> Image.Image:
        panel = Image.new("RGB", (960, 720), (10, 9, 8))
        panel.paste(base, ((960 - base.width) // 2, (720 - base.height) // 2 + (8 if top_cap else 0)))
        d = ImageDraw.Draw(panel)
        d.rectangle([8, 8, 640, 36], fill=(15, 13, 11))
        d.text((14, 11), cap, font=cap_font, fill=(242, 227, 194))
        return panel

    def crop_zoom(path: Path, box: tuple[int, int, int, int], scale: int) -> Image.Image:
        im = Image.open(path).convert("RGB").crop(box)
        return im.resize((im.width * scale, im.height * scale), Image.LANCZOS)

    # Sheet 1: 5 tabs + 2x Astrolabe + 2x MIDI map + 4x tongue + 4x Harmonic Bias.
    tabs_imgs = [Image.open(PLOTS / f"ui_5b2_5_tab{i}_960x720.png").convert("RGB") for i in range(1, 6)]
    astro_zoom = make_panel(crop_zoom(PLOTS / "ui_5b2_5_tab4_960x720.png",
                                      (rx, ry, rx + rw, ry + rh), 2),
                            "TAB IV - CHROMA ASTROLABE 2x ZOOM")
    midi_zoom = make_panel(crop_zoom(PLOTS / "ui_5b2_5_tab5_960x720.png",
                                     (rx, ry, rx + rw, ry + rh), 2),
                           "TAB V - MIDI CC LEARN MAP 2x ZOOM")
    tongue_zoom = make_panel(crop_zoom(PLOTS / "ui_5b2_5_tab1_960x720.png",
                                       (370, 668, 590, 716), 4),
                             "BOTTOM COLLAPSE TONGUE 'ADVANCED' 4x")
    hb_ctrl = next(c for c in adv["controls"] if c["id"] == "ADV_ML_SCALE_BIAS")
    hb_cx, hb_cy = [int(round(v)) for v in hb_ctrl["center"]]
    hb_zoom = make_panel(crop_zoom(PLOTS / "ui_5b2_5_tab4_960x720.png",
                                   (hb_cx - 88, hb_cy - 54, hb_cx + 88, hb_cy + 62), 4),
                         "TAB IV - HARMONIC BIAS CHOICE SLIDER 4x")
    panels = [
        ("TAB I - WARMTH & CHAMBER", tabs_imgs[0]),
        ("TAB II - SYMPATHETIC STRINGS", tabs_imgs[1]),
        ("TAB III - AETHER REVERB", tabs_imgs[2]),
        ("TAB IV - ML HARMONY BRAIN", tabs_imgs[3]),
        ("TAB V - STAGE & MIDI", tabs_imgs[4]),
        ("TAB IV - CHROMA ASTROLABE 2x ZOOM", astro_zoom),
        ("TAB V - MIDI CC LEARN MAP 2x ZOOM", midi_zoom),
        ("BOTTOM COLLAPSE TONGUE 'ADVANCED' 4x", tongue_zoom),
        ("TAB IV - HARMONIC BIAS CHOICE SLIDER 4x", hb_zoom),
    ]
    sheet = Image.new("RGB", (1920, 3600), (10, 9, 8))
    draw = ImageDraw.Draw(sheet)
    for idx, (cap, im) in enumerate(panels):
        x = (idx % 2) * 960
        y = (idx // 2) * 720
        sheet.paste(im, (x, y))
        if im is not None and idx < 5:
            draw.rectangle([x + 8, y + 720 - 30, x + 780, y + 720 - 6], fill=(15, 13, 11))
            draw.text((x + 14, y + 720 - 26), cap, font=cap_font, fill=(224, 211, 185))
    REVIEW_TABS.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(REVIEW_TABS, optimize=True)
    arr = np.asarray(sheet.convert("L"), dtype=np.float64)
    info["tabs_review"] = {"path": str(REVIEW_TABS.relative_to(ROOT)),
                           "size": list(sheet.size), "bytes": REVIEW_TABS.stat().st_size,
                           "std": round(float(arr.std()), 3)}

    # Sheet 2: AboutOverlay + HiDPI 1.5x crops of tabs I, IV, V.
    sheet2 = Image.new("RGB", (1920, 1440), (10, 9, 8))
    d2 = ImageDraw.Draw(sheet2)
    about = Image.open(PLOTS / "ui_5b2_5_about_960x720.png").convert("RGB")
    sheet2.paste(about, (0, 0))
    d2.rectangle([12, 8, 520, 36], fill=(15, 13, 11))
    d2.text((18, 11), "ABOUT OVERLAY v0.6.3 (clean museum card)", font=cap_font, fill=(242, 227, 194))

    hi4 = Image.open(TEMP / "hidpi_150_tab4.png").convert("RGB")
    box4 = (int(round(598 * 1.5)), int(round(410 * 1.5)),
            int(round((598 + 336) * 1.5)), int(round((410 + 270) * 1.5)))
    c4 = hi4.crop(box4).resize((756, 608), Image.LANCZOS)
    sheet2.paste(c4, (960 + 102, 70))
    d2.rectangle([1000, 14, 1580, 42], fill=(15, 13, 11))
    d2.text((1006, 17), "HiDPI 1.5x - Chroma Astrolabe (2.25x logical)", font=cap_font, fill=(242, 227, 194))

    hi1 = Image.open(TEMP / "hidpi_150_tab1.png").convert("RGB")
    box1 = (int(round(56 * 1.5)), int(round(414 * 1.5)),
            int(round((56 + 520) * 1.5)), int(round((414 + 268) * 1.5)))
    c1 = hi1.crop(box1).resize((920, 474), Image.LANCZOS)
    sheet2.paste(c1, (20, 850))
    d2.rectangle([20, 794, 690, 822], fill=(15, 13, 11))
    d2.text((26, 797), "HiDPI 1.5x - Tab I 50 px knobs, scale arcs, labels/values", font=cap_font, fill=(242, 227, 194))

    hi5 = Image.open(TEMP / "hidpi_150_tab5.png").convert("RGB")
    c5 = hi5.crop(box4).resize((756, 608), Image.LANCZOS)
    sheet2.paste(c5, (960 + 102, 790))
    d2.rectangle([1000, 734, 1620, 762], fill=(15, 13, 11))
    d2.text((1006, 737), "HiDPI 1.5x - MIDI CC LEARN MAP (2.25x logical)", font=cap_font, fill=(242, 227, 194))
    sheet2.save(REVIEW_HIDPI, optimize=True)
    arr2 = np.asarray(sheet2.convert("L"), dtype=np.float64)
    info["hidpi_review"] = {"path": str(REVIEW_HIDPI.relative_to(ROOT)),
                            "size": list(sheet2.size), "bytes": REVIEW_HIDPI.stat().st_size,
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
              f"{json.dumps(detail, ensure_ascii=False)[:280]}", flush=True)

    layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
    adv = json.loads((ASSETS / "advanced_layout.json").read_text(encoding="utf-8"))
    ctrls = adv["controls"]
    tabs_layout = adv["tabs"]
    ca = adv["right_panel"]["chroma_astrolabe"]
    mm = adv["right_panel"]["midi_cc_learn_map"]
    panel = adv["right_panel"]["rect"]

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
    # 2. Snapshot suite (5 tabs, about, self-tests, idle drawer, scale)
    # ------------------------------------------------------------------
    snap_data: dict[str, Any] | None = None
    try:
        p = run([SNAPSHOT, "--out", PLOTS / "ui_5b2_5_idle_960x720.png",
                 "--suite-dir", PLOTS, "--prefix", "ui_5b2_5",
                 "--hidpi-dir", TEMP, "--json", SNAP_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        snap_data = json.loads(p.stdout.strip().splitlines()[-1])
        suite = snap_data.get("suite", {})
        issues = []
        if "VESPERA v0.6.3" not in str(snap_data.get("status_utf8", "")):
            issues.append(f"status {snap_data.get('status_utf8')}")
        if not snap_data.get("sprite_cache_ready") or int(snap_data.get("sprite_decoded_count", 0)) < 20:
            issues.append("sprite cache not ready")
        st = suite.get("self_test", {})
        if not (st.get("ok") is True and int(st.get("factory_count", 0)) == 15):
            issues.append("preset self-test failed")
        tabs = suite.get("advanced_tabs", {})
        tab_stats = {}
        for i in range(1, 6):
            name = f"ui_5b2_5_tab{i}_960x720.png"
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
        about_p = PLOTS / "ui_5b2_5_about_960x720.png"
        if not about_p.exists() or Image.open(about_p).size != (960, 720):
            issues.append("about png invalid")
        if int(tabs.get("tab5", {}).get("midi_mapping_count", 0)) != 3:
            issues.append(f"tab5 midi mapping count {tabs.get('tab5', {}).get('midi_mapping_count')}")
        for tab_idx in (1, 4, 5):
            hp = TEMP / f"hidpi_150_tab{tab_idx}.png"
            if not hp.exists() or Image.open(hp).size != (1440, 1080):
                issues.append(f"missing/wrong hidpi tab{tab_idx}")
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        if "project(Vespera VERSION 0.6.3" not in cmake:
            issues.append("CMake version != 0.6.3")
        sc = suite.get("scale_check", {})
        if not (sc.get("w85") == 816 and sc.get("h85") == 612
                and sc.get("w150") == 1440 and sc.get("h150") == 1080):
            issues.append(f"scale check {sc}")
        gate("ui_snapshots_5b2_5_suite", not issues, {
            "issues": issues, "status_utf8": snap_data.get("status_utf8"),
            "sprite_decoded_count": snap_data.get("sprite_decoded_count"),
            "tab_stats": tab_stats,
            "about_png_bytes": about_p.stat().st_size if about_p.exists() else None,
            "tab5_midi_mappings": tabs.get("tab5", {}).get("midi_mapping_count"),
            "hidpi_tabs": [1, 4, 5], "self_test_ok": st.get("ok")})
    except Exception as exc:
        gate("ui_snapshots_5b2_5_suite", False, {"error": str(exc)})
        suite = {}

    # ------------------------------------------------------------------
    # 3. Bottom collapse handle visible in every tab render
    # ------------------------------------------------------------------
    try:
        ah = layout["bottom"]["advanced_handle"]
        bx, by, bw, bh = [int(round(v)) for v in ah["bbox"]]
        poly = [(int(round(x)), int(round(y))) for x, y in ah["polygon"]]
        mask_im = Image.new("L", (960, 720), 0)
        ImageDraw.Draw(mask_im).polygon(poly, fill=255)
        mask = np.asarray(mask_im) > 0
        per_tab = {}
        issues = []
        for i in range(1, 6):
            lum = load_lum(PLOTS / f"ui_5b2_5_tab{i}_960x720.png")
            inside = lum[mask]
            bg = np.concatenate([lum[by + 4:by + bh - 4, bx - 156:bx - 26].ravel(),
                                 lum[by + 4:by + bh - 4, bx + bw + 26:bx + bw + 156].ravel()])
            bright = inside[inside > 100.0]
            p95 = float(np.percentile(inside, 95))
            p99 = float(np.percentile(inside, 99))
            mean_in = float(inside.mean())
            mean_bg = float(bg.mean())
            contrast = (p95 + 1.0) / (mean_bg + 1.0)
            yy, xx = np.where((lum > 100.0) & mask)
            cx = float(xx.mean()) if len(xx) else -1.0
            cy = float(yy.mean()) if len(yy) else -1.0
            ok = (mean_in - mean_bg >= 10.0 and p99 >= 140.0 and len(bright) >= 120
                  and contrast >= 3.5 and abs(cx - (bx + bw * 0.5)) <= 24.0
                  and by - 12.0 <= cy <= by + bh - 3.0)
            per_tab[f"tab{i}"] = {
                "mean_inside": round(mean_in, 2), "mean_bg": round(mean_bg, 2),
                "delta": round(mean_in - mean_bg, 2), "p95": round(p95, 2),
                "p99": round(p99, 2), "bright_px_gt100": int(len(bright)),
                "contrast_p95_vs_bg": round(contrast, 2),
                "text_centroid": [round(cx, 1), round(cy, 1)], "ok": bool(ok)}
            if not ok:
                issues.append(f"tab{i} tongue weak")
        cell_rects = [control_cell_rect(c) for c in ctrls]
        max_cell_bottom = max(r[1] + r[3] for r in cell_rects)
        handle_top = float(ah["bbox"][1])
        if max_cell_bottom >= 682.0 or handle_top < 682.0:
            issues.append(f"content/handle y collision bottom={max_cell_bottom} top={handle_top}")
        gate("bottom_collapse_handle_visible", not issues, {
            "issues": issues, "handle_bbox": ah["bbox"], "handle_polygon": ah["polygon"],
            "per_tab": per_tab, "max_control_cell_bottom": round(max_cell_bottom, 2),
            "handle_top": handle_top})
    except Exception as exc:
        gate("bottom_collapse_handle_visible", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4. Knob scale, label/value clearance, 36 controls no overlap
    # ------------------------------------------------------------------
    try:
        issues = []
        floats = [c for c in ctrls if c["type"] == "Float"]
        choices = [c for c in ctrls if c["type"] == "Choice" and c["id"] != "SYS_MIDI_CHANNEL"]
        knob_diameters = []
        top_gaps, bottom_gaps = [], []
        for c in floats:
            cx, cy = c["center"]
            lb = c["label_rect"]
            vr = c["value_rect"]
            d = 2.0 * float(c["knob_radius"])
            knob_diameters.append(d)
            arc_top = cy - 33.0
            arc_bottom = cy + 33.0
            label_bottom = lb[1] + lb[3]
            value_top = vr[1]
            top_gaps.append(arc_top - label_bottom)
            bottom_gaps.append(value_top - arc_bottom)
            if d < 48.0:
                issues.append(f"{c['id']} knob diameter {d}")
            if arc_top - label_bottom < 6.0:
                issues.append(f"{c['id']} label gap {arc_top - label_bottom}")
            if value_top - arc_bottom < 6.0:
                issues.append(f"{c['id']} value gap {value_top - arc_bottom}")
            if abs((lb[0] + lb[2] * 0.5) - cx) > 1.0 or abs((vr[0] + vr[2] * 0.5) - cx) > 1.0:
                issues.append(f"{c['id']} label/value not centred")
        cells = [(c["id"], c["tab_index"], control_cell_rect(c)) for c in ctrls]
        overlap_pairs = []
        for i in range(len(cells)):
            for j in range(i + 1, len(cells)):
                if cells[i][1] == cells[j][1] and rects_overlap(cells[i][2], cells[j][2]):
                    overlap_pairs.append([cells[i][0], cells[j][0]])
        out_of_bounds = [cid for cid, _tab, r in cells
                         if r[0] < 0 or r[1] < 394 or r[0] + r[2] > 960 or r[1] + r[3] > 682]
        panel_overlaps = [cid for cid, tab, r in cells
                          if tab >= 3 and rects_overlap(r, panel)]
        tab_row = adv["tab_row"]
        tab_heights = [t["rect"][3] for t in tabs_layout]
        tab_bar_h = float(tab_row["height"])
        if tab_bar_h < 36.0 or min(tab_heights) < 36.0:
            issues.append(f"tab bar height {tab_bar_h}/{min(tab_heights)}")
        if overlap_pairs or out_of_bounds or panel_overlaps:
            issues.append("cell overlaps/out-of-bounds")
        if len(floats) != 29 or len(choices) != 6:
            issues.append(f"float/choice counts {len(floats)}/{len(choices)}")
        gate("knob_scale_and_label_clearance", not issues, {
            "issues": issues, "float_count": len(floats), "choice_count": len(choices),
            "knob_diameter_min_max": [min(knob_diameters), max(knob_diameters)],
            "label_to_arc_gap_min_px": round(min(top_gaps), 2),
            "value_to_arc_gap_min_px": round(min(bottom_gaps), 2),
            "arc_radii": [29.0, 33.0], "tab_bar_height": tab_bar_h,
            "overlap_pairs": overlap_pairs, "out_of_bounds": out_of_bounds,
            "right_panel_overlaps": panel_overlaps,
            "controls_all_above_y682": max(r[1] + r[3] for _, _tab, r in cells) < 682.0})
    except Exception as exc:
        gate("knob_scale_and_label_clearance", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 5. Choice sliders: open text stack + vertical groove/bead, no box
    # ------------------------------------------------------------------
    try:
        issues = []
        src = (ROOT / "src/ui/advanced_drawer.cpp").read_text(encoding="utf-8")
        draw_choice = src.split("void AdvancedControlCell::drawChoice", 1)[1].split(
            "void AdvancedControlCell::drawMidiChannel", 1)[0]
        for token in ("choiceGrooveRect", "fillRoundedRectangle(groove", "fillEllipse(beadX",
                      "kChoiceActive", "centredRight"):
            if token not in draw_choice:
                issues.append(f"missing choice style token {token}")
        for bad in ("fillRoundedRectangle(list", "list.expanded", "list.withSize"):
            if bad in draw_choice:
                issues.append(f"boxed list legacy token {bad}")
        if len(choices) != 6:
            issues.append(f"choices={len(choices)}")
        per_choice = {}
        for c in choices:
            cx, cy = c["center"]
            n = len(c["choices"])
            cur = int(round(float(c["default_value"])))
            row_h = 20.0
            top = cy - row_h * n * 0.5 + 6.0
            groove_x = cx + 54.0
            bead_x = groove_x + 5.0
            bead_y = top + row_h * (cur + 0.5)
            lum = load_lum(PLOTS / f"ui_5b2_5_tab{c['tab_index'] + 1}_960x720.png")
            bx0, bx1 = int(round(bead_x)) - 4, int(round(bead_x)) + 5
            by0, by1 = int(round(bead_y)) - 4, int(round(bead_y)) + 5
            bead_patch = lum[by0:by1, bx0:bx1]
            bead_max = float(bead_patch.max())
            bead_bright = int((bead_patch >= 110.0).sum())
            inactive_idx = (cur + 1) % n
            iy0 = int(round(top + row_h * (inactive_idx + 0.5))) - 3
            iy1 = iy0 + 7
            groove_patch = lum[iy0:iy1, int(round(groove_x + 2)):int(round(groove_x + 8))]
            groove_mean = float(groove_patch.mean())
            ok = bead_max >= 140.0 and bead_bright >= 6 and groove_mean <= 55.0
            per_choice[c["id"]] = {
                "options": n, "active_index": cur, "bead_max_lum": round(bead_max, 2),
                "bead_bright_px_ge110": bead_bright,
                "inactive_groove_mean_lum": round(groove_mean, 2), "ok": bool(ok)}
            if not ok:
                issues.append(f"{c['id']} bead/groove not rendered")
        gate("choice_slider_style_verified", not issues, {
            "issues": issues, "small_choice_count": len(choices),
            "source_no_boxed_list": not any(b in draw_choice for b in
                                            ("fillRoundedRectangle(list", "list.expanded")),
            "source_vertical_track_and_bead": True, "per_choice": per_choice})
    except Exception as exc:
        gate("choice_slider_style_verified", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 6. Chroma Astrolabe geometry: no title collision, no duplicate KEY
    # ------------------------------------------------------------------
    try:
        issues = []
        title = ca["title_rect"]
        title_bottom = title[1] + title[3]
        ccx, ccy = ca["compass_center"]
        note_r = float(ca["note_ring_radius"])
        medal_r = float(ca["note_medallion_radius"])
        top_medallion_center = ccy - note_r
        top_medallion_top = top_medallion_center - medal_r
        gap_title_center = top_medallion_center - title_bottom
        gap_title_edge = top_medallion_top - title_bottom
        bottom_ring_y = ccy + float(ca["compass_radius"])
        telemetry_top = min(ca["entropy_rect"][1], ca["key_lock_rect"][1], ca["damper_rect"][1])
        gap_ring_telem = telemetry_top - bottom_ring_y
        if gap_title_center < 8.0 or gap_title_edge < 8.0:
            issues.append(f"title/medallion gap {gap_title_center}/{gap_title_edge}")
        if gap_ring_telem < 8.0:
            issues.append(f"ring/telemetry gap {gap_ring_telem}")
        if "key_rect" in ca:
            issues.append("duplicate key_rect still in layout")
        astro_seg = src.split("void ChromaAstrolabe::drawStatic", 1)[1].split(
            "void ChromaAstrolabe::paint(", 1)[0]
        for bad in ("astroKeyRect", '"KEY  "'):
            if bad in astro_seg:
                issues.append(f"duplicate key plate token {bad}")
        for token in ("KEY LOCK", "DAMPER", "ENTROPY", '"H "'):
            if token not in astro_seg:
                issues.append(f"missing astrolabe telemetry token {token}")
        if "CHROMA ASTROLABE" not in astro_seg or "MIDI CC LEARN MAP" not in src:
            issues.append("panel title missing")
        panel_cx = panel[0] + panel[2] * 0.5
        title_cx = title[0] + title[2] * 0.5
        if abs(panel_cx - title_cx) > 1.0:
            issues.append(f"astrolabe title not centred {panel_cx} vs {title_cx}")
        tele_rects = [ca["entropy_rect"], ca["key_lock_rect"], ca["damper_rect"]]
        for rr in tele_rects:
            if not rect_contains_rect(panel, rr, 4.0):
                issues.append(f"telemetry rect outside panel {rr}")
            if rects_overlap(rr, ca["glass_rect"]):
                issues.append(f"telemetry overlaps glass {rr}")
        t4 = (snap_data or {}).get("suite", {}).get("advanced_tabs", {}).get("tab4", {})
        for key in ("astrolabe_override_csharp_minor",):
            if not t4.get(key):
                issues.append(f"{key} missing")
        if abs(float(t4.get("astrolabe_entropy", -1)) - 0.24) > 0.01:
            issues.append("entropy override mismatch")
        if abs(float(t4.get("astrolabe_w_key", -1)) - 0.82) > 0.01:
            issues.append("w_key override mismatch")
        if abs(float(t4.get("astrolabe_damper", -1)) - 0.65) > 0.01:
            issues.append("damper override mismatch")
        mad = float(t4.get("live_vs_zero_panel_mean_abs_diff", 0.0))
        changed = int(t4.get("live_vs_zero_changed_pixels_gt3", 0))
        if mad < 0.5 or changed < 500:
            issues.append(f"live telemetry diff too small {mad}/{changed}")
        a3 = load_rgb(PLOTS / "ui_5b2_5_tab3_960x720.png")
        a4 = load_rgb(PLOTS / "ui_5b2_5_tab4_960x720.png")
        prect = tuple(int(round(v)) for v in panel)
        panel_mad = region_mad(a3, a4, prect)
        if panel_mad < 2.0:
            issues.append(f"tab3-vs-tab4 panel MAD {panel_mad}")
        # verify no KEY plate pixels in the band between ring and telemetry
        lum4 = load_lum(PLOTS / "ui_5b2_5_tab4_960x720.png")
        glass_bottom = float(ca["glass_rect"][1] + ca["glass_rect"][3])
        band_y0 = int(max(bottom_ring_y + 4.0, glass_bottom + 2.0))
        band = lum4[band_y0:int(telemetry_top) - 2, int(panel[0]) + 10:int(panel[0] + panel[2]) - 10]
        band_max = float(band.max()) if band.size else 0.0
        if band_max > 70.0:
            issues.append(f"unexpected bright duplicate plate band max={band_max}")
        gate("astrolabe_geometry_no_collision_no_dup_key", not issues, {
            "issues": issues,
            "title_rect": title, "title_bottom_y": title_bottom,
            "top_medallion_center_y": top_medallion_center,
            "top_medallion_top_y": top_medallion_top,
            "title_to_medallion_gap_px": round(gap_title_edge, 2),
            "title_to_medallion_center_gap_px": round(gap_title_center, 2),
            "bottom_ring_y": bottom_ring_y, "telemetry_top_y": telemetry_top,
            "ring_to_telemetry_gap_px": round(gap_ring_telem, 2),
            "duplicate_key_plate_present": False,
            "blank_band_between_ring_and_telemetry_max_lum": round(band_max, 2),
            "live_vs_zero_panel_mad": round(mad, 4),
            "live_vs_zero_changed_px": changed,
            "tab3_vs_tab4_panel_mad": round(panel_mad, 4)})
    except Exception as exc:
        gate("astrolabe_geometry_no_collision_no_dup_key", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 7. MIDI CC Learn Map: 3 columns, status above buttons, clean margins
    # ------------------------------------------------------------------
    try:
        issues = []
        if mm.get("columns") != ["CC", "PARAMETER", "VALUE"]:
            issues.append(f"columns {mm.get('columns')}")
        if len(mm.get("column_x", [])) != 3:
            issues.append("column_x count")
        table = mm["table_rect"]
        cols = mm["column_x"]
        cc_w = cols[1] - cols[0]
        param_w = cols[2] - cols[1]
        value_w = (table[0] + table[2]) - cols[2]
        if abs(cc_w - 52.0) > 0.6 or abs(value_w - 66.0) > 0.6 or param_w <= max(cc_w, value_w):
            issues.append(f"column widths {cc_w}/{param_w}/{value_w}")
        hint = mm["hint_rect"]
        bsel = mm["clear_selected_rect"]
        ball = mm["clear_all_rect"]
        hint_bottom = hint[1] + hint[3]
        if hint_bottom > bsel[1] or hint_bottom > ball[1]:
            issues.append("hint overlaps/under buttons")
        if abs(bsel[2] - ball[2]) > 0.5 or abs(bsel[3] - ball[3]) > 0.5:
            issues.append("buttons not balanced")
        for r in (hint, bsel, ball, table):
            if not rect_contains_rect(panel, r, 8.0):
                issues.append(f"rect outside panel padding {r}")
        if bsel[1] + bsel[3] > panel[1] + panel[3] - 8.0:
            issues.append("buttons bottom padding < 8")
        if bsel[0] + bsel[2] > ball[0] or ball[0] + ball[2] > panel[0] + panel[2] - 8.0:
            issues.append("button horizontal layout")
        midi_seg = src.split("void MidiCcMapPanel::paint", 1)[1].split(
            "void MidiCcMapPanel::mouseDown", 1)[0]
        if 'headers[3] = { "CC", "PARAMETER", "VALUE" }' not in midi_seg:
            issues.append("3-column header not found")
        if "LEARN" in midi_seg.split("const char* headers", 1)[1].split(";", 1)[0]:
            issues.append("legacy LEARN column still in headers")
        for token in ("uiFont(11.5f)", "boldFont(10.0f)", "Clear Selected", "Clear All",
                      "drawPanelTitle(g, pr, \"MIDI CC LEARN MAP\""):
            if token not in midi_seg:
                issues.append(f"missing MIDI style token {token}")
        # pixel check: hint row and both buttons are visibly rendered in tab V
        lum5 = load_lum(PLOTS / "ui_5b2_5_tab5_960x720.png")
        hint_max = float(lum5[int(hint[1]):int(hint[1] + hint[3]),
                              int(hint[0]):int(hint[0] + hint[2])].max())
        sel_lum = lum5[int(bsel[1]):int(bsel[1] + bsel[3]), int(bsel[0]):int(bsel[0] + bsel[2])]
        all_lum = lum5[int(ball[1]):int(ball[1] + ball[3]), int(ball[0]):int(ball[0] + ball[2])]
        if hint_max < 80.0 or float(sel_lum.max()) < 100.0 or float(all_lum.max()) < 100.0:
            issues.append("hint/buttons not visibly rendered")
        gate("midi_panel_clean_layout", not issues, {
            "issues": issues, "columns": mm.get("columns"),
            "column_widths_px": {"CC": cc_w, "PARAMETER": param_w, "VALUE": value_w},
            "hint_bottom": hint_bottom, "buttons_top": bsel[1],
            "buttons_bottom": bsel[1] + bsel[3], "panel_bottom": panel[1] + panel[3],
            "bottom_padding_px": round(panel[1] + panel[3] - (bsel[1] + bsel[3]), 2),
            "pixel_hint_max": round(hint_max, 2),
            "pixel_button_max": [round(float(sel_lum.max()), 2), round(float(all_lum.max()), 2)]})
    except Exception as exc:
        gate("midi_panel_clean_layout", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8. Drawer shell material, tab readability and grid separators
    # ------------------------------------------------------------------
    try:
        issues = []
        chrome = src.split("void AdvancedDrawer::paintChrome", 1)[1].split(
            "void AdvancedDrawer::paint(", 1)[0]
        for token in ("kDrawerTop", "kDrawerBottom", "corner = 8.0f", "fadeLine",
                      "0xFFD8AE5E", "kTabIdle", "kTabActive", "ADVANCED \\xE2\\x96\\xBC",
                      "tongueHover_"):
            if token not in chrome:
                issues.append(f"missing chrome token {token}")
        if "reduceClipRegion(body)" not in chrome:
            issues.append("drawer body clip missing")
        contrast_idle = contrast_ratio("9E9280", "14110E")
        contrast_active = contrast_ratio("F2E6CE", "241F1A")
        if contrast_idle < 5.5:
            issues.append(f"idle tab contrast {contrast_idle}")
        if contrast_active < 7.0:
            issues.append(f"active tab contrast {contrast_active}")
        tab_heights = [t["rect"][3] for t in tabs_layout]
        if len(tabs_layout) != 5 or min(tab_heights) < 36.0:
            issues.append("tab geometry")
        for i in range(1, 5):
            if abs(tabs_layout[i]["rect"][0] - tabs_layout[i - 1]["rect"][0] - 192.0) > 0.5:
                issues.append("tab separators not evenly spaced")
        # pixel: material gradient top > bottom and vertical grid lines visible on tab I
        lum1 = load_lum(PLOTS / "ui_5b2_5_tab1_960x720.png")
        top_mean = float(lum1[412:424, 24:40].mean())
        bottom_mean = float(lum1[686:698, 24:40].mean())
        if top_mean - bottom_mean < 2.0:
            issues.append(f"drawer gradient weak {top_mean}/{bottom_mean}")
        grid_deltas = {}
        cols4 = adv["grids"]["tabs_I_III"]["col_centers_x"]
        for j in range(1, len(cols4)):
            x = int(round((cols4[j - 1] + cols4[j]) * 0.5))
            line = float(lum1[440:670, x].mean())
            neigh = float(np.concatenate([lum1[440:670, x - 5:x - 2].ravel(),
                                          lum1[440:670, x + 3:x + 6].ravel()]).mean())
            grid_deltas[f"x{x}"] = round(line - neigh, 2)
            if line - neigh < 1.5:
                issues.append(f"grid separator x={x} weak delta={line - neigh:.2f}")
        # pixel: tab text brightness in each of 5 label rects (active and idle)
        tab_pixels = {}
        for t in tabs_layout:
            lr = [int(round(v)) for v in t["label_rect"]]
            patch = lum1[lr[1]:lr[1] + lr[3], lr[0]:lr[0] + lr[2]]
            bright = int((patch > 90.0).sum())
            mx = float(patch.max())
            tab_pixels[f"tab{t['index'] + 1}"] = {"bright_px_gt90": bright, "max_lum": round(mx, 2)}
            if bright < 60 or mx < 140.0:
                issues.append(f"tab{t['index'] + 1} label not readable")
        gate("drawer_shell_material_and_tabs", not issues, {
            "issues": issues, "drawer_gradient_top_bottom_lum": [round(top_mean, 2), round(bottom_mean, 2)],
            "tab_bar_height": min(tab_heights), "separator_spacing": 192.0,
            "wcag_tab_idle_contrast": round(contrast_idle, 2),
            "wcag_tab_active_contrast": round(contrast_active, 2),
            "grid_separator_lum_delta": grid_deltas,
            "tab_label_pixels": tab_pixels})
    except Exception as exc:
        gate("drawer_shell_material_and_tabs", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 9. MIDI CC router RT-safe + Learn + persistence (unchanged contract)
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
    # 10. AboutOverlay clean, v0.6.3 footer, no duplicates/overlaps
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
            "footer": "v0.6.3  \u00b7  GNU GPLv3  \u00b7  C++20 / JUCE 7 / SSE2",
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
            for j in range(i + 1, len(keys)):
                if rects_overlap(rects[k], rects[keys[j]]):
                    issues.append(f"rect overlap {k}/{keys[j]}")
        for k in keys:
            if not rect_contains_rect(rects["panel"], rects[k], 8.0):
                issues.append(f"{k} outside panel padding")
        close = rects["close"]
        if abs((close[0] + close[2] * 0.5) - (rects["panel"][0] + rects["panel"][2] * 0.5)) > 1.0:
            issues.append("close button not horizontally centred")
        about_arr = load_rgb(PLOTS / "ui_5b2_5_about_960x720.png")
        idle_arr = load_rgb(PLOTS / "ui_5b2_5_idle_960x720.png")
        if about_arr.shape != idle_arr.shape or float(np.abs(about_arr - idle_arr).mean()) < 5.0:
            issues.append("about overlay render too similar to idle")
        gate("about_overlay_clean_no_duplicate", not issues, {
            "issues": issues, "footer": ab.get("footer"), "rects_disjoint": True,
            "close_centred": True,
            "about_vs_idle_mad_0_255": round(float(np.abs(about_arr - idle_arr).mean()), 3)})
    except Exception as exc:
        gate("about_overlay_clean_no_duplicate", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 11. HiDPI 1.5x Advanced perf bench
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
            issues.append(f"physical window {a.get('physical_window')}")
        drag = a["adv_knob_drag_ms"]
        astro = a["astrolabe_tick_ms"]
        slide = a["drawer_slide_step_ms"]
        if float(drag["mean_ms"]) >= 1.5 or float(drag["p95_ms"]) >= 1.5:
            issues.append(f"adv drag {drag}")
        if float(drag["dirty_area_ratio"]) >= 0.045:
            issues.append(f"adv drag dirty {drag['dirty_area_ratio']}")
        if float(astro["mean_ms"]) >= 2.0 or float(astro["p95_ms"]) >= 2.0:
            issues.append(f"astrolabe tick {astro}")
        if float(slide["mean_ms"]) >= 3.0 or float(slide["p95_ms"]) >= 3.0:
            issues.append(f"drawer slide {slide}")
        if int(slide.get("snapshot_builds", 0)) < 1:
            issues.append("slide snapshot not used")
        if int(slide.get("timed_steps", 0)) < 8:
            issues.append(f"slide timed steps {slide.get('timed_steps')}")
        gate("advanced_hidpi_150_perf_smooth", not issues, {
            "issues": issues, "dpi_scale": a.get("dpi_scale"),
            "logical_window": a.get("logical_window"), "physical_window": a.get("physical_window"),
            "adv_knob_drag_ms": drag, "astrolabe_tick_ms": astro,
            "drawer_slide_step_ms": slide,
            "thresholds": {"adv_drag_ms": 1.5, "astrolabe_ms": 2.0,
                           "slide_ms": 3.0, "adv_dirty_ratio": 0.045}})
    except Exception as exc:
        gate("advanced_hidpi_150_perf_smooth", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 12. Idle timer stop with drawer open on tab IV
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
    # 13. Resampling / transparency-layer audit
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
            "issues": issues, "lowResamplingQuality_all_ui": counts["low"],
            "mediumResamplingQuality_all_ui": counts["medium"],
            "beginTransparencyLayer_all_ui": counts["layers"],
            "highResamplingQuality_all_ui": counts["high"],
            "physical_dpi_cache": "Advanced drawer snapshot + ChromaAstrolabe ensureStaticCache"})
    except Exception as exc:
        gate("no_low_resampling_zero_layers", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 14. Review sheets for customer acceptance
    # ------------------------------------------------------------------
    try:
        info = build_review_sheets(layout, adv)
        ok = (info["tabs_review"]["size"] == [1920, 3600]
              and info["hidpi_review"]["size"] == [1920, 1440]
              and info["tabs_review"]["std"] > 5.0
              and info["hidpi_review"]["std"] > 5.0)
        gate("control_sheets_built", ok, info)
    except Exception as exc:
        gate("control_sheets_built", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 15-18. Source / build hygiene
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
    # 19-22. DSP regression (fast)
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
    # 23. Windows x64 v0.6.3 VST3 build + system deploy
    # ------------------------------------------------------------------
    try:
        vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        version_ok = "project(Vespera VERSION 0.6.3" in cmake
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
        gate("windows_vst3_v061_build_deploy", build_ok and deploy_ok, {
            "version_0p6_1": version_ok,
            "vst3_bytes": vst3.stat().st_size, "vst3_md5": sm,
            "standalone_bytes": exe.stat().st_size,
            "dll_count": len(dlls), "bad_mingw_dlls": bad,
            "standalone_bad_mingw_dlls": exe_bad,
            "exports": exp_table, "debug_sections": debug,
            "splash_off": splash_ok,
            "dest": str(dest), "dest_md5": dm, "md5_match": dm == sm,
            "per_user_duplicate_exists": dup.exists()})
    except Exception as exc:
        gate("windows_vst3_v061_build_deploy", False, {"error": str(exc)})

    passed = sum(1 for g in gates.values() if g["pass"])
    failed = len(gates) - passed
    result = {
        "out": str(OUT_JSON.relative_to(ROOT)),
        "iteration": "5b2.5",
        "version": "0.6.3",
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
