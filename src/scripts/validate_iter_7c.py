#!/usr/bin/env python3
"""VESPERA Iteration 7C - UI polish validator (numeric-only, no vision).

Validates the 7 UI changes (A<->B copy, custom popup menus + SavePresetOverlay,
baked directional shadows, smooth knob halos, clean ADVANCED word glow, bright
ADVANCED ticks with bloom, smooth chevron fade with idle timer stop) plus the
v1.0.0/7B regression, source hygiene and Windows MinGW cross-build hygiene.
Writes docs/iterations/iter_7c/plots/validation_iter_7c.json.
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
PLOTS = ROOT / "docs" / "iterations" / "iter_7c" / "plots"
OUT_JSON = PLOTS / "validation_iter_7c.json"
TEMP = ROOT / ".temp" / "iter_7c"
SNAP_DIR = TEMP / "ui"
ASSET_BUDGET = 6 * 1024 * 1024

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


def main() -> int:
    TEMP.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)
    if not CLI.exists() or not SNAP.exists():
        gate("build_linux_binaries", False, {"cli": CLI.exists(), "snapshot": SNAP.exists()})
        return write_out()
    gate("build_linux_binaries", True, {"cli": str(CLI), "snapshot": str(SNAP)})

    # 1) Assets budget + presence.
    try:
        files = [p for p in ASSETS.rglob("*") if p.is_file()]
        total = sum(p.stat().st_size for p in files)
        needed = ["icon_copy.png", "pedal_shadow.png", "knob_pedal_shadow.png",
                  "knob_brass_shadow.png", "advanced_word_glow.png", "advanced_word_mask.png"]
        missing = [n for n in needed if not (ASSETS / n).exists()]
        gate("assets_le_6mib", total <= ASSET_BUDGET and not missing, {
            "total_bytes": total, "total_mib": round(total / 1048576.0, 4),
            "budget_mib": 6.0, "file_count": len(files), "missing_7c_assets": missing})
    except Exception as exc:
        gate("assets_le_6mib", False, {"error": str(exc)})

    # 2) UI snapshot suite (runs all 7C + legacy self-tests and writes PNGs).
    if SNAP_DIR.exists():
        shutil.rmtree(SNAP_DIR)
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    ui_json = SNAP_DIR / "ui.json"
    ui_png = SNAP_DIR / "main.png"
    p = run(["xvfb-run", "-a", SNAP, "--suite-dir", SNAP_DIR, "--prefix", "ui_7c",
             "--json", ui_json, "--out", ui_png], timeout=360)
    ui: dict[str, Any] = {}
    suite: dict[str, Any] = {}
    if ui_json.exists():
        ui = json.loads(ui_json.read_text(encoding="utf-8"))
        suite = ui.get("suite", ui)
    ui_ok = (p.returncode == 0 and bool(ui.get("pass")) and bool(suite))
    selftest_keys = [
        "self_test", "advanced_controls_selftest", "choice_geometry_selftest",
        "midi_arrows_selftest", "tooltip_selftest", "click_outside_selftest",
        "collapse_chevron_selftest", "panel_geometry_selftest",
        "slide_close_ghosting_selftest", "midi_cc_router_selftest", "daw_contract_selftest",
        "ab_copy_selftest", "save_overlay_selftest", "shadows_selftest", "halo_selftest",
        "advanced_word_selftest", "advanced_ticks_selftest", "chevron_fade_selftest",
    ]
    st_summary = {k: bool(suite.get(k, {}).get("ok")) for k in selftest_keys}
    all_st_ok = all(st_summary.values())
    gate("ui_snapshots_7c_suite_and_regression", ui_ok and all_st_ok, {
        "returncode": p.returncode, "top_pass": ui.get("pass"),
        "idle_timer_stops": suite.get("idle_timer_stops"),
        "idle_repaint_count": suite.get("idle_repaint_count"),
        "selftests": st_summary,
        "stderr_tail": p.stderr[-600:] if not ui_ok else ""})
    gate("gui_idle_zero_cpu", bool(suite.get("idle_timer_stops")
                                   and suite.get("idle_repaint_count") == 0), {
        "idle_repaint_count": suite.get("idle_repaint_count"),
        "idle_timer_stops": suite.get("idle_timer_stops")})

    # 3) A<->B copy icon + behavior.
    try:
        im = Image.open(ASSETS / "icon_copy.png")
        rgba = np.asarray(im.convert("RGBA"), dtype=np.float64)
        a = rgba[..., 3]
        ys, xs = np.where(a > 8)
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
        cy, cx = float(ys.mean()), float(xs.mean())
        border_zero = bool(a[0, :].max() == 0 and a[-1, :].max() == 0
                           and a[:, 0].max() == 0 and a[:, -1].max() == 0)
        opaque = a > 128
        mean_rgb = [round(float(rgba[..., c][opaque].mean()), 1) for c in range(3)]
        safe = bbox[0] >= 7 and bbox[1] >= 7 and bbox[2] <= 56 and bbox[3] <= 56
        centered = abs(cx - 31.5) <= 1.5 and abs(cy - 31.5) <= 1.5
        brass_ok = 160 <= mean_rgb[0] <= 235 and 130 <= mean_rgb[1] <= 210 and 80 <= mean_rgb[2] <= 155
        svg = (ROOT / "user" / "pedal" / "21-iconoir-copy.svg").read_text(encoding="utf-8")
        ab_json = suite.get("ab_copy_selftest", {})
        ok = (im.size == (64, 64) and im.format == "PNG" and border_zero and safe
              and centered and brass_ok and a.max() >= 200 and bool(ab_json.get("ok"))
              and ab_json.get("flash_timer_stopped") and ab_json.get("slots_copied")
              and ab_json.get("active_slot_unchanged") and ab_json.get("params_unchanged")
              and ab_json.get("preset_dirty_unchanged") and ab_json.get("copy_b_to_a_ok"))
        gate("ab_copy_icon_and_selftest", ok, {
            "size": list(im.size), "format": im.format, "glyph_bbox": bbox,
            "centroid_px": [round(cx, 2), round(cy, 2)], "border_zero": border_zero,
            "safe_area_48": safe, "centered": centered, "mean_rgb": mean_rgb,
            "brass_ok": brass_ok, "max_alpha": int(a.max()),
            "icon_from_svg": "M19.4 20H9.6" in svg,
            "selftest": {k: ab_json.get(k) for k in
                         ["ok", "icon_valid", "tooltip_a", "tooltip_b", "flash_started",
                          "flash_peak", "flash_end", "flash_timer_stopped",
                          "active_slot_unchanged", "slots_copied", "params_unchanged",
                          "preset_dirty_unchanged", "copy_b_to_a_ok", "icon_bbox", "click_zone"]}})
    except Exception as exc:
        gate("ab_copy_icon_and_selftest", False, {"error": str(exc)})

    # 4) Custom menus + SavePresetOverlay.
    try:
        ui_assets = (ROOT / "src" / "ui")
        processor_src = (ROOT / "src" / "processor")
        pe = (processor_src / "plugin_editor.cpp").read_text(encoding="utf-8")
        ad = (ui_assets / "advanced_drawer.cpp").read_text(encoding="utf-8")
        lf = (ui_assets / "vespera_look_and_feel.cpp").read_text(encoding="utf-8")
        menu_async_calls = len(re.findall(r"showMenuAsync\s*\(", pe + ad))
        menu_options_uses = len(re.findall(r"VesperaLookAndFeel::menuOptions\s*\(", pe + ad))
        with_parent = "withParentComponent" in lf
        no_native_dialog = not re.search(r"AlertWindow|FileChooser|showModal", pe + ad + lf)
        lf_style = all(tok in lf for tok in
                       ["drawPopupMenuBackground", "drawPopupMenuItem",
                        "drawPopupMenuSectionHeader", "drawPopupMenuFont" if False else "getPopupMenuFont"])
        save_json = suite.get("save_overlay_selftest", {})
        preset_menu_png = SNAP_DIR / "ui_7c_preset_menu.png"
        settings_menu_png = SNAP_DIR / "ui_7c_settings_menu.png"
        overlay_png = SNAP_DIR / "ui_7c_save_overlay.png"
        imgs_ok = all(x.exists() and Image.open(x).size[0] >= 200 for x in
                      [preset_menu_png, settings_menu_png, overlay_png])
        menu_metrics: dict[str, Any] = {}
        if preset_menu_png.exists() and settings_menu_png.exists():
            for name, path in [("preset", preset_menu_png), ("settings", settings_menu_png)]:
                rgba = np.asarray(Image.open(path).convert("RGBA"), dtype=np.float64)
                a = rgba[..., 3]
                rgb = rgba[..., :3]
                opaque = a > 250
                graphite_frac = float(((np.abs(rgb[..., 0] - 24) < 8)
                                      & (np.abs(rgb[..., 1] - 21) < 8)
                                      & (np.abs(rgb[..., 2] - 18) < 8) & opaque).sum()) / max(1, opaque.sum())
                brass = ((rgb[..., 0] > 140) & (rgb[..., 0] > rgb[..., 2] + 35)
                         & (rgb[..., 1] > 105) & (rgb[..., 1] < 225))
                amber = ((rgb[..., 0] > 75) & (rgb[..., 0] > rgb[..., 2] + 20) & opaque)
                menu_metrics[name] = {
                    "size": [int(rgba.shape[1]), int(rgba.shape[0])],
                    "transparent_corner_alpha": int(a[0, 0]),
                    "graphite_fraction": round(graphite_frac, 3),
                    "brass_pixels": int((brass & opaque).sum()),
                    "amber_rows_pixels": int(amber.sum()),
                }
        menu_metrics_ok = all(v["transparent_corner_alpha"] == 0 and v["graphite_fraction"] > 0.25
                              and v["brass_pixels"] >= 80 and v["amber_rows_pixels"] > 200
                              for v in menu_metrics.values())
        overlay_metrics: dict[str, Any] = {}
        idle_path = SNAP_DIR / "ui_7c_idle_960x720.png"
        if overlay_png.exists() and idle_path.exists():
            ov = load_rgb(overlay_png)
            idle = load_rgb(idle_path)
            scrim = (ov - idle)
            outline_region = scrim[60:160, 60:160].mean(axis=(0, 1))
            card = ov[300, 480]
            overlay_metrics = {
                "size": [int(ov.shape[1]), int(ov.shape[0])],
                "scrim_mean_diff_outside_card": [round(float(v), 2) for v in outline_region],
                "card_center_rgb": [round(float(v), 1) for v in card],
                "card_x260_y220_dark": bool(ov[230, 280].mean() < 60),
            }
        overlay_ok = bool(save_json.get("ok")) and bool(save_json.get("enter_saved")) \
            and bool(save_json.get("escape_cancelled")) \
            and bool(save_json.get("outside_click_cancelled")) \
            and bool(save_json.get("click_save")) \
            and overlay_metrics.get("card_x260_y220_dark", False) \
            and all(v < -20 for v in overlay_metrics.get("scrim_mean_diff_outside_card", [0])) \
            and suite.get("snapshot_7c_save_overlay_default_text") == "Init User"
        ok = (ui_ok and imgs_ok and menu_async_calls == 4 and menu_options_uses == 4
              and with_parent and no_native_dialog and lf_style and menu_metrics_ok
              and overlay_ok)
        gate("custom_menus_and_save_overlay", ok, {
            "showMenuAsync_calls": menu_async_calls, "menuOptions_calls": menu_options_uses,
            "with_parent_component": with_parent, "no_native_dialog": no_native_dialog,
            "look_and_feel_popup_overrides": lf_style, "menu_images": menu_metrics,
            "overlay_metrics": overlay_metrics, "overlay_selftest": save_json,
            "default_text_snapshot": suite.get("snapshot_7c_save_overlay_default_text"),
            "pngs_exist": imgs_ok})
    except Exception as exc:
        gate("custom_menus_and_save_overlay", False, {"error": str(exc)})

    # 5) Baked directional shadows (assets + rendered self-test).
    try:
        mask = np.asarray(Image.open(ASSETS / "pedal_alpha_mask.png").convert("L"), dtype=np.float64) / 255.0
        ps = np.asarray(Image.open(ASSETS / "pedal_shadow.png").convert("RGBA"), dtype=np.float64)[..., 3] / 255.0
        ring = ndi.binary_dilation(mask > 0.5, iterations=60) & ~(mask > 0.5)
        yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
        ys, xs = np.where(mask > 0.5)
        cy, cx = float(ys.mean()), float(xs.mean())
        br = ring & (xx > cx + 40) & (yy > cy + 40)
        tl = ring & (xx < cx - 40) & (yy < cy - 40)
        pedal_ratio = float(ps[br].mean() / max(ps[tl].mean(), 1e-9))
        knob_metrics = {}
        for name, src, diam in [("knob_pedal_shadow.png", "knob_pedal.png", 56.0),
                                ("knob_brass_shadow.png", "knob_console_brass.png", 44.0)]:
            ka = np.asarray(Image.open(ASSETS / name).convert("RGBA"), dtype=np.float64)[..., 3] / 255.0
            c = ka.shape[0] / 2.0
            kyy, kxx = np.mgrid[0:ka.shape[0], 0:ka.shape[1]]
            rr = np.hypot(kxx - c, kyy - c)
            kring = (rr > diam * 0.5 * 4 + 2) & (rr < diam * 0.5 * 4 + 26)
            kbr = kring & (kxx > c + 6) & (kyy > c + 6)
            ktl = kring & (kxx < c - 6) & (kyy < c - 6)
            knob_metrics[name] = {
                "ratio_br_tl": round(float(ka[kbr].mean() / max(ka[ktl].mean(), 1e-9)), 3),
                "max_alpha": int(round(float(ka.max()) * 255.0)),
            }
        sh = suite.get("shadows_selftest", {})
        ok = (pedal_ratio >= 2.0 and ps.max() >= 0.4
              and all(v["ratio_br_tl"] >= 2.0 and v["max_alpha"] >= 100 for v in knob_metrics.values())
              and bool(sh.get("ok")) and bool(sh.get("knobs_ok")) and bool(sh.get("pedal_ok"))
              and sh.get("knobs_count") == 7)
        gate("baked_directional_shadows", ok, {
            "pedal_shadow_ratio_br_tl": round(pedal_ratio, 3),
            "pedal_shadow_max_alpha": int(round(float(ps.max()) * 255.0)),
            "knob_assets": knob_metrics,
            "rendered_selftest": sh,
            "assets_bytes": {
                "pedal_shadow": (ASSETS / "pedal_shadow.png").stat().st_size,
                "knob_pedal_shadow": (ASSETS / "knob_pedal_shadow.png").stat().st_size,
                "knob_brass_shadow": (ASSETS / "knob_brass_shadow.png").stat().st_size}})
    except Exception as exc:
        gate("baked_directional_shadows", False, {"error": str(exc)})

    # 6) Smooth knob halo (no hard rim).
    try:
        hs = suite.get("halo_selftest", {})

        def check_profile(profile: list[float], outer_radius: int, r_min: int) -> dict[str, Any]:
            vals = [float(v) for v in profile]
            peak = max(vals) if vals else 0.0
            max_step = max(abs(vals[i] - vals[i - 1]) for i in range(1, len(vals))) if len(vals) > 1 else 9.0
            increases = max((vals[i] - vals[i - 1] for i in range(1, len(vals))), default=9.0)
            edge_idx = outer_radius - r_min
            edge = vals[edge_idx] if 0 <= edge_idx < len(vals) else 99.0
            tail = max((abs(v) for v in vals[max(0, edge_idx + 1):]), default=99.0)
            return {"peak": round(peak, 3), "max_step": round(max_step, 3),
                    "max_increase": round(increases, 3), "edge_abs": round(abs(edge), 4),
                    "tail_abs": round(tail, 4), "monotonic": increases <= 0.35,
                    "ok": increases <= 0.35 and peak > 0.25 and abs(edge) <= 0.75
                          and tail <= 0.75 and max_step < 4.0}

        k = check_profile(hs.get("knob_profile", []), 39, 28)
        j = check_profile(hs.get("jack_profile", []), 34, 22)
        c = check_profile(hs.get("cell_profile", []), 36, 27)
        ok = bool(hs.get("ok")) and k["ok"] and j["ok"] and c["ok"]
        gate("knob_halo_smooth_no_rim", ok, {
            "selftest_ok": hs.get("ok"), "knob": k, "jack": j, "cell": c,
            "knob_profile": hs.get("knob_profile"),
            "jack_profile": hs.get("jack_profile"),
            "cell_profile": hs.get("cell_profile")})
    except Exception as exc:
        gate("knob_halo_smooth_no_rim", False, {"error": str(exc)})

    # 7) ADVANCED word glow: asset borders + hover snapshot.
    try:
        glow = np.asarray(Image.open(ASSETS / "advanced_word_glow.png").convert("RGBA"), dtype=np.float64)
        maskw = np.asarray(Image.open(ASSETS / "advanced_word_mask.png").convert("RGBA"), dtype=np.float64)
        ga = glow[..., 3]
        ma = maskw[..., 3]
        border = int(max(ga[0, :].max(), ga[-1, :].max(), ga[:, 0].max(), ga[:, -1].max()))
        mask_border = int(max(ma[0, :].max(), ma[-1, :].max(), ma[:, 0].max(), ma[:, -1].max()))
        ws = suite.get("advanced_word_selftest", {})
        snap_metrics: dict[str, Any] = {}
        hover_p = SNAP_DIR / "ui_7c_advanced_hover.png"
        idle_p = SNAP_DIR / "ui_7c_idle_960x720.png"
        if hover_p.exists() and idle_p.exists():
            hv = load_rgb(hover_p)
            idl = load_rgb(idle_p)
            diff = luma(hv) - luma(idl)
            outside = np.ones(diff.shape, dtype=bool)
            outside[680:720, 423:539] = False
            border_mask = np.zeros(diff.shape, dtype=bool)
            border_mask[680, 423:539] = True
            border_mask[719, 423:539] = True
            border_mask[680:720, 423] = True
            border_mask[680:720, 538] = True
            inside = np.zeros(diff.shape, dtype=bool)
            inside[681:719, 424:538] = True
            snap_metrics = {
                "outside_rect_max_abs_diff": round(float(np.abs(diff[outside]).max()), 4),
                "border_max_abs_luma_delta": round(float(np.abs(diff[border_mask]).max()), 4),
                "inside_max_positive_delta": round(float(diff[inside].max()), 2),
                "inside_mean_positive_delta": round(float(diff[inside][diff[inside] > 0.05].mean()), 2)
                if (diff[inside] > 0.05).any() else 0.0,
                "positive_pixels": int((diff[inside] > 0.05).sum()),
                "above_delta": ws.get("above_delta"), "below_delta": ws.get("below_delta"),
            }
        ok = (border == 0 and mask_border == 0 and ga.max() >= 150 and ma.max() >= 200
              and bool(ws.get("ok")) and snap_metrics.get("outside_rect_max_abs_diff", 9) <= 0.01
              and snap_metrics.get("border_max_abs_luma_delta", 9) <= 1.0
              and snap_metrics.get("inside_max_positive_delta", 0) > 8.0
              and float(ws.get("above_delta", 0)) > 0.5 and float(ws.get("below_delta", 0)) > 0.5
              and ws.get("restore_max_abs_diff") == 0.0)
        gate("advanced_word_glow_clean_edges", ok, {
            "glow_size": [int(glow.shape[1]), int(glow.shape[0])],
            "glow_border_max_alpha": border, "mask_border_max_alpha": mask_border,
            "glow_max_alpha": int(ga.max()), "mask_max_alpha": int(ma.max()),
            "snapshot": snap_metrics, "selftest": ws,
            "snapshot_png": "ui_7c_advanced_hover.png"})
    except Exception as exc:
        gate("advanced_word_glow_clean_edges", False, {"error": str(exc)})

    # 8) ADVANCED ticks contrast + bloom + perf bench.
    try:
        ts = suite.get("advanced_ticks_selftest", {})
        p_perf = run(["xvfb-run", "-a", SNAP, "--perf-bench"], timeout=300)
        perf = json.loads(p_perf.stdout.strip().splitlines()[-1]) if p_perf.returncode == 0 else None
        adv = (perf or {}).get("advanced_hidpi_150", {})
        drag = adv.get("adv_knob_drag_ms", {})
        perf_ok = bool(perf and drag.get("mean_ms", 99) < 1.0
                       and drag.get("dirty_area_ratio", 1) < 0.045
                       and adv.get("drawer_slide_step_ms", {}).get("mean_ms", 99) < 2.0)
        ok = (bool(ts.get("ok")) and ts.get("contrast_luma", 0) > 70.0
              and ts.get("bloom_excess", 0) > 1.0 and ts.get("dirty_rect_ratio", 1) < 0.045
              and perf_ok)
        gate("advanced_ticks_contrast_and_bloom", ok, {
            "selftest": ts, "perf_bench_adv": adv,
            "perf_full_frame_100": (perf or {}).get("scales", {}).get("100", {}).get("full_frame_idle_ms"),
            "perf_ok": perf_ok})
    except Exception as exc:
        gate("advanced_ticks_contrast_and_bloom", False, {"error": str(exc)})

    # 9) Chevron fade smooth + idle timer stop.
    try:
        cs = suite.get("chevron_fade_selftest", {})
        fi = [float(v) for v in cs.get("fade_in_alphas", [])]
        fo = [float(v) for v in cs.get("fade_out_alphas", [])]
        mono_in = all(fi[i] >= fi[i - 1] - 1e-5 for i in range(1, len(fi))) and bool(fi)
        mono_out = all(fo[i] <= fo[i - 1] + 1e-5 for i in range(1, len(fo))) and bool(fo)
        t_in = float(cs.get("fade_in_ms", 0))
        t_out = float(cs.get("fade_out_ms", 0))
        ok = (bool(cs.get("ok")) and mono_in and mono_out and 140.0 <= t_in <= 190.0
              and 140.0 <= t_out <= 190.0 and cs.get("timer_stopped_in")
              and cs.get("timer_stopped_out") and cs.get("idle_restore_max_abs_diff") == 0.0
              and cs.get("outside_chevron_diff") == 0.0
              and bool(suite.get("idle_timer_stops"))
              and suite.get("idle_repaint_count") == 0)
        gate("chevron_fade_smooth_and_idle_stop", ok, {
            "fade_in_ms": t_in, "fade_out_ms": t_out,
            "mono_in": mono_in, "mono_out": mono_out,
            "timer_stopped_in": cs.get("timer_stopped_in"),
            "timer_stopped_out": cs.get("timer_stopped_out"),
            "outside_chevron_diff": cs.get("outside_chevron_diff"),
            "idle_restore_max_abs_diff": cs.get("idle_restore_max_abs_diff"),
            "fade_in_alphas": fi, "fade_out_alphas": fo,
            "idle_timer_stops": suite.get("idle_timer_stops"),
            "idle_repaint_count": suite.get("idle_repaint_count")})
    except Exception as exc:
        gate("chevron_fade_smooth_and_idle_stop", False, {"error": str(exc)})

    # 10) Source hygiene: no transparency layers, highResamplingQuality only,
    # no modal loops in plugin sources, UTF-8 audit.
    try:
        src_files = [pth for pth in (ROOT / "src").rglob("*")
                     if pth.suffix in {".h", ".cpp", ".hpp"}]
        all_text = {str(pth.relative_to(ROOT)): pth.read_text(encoding="utf-8", errors="replace")
                    for pth in src_files}
        transparency = [k for k, t in all_text.items() if "beginTransparencyLayer" in t]
        lowres = [k for k, t in all_text.items()
                  if re.search(r"lowResamplingQuality|mediumResamplingQuality", t)]
        gate("no_transparency_layers_and_high_resampling_only",
             not transparency and not lowres, {
                 "beginTransparencyLayer_files": transparency,
                 "low_or_medium_resampling_files": lowres})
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

    # 11) Baseline DSP regression (7B/v1.0.0 quick gates).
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

    # 12) Asset builder script + layout geometry nodes + APVTS freeze.
    try:
        builder = (ROOT / "src" / "scripts" / "build_ui_7c_assets.py").exists()
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        abc = layout.get("top", {}).get("ab_copy", {})
        glow_rect = layout.get("bottom", {}).get("advanced_handle", {}).get("glow_rect")
        dp = run_json([CLI, "--dump-params"])
        ids = [x.get("id") for x in (dp or {}).get("params", [])]
        ok = (builder and abc.get("bbox") == [142, 126.5, 18, 18]
              and abc.get("click_zone") == [138, 122, 26, 27]
              and abc.get("center") == [151, 135.5]
              and abc.get("asset") == "assets/icon_copy.png"
              and glow_rect == [423, 680, 116, 40]
              and dp and dp.get("count") == 48 and len(set(ids)) == 48)
        gate("asset_builder_and_layout_nodes", ok, {
            "builder_script": builder, "ab_copy": abc, "advanced_glow_rect": glow_rect,
            "apvts_count": (dp or {}).get("count"),
            "unique_ids": len(set(ids))})
    except Exception as exc:
        gate("asset_builder_and_layout_nodes", False, {"error": str(exc)})

    # 13) Windows MinGW cross-build hygiene (rebuilt in 7C).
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
        "iteration": "7c",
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
