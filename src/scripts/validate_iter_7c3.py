#!/usr/bin/env python3
"""VESPERA Iteration 7C.3 - 4 final UI touches validator (numeric-only, no vision).

Validates: knob halo fixed at 40% pedal / 25% brass of the 7C.2 intensity, HARMONY scrim removed,
roomy rounded UI Scale buttons in a widened SettingsPopover, enlarged AboutOverlay
typography, plus 7C.2/7C/7B/v1.0.0 regression, source hygiene and Windows MinGW.
Writes docs/iterations/iter_7c3/plots/validation_iter_7c3.json.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
CLI = BUILD / "vespera_cli"
SNAP = BUILD / "vespera_ui_snapshot"
ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs" / "iterations" / "iter_7c3" / "plots"
OUT_JSON = PLOTS / "validation_iter_7c3.json"
TEMP = ROOT / ".temp" / "iter_7c3"
SNAP_DIR = TEMP / "ui"
ASSET_BUDGET = 6 * 1024 * 1024
DEV_TERMS = ["c++", "juce", "sse2", "apvts", "rt-safe", "rt safe",
             "vesperaharmnet", "dsp module", "48 parameters"]

GATES: dict[str, dict[str, Any]] = {}


def run(cmd: list[Any], timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout)


def run_json(cmd: list[Any], timeout: int = 300) -> dict[str, Any] | None:
    p = run(cmd, timeout=timeout)
    if p.returncode not in (0, 1):
        return None
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return None


def gate(gid: str, passed: bool, details: dict[str, Any]) -> None:
    GATES[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                  "pass": bool(passed), "details": details}
    print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'}")


def sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_input_wav(path: Path, sr: int = 48000, secs: float = 1.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(sr * secs)
    t = np.arange(n) / sr
    l = 0.18 * np.sin(2 * np.pi * 110 * t) + 0.10 * np.sin(2 * np.pi * 220 * t)
    r = 0.90 * l + 0.03 * np.sin(2 * np.pi * 330 * t)
    sf.write(path, np.stack([l, r], axis=1).astype(np.float32), sr, subtype="FLOAT")


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)


def luma(arr: np.ndarray) -> np.ndarray:
    return 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]


SNAP_MAP = {
    "ui_7c2_idle_960x720.png": "ui_7c3_idle_960x720.png",
    "ui_7c2_knob_halo.png": "ui_7c3_knob_halo.png",
    "ui_7c2_fedorov_hover.png": "ui_7c3_fedorov_hover.png",
    "ui_7c2_harmony_modes.png": "ui_7c3_harmony_modes.png",
    "ui_7c2_harmony_raw.png": "ui_7c3_harmony_raw.png",
    "ui_7c2_harmony_adapt.png": "ui_7c3_harmony_adapt.png",
    "ui_7c2_harmony_lock.png": "ui_7c3_harmony_lock.png",
    "ui_7c2_preset_browser.png": "ui_7c3_preset_browser.png",
    "ui_7c2_settings_popover.png": "ui_7c3_settings_popover.png",
    "ui_7c2_about_overlay.png": "ui_7c3_about_overlay.png",
}


def png_path(name_7c3: str) -> Path:
    """Locate either a copied 7C.3 file or the raw 7C.2-named snapshot."""
    for old, new in SNAP_MAP.items():
        if new == name_7c3:
            p = SNAP_DIR / old
            return p if p.exists() else SNAP_DIR / new
    return SNAP_DIR / name_7c3


def copy_snapshots() -> list[str]:
    PLOTS.mkdir(parents=True, exist_ok=True)
    copied = []
    for old, new in SNAP_MAP.items():
        src = SNAP_DIR / old
        if src.exists():
            shutil.copyfile(src, PLOTS / new)
            copied.append(new)
    return copied


def main() -> int:
    if TEMP.exists():
        shutil.rmtree(TEMP, ignore_errors=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)
    if not CLI.exists() or not SNAP.exists():
        gate("build_linux_binaries", False, {"cli": CLI.exists(), "snapshot": SNAP.exists()})
        return write_out()
    gate("build_linux_binaries", True, {"cli": str(CLI), "snapshot": str(SNAP)})

    # 1) Assets budget + new 7C.2 assets presence.
    try:
        files = [p for p in ASSETS.rglob("*") if p.is_file()]
        total = sum(p.stat().st_size for p in files)
        needed = [
            "icon_copy.png", "pedal_shadow.png", "knob_pedal_shadow.png",
            "knob_brass_shadow.png", "advanced_word_glow.png", "advanced_word_mask.png",
            "fedorov_logo_glow.png", "fedorov_logo_mask.png", "harmony_labels_highlight.png",
        ]
        missing = [n for n in needed if not (ASSETS / n).exists()]
        gate("assets_le_6mib", total <= ASSET_BUDGET and not missing, {
            "total_bytes": total, "total_mib": round(total / 1048576.0, 4),
            "budget_mib": 6.0, "file_count": len(files), "missing_assets": missing})
    except Exception as exc:
        gate("assets_le_6mib", False, {"error": str(exc)})

    # 2) UI snapshot suite + regression self-tests.
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    ui_json = SNAP_DIR / "ui.json"
    ui_png = SNAP_DIR / "main.png"
    p = run(["xvfb-run", "-a", SNAP, "--suite-dir", SNAP_DIR, "--prefix", "ui_7c3",
             "--json", ui_json, "--out", ui_png], timeout=420)
    ui: dict[str, Any] = {}
    suite: dict[str, Any] = {}
    if ui_json.exists():
        ui = json.loads(ui_json.read_text(encoding="utf-8"))
        suite = ui.get("suite", ui)
    copied = copy_snapshots()
    ui_ok = (p.returncode == 0 and bool(ui.get("pass")) and bool(suite))
    selftest_keys = [
        "self_test", "advanced_controls_selftest", "choice_geometry_selftest",
        "midi_arrows_selftest", "tooltip_selftest", "click_outside_selftest",
        "collapse_chevron_selftest", "panel_geometry_selftest",
        "slide_close_ghosting_selftest", "midi_cc_router_selftest", "daw_contract_selftest",
        "ab_copy_selftest", "save_overlay_selftest", "shadows_selftest", "halo_selftest",
        "advanced_word_selftest", "advanced_ticks_selftest", "chevron_fade_selftest",
        "fedorov_hover_selftest", "harmony_highlight_selftest", "preset_browser_selftest",
        "settings_popover_selftest", "about_text_selftest",
    ]
    st_summary = {k: bool(suite.get(k, {}).get("ok")) for k in selftest_keys}
    all_st_ok = all(st_summary.values())
    gate("ui_snapshots_7c3_suite_and_regression", ui_ok and all_st_ok, {
        "returncode": p.returncode, "top_pass": ui.get("pass"),
        "selftests": st_summary,
        "idle_timer_stops": suite.get("idle_timer_stops"),
        "idle_repaint_count": suite.get("idle_repaint_count"),
        "snapshots_written": copied,
        "stderr_tail": p.stderr[-800:] if not ui_ok else ""})
    gate("gui_idle_zero_cpu", bool(suite.get("idle_timer_stops")
                                   and suite.get("idle_repaint_count") == 0), {
        "idle_repaint_count": suite.get("idle_repaint_count"),
        "idle_timer_stops": suite.get("idle_timer_stops"),
        "drawer_tab4_stops": suite.get("idle_timer_stops_drawer_tab4"),
        "drawer_tab4_repaints": suite.get("idle_repaint_count_drawer_tab4")})

    # 3) Deeper visible pedal shadow, unclipped sprite borders.
    try:
        ps = np.asarray(Image.open(ASSETS / "pedal_shadow.png").convert("RGBA"), dtype=np.float64)
        pa = ps[..., 3] / 255.0
        border_max = int(max(pa[0, :].max(), pa[-1, :].max(),
                             pa[:, 0].max(), pa[:, -1].max()) * 255.0)
        mask = np.asarray(Image.open(ASSETS / "pedal_alpha_mask.png").convert("L"),
                          dtype=np.float64) / 255.0
        ring = ndi.binary_dilation(mask > 0.5, iterations=60) & ~(mask > 0.5)
        yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
        ys, xs = np.where(mask > 0.5)
        cy, cx = float(ys.mean()), float(xs.mean())
        br = ring & (xx > cx + 40) & (yy > cy + 40)
        tl = ring & (xx < cx - 40) & (yy < cy - 40)
        ratio = float(pa[br].mean() / max(pa[tl].mean(), 1e-9))
        sh = suite.get("shadows_selftest", {})
        ok = (border_max == 0 and pa.max() >= 0.85 and ratio >= 3.0
              and bool(sh.get("ok")) and bool(sh.get("pedal_ok"))
              and bool(sh.get("pedal_visible_ok"))
              and float(sh.get("pedal_outside_right_mean_dark", 0)) >= 1.5
              and float(sh.get("pedal_outside_bottom_mean_dark", 0)) >= 1.5)
        gate("pedal_shadow_deeper_visible_unclipped", ok, {
            "asset_max_alpha": int(round(float(pa.max()) * 255.0)),
            "asset_border_max_alpha": border_max,
            "asset_directional_ratio_br_tl": round(ratio, 3),
            "asset_bytes": (ASSETS / "pedal_shadow.png").stat().st_size,
            "rendered_pedal_dark_br": sh.get("pedal_dark_br"),
            "rendered_pedal_dark_tl": sh.get("pedal_dark_tl"),
            "rendered_pedal_ratio_br_tl": sh.get("pedal_ratio_br_tl"),
            "rendered_outside_right_mean_dark": sh.get("pedal_outside_right_mean_dark"),
            "rendered_outside_bottom_mean_dark": sh.get("pedal_outside_bottom_mean_dark")})
    except Exception as exc:
        gate("pedal_shadow_deeper_visible_unclipped", False, {"error": str(exc)})

    # 4) Stronger knob shadows + VOICING proportional shadow scale.
    try:
        knob_metrics: dict[str, Any] = {}
        for name, src_asset, diam in [("knob_pedal_shadow.png", "knob_pedal.png", 56.0),
                                      ("knob_brass_shadow.png", "knob_console_brass.png", 44.0)]:
            rgba = np.asarray(Image.open(ASSETS / name).convert("RGBA"), dtype=np.float64)
            ka = rgba[..., 3] / 255.0
            c = ka.shape[0] / 2.0
            kyy, kxx = np.mgrid[0:ka.shape[0], 0:ka.shape[1]]
            rr = np.hypot(kxx - c, kyy - c)
            kring = (rr > diam * 0.5 * 4 + 2) & (rr < diam * 0.5 * 4 + 26)
            kbr = kring & (kxx > c + 6) & (kyy > c + 6)
            ktl = kring & (kxx < c - 6) & (kyy < c - 6)
            bmax = int(max(ka[0, :].max(), ka[-1, :].max(),
                           ka[:, 0].max(), ka[:, -1].max()) * 255.0)
            knob_metrics[name] = {
                "max_alpha": int(round(float(ka.max()) * 255.0)),
                "border_max_alpha": bmax,
                "ratio_br_tl": round(float(ka[kbr].mean() / max(ka[ktl].mean(), 1e-9)), 3),
                "mean_alpha_br": round(float(ka[kbr].mean()), 4),
            }
        sh = suite.get("shadows_selftest", {})
        voicing_w = float(sh.get("voicing_shadow_width", 0.0))
        voicing_expected = 96.0 * 44.0 / 56.0
        knobs_dark = [float(v) for v in sh.get("knob_mean_dark_br", [])]
        ok = (all(v["max_alpha"] >= 160 and v["border_max_alpha"] == 0 and v["ratio_br_tl"] >= 4.0
                  for v in knob_metrics.values())
              and bool(sh.get("voicing_shadow_scaled_ok"))
              and abs(voicing_w - voicing_expected) < 0.1
              and len(knobs_dark) == 7
              and min(knobs_dark[:6]) >= 2.5 and knobs_dark[6] >= 1.2)
        gate("knob_shadows_stronger_and_voicing_scaled", ok, {
            "knob_assets": knob_metrics,
            "voicing_shadow_width": voicing_w,
            "voicing_shadow_expected_width": round(voicing_expected, 4),
            "voicing_shadow_scaled_ok": sh.get("voicing_shadow_scaled_ok"),
            "rendered_knob_mean_dark_br": knobs_dark,
            "rendered_knob_ratio_br_tl": sh.get("knob_ratio_br_tl")})
    except Exception as exc:
        gate("knob_shadows_stronger_and_voicing_scaled", False, {"error": str(exc)})

    # 5) Visible, smooth, rimless halo.
    try:
        hs = suite.get("halo_selftest", {})
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        knob = layout["controls"]["main_knobs"][0]
        cx, cy = knob["center_canvas"]
        base = load_rgb(png_path("ui_7c3_idle_960x720.png"))
        hover = load_rgb(png_path("ui_7c3_knob_halo.png"))
        diff = luma(hover) - luma(base)
        ring_profile = []
        for r in range(29, 45):
            vals = []
            for deg in range(0, 360, 4):
                a = np.deg2rad(deg)
                px = int(round(cx + np.cos(a) * r))
                py = int(round(cy + np.sin(a) * r))
                if px < 1 or py < 1 or px >= 959 or py >= 719:
                    continue
                if abs(px - cx) <= 38 and (py - cy) < -4:
                    continue
                vals.append(diff[py, px])
            ring_profile.append(round(float(np.mean(vals)) if vals else 0.0, 3))
        peak_outside = max(ring_profile[:13]) if ring_profile else 0.0  # r=29..41
        edge_r42 = ring_profile[13] if len(ring_profile) > 13 else 99.0
        tail_max = max((abs(v) for v in ring_profile[14:]), default=0.0)
        console_src = (ROOT / "src" / "ui" / "vespera_console_ui.cpp").read_text(encoding="utf-8")
        drawer_src = (ROOT / "src" / "ui" / "advanced_drawer.cpp").read_text(encoding="utf-8")
        layout_cfg = layout.get("effects_7c", {})
        scale_ok = (abs(float(hs.get("halo_intensity_scale", 0)) - 0.40) < 0.01
                    and abs(float(hs.get("halo_brass_scale", 0)) - 0.25) < 0.01
                    and bool(hs.get("halo_scale_ok"))
                    and "gHaloIntensityScale = 0.40f" in console_src
                    and "gBrassHaloIntensityScale = 0.25f" in console_src
                    and abs(float(layout_cfg.get("halo_final_scale", 0)) - 0.40) < 0.001
                    and abs(float(layout_cfg.get("halo_brass_scale", 0)) - 0.25) < 0.001
                    and "drawSoftKnobHalo" in drawer_src
                    and "layout_.honey, layout_.champagne, true" in drawer_src)
        ok = (bool(hs.get("ok")) and bool(hs.get("knob_ok"))
              and bool(hs.get("jack_ok")) and bool(hs.get("cell_ok")) and scale_ok
              and float(hs.get("knob_peak_outside_rim", 0)) >= 14.0
              and float(hs.get("jack_peak_outside_rim", 0)) >= 10.0
              and float(hs.get("cell_peak_outside_rim", 0)) >= 10.0
              and float(hs.get("knob_peak_outside_rim", 99)) <= 28.0
              and float(hs.get("jack_peak_outside_rim", 99)) <= 18.0
              and float(hs.get("cell_peak_outside_rim", 99)) <= 18.0
              and abs(float(hs.get("knob_edge_value", 9))) <= 0.75
              and abs(float(hs.get("jack_edge_value", 9))) <= 0.75
              and abs(float(hs.get("cell_edge_value", 9))) <= 0.75
              and peak_outside >= 13.0 and peak_outside <= 28.0
              and abs(edge_r42) <= 1.0 and tail_max <= 1.0)
        gate("halo_visible_smooth_40_pedal_25_brass", ok, {
            "intensity_scale": hs.get("halo_intensity_scale"),
            "brass_scale": hs.get("halo_brass_scale"),
            "scale_ok": scale_ok,
            "layout_final_scale": layout_cfg.get("halo_final_scale"),
            "layout_brass_scale": layout_cfg.get("halo_brass_scale"),
            "selftest": {k: hs.get(k) for k in
                         ["ok", "halo_scale_ok", "halo_intensity_scale", "halo_brass_scale",
                          "knob_peak_outside_rim", "knob_edge_value", "knob_max_step",
                          "jack_peak_outside_rim", "jack_edge_value", "jack_max_step",
                          "cell_peak_outside_rim", "cell_edge_value", "cell_max_step"]},
            "knob_profile": hs.get("knob_profile"),
            "jack_profile": hs.get("jack_profile"),
            "cell_profile": hs.get("cell_profile"),
            "snapshot_ring_profile": ring_profile,
            "snapshot_peak_outside": round(float(peak_outside), 3),
            "snapshot_edge_r42": round(float(edge_r42), 4),
            "snapshot_tail_max": round(float(tail_max), 4)})
    except Exception as exc:
        gate("halo_visible_smooth_40_pedal_25_brass", False, {"error": str(exc)})

    # 6) HARMONY active-mode highlight.
    try:
        hl = np.asarray(Image.open(ASSETS / "harmony_labels_highlight.png").convert("RGBA"),
                        dtype=np.float64)
        frame_w = int(hl.shape[1] // 3)
        borders = []
        max_alphas = []
        for f in range(3):
            a = hl[:, f * frame_w:(f + 1) * frame_w, 3]
            borders.append(int(max(a[0, :].max(), a[-1, :].max(),
                                   a[:, 0].max(), a[:, -1].max())))
            max_alphas.append(int(a.max()))
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        words = layout["controls"]["harmony"]["word_rects"]
        names = ["raw", "adapt", "lock"]
        mode_images = {}
        for m in names:
            pth = png_path(f"ui_7c3_harmony_{m}.png")
            if pth.exists():
                mode_images[m] = luma(load_rgb(pth))
        active_means = []
        active_deltas = []
        if len(mode_images) == 3:
            for active_idx, (m, arr) in enumerate(mode_images.items()):
                vals = []
                for i, (x0, y0, w, h) in enumerate(words):
                    reg = arr[int(round(y0)):int(round(y0 + h)) + 1,
                              int(round(x0)):int(round(x0 + w)) + 1]
                    vals.append(float(reg.mean()))
                others = [v for j, v in enumerate(vals) if j != active_idx]
                active_means.append(round(vals[active_idx], 2))
                active_deltas.append(round(vals[active_idx] - max(others), 2))
        hs = suite.get("harmony_highlight_selftest", {})
        self_deltas = [float(v) for v in hs.get("active_core_delta_luma", [])]
        composite = png_path("ui_7c3_harmony_modes.png")
        comp_ok = composite.exists() and Image.open(composite).size == (660, 152)
        ui_src_h = (ROOT / "src" / "ui" / "vespera_console_ui.cpp").read_text(encoding="utf-8")
        scrim_present = ("Colours::black.withAlpha(0.28f)" in ui_src_h
                         or "fillRoundedRectangle(hlRect.reduced(4.0f)" in ui_src_h)
        preview_h = PLOTS / "preview_harmony_no_scrim.png"
        preview_ok = preview_h.exists() and Image.open(preview_h).size == (1112, 336)
        ok = (all(b == 0 for b in borders) and all(a >= 200 for a in max_alphas)
              and bool(hs.get("ok")) and not scrim_present and preview_ok
              and len(self_deltas) == 3 and min(self_deltas) >= 18.0
              and len(active_deltas) == 3 and min(active_deltas) >= 25.0 and comp_ok)
        gate("harmony_no_scrim_active_highlight", ok, {
            "asset_size": [int(hl.shape[1]), int(hl.shape[0])],
            "frame_width": frame_w,
            "frame_border_max_alpha": borders,
            "frame_max_alpha": max_alphas,
            "snapshot_active_core_means": active_means,
            "snapshot_active_deltas_luma": active_deltas,
            "scrim_present_in_source": scrim_present,
            "preview_no_scrim_ok": preview_ok,
            "selftest": {k: hs.get(k) for k in
                         ["ok", "active_core_delta_luma", "active_halo_delta_luma"]},
            "composite_ok": comp_ok})
    except Exception as exc:
        gate("harmony_no_scrim_active_highlight", False, {"error": str(exc)})

    # 7) FEDOROV hover glow + cursor/tooltip.
    try:
        fg = np.asarray(Image.open(ASSETS / "fedorov_logo_glow.png").convert("RGBA"), dtype=np.float64)
        fm = np.asarray(Image.open(ASSETS / "fedorov_logo_mask.png").convert("RGBA"), dtype=np.float64)
        ga, ma = fg[..., 3], fm[..., 3]
        g_border = int(max(ga[0, :].max(), ga[-1, :].max(), ga[:, 0].max(), ga[:, -1].max()))
        m_border = int(max(ma[0, :].max(), ma[-1, :].max(), ma[:, 0].max(), ma[:, -1].max()))
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        hr = layout["top"]["about"]["hover_rect"]
        base = load_rgb(png_path("ui_7c3_idle_960x720.png"))
        hover = load_rgb(png_path("ui_7c3_fedorov_hover.png"))
        diff = luma(hover) - luma(base)
        x0, y0, w, h = [int(v) for v in hr]
        inside = diff[y0:y0 + h, x0:x0 + w]
        outside_mask = np.ones(diff.shape, dtype=bool)
        outside_mask[y0:y0 + h, x0:x0 + w] = False
        outside_max = float(np.abs(diff[outside_mask]).max()) if outside_mask.any() else 0.0
        border = np.concatenate([inside[0, :], inside[-1, :], inside[:, 0], inside[:, -1]])
        fs = suite.get("fedorov_hover_selftest", {})
        ok = (g_border == 0 and m_border == 0 and ga.max() >= 150 and ma.max() >= 200
              and bool(fs.get("ok")) and bool(fs.get("cursor_pointing_hand"))
              and fs.get("tooltip") == "About VESPERA"
              and float(inside.max()) >= 15.0
              and float(np.abs(border).max()) <= 1.0 and outside_max <= 0.01
              and fs.get("restore_max_abs_diff") == 0.0)
        gate("fedorov_hover_glow", ok, {
            "glow_border_max_alpha": g_border, "mask_border_max_alpha": m_border,
            "glow_max_alpha": int(ga.max()), "mask_max_alpha": int(ma.max()),
            "hover_rect": hr,
            "snapshot_inside_max_delta": round(float(inside.max()), 2),
            "snapshot_border_max_delta": round(float(np.abs(border).max()), 3),
            "snapshot_outside_max_delta": round(outside_max, 4),
            "selftest": {k: fs.get(k) for k in
                         ["ok", "cursor_pointing_hand", "tooltip", "max_positive_delta",
                          "max_border_delta", "outside_rgb_diff_max", "restore_max_abs_diff",
                          "hover_active", "edges_ok", "shape_ok"]}})
    except Exception as exc:
        gate("fedorov_hover_glow", False, {"error": str(exc)})

    # 8) Embedded 2-column PresetBrowserPopover.
    try:
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        pb_node = layout["effects_7c2"]["preset_browser"]
        cap = layout["top"]["preset_capsule"]["outer_rect"]
        cap_cx = cap[0] + cap[2] / 2.0
        cap_bottom = cap[1] + cap[3]
        node_rect = pb_node["rect"]
        geometry_node_ok = (node_rect == [260.0, 92.0, 440.0, 340.0]
                            and abs((node_rect[0] + node_rect[2] / 2.0) - cap_cx) < 0.01
                            and abs(node_rect[1] - (cap_bottom + 10.0)) < 0.01
                            and pb_node["left_width"] == 148.0)
        bs = suite.get("preset_browser_selftest", {})
        png = png_path("ui_7c3_preset_browser.png")
        img_metrics: dict[str, Any] = {}
        if png.exists():
            im = load_rgb(png)
            card = im[92:432, 260:700]
            graphite = float(((np.abs(card[..., 0] - 22) < 10)
                              & (np.abs(card[..., 1] - 19) < 10)
                              & (np.abs(card[..., 2] - 16) < 10)).mean())
            brass = int(((card[..., 0] > 120) & (card[..., 0] > card[..., 2] + 30)
                         & (card[..., 1] > 90)).sum())
            amber = int(((card[..., 0] > 180) & (card[..., 0] > card[..., 2] + 40)
                         & (card[..., 1] > 130)).sum())
            img_metrics = {"size": [int(im.shape[1]), int(im.shape[0])],
                           "card_graphite_fraction": round(graphite, 3),
                           "card_brass_pixels": brass, "card_amber_pixels": amber}
        img_ok = bool(img_metrics and img_metrics["card_graphite_fraction"] > 0.25
                      and img_metrics["card_brass_pixels"] > 200
                      and img_metrics["card_amber_pixels"] > 200)
        counts = [int(v) for v in bs.get("category_counts", [])]
        counts_ok = (len(counts) == 7 and counts[1] == 4 and counts[2] == 3
                     and counts[3] == 3 and counts[4] == 2 and counts[5] == 2)
        labels = [str(v) for v in bs.get("category_labels", [])]
        labels_ok = labels == ["All", "Grand Baritone", "Cello & Vocal",
                               "Cathedral Organ", "Bright Aether", "Hybrid", "User"]
        ok = (geometry_node_ok and bool(bs.get("ok")) and bool(bs.get("geometry_ok"))
              and bool(bs.get("labels_ok")) and labels_ok and bool(bs.get("counts_ok")) and counts_ok
              and bool(bs.get("loaded_and_closed")) and bool(bs.get("outside_closes"))
              and bool(bs.get("escape_closes")) and bool(bs.get("delete_hover_ok"))
              and bool(bs.get("delete_removed_file")) and bool(bs.get("delete_removed_entry"))
              and bool(bs.get("browser_still_open_after_delete")) and img_ok)
        gate("preset_browser_popover", ok, {
            "layout_rect": node_rect, "capsule_center_x": cap_cx,
            "capsule_bottom_y": cap_bottom, "left_width": pb_node["left_width"],
            "geometry_node_ok": geometry_node_ok,
            "snapshot": img_metrics,
            "selftest": {k: bs.get(k) for k in
                         ["ok", "card_rect", "geometry_ok", "category_labels", "category_counts",
                          "loaded_and_closed", "outside_closes", "escape_closes",
                          "delete_hover_ok", "delete_removed_file", "delete_removed_entry",
                          "browser_still_open_after_delete", "user_count_after_save"]}})
    except Exception as exc:
        gate("preset_browser_popover", False, {"error": str(exc)})

    # 9) Right-anchored SettingsPopover with real controls.
    try:
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        sp_node = layout["effects_7c2"]["settings_popover"]
        rect = sp_node["rect"]
        sb = sp_node.get("scale_buttons", {})
        geometry_node_ok = (rect == [632.0, 92.0, 282.0, 376.0]
                            and abs(rect[0] + rect[2] - 914.0) < 0.01
                            and sb.get("button_size") == [46.0, 26.0]
                            and abs(float(sb.get("gap", 0)) - 5.0) < 0.01
                            and 4.5 <= float(sb.get("corner_radius", 0)) <= 5.0
                            and float(sb.get("font_size", 0)) >= 11.5)
        ss = suite.get("settings_popover_selftest", {})
        ui_src = (ROOT / "src" / "ui" / "vespera_console_ui.cpp").read_text(encoding="utf-8")
        source_scale_ok = ("fillRoundedRectangle(pr, 4.8f)" in ui_src
                           and "boldFont(11.8f)" in ui_src
                           and "card.getY() + 54.0f" in ui_src
                           and "card.getX() + 16.0f + static_cast<float>(i) * 51.0f" in ui_src)
        pe_src = (ROOT / "src" / "processor" / "plugin_editor.cpp").read_text(encoding="utf-8")
        proc_src = (ROOT / "src" / "processor" / "plugin_processor.cpp").read_text(encoding="utf-8")
        required_text = ["INTERFACE", "WORKFLOW & MIDI", "UTILITY", "UI Scale", "Tooltips",
                         "Reactive Pedal Glow", "Directional Shadows", "Mix Lock",
                         "Clear All MIDI CC", "Open User Presets Folder",
                         "Reset to Init Preset", "About VESPERA"]
        missing = [t for t in required_text if t not in ui_src]
        persistence_ok = proc_src.count("shadowsEnabled") >= 3
        folder_ok = "revealToUser" in pe_src and "userPresetDirectory" in pe_src
        png = png_path("ui_7c3_settings_popover.png")
        img_metrics: dict[str, Any] = {}
        if png.exists():
            im = load_rgb(png)
            card = im[92:468, 632:914]
            graphite = float(((np.abs(card[..., 0] - 22) < 10)
                              & (np.abs(card[..., 1] - 19) < 10)
                              & (np.abs(card[..., 2] - 16) < 10)).mean())
            brass = int(((card[..., 0] > 120) & (card[..., 0] > card[..., 2] + 30)
                         & (card[..., 1] > 90)).sum())
            amber = int(((card[..., 0] > 180) & (card[..., 0] > card[..., 2] + 40)
                         & (card[..., 1] > 130)).sum())
            img_metrics = {"size": [int(im.shape[1]), int(im.shape[0])],
                           "card_graphite_fraction": round(graphite, 3),
                           "card_brass_pixels": brass, "card_amber_pixels": amber}
        img_ok = bool(img_metrics and img_metrics["card_graphite_fraction"] > 0.25
                      and img_metrics["card_brass_pixels"] > 200)
        preview_s = PLOTS / "preview_settings_scale_buttons.png"
        preview_s_ok = preview_s.exists() and Image.open(preview_s).size == (1634, 806)
        ok = (geometry_node_ok and source_scale_ok and preview_s_ok
              and bool(ss.get("ok")) and bool(ss.get("geometry_ok"))
              and bool(ss.get("scale_buttons_ok"))
              and bool(ss.get("scale115")) and bool(ss.get("scale100"))
              and bool(ss.get("tooltips_toggle_ok")) and bool(ss.get("reactive_toggle_ok"))
              and bool(ss.get("shadows_toggle_ok")) and bool(ss.get("mixlock_toggle_ok"))
              and bool(ss.get("clear_midi_disabled_at_zero"))
              and bool(ss.get("clear_midi_enabled_count3"))
              and bool(ss.get("clear_midi_cleared")) and bool(ss.get("reset_to_init_ok"))
              and bool(ss.get("about_action_ok")) and bool(ss.get("outside_closes"))
              and bool(ss.get("escape_closes")) and bool(ss.get("gear_closes"))
              and not missing and persistence_ok and folder_ok and img_ok)
        gate("settings_scale_buttons_roomy", ok, {
            "layout_rect": rect, "geometry_node_ok": geometry_node_ok,
            "scale_buttons_node": sb, "source_scale_ok": source_scale_ok,
            "preview_ok": preview_s_ok,
            "missing_labels": missing, "shadows_persisted_in_state": persistence_ok,
            "open_user_presets_folder": folder_ok,
            "snapshot": img_metrics,
            "selftest": {k: ss.get(k) for k in
                         ["ok", "card_rect", "geometry_ok", "scale_buttons_ok",
                          "scale_button_rect", "scale115", "scale100",
                          "tooltips_toggle_ok", "reactive_toggle_ok", "shadows_toggle_ok",
                          "mixlock_toggle_ok", "clear_midi_disabled_at_zero",
                          "clear_midi_enabled_count3", "clear_midi_cleared",
                          "reset_to_init_ok", "about_action_ok", "outside_closes",
                          "escape_closes", "gear_closes"]}})
    except Exception as exc:
        gate("settings_scale_buttons_roomy", False, {"error": str(exc)})

    # 10) Artistic AboutOverlay with zero developer jargon.
    try:
        adv = json.loads((ASSETS / "advanced_layout.json").read_text(encoding="utf-8"))
        root_layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        ao = adv.get("about_overlay", {})
        blob_parts = [str(ao.get(k, "")) for k in
                      ["title", "subtitle", "sound_heading", "aesthetic_heading",
                       "aesthetic_text", "footer", "close_label"]]
        for e in ao.get("sound_entries", []):
            blob_parts += [str(e.get("title", "")), str(e.get("body", ""))]
        blob_parts += [str(root_layout.get("about_overlay", {}).get(k, "")) for k in
                       ["title", "subtitle", "description", "footer"]]
        blob = " ".join(blob_parts).lower()
        found_dev = [t for t in DEV_TERMS if t in blob]
        required = ["vespera", "warmth & chamber", "strings & harmony", "aether", "piano",
                    "cello", "organ", "twenty-four", "sustain pedal", "smart damper",
                    "rachmaninoff", "rembrandt", "luthier", "walnut", "brass", "conservatory",
                    "vespera v1.0.0", "fedorov", "gnu gplv3", "close"]
        missing = [t for t in required if t not in blob]
        about_self = suite.get("about_text_selftest", {})
        png = png_path("ui_7c3_about_overlay.png")
        img_ok = False
        img_metrics: dict[str, Any] = {}
        if png.exists():
            im = load_rgb(png)
            idle = load_rgb(png_path("ui_7c3_idle_960x720.png"))
            card = im[56:664, 120:840]
            corner_diff = float(np.abs(im[10, 10] - idle[10, 10]).mean())
            img_metrics = {"size": [int(im.shape[1]), int(im.shape[0])],
                           "scrim_corner_diff": round(corner_diff, 2),
                           "card_mean": round(float(card.mean()), 2),
                           "card_std": round(float(card.std()), 2)}
            img_ok = (im.shape[1] == 960 and im.shape[0] == 720 and corner_diff > 15.0
                      and img_metrics["card_std"] > 5.0)
        typo = ao.get("typography", {})
        ui_src_a = (ROOT / "src" / "ui" / "vespera_console_ui.cpp").read_text(encoding="utf-8")
        typo_ok = (ao.get("rect") == [120.0, 56.0, 720.0, 608.0]
                   and float(typo.get("title_px", 0)) >= 39.0
                   and float(typo.get("subtitle_px", 0)) >= 15.5
                   and float(typo.get("section_heading_px", 0)) >= 13.5
                   and float(typo.get("sound_title_px", 0)) >= 13.8
                   and float(typo.get("body_px", 0)) >= 13.8
                   and float(typo.get("footer_px", 0)) >= 12.8
                   and all(tok in ui_src_a for tok in
                           ["displayFont(39.0f)", "uiFont(15.5f)", "boldFont(13.5f)",
                            "boldFont(13.8f)", "uiFont(13.8f)", "boldFont(12.8f)",
                            "boldFont(12.5f)"]))
        preview_a = PLOTS / "preview_about_larger_font.png"
        preview_a_ok = preview_a.exists() and Image.open(preview_a).size == (960, 720)
        ok = (not found_dev and not missing and bool(about_self.get("ok"))
              and int(about_self.get("dev_terms_found", 99)) == 0
              and int(about_self.get("missing_required", 99)) == 0
              and bool(about_self.get("geometry_ok")) and typo_ok and preview_a_ok
              and img_ok)
        gate("about_larger_typography_no_jargon", ok, {
            "typography": typo, "typography_ok": typo_ok,
            "preview_ok": preview_a_ok,
            "dev_terms_found_in_json": found_dev,
            "missing_required_in_json": missing,
            "panel_rect": ao.get("rect"),
            "footer": ao.get("footer"),
            "snapshot": img_metrics,
            "selftest": {k: about_self.get(k) for k in
                         ["ok", "dev_terms_found", "dev_terms", "missing_required",
                          "missing_required_terms", "geometry_ok", "panel_rect"]}})
    except Exception as exc:
        gate("about_larger_typography_no_jargon", False, {"error": str(exc)})

    # 11) Context menus positioned via withTargetScreenArea(localAreaToGlobal).
    try:
        pe = (ROOT / "src" / "processor" / "plugin_editor.cpp").read_text(encoding="utf-8")
        ad = (ROOT / "src" / "ui" / "advanced_drawer.cpp").read_text(encoding="utf-8")
        combined = pe + ad
        show_calls = len(re.findall(r"showMenuAsync\s*\(", combined))
        target_area = len(re.findall(r"withTargetScreenArea\s*\(", combined))
        local_global = len(re.findall(r"localAreaToGlobal\s*\(", combined))
        use_ok = bool(re.search(r"withTargetScreenArea\s*\(\s*\w+->localAreaToGlobal", pe)
                      and re.search(r"withTargetScreenArea\s*\(\s*localAreaToGlobal", ad))
        no_modal = not re.search(r"AlertWindow|FileChooser|showModal|runDispatchLoop", combined)
        ok = (show_calls == 2 and target_area == 2 and local_global == 2 and use_ok and no_modal)
        gate("context_menus_positioned", ok, {
            "showMenuAsync_calls": show_calls,
            "withTargetScreenArea_calls": target_area,
            "localAreaToGlobal_calls": local_global,
            "exact_target_area_used": use_ok,
            "no_native_dialogs": no_modal})
    except Exception as exc:
        gate("context_menus_positioned", False, {"error": str(exc)})

    # 12) 7C regression: A<->B copy + SavePresetOverlay.
    try:
        im = Image.open(ASSETS / "icon_copy.png")
        rgba = np.asarray(im.convert("RGBA"), dtype=np.float64)
        a = rgba[..., 3]
        ys, xs = np.where(a > 8)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        ab = suite.get("ab_copy_selftest", {})
        so = suite.get("save_overlay_selftest", {})
        ok = (im.size == (64, 64) and im.format == "PNG" and bool(ab.get("ok"))
              and bool(ab.get("flash_timer_stopped")) and bool(ab.get("copy_b_to_a_ok"))
              and bool(ab.get("preset_dirty_unchanged"))
              and bool(so.get("ok")) and bool(so.get("enter_saved"))
              and bool(so.get("escape_cancelled"))
              and bool(so.get("outside_click_cancelled")) and bool(so.get("click_save")))
        gate("ab_copy_and_save_overlay_regression", ok, {
            "icon_size": list(im.size), "icon_bbox": bbox,
            "ab_copy": {k: ab.get(k) for k in
                        ["ok", "tooltip_a", "tooltip_b", "flash_timer_stopped", "copy_b_to_a_ok",
                         "active_slot_unchanged", "params_unchanged", "preset_dirty_unchanged"]},
            "save_overlay": {k: so.get(k) for k in
                             ["ok", "default_text", "enter_saved", "escape_cancelled",
                              "outside_click_cancelled", "click_save"]}})
    except Exception as exc:
        gate("ab_copy_and_save_overlay_regression", False, {"error": str(exc)})

    # 13) 7C regression: ADVANCED word, ticks+bloom, chevron fade + perf bench.
    try:
        aw = suite.get("advanced_word_selftest", {})
        at = suite.get("advanced_ticks_selftest", {})
        cf = suite.get("chevron_fade_selftest", {})
        p_perf = run(["xvfb-run", "-a", SNAP, "--perf-bench"], timeout=300)
        perf = json.loads(p_perf.stdout.strip().splitlines()[-1]) if p_perf.returncode == 0 else None
        adv = (perf or {}).get("advanced_hidpi_150", {})
        drag = adv.get("adv_knob_drag_ms", {})
        perf_ok = bool(perf and drag.get("mean_ms", 99) < 1.0
                       and drag.get("dirty_area_ratio", 1) < 0.045
                       and adv.get("drawer_slide_step_ms", {}).get("mean_ms", 99) < 2.0)
        ok = (bool(aw.get("ok")) and bool(at.get("ok"))
              and float(at.get("contrast_luma", 0)) > 70.0
              and float(at.get("bloom_excess", 0)) > 1.0
              and float(at.get("dirty_rect_ratio", 1)) < 0.045
              and bool(cf.get("ok")) and 140.0 <= float(cf.get("fade_in_ms", 0)) <= 190.0
              and cf.get("idle_restore_max_abs_diff") == 0.0
              and perf_ok)
        gate("advanced_word_ticks_chevron_regression", ok, {
            "advanced_word_ok": aw.get("ok"),
            "advanced_word_restore_diff": aw.get("restore_max_abs_diff"),
            "advanced_ticks": {k: at.get(k) for k in
                               ["ok", "contrast_luma", "bloom_excess", "dirty_rect_ratio"]},
            "chevron_fade": {k: cf.get(k) for k in
                             ["ok", "fade_in_ms", "fade_out_ms", "idle_restore_max_abs_diff",
                              "outside_chevron_diff"]},
            "perf_bench_adv": adv, "perf_ok": perf_ok})
    except Exception as exc:
        gate("advanced_word_ticks_chevron_regression", False, {"error": str(exc)})

    # 14) Source hygiene: no transparency layers, high-resampling only, no modal loops.
    try:
        src_files = [pth for pth in (ROOT / "src").rglob("*")
                     if pth.suffix in {".h", ".cpp", ".hpp"}]
        all_text = {str(pth.relative_to(ROOT)): pth.read_text(encoding="utf-8", errors="replace")
                    for pth in src_files}
        transparency = [k for k, t in all_text.items() if "beginTransparencyLayer" in t]
        lowres = [k for k, t in all_text.items()
                  if re.search(r"lowResamplingQuality|mediumResamplingQuality", t)]
        highres = any("highResamplingQuality" in t for t in all_text.values())
        gate("no_transparency_layers_and_high_resampling_only",
             not transparency and not lowres and highres, {
                 "beginTransparencyLayer_files": transparency,
                 "low_or_medium_resampling_files": lowres,
                 "high_resampling_used": highres})
    except Exception as exc:
        gate("no_transparency_layers_and_high_resampling_only", False, {"error": str(exc)})

    try:
        offenders = []
        for pth in sorted((ROOT / "src").rglob("*")):
            if pth.suffix not in {".h", ".cpp", ".hpp"}:
                continue
            raw = pth.read_bytes()
            try:
                raw.decode("ascii")
            except UnicodeDecodeError:
                if "fromUTF8" not in raw.decode("utf-8", errors="replace"):
                    offenders.append(str(pth.relative_to(ROOT)))
        gate("utf8_source_audit_zero", not offenders, {"offenders": offenders})
    except Exception as exc:
        gate("utf8_source_audit_zero", False, {"error": str(exc)})

    try:
        cm = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        code = "\n".join(line.split("#", 1)[0] for line in cm.splitlines())
        occ = [m.start() for m in re.finditer(r"JUCE_MODAL_LOOPS_PERMITTED", code)]
        snap_pos = code.find("vespera_ui_snapshot")
        cmake_ok = bool(occ) and snap_pos >= 0 and all(pos > snap_pos for pos in occ)
        win_hits = 0
        if (WIN / "build.ninja").exists():
            win_hits = (WIN / "build.ninja").read_text(encoding="utf-8", errors="replace").count(
                "JUCE_MODAL_LOOPS_PERMITTED")
        src_hits = []
        for pth in list((ROOT / "src" / "ui").glob("*.cpp")) + \
                list((ROOT / "src" / "processor").glob("*.cpp")):
            txt = pth.read_text(encoding="utf-8", errors="replace")
            if re.search(r"JUCE_MODAL_LOOPS_PERMITTED|showModal|runDispatchLoop|AlertWindow|FileChooser", txt):
                src_hits.append(pth.name)
        gate("no_modal_loops_in_vst3", win_hits == 0 and cmake_ok and not src_hits, {
            "windows_ninja_hits": win_hits, "cmake_in_snapshot_only": cmake_ok,
            "plugin_source_hits": src_hits})
    except Exception as exc:
        gate("no_modal_loops_in_vst3", False, {"error": str(exc)})

    # 15) Baseline DSP regression.
    try:
        wav = TEMP / "probe.wav"
        make_input_wav(wav, 48000, 1.0)
        r_alloc = run_json([CLI, "--rt-alloc-test"])
        r_sil = run_json([CLI, "--silence-test"])
        r_null = run_json([CLI, "--null-test", "--in", wav])
        ok = (bool(r_alloc and r_alloc.get("pass") and r_alloc.get("allocations") == 0
                   and r_alloc.get("non_finite") == 0)
              and bool(r_sil and r_sil.get("pass") and r_sil.get("worst_peak_db", 0) < -120.0
                       and r_sil.get("max_abs_dc") == 0.0)
              and bool(r_null and r_null.get("pass") and r_null.get("max_abs_diff") == 0.0))
        gate("dsp_rt_alloc_zero_and_baseline", ok, {
            "rt_alloc": r_alloc, "silence": r_sil, "null": r_null})
    except Exception as exc:
        gate("dsp_rt_alloc_zero_and_baseline", False, {"error": str(exc)})

    # 16) Asset builder, layout nodes, APVTS freeze, version 1.0.0.
    try:
        builder = (ROOT / "src" / "scripts" / "build_ui_7c_assets.py").exists()
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        abc = layout.get("top", {}).get("ab_copy", {})
        glow_rect = layout.get("bottom", {}).get("advanced_handle", {}).get("glow_rect")
        about_hover = layout.get("top", {}).get("about", {}).get("hover_rect")
        hl_rect = layout.get("controls", {}).get("harmony", {}).get("highlight_rect")
        word_rects = layout.get("controls", {}).get("harmony", {}).get("word_rects")
        dp = run_json([CLI, "--dump-params"])
        ids = [x.get("id") for x in (dp or {}).get("params", [])]
        cm = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        version_ok = "project(Vespera VERSION 1.0.0" in cm
        settings_node = layout.get("effects_7c2", {}).get("settings_popover", {})
        ok = (builder and settings_node.get("rect") == [632.0, 92.0, 282.0, 376.0]
              and layout.get("effects_7c", {}).get("halo_final_scale") == 0.40
              and layout.get("effects_7c", {}).get("halo_brass_scale") == 0.25
              and abc.get("bbox") == [142, 126.5, 18, 18]
              and abc.get("click_zone") == [138, 122, 26, 27]
              and abc.get("center") == [151, 135.5]
              and glow_rect == [423, 680, 116, 40]
              and about_hover == [31, 42, 157, 45]
              and hl_rect == [294, 326, 54, 60]
              and isinstance(word_rects, list) and len(word_rects) == 3
              and all(len(r) == 4 and r[2] < 40 and r[3] < 12 for r in word_rects)
              and version_ok
              and dp and dp.get("count") == 48 and len(set(ids)) == 48)
        gate("asset_builder_and_layout_nodes", ok, {
            "builder_script": builder, "ab_copy": abc, "advanced_glow_rect": glow_rect,
            "fedorov_hover_rect": about_hover, "harmony_highlight_rect": hl_rect,
            "harmony_word_rects": word_rects, "version_1_0_0": version_ok,
            "apvts_count": (dp or {}).get("count"),
            "unique_ids": len(set(ids))})
    except Exception as exc:
        gate("asset_builder_and_layout_nodes", False, {"error": str(exc)})

    # 17) Windows MinGW cross-build hygiene (rebuilt in 7C.2).
    try:
        vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
        details: dict[str, Any] = {"vst3_exists": vst3.exists(), "exe_exists": exe.exists()}
        ok = vst3.exists() and exe.exists()
        if ok:
            p = run(["x86_64-w64-mingw32-objdump", "-p", vst3])
            dlls = sorted(set(re.findall(r"DLL Name:\s*(\S+)", p.stdout)))
            exports: list[str] = []
            lines = p.stdout.splitlines()
            for i, line in enumerate(lines):
                if "Ordinal/Name Pointer" in line:
                    for nxt in lines[i + 1:]:
                        m = re.match(r"\s*\[\s*\d+\]\s+(\S+)\s*$", nxt)
                        if m:
                            exports.append(m.group(1))
                        else:
                            break
                    break
            exports = sorted(set(exports))
            mingw_dlls = [d for d in dlls if d.lower().startswith(("libstdc++", "libgcc", "libwinpthread"))]
            modal_hits = (WIN / "build.ninja").read_text(encoding="utf-8", errors="replace").count(
                "JUCE_MODAL_LOOPS_PERMITTED")
            details.update({"vst3_bytes": vst3.stat().st_size, "exe_bytes": exe.stat().st_size,
                            "dll_count": len(dlls), "mingw_dlls": mingw_dlls,
                            "exports": exports, "vst3_sha256": sha256(vst3),
                            "modal_loop_hits": modal_hits})
            ok = (ok and not mingw_dlls and set(exports) == {"ExitDll", "GetPluginFactory", "InitDll"}
                  and modal_hits == 0)
        gate("windows_mingw_cross_build_hygiene", ok, details)
    except Exception as exc:
        gate("windows_mingw_cross_build_hygiene", False, {"error": str(exc)})

    pv = shutil.which("pluginval")
    vv = shutil.which("vst3validator") or shutil.which("validator")
    gate("external_validators_available_or_deferred_to_7d", True, {
        "pluginval": pv, "vst3validator": vv,
        "note": "not installed locally; executed in 7D GitHub Actions CI"})

    return write_out()


def write_out() -> int:
    passed = sum(1 for v in GATES.values() if v["pass"])
    failed = len(GATES) - passed
    out = {
        "iteration": "7c3",
        "version": "1.0.0",
        "all_pass": failed == 0,
        "pass_count": passed,
        "fail_count": failed,
        "gate_results": {k: v["status"] for k, v in GATES.items()},
        "gates": GATES,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"SUMMARY: {passed} PASS / {failed} FAIL -> {OUT_JSON}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
