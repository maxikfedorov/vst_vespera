#!/usr/bin/env python3
"""VESPERA Iteration 5A - numerical UI asset calibration and offscreen mockups.

Phase A only: production C++ / CMakeLists are not touched.  Inputs in
user/pedal/ are strictly read-only and their real container format is always
read via PIL.Image.open(...).format.  No vision model is used anywhere.

Outputs:
  assets/console_plate.jpg
  assets/pedal_plate_{1_v1,2_glow,3_glow_v2,4_glow_v3,5_glow_v4}.jpg
  assets/pedal_alpha_mask.png
  assets/knob_pedal.png, knob_console_brass.png,
         toggle_harmony_3pos.png, switch_ab_2pos.png, fs_button.png
  assets/icon_{undo,redo,save,gear,mixlock}.png
  assets/layout.json, assets/advanced_layout.json, assets/presets_5a.json
  docs/iterations/iter_5a/plots/ui_mockup_console_states_2x2_5a.png
  docs/iterations/iter_5a/plots/console_hall_blend_3way_5a.png
  docs/iterations/iter_5a/plots/pedal_5stage_led_and_fholes_5a.png
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import contourpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
PEDAL = ROOT / "user" / "pedal"
ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs" / "iterations" / "iter_5a" / "plots"
CLI = ROOT / "build_linux" / "vespera_cli"

W, H = 960, 720
PLATE_SIZE = 1536          # native-sharp pedal plates for HiDPI (150% UI x 1.5 DPI)
CONSOLE_W, CONSOLE_H = 2304, 1728  # native console plate resolution (1.5x of 1536x1152)
ASSET_BUDGET = 6 * 1024 * 1024

# Source-space constants (vespera_frame_v1.png, 2048x2048, from iter_0 audit).
SOURCE_SIZE = 2048
SRC_KNOBS = [
    ("CORE_WARMTH", "WARMTH", 514.5, 715.0),
    ("CORE_CHAMBER", "CHAMBER", 709.5, 715.0),
    ("CORE_STRINGS", "STRINGS", 904.5, 715.0),
    ("CORE_STRETCH", "STRETCH", 1142.0, 714.5),
    ("CORE_SHEEN", "SHEEN", 1336.5, 714.5),
    ("CORE_PEDAL", "PEDAL", 1532.0, 714.5),
]
SRC_HARMONY = (507.5, 1024.5)
SRC_VOICING = (1532.0, 1024.5)
SRC_VOICING_DOTS = {
    "PIANO": (1482.22, 962.05),   # left
    "CELLO": (1536.38, 938.92),   # upper centre
    "ORGAN": (1590.13, 962.32),   # right
}
SRC_LEDS = {
    "CHAMBER": (703.0, 1289.0, 66.0),
    "AETHER": (1344.5, 1289.0, 67.0),
}
SRC_FOOTSWITCHES = {
    "CHAMBER": (702.5, 1449.0, 118.0),
    "AETHER": (1343.0, 1448.5, 118.0),
}
SRC_OPAQUE_BBOX = (365, 418, 1682, 1633)

PALETTE = {
    "obsidian_graphite": "#151311",
    "graphite_panel": "#1E1B18",
    "antique_brass": "#C2A878",
    "brass_dark": "#8C6A3F",
    "aged_ivory": "#E0D3B9",
    "honey_amber": "#E9B872",
    "pearl_champagne": "#F2E3C2",
    "meter_gold": "#F4D09A",
}

PLATE_SOURCES = [
    ("v1", "vespera_frame_v1.png"),
    ("glow", "vespera_frame_glow.png"),
    ("glow_v2", "vespera_frame_glow_v2.png"),
    ("glow_v3", "vespera_frame_glow_v3.png"),
    ("glow_v4", "vespera_frame_glow_v4.png"),
]


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rel_luminance(rgb255) -> float:
    c = np.asarray(rgb255, dtype=np.float64) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])


def contrast_ratio(a, b) -> float:
    la, lb = rel_luminance(a), rel_luminance(b)
    return round((max(la, lb) + 0.05) / (min(la, lb) + 0.05), 3)


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0 + 1e-12), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def round_list(v, nd=3):
    if isinstance(v, (list, tuple, np.ndarray)):
        return [round_list(x, nd) for x in v]
    if isinstance(v, (float, np.floating)):
        return round(float(v), nd)
    if isinstance(v, (int, np.integer)):
        return int(v)
    return v


def pil_format(path: Path) -> str:
    with Image.open(path) as im:
        return str(im.format)


def load_rgb960(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB").resize((W, H), Image.LANCZOS), dtype=np.float32)


def load_rgba_native(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(ASSETS / name), size)


def load_registry() -> dict[str, dict[str, Any]]:
    """Read the frozen 48-parameter registry through production --dump-params."""
    specs: dict[str, dict[str, Any]] = {}
    try:
        out = subprocess.check_output([str(CLI), "--dump-params"], text=True)
        data = json.loads(out.strip().splitlines()[-1])
        for p in data["params"]:
            specs[p["id"]] = p
    except Exception:
        # Fallback: parse the C++ header literal table.
        import re
        text = (ROOT / "src" / "dsp" / "parameter_registry.h").read_text(encoding="utf-8")
        pat = re.compile(
            r'\{\s*"([A-Z0-9_]+)"\s*,\s*"([^"]+)"\s*,\s*ParamType::(\w+)\s*,\s*'
            r'([-0-9.eE+]+)f?\s*,\s*([-0-9.eE+]+)f?\s*,\s*([-0-9.eE+]+)f?\s*,\s*(true|false)\s*,\s*'
            r'(nullptr|"([^"]*)")\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"\s*\}'
        )
        for m in pat.finditer(text):
            pid, disp, typ, mn, mx, df, log, _, choices, rng, dft, skew = m.groups()
            if pid in specs:
                continue
            specs[pid] = {
                "id": pid, "display_name": disp, "type": typ,
                "min": float(mn), "max": float(mx), "default_value": float(df),
                "log": log == "true", "range": rng, "default": dft, "skew": skew,
                "choices": choices.split("|") if choices else [],
            }
    if len(specs) != 48:
        raise RuntimeError(f"registry parse expected 48 params, got {len(specs)}")
    return specs


# --------------------------------------------------------------------------
# 1. inventory + subpixel registration console_plate_clean <-> reference
# --------------------------------------------------------------------------
def register_clean_to_reference(clean_path: Path, ref_path: Path) -> dict[str, Any]:
    clean_img = Image.open(clean_path).convert("RGB")
    ref_img = Image.open(ref_path).convert("RGB")
    cw, ch = clean_img.size
    clean = np.asarray(clean_img, dtype=np.float32).mean(axis=2)
    ref = np.asarray(ref_img.resize((cw, ch), Image.LANCZOS), dtype=np.float32).mean(axis=2)
    a = ndi.gaussian_filter(clean, 4.0)
    b = ndi.gaussian_filter(ref, 4.0)
    mask = np.zeros(a.shape, dtype=bool)
    mask[:, :110] = True
    mask[:, -110:] = True
    mask[:80, :] = True
    mask[-60:, :] = True
    ys, xs = np.where(mask)

    def loss(p):
        dx, dy = float(p[0]), float(p[1])
        bb = ndi.shift(b, [dy, dx], order=1, mode="nearest")
        return float(np.abs(bb[ys, xs] - a[ys, xs]).mean())

    res = minimize(loss, [0.0, 0.0], method="Nelder-Mead",
                   options={"xatol": 0.005, "fatol": 1e-5, "maxiter": 200})
    dx, dy = float(res.x[0]), float(res.x[1])
    residual_px = float(math.hypot(dx, dy))
    return {
        "clean": clean_path.name,
        "reference": ref_path.name,
        "clean_real_format": pil_format(clean_path),
        "reference_real_format": pil_format(ref_path),
        "clean_size": [cw, ch],
        "reference_size": list(ref_img.size),
        "common_size": [cw, ch],
        "dx_px": round(dx, 5),
        "dy_px": round(dy, 5),
        "residual_px": round(residual_px, 5),
        "loss_before": round(loss([0.0, 0.0]), 5),
        "loss_after": round(float(res.fun), 5),
        "threshold_px": 0.15,
    }


# --------------------------------------------------------------------------
# 2. numerical geometry extraction from reference / clean plate
# --------------------------------------------------------------------------
def gradient_magnitude(lum: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    sm = ndi.gaussian_filter(lum, sigma)
    return np.hypot(ndi.sobel(sm, 1), ndi.sobel(sm, 0))


def fit_circle_gradient(lum: np.ndarray, cx0: float, cy0: float, win: float,
                        rmin: float, rmax: float, coarse: float = 1.0,
                        fine: float = 0.25, n_ang: int = 180) -> dict[str, float]:
    g = gradient_magnitude(lum, 1.0)
    ang = np.linspace(0.0, 2.0 * np.pi, n_ang, endpoint=False)
    ct, st = np.cos(ang), np.sin(ang)
    h, w = lum.shape

    def score(cx, cy, r):
        xs = np.round(cx + r * ct).astype(int)
        ys = np.round(cy + r * st).astype(int)
        ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
        return float(g[ys[ok], xs[ok]].mean())

    best = (-1.0, cx0, cy0, rmin)
    for cx in np.arange(cx0 - win, cx0 + win + 1e-6, coarse):
        for cy in np.arange(cy0 - win, cy0 + win + 1e-6, coarse):
            for r in np.arange(rmin, rmax + 1e-6, coarse):
                sc = score(cx, cy, r)
                if sc > best[0]:
                    best = (sc, cx, cy, r)
    _, bx, by, br = best
    best = (-1.0, bx, by, br)
    for cx in np.arange(bx - coarse, bx + coarse + 1e-6, fine):
        for cy in np.arange(by - coarse, by + coarse + 1e-6, fine):
            for r in np.arange(max(1.0, br - coarse), br + coarse + 1e-6, fine):
                sc = score(cx, cy, r)
                if sc > best[0]:
                    best = (sc, cx, cy, r)
    return {"score": round(float(best[0]), 2), "cx": round(float(best[1]), 3),
            "cy": round(float(best[2]), 3), "r": round(float(best[3]), 3),
            "d": round(float(2.0 * best[3]), 3)}


def detect_pedal_transform(ref: np.ndarray) -> dict[str, Any]:
    """Detect the 6 main knobs and fit the uniform source->canvas transform."""
    lum = ref.mean(axis=2).astype(np.float64)
    # Coarse expected positions come from the 6-hole layout at ~0.39 scale.
    seeds = [(279, 233), (356, 233), (431, 233), (527, 233), (603, 233), (679, 233)]
    detected = []
    for (sx, sy), (cx0, cy0) in zip([(k[2], k[3]) for k in SRC_KNOBS], seeds):
        fit = fit_circle_gradient(lum, cx0, cy0, 7.0, 21.0, 28.0, coarse=1.0, fine=0.25)
        detected.append({"source": [sx, sy], "canvas": [fit["cx"], fit["cy"]],
                         "radius_canvas": fit["r"], "score": fit["score"]})
    src = np.array([[d["source"][0], d["source"][1], 1.0] for d in detected], dtype=np.float64)
    dstx = np.array([d["canvas"][0] for d in detected], dtype=np.float64)
    dsty = np.array([d["canvas"][1] for d in detected], dtype=np.float64)
    # uniform scale s and independent offsets px, py: x = s*sx + px, y = s*sy + py
    A = np.zeros((12, 3), dtype=np.float64)
    b = np.zeros(12, dtype=np.float64)
    for i in range(6):
        A[2 * i, 0] = src[i, 0]
        A[2 * i, 1] = 1.0
        b[2 * i] = dstx[i]
        A[2 * i + 1, 0] = src[i, 1]
        A[2 * i + 1, 2] = 1.0
        b[2 * i + 1] = dsty[i]
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    s, px, py = float(sol[0]), float(sol[1]), float(sol[2])
    residuals = []
    for d in detected:
        mx = s * d["source"][0] + px
        my = s * d["source"][1] + py
        d["fit_canvas"] = [round(mx, 3), round(my, 3)]
        d["residual_px"] = round(float(math.hypot(mx - d["canvas"][0], my - d["canvas"][1])), 3)
        residuals.append(d["residual_px"])
    return {"scale": s, "px": px, "py": py, "size_canvas": s * SOURCE_SIZE,
            "knobs": detected, "fit_rms_px": round(float(np.sqrt(np.mean(np.square(residuals)))), 3),
            "fit_max_px": round(float(max(residuals)), 3)}


def _diff_component(diff: np.ndarray, x0: int, y0: int, x1: int, y1: int,
                    thr: float = 15.0, min_px: int = 12) -> tuple[int, int, int, int, int] | None:
    """Largest connected component of |clean - ref| inside an ROI."""
    m = diff[y0:y1, x0:x1] > thr
    lab, n = ndi.label(m)
    best = None
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) < min_px:
            continue
        c = (len(xs), x0 + int(xs.min()), x0 + int(xs.max()),
             y0 + int(ys.min()), y0 + int(ys.max()))
        if best is None or c[0] > best[0]:
            best = c
    return best


def _comp_to_box(comp: tuple[int, int, int, int, int], pad: int = 1) -> dict[str, Any]:
    _, x0, x1, y0, y1 = comp
    bx0, by0 = x0 - pad, y0 - pad
    bw, bh = (x1 - x0 + 1) + 2 * pad, (y1 - y0 + 1) + 2 * pad
    return {"bbox": [bx0, by0, bw, bh],
            "center": [round((x0 + x1) / 2.0, 2), round((y0 + y1) / 2.0, 2)],
            "pixels": int(comp[0])}


def extract_top_elements(ref: np.ndarray, clean: np.ndarray) -> dict[str, Any]:
    """Extract top console controls strictly inside their native reference ROIs.

    Layout audit 5B1: no global 5-icon row.  Undo/Redo sit under FEDOROV in
    the left column, A/B is between the baked A and B letters, Save is right
    of the preset capsule, and Settings Gear occupies the top-right corner
    (which 5A mis-assigned to A/B).
    """
    diff = np.abs(clean - ref).mean(axis=2)
    lum = ref.mean(axis=2)
    hp = lum - ndi.gaussian_filter(lum, 15.0)

    # FEDOROV (About click zone): bright text in x40..180, y45..85.
    m = diff[45:85, 40:180] > 20.0
    ys, xs = np.where(m)
    fx0, fx1 = 40 + int(xs.min()), 40 + int(xs.max())
    fy0, fy1 = 45 + int(ys.min()), 45 + int(ys.max())
    about_bbox = [fx0 - 8, fy0 - 8, (fx1 - fx0 + 1) + 16, (fy1 - fy0 + 1) + 16]

    # Capsule border (rounded rectangle) via high-pass border lines.
    top_rows = []
    for y in range(42, 88):
        if float(hp[y, 300:660].mean()) > 40.0:
            top_rows.append(y)
    top_y, bottom_y = min(top_rows), max(top_rows)
    col_xs = []
    for x in range(300, 660):
        if int((hp[40:90, x] > 12.0).sum()) > 24:
            col_xs.append(x)
    left_x, right_x = min(col_xs), max(col_xs)
    outer = [left_x, top_y, right_x - left_x + 1, bottom_y - top_y + 1]

    # Capsule content components (left arrow, text, right arrow).
    cm = diff[top_y + 6:bottom_y - 5, left_x + 4:right_x - 3] > 18.0
    lab, n = ndi.label(cm)
    comps = []
    for i in range(1, n + 1):
        yy, xx = np.where(lab == i)
        if len(xx) >= 8:
            comps.append((len(xx), left_x + 4 + int(xx.min()), left_x + 4 + int(xx.max()),
                          top_y + 6 + int(yy.min()), top_y + 6 + int(yy.max())))
    comps.sort(key=lambda c: c[1])
    left_arrow = next(c for c in comps if c[2] < left_x + 50)
    right_arrow = next(c for c in reversed(comps) if c[1] > right_x - 50)
    text_comps = [c for c in comps if c[1] >= left_x + 50 and c[2] <= right_x - 50]
    tx0 = min(c[1] for c in text_comps)
    tx1 = max(c[2] for c in text_comps)
    ty0 = min(c[3] for c in text_comps)
    ty1 = max(c[4] for c in text_comps)
    inner = [left_arrow[1] - 3, min(ty0, left_arrow[3]) - 2,
             right_arrow[2] - left_arrow[1] + 7,
             max(ty1, right_arrow[4]) - min(ty0, left_arrow[3]) + 5]

    # Left column: Undo / Redo directly under FEDOROV (x70..150, y90..122).
    undo_c = _diff_component(diff, 72, 90, 108, 122, 15.0, 20)
    redo_c = _diff_component(diff, 110, 90, 148, 122, 15.0, 20)
    if undo_c is None or redo_c is None:
        raise RuntimeError("Undo/Redo ROI components not found")
    undo = _comp_to_box(undo_c, pad=2)
    redo = _comp_to_box(redo_c, pad=2)

    # A/B switch: strictly between the baked A (x81..88) and B (x129..136) letters.
    ab_c = _diff_component(diff, 90, 122, 128, 152, 15.0, 20)
    if ab_c is None:
        raise RuntimeError("A/B switch ROI component not found")
    ab_box = _comp_to_box(ab_c, pad=2)
    ab_cx, ab_cy = ab_box["center"]

    # Save: visible floppy slot right of the capsule (x645..690, y45..85).
    save_c = _diff_component(diff, 645, 45, 690, 85, 15.0, 20)
    if save_c is None:
        raise RuntimeError("Save icon ROI component not found")
    save = _comp_to_box(save_c, pad=1)

    # Settings Gear: top-right corner (x830..872, y44..84) - NOT A/B.
    gear_c = _diff_component(diff, 830, 44, 872, 84, 15.0, 20)
    if gear_c is None:
        raise RuntimeError("Settings Gear ROI component not found")
    gear = _comp_to_box(gear_c, pad=1)

    # 5B1 polish: tight 128px icon assets are drawn at their exact layout bbox;
    # undo/redo/gear/save are enlarged per reference visual audit.
    def icon_bbox(center, w, h):
        return [round(center[0] - w / 2.0, 2), round(center[1] - h / 2.0, 2), w, h]

    icons = [
        {"id": "save", "label": "Save", "center": save["center"],
         "bbox": icon_bbox(save["center"], 21.0, 21.0), "click_zone": [650, 46, 36, 36],
         "zone": "top_center_right_of_capsule", "source": "reference_roi_diff"},
        {"id": "undo", "label": "Undo", "center": undo["center"],
         "bbox": icon_bbox(undo["center"], 26.0, 19.09), "click_zone": [74, 90, 36, 32],
         "zone": "left_column_under_FEDOROV", "source": "tenebrae_icon_recolored_brass"},
        {"id": "redo", "label": "Redo", "center": redo["center"],
         "bbox": icon_bbox(redo["center"], 26.0, 19.09), "click_zone": [110, 90, 36, 32],
         "zone": "left_column_under_FEDOROV", "source": "tenebrae_icon_recolored_brass"},
        {"id": "gear", "label": "Gear", "center": gear["center"],
         "bbox": icon_bbox(gear["center"], 26.0, 26.0), "click_zone": [830, 44, 42, 40],
         "zone": "top_right_corner", "source": "reference_roi_diff"},
    ]

    return {
        "about": {"bbox": about_bbox, "text_bbox": [fx0, fy0, fx1 - fx0 + 1, fy1 - fy0 + 1],
                  "center": [round((fx0 + fx1) / 2.0, 2), round((fy0 + fy1) / 2.0, 2)]},
        "preset_capsule": {
            "outer_rect": outer,
            "inner_rect": inner,
            "text_rect": [tx0, ty0, tx1 - tx0 + 1, ty1 - ty0 + 1],
            "left_arrow_bbox": [left_arrow[1], left_arrow[3],
                                left_arrow[2] - left_arrow[1] + 1,
                                left_arrow[4] - left_arrow[3] + 1],
            "right_arrow_bbox": [right_arrow[1], right_arrow[3],
                                 right_arrow[2] - right_arrow[1] + 1,
                                 right_arrow[4] - right_arrow[3] + 1],
            "left_arrow_center": [round((left_arrow[1] + left_arrow[2]) / 2.0, 2),
                                  round((left_arrow[3] + left_arrow[4]) / 2.0, 2)],
            "right_arrow_center": [round((right_arrow[1] + right_arrow[2]) / 2.0, 2),
                                   round((right_arrow[3] + right_arrow[4]) / 2.0, 2)],
            "left_arrow_direction": "left",
            "right_arrow_direction": "right",
        },
        "icons": icons,
        "ab_switch": {
            "center": [ab_cx, ab_cy],
            "socket_radius": 15.0,
            "socket_rect": ab_box["bbox"],
            "socket_diameter": 30.0,
            "draw_size_canvas": 42.0,
            "labels": ["A", "B"],
            "baked_letters": {"A": [81, 130, 8, 9], "B": [129, 130, 8, 9]},
            "zone": "left_column_between_baked_A_and_B",
            "sprite": "assets/switch_ab_2pos.png",
            "source": "reference_roi_diff",
        },
        "note": "5B1 ROI fix + polish: Undo/Redo under FEDOROV (TENEBRA glyphs recolored brass, "
                "26x19.09 aspect-locked), A/B between baked A and B (draw 42 px, original color), "
                "Save right of capsule (21 px), Settings Gear top-right (26 px); Mix-Lock at bottom-left "
                "MIX jack (20 px, opacity 60% / transparency 40%, original aspect from TENEBRA native 84x91/91x111); "
                "RAW/ADAPT/LOCK draw 51.5x86.5 (+3%), brass-honey tint.",
    }


def extract_meters(ref: np.ndarray, clean: np.ndarray) -> dict[str, Any]:
    lum = ref.mean(axis=2).astype(np.float64)
    hp = lum - ndi.gaussian_filter(lum, 15.0)
    diff = np.abs(clean - ref).mean(axis=2)

    def find_runs(cols: np.ndarray, min_len: int = 2):
        runs = []
        inr = False
        s = 0
        for i, v in enumerate(cols):
            if v and not inr:
                s = i
                inr = True
            if not v and inr:
                if i - s >= min_len:
                    runs.append((s, i - 1))
                inr = False
        if inr and len(cols) - s >= min_len:
            runs.append((s, len(cols) - 1))
        return runs

    # Groove columns from the lit overlay (diff > 25 over y 300..530).
    left_runs = [(s + 80, e + 80) for s, e in find_runs((diff[300:530, 80:140] > 25).mean(axis=0) > 0.25, 4)]
    right_runs = [(s + 825, e + 825) for s, e in find_runs((diff[300:530, 825:875] > 25).mean(axis=0) > 0.25, 4)]

    # Vertical frame borders via hp.
    left_borders = [x for x in range(80, 145) if hp[190:540, x].mean() > 30.0]
    right_borders = [x for x in range(815, 890) if hp[190:540, x].mean() > 30.0]
    lf0, lf1 = min(left_borders), max(left_borders)
    rf0, rf1 = min(right_borders), max(right_borders)

    # Horizontal frame extent.
    frame_rows = [y for y in range(180, 555)
                  if (hp[y, lf0:lf1 + 1] > 12.0).sum() > (lf1 - lf0) * 0.45]
    fy0, fy1 = min(frame_rows), max(frame_rows)

    # Scale label rows in both side bands.
    def label_rows(x0: int, x1: int):
        rows = hp[180:550, x0:x1].max(axis=1)
        m = rows > 12.0
        lab, n = ndi.label(m)
        groups = []
        for i in range(1, n + 1):
            ys = np.where(lab == i)[0]
            if len(ys) >= 3:
                groups.append((180 + int(ys.min()), 180 + int(ys.max()),
                               round(180 + float(ys.mean()), 2)))
        return groups

    rows_l = label_rows(45, 80)
    rows_r = label_rows(140, 168)
    rows = []
    for a, b in zip(rows_l, rows_r):
        rows.append(round((a[2] + b[2]) / 2.0, 2))
    dbs = [6, 0, -6, -12, -24, -48]
    db_scale = [{"db": d, "y": y} for d, y in zip(dbs, rows)]
    # Piecewise linear dB -> y segments.
    segments = []
    for i in range(len(db_scale) - 1):
        p0, p1 = db_scale[i], db_scale[i + 1]
        segments.append({"db0": p0["db"], "db1": p1["db"], "y0": p0["y"], "y1": p1["y"],
                         "px_per_db": round((p1["y"] - p0["y"]) / (p1["db"] - p0["db"]), 4)})

    # Groove vertical extent from clean segment stack (first/last row > 10 above bg).
    cl = clean.mean(axis=2).astype(np.float64)
    ys_all = []
    for x0, x1 in left_runs + right_runs:
        prof = cl[:, x0:x1 + 1].mean(axis=1) - cl[:, x0 - 6]
        ys = np.where(prof[195:540] > 8.0)[0] + 195
        ys_all.extend(ys.tolist())
    gy0, gy1 = int(min(ys_all)), int(max(ys_all))

    def meter_obj(runs, frame):
        return {
            "frame_rect": [int(frame[0]), int(fy0), int(frame[1] - frame[0] + 1), int(fy1 - fy0 + 1)],
            "grooves": {
                "L": [int(runs[0][0]), gy0, int(runs[0][1] - runs[0][0] + 1), gy1 - gy0 + 1],
                "R": [int(runs[1][0]), gy0, int(runs[1][1] - runs[1][0] + 1), gy1 - gy0 + 1],
            },
            "groove_y_range": [gy0, gy1],
        }

    return {
        "in": meter_obj(left_runs, (lf0, lf1)),
        "out": meter_obj(right_runs, (rf0, rf1)),
        "db_scale": db_scale,
        "db_to_y_segments": segments,
        "label_rows_left": [list(map(float, r)) for r in rows_l],
        "label_rows_right": [list(map(float, r)) for r in rows_r],
        "labels_both_sides": True,
        "mapping": "piecewise-linear per adjacent dB tick; above +6 / below -48 extrapolate linearly",
    }


def extract_bottom(clean: np.ndarray, ref: np.ndarray) -> dict[str, Any]:
    lum = clean.mean(axis=2).astype(np.float64)
    hp = lum - ndi.gaussian_filter(lum, 12.0)
    diff = np.abs(clean - ref).mean(axis=2)

    mix_outer = fit_circle_gradient(lum, 108.0, 626.0, 4.0, 23.0, 31.0, coarse=0.5, fine=0.25)
    mix_inner = fit_circle_gradient(lum, 108.0, 627.0, 4.0, 6.0, 14.0, coarse=0.5, fine=0.25)
    out_outer = fit_circle_gradient(lum, 850.0, 626.0, 4.0, 23.0, 31.0, coarse=0.5, fine=0.25)
    out_inner = fit_circle_gradient(lum, 850.0, 627.0, 4.0, 6.0, 14.0, coarse=0.5, fine=0.25)

    # Reference knob overlay radius around each jack (diff energy falls off ~r=22).
    knob_radius = 22.0

    # Mix-Lock: reference vector icon right of the baked MIX label (x134..166, y645..678).
    ml_c = _diff_component(diff, 136, 648, 166, 678, 15.0, 12)
    if ml_c is None:
        raise RuntimeError("Mix-Lock ROI component not found")
    ml = _comp_to_box(ml_c, pad=2)

    # ADVANCED trapezoid from the clean plate engraving.
    top_ys = []
    for y in range(680, 695):
        xs = np.where(hp[y, 380:580] > 8.0)[0] + 380
        if len(xs) > 90:
            top_ys.append((y, int(xs.min()), int(xs.max())))
    ty, tx0, tx1 = top_ys[0]
    side = []
    for y in range(ty, 712):
        xs = np.where(hp[y, 380:580] > 8.0)[0] + 380
        if len(xs) >= 2 and (int(xs.max()) - int(xs.min())) < 180:
            side.append((y, int(xs.min()), int(xs.max())))
    by, bx0, bx1 = side[-1]
    poly = [[tx0, ty], [tx1, ty], [bx1, by], [bx0, by]]
    text_bbox = [447, 694, 67, 13]
    return {
        "mix": {
            "center": [mix_outer["cx"], mix_outer["cy"]],
            "socket_diameter": mix_outer["d"], "socket_radius": mix_outer["r"],
            "hole_diameter": mix_inner["d"], "hole_radius": mix_inner["r"],
            "socket_bbox": [round(mix_outer["cx"] - mix_outer["r"], 2),
                            round(mix_outer["cy"] - mix_outer["r"], 2),
                            mix_outer["d"], mix_outer["d"]],
            "knob_sprite": "assets/knob_console_brass.png",
            "knob_diameter_canvas": 2.0 * knob_radius,
            "knob_radius_canvas": knob_radius,
            "param": "SYS_MIX",
            "draw_rings": False,
        },
        "out": {
            "center": [out_outer["cx"], out_outer["cy"]],
            "socket_diameter": out_outer["d"], "socket_radius": out_outer["r"],
            "hole_diameter": out_inner["d"], "hole_radius": out_inner["r"],
            "socket_bbox": [round(out_outer["cx"] - out_outer["r"], 2),
                            round(out_outer["cy"] - out_outer["r"], 2),
                            out_outer["d"], out_outer["d"]],
            "knob_sprite": "assets/knob_console_brass.png",
            "knob_diameter_canvas": 2.0 * knob_radius,
            "knob_radius_canvas": knob_radius,
            "param": "SYS_OUTPUT",
            "draw_rings": False,
        },
        "mix_lock": {
            "id": "mix_lock", "label": "Mix-Lock",
            "center": ml["center"],
            "bbox": [round(ml["center"][0] - 10.0, 2), round(ml["center"][1] - 10.0, 2), 20.0, 20.0],
            "click_zone": [round(ml["center"][0] - 16.0, 2), round(ml["center"][1] - 16.0, 2), 32.0, 32.0],
            "asset": "assets/icon_mixlock.png",
            "asset_closed": "assets/icon_lock_closed.png",
            "asset_open": "assets/icon_lock_open.png",
            "zone": "bottom_left_right_of_MIX",
            "source": "reference_roi_diff",
        },
        "advanced_handle": {
            "polygon": poly,
            "bbox": [min(p[0] for p in poly), min(p[1] for p in poly),
                     max(p[0] for p in poly) - min(p[0] for p in poly),
                     max(p[1] for p in poly) - min(p[1] for p in poly)],
            "text_rect": text_bbox,
            "label": "ADVANCED",
        },
    }


# --------------------------------------------------------------------------
# 3. f-hole masks from glow_v4 - v1, voicing angles, LED lens unification
# --------------------------------------------------------------------------
def simplify_rdp(points: np.ndarray, eps: float = 1.5) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 3:
        return pts

    def _rdp(seq):
        if len(seq) < 3:
            return seq
        a, b = seq[0], seq[-1]
        ab = b - a
        denom = float(np.hypot(ab[0], ab[1])) or 1.0
        d = np.abs(ab[0] * (a[1] - seq[:, 1]) - (a[0] - seq[:, 0]) * ab[1]) / denom
        idx = int(np.argmax(d))
        if d[idx] > eps:
            left = _rdp(seq[: idx + 1])
            right = _rdp(seq[idx:])
            return np.vstack([left[:-1], right])
        return np.vstack([a, b])

    far = int(np.argmax(np.hypot(pts[:, 0] - pts[0, 0], pts[:, 1] - pts[0, 1])))
    first = _rdp(pts[: far + 1])
    second = _rdp(np.vstack([pts[far:], pts[0:1]]))
    return np.vstack([first[:-1], second])


def extract_fholes(v1: np.ndarray, g4: np.ndarray) -> dict[str, Any]:
    diff = (g4[..., :3] - v1[..., :3]).mean(axis=2)
    m = diff > 60.0
    m = ndi.binary_opening(m, iterations=1)
    m = ndi.binary_closing(m, iterations=2)
    m = ndi.binary_fill_holes(m)
    lab, n = ndi.label(m)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        if len(xs) > 5000:
            comps.append((len(xs), i, float(xs.mean()), float(ys.mean())))
    comps.sort(reverse=True)
    if len(comps) < 2:
        raise RuntimeError("f-hole mask extraction found fewer than 2 components")
    left = min(comps[:3], key=lambda c: c[2])
    right = max(comps[:3], key=lambda c: c[2])
    out = {}
    for name, comp in (("left", left), ("right", right)):
        mask = lab == comp[1]
        ys, xs = np.where(mask)
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
        sub = mask[y0:y1 + 1, x0:x1 + 1]
        gen = contourpy.contour_generator(z=sub.astype(np.float32))
        lines = gen.lines(0.5)
        polys = []
        for line in lines:
            pts = np.column_stack([line[:, 0] + x0, line[:, 1] + y0])
            if not np.allclose(pts[0], pts[-1]):
                pts = np.vstack([pts, pts[0]])
            simp = simplify_rdp(pts, 1.5)
            polys.append(round_list(simp, 2))
        polys.sort(key=lambda c: -len(c))
        out[name] = {
            "bbox_source": [x0, y0, x1 - x0 + 1, y1 - y0 + 1],
            "area_source_px": int(mask.sum()),
            "centroid_source": [round(float(xs.mean()), 2), round(float(ys.mean()), 2)],
            "polygons_source": polys,
            "threshold_diff": 60.0,
            "source": "glow_v4 - v1 RGB mean difference (not lum<22)",
        }
    return out


def detect_voicing_label_boxes(v1: np.ndarray) -> dict[str, list[int]]:
    """Locate the three baked voicing words in source pixels (high-pass + CC)."""
    lum = v1[..., :3].mean(axis=2).astype(np.float64)
    x0, x1, y0, y1 = 1350, 1750, 840, 1120
    crop = lum[y0:y1, x0:x1]
    hp = crop - ndi.gaussian_filter(crop, 12.0)
    mask = hp > 12.0
    dil = ndi.binary_dilation(mask, structure=np.ones((1, 7)))
    lab, n = ndi.label(dil)
    boxes: list[tuple[int, int, int, int]] = []
    for i, sl in enumerate(ndi.find_objects(lab)):
        if sl is None:
            continue
        h = int(sl[0].stop - sl[0].start)
        w = int(sl[1].stop - sl[1].start)
        area = int((lab[sl] == i + 1).sum())
        if 15 <= h <= 22 and 55 <= w <= 95 and area > 900:
            boxes.append((x0 + int(sl[1].start), y0 + int(sl[0].start), w, h))
    boxes.sort(key=lambda b: b[0])
    if len(boxes) != 3:
        raise RuntimeError(f"expected 3 voicing label boxes, found {boxes}")
    names = ("PIANO", "CELLO", "ORGAN")
    return {name: [int(v) for v in box] for name, box in zip(names, boxes)}


def compute_voicing(v1: np.ndarray) -> dict[str, Any]:
    cx, cy = SRC_VOICING
    items = {}
    for name, (x, y) in SRC_VOICING_DOTS.items():
        dx, dy = x - cx, y - cy
        radius = math.hypot(dx, dy)
        ang_x = math.degrees(math.atan2(dy, dx))
        ang_top = math.degrees(math.atan2(dx, -dy))  # clockwise from top
        items[name] = {
            "source_point": [x, y],
            "dx": round(dx, 2), "dy": round(dy, 2),
            "radius_px": round(radius, 3),
            "angle_deg_from_plus_x": round(ang_x, 3),
            "angle_deg_from_top_clockwise": round(ang_top, 3),
        }
    return {
        "center_source": [cx, cy],
        "center_hole_diameter_source": 62.0,
        "points": items,
        "label_boxes_source": detect_voicing_label_boxes(v1),
        "order": ["PIANO", "CELLO", "ORGAN"],
        "note": "PIANO is left, CELLO is upper centre, ORGAN is right; angles are computed from the "
                "voicing hole centre (1532.0, 1024.5), not from the circle through the three dots.",
    }


def unify_leds_in_frame(frame: np.ndarray, patch_src: np.ndarray,
                        yy: np.ndarray, xx: np.ndarray) -> np.ndarray:
    out = frame.copy()
    for name, (cx, cy, d) in SRC_LEDS.items():
        r = d / 2.0
        rr = np.hypot(xx - cx, yy - cy)
        # feather 3 px ring: fully replaced inside r-3, zero outside r
        w = np.clip((r - rr) / 3.0, 0.0, 1.0)
        w = w * w * (3.0 - 2.0 * w)
        m = w[..., None]
        out[..., :3] = patch_src[..., :3] * m + out[..., :3] * (1.0 - m)
    return out


def generate_pedal_assets(v1: np.ndarray, g4: np.ndarray) -> dict[str, Any]:
    yy, xx = np.mgrid[0:SOURCE_SIZE, 0:SOURCE_SIZE].astype(np.float32)
    # Clean unlit LED lens patches are taken from baseline v1.
    led_patch = v1[..., :3].copy()
    stages = []
    for idx, (stage, fname) in enumerate(PLATE_SOURCES, start=1):
        src_path = PEDAL / fname
        arr = load_rgba_native(src_path)
        arr = unify_leds_in_frame(arr, led_patch, yy, xx)
        rgb = Image.fromarray(np.clip(arr[..., :3], 0, 255).astype(np.uint8), mode="RGB")
        rgb = rgb.resize((PLATE_SIZE, PLATE_SIZE), Image.LANCZOS)
        out_name = f"pedal_plate_{idx}_{stage}.jpg"
        rgb.save(ASSETS / out_name, format="JPEG", quality=86, optimize=True, subsampling=1)
        stages.append({
            "index": idx, "stage": stage, "source": f"user/pedal/{fname}",
            "asset": f"assets/{out_name}", "size": [PLATE_SIZE, PLATE_SIZE],
            "bytes": (ASSETS / out_name).stat().st_size,
        })
    # Shared cleaned alpha mask (noise 0 < alpha < 8 -> 0).
    alpha = v1[..., 3].copy()
    noise_before = int(((alpha > 0) & (alpha < 8)).sum())
    alpha[alpha < 8] = 0.0
    alpha[alpha > 250] = 255.0
    noise_after = int(((alpha > 0) & (alpha < 8)).sum())
    alpha_img = Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8))
    alpha_img = alpha_img.resize((PLATE_SIZE, PLATE_SIZE), Image.LANCZOS)
    aa = np.asarray(alpha_img, dtype=np.uint8).copy()
    aa[aa < 8] = 0
    alpha_img = Image.fromarray(aa)
    alpha_img.save(ASSETS / "pedal_alpha_mask.png", optimize=True)
    # LED verification on the produced plates (resized region).
    led_check = {}
    sx = PLATE_SIZE / SOURCE_SIZE
    for name, (cx, cy, d) in SRC_LEDS.items():
        vals = []
        for st in stages:
            im = np.asarray(Image.open(ROOT / st["asset"]).convert("RGB"), dtype=np.float32)
            pcx, pcy, pr = cx * sx, cy * sx, (d / 2.0 - 3.0) * sx
            yy2, xx2 = np.ogrid[0:PLATE_SIZE, 0:PLATE_SIZE]
            mask = (xx2 - pcx) ** 2 + (yy2 - pcy) ** 2 <= pr ** 2
            vals.append(im[mask].mean(axis=0))
        arrv = np.array(vals)
        led_check[name] = {
            "stage_means": [round(float(v), 2) for v in arrv.mean(axis=1)],
            "max_abs_diff_across_stages": round(float(np.max(np.abs(arrv - arrv[0]))), 3),
        }
    return {
        "stages": stages,
        "alpha_mask": {"asset": "assets/pedal_alpha_mask.png", "size": [PLATE_SIZE, PLATE_SIZE],
                       "noise_px_before": noise_before, "noise_px_after": noise_after,
                       "bytes": (ASSETS / "pedal_alpha_mask.png").stat().st_size},
        "led_unification": {"source": "vespera_frame_v1.png", "feather_px": 3.0,
                            "checks": led_check},
    }


def generate_console_plate(hall_blend: float = 0.0) -> dict[str, Any]:
    clean_path = PEDAL / "console_plate_clean.jpeg"
    bg_path = PEDAL / "background_v1.jpeg"
    clean_img = Image.open(clean_path).convert("RGB").resize((CONSOLE_W, CONSOLE_H), Image.LANCZOS)
    clean = np.asarray(clean_img, dtype=np.float32)
    if hall_blend > 0.0:
        bg = np.asarray(Image.open(bg_path).convert("RGB").resize((CONSOLE_W, CONSOLE_H), Image.LANCZOS),
                        dtype=np.float32)
        clean = blend_hall(clean, bg, hall_blend)
    out = Image.fromarray(np.clip(clean, 0, 255).astype(np.uint8), mode="RGB")
    out.save(ASSETS / "console_plate.jpg", format="JPEG", quality=88, optimize=True, subsampling=1)
    return {"asset": "assets/console_plate.jpg", "size": [CONSOLE_W, CONSOLE_H],
            "hall_blend": round(float(hall_blend), 3),
            "bytes": (ASSETS / "console_plate.jpg").stat().st_size,
            "real_format": pil_format(ASSETS / "console_plate.jpg")}


def hall_mask(h: int, w: int) -> np.ndarray:
    """Radial mask strictly behind the central pedal zone; protects side meters/top."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.5, h * 0.5
    rx, ry = w * 0.3125, h * 0.4028   # 300 x 290 px on 960x720
    r = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    m = 1.0 - smoothstep(0.45, 1.0, r)
    # protect FEDOROV/top bar, IN/OUT meter columns and bottom edge
    x960 = xx * (960.0 / w)
    y720 = yy * (720.0 / h)
    m *= smoothstep(100.0, 130.0, y720)
    m *= smoothstep(175.0, 205.0, x960) * (1.0 - smoothstep(760.0, 790.0, x960))
    m *= 1.0 - smoothstep(650.0, 685.0, y720)
    return np.clip(m, 0.0, 1.0)


def blend_hall(clean: np.ndarray, bg: np.ndarray, amount: float) -> np.ndarray:
    h, w = clean.shape[:2]
    m = hall_mask(h, w)[..., None] * float(amount)
    return clean * (1.0 - m) + bg * m


# --------------------------------------------------------------------------
# 4. sprite calibration
# --------------------------------------------------------------------------
def alpha_bbox_center(alpha: np.ndarray, thr: float = 32.0) -> tuple[float, float]:
    ys, xs = np.where(alpha > thr)
    return (float(xs.min() + xs.max()) / 2.0, float(ys.min() + ys.max()) / 2.0)


def recenter_rgba_sprite(img: Image.Image, thr: float = 32.0) -> Image.Image:
    """Shift sprite content so its alpha bbox centre lands on (127.5, 127.5)."""
    arr = np.asarray(img, dtype=np.float32)
    cx, cy = alpha_bbox_center(arr[..., 3], thr)
    dx, dy = 127.5 - cx, 127.5 - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return img
    out = np.empty_like(arr)
    for ch in range(4):
        out[..., ch] = ndi.shift(arr[..., ch], [dy, dx], order=1, mode="constant", cval=0.0)
    out[..., 3][out[..., 3] < 8] = 0.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def premultiplied_resize(arr: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Resize straight-alpha RGBA in premultiplied space (no dark fringes)."""
    rgb = arr[..., :3].astype(np.float64)
    a = arr[..., 3].astype(np.float64)
    af = np.clip(a / 255.0, 0.0, 1.0)
    pm = np.concatenate([rgb * af[..., None], a[..., None]], axis=2)
    chans = []
    for i in range(4):
        im = Image.fromarray(np.clip(pm[..., i], 0, 255).astype(np.uint8), mode="L")
        chans.append(np.asarray(im.resize(size, Image.LANCZOS), dtype=np.float64))
    out = np.stack(chans, axis=2)
    ao = np.clip(out[..., 3], 0.0, 255.0)
    denom = np.maximum(ao[..., None] / 255.0, 1e-6)
    rgb_out = np.where(ao[..., None] > 0.5, out[..., :3] / denom, 0.0)
    return np.concatenate([np.clip(rgb_out, 0, 255), ao[..., None]], axis=2)


def largest_alpha_component(arr: np.ndarray) -> np.ndarray:
    """Keep only the largest connected alpha>8 component (removes stray pixels)."""
    mask = arr[..., 3] > 8.0
    lab, n = ndi.label(mask)
    if n <= 1:
        return arr
    counts = np.bincount(lab.ravel())
    counts[0] = 0
    keep = lab == int(np.argmax(counts))
    out = arr.copy()
    out[~keep] = 0.0
    return out


def tight_icon_rgba(img: Image.Image, out_size: int | None = 128,
                    recolor: tuple[int, int, int] | None = None,
                    square: bool = False) -> Image.Image:
    """Crop to alpha bbox, preserve aspect, optionally fit into out_size.
    out_size=None keeps native tight pixels (locks, exact original aspect)."""
    im = img.convert("RGBA")
    arr = np.asarray(im, dtype=np.float32)
    a = arr[..., 3]
    ys, xs = np.where(a > 16)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    crop = im.crop((x0, y0, x1, y1))
    w, h = crop.size
    if out_size is None:
        if recolor is not None:
            ra = np.asarray(crop, dtype=np.float32)
            lum = 0.2126 * ra[..., 0] + 0.7152 * ra[..., 1] + 0.0722 * ra[..., 2]
            alpha_w = ra[..., 3] / 255.0
            mean_l = max(float(np.average(lum, weights=alpha_w)), 1e-6)
            target = np.array(recolor, dtype=np.float32)[None, None, :]
            ra[..., :3] = np.clip(target * (lum / mean_l)[..., None], 0.0, 255.0)
            crop = Image.fromarray(np.clip(ra, 0, 255).astype(np.uint8))
        return crop
    scale = float(out_size) / float(max(w, h))
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    res = crop.resize((nw, nh), Image.LANCZOS)
    if recolor is not None:
        ra = np.asarray(res, dtype=np.float32)
        lum = 0.2126 * ra[..., 0] + 0.7152 * ra[..., 1] + 0.0722 * ra[..., 2]
        alpha_w = ra[..., 3] / 255.0
        mean_l = max(float(np.average(lum, weights=alpha_w)), 1e-6)
        target = np.array(recolor, dtype=np.float32)[None, None, :]
        ra[..., :3] = np.clip(target * (lum / mean_l)[..., None], 0.0, 255.0)
        res = Image.fromarray(np.clip(ra, 0, 255).astype(np.uint8))
    if not square:
        return res
    canvas = Image.new("RGBA", (out_size, out_size), (0, 0, 0, 0))
    canvas.paste(res, ((out_size - nw) // 2, (out_size - nh) // 2), res)
    return canvas


def tint_brass_asset(img: Image.Image, amount: float = 0.30,
                     target_hex: str | None = None, lifted: bool = False) -> Image.Image:
    """Blend RGB toward a brass target while preserving luminance shading.
    lifted=True uses a raised-floor luminance ramp for brighter brass alloys."""
    arr = np.asarray(img.convert("RGBA"), dtype=np.float32)
    lum = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    brass = np.array(hex_rgb(target_hex or PALETTE["antique_brass"]), dtype=np.float32)
    if lifted:
        scale = 0.55 + 0.45 * (lum / 255.0)
    else:
        brass_l = float(0.2126 * brass[0] + 0.7152 * brass[1] + 0.0722 * brass[2])
        scale = lum / brass_l
    target = np.clip(brass[None, None, :] * scale[..., None], 0.0, 255.0)
    out = arr.copy()
    out[..., :3] = arr[..., :3] * (1.0 - amount) + target * amount
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def generate_sprites() -> dict[str, Any]:
    info: dict[str, Any] = {}
    # knob_pedal from knob_tenebrae_flat_v2.png
    im = Image.open(PEDAL / "knob_tenebrae_flat_v2.png").convert("RGBA")
    a = np.asarray(im, dtype=np.float32)[..., 3]
    cx, cy = alpha_bbox_center(a)
    half = 725.0
    box = (int(round(cx - half)), int(round(cy - half)),
           int(round(cx + half)), int(round(cy + half)))
    out = im.crop(box).resize((256, 256), Image.LANCZOS)
    oa = np.asarray(out, dtype=np.float32)[..., 3]
    oa[oa < 8] = 0
    out.putalpha(Image.fromarray(np.clip(oa, 0, 255).astype(np.uint8), mode="L"))
    out = recenter_rgba_sprite(out)
    out.save(ASSETS / "knob_pedal.png", optimize=True)
    cxo, cyo = alpha_bbox_center(np.asarray(out)[..., 3])
    info["knob_pedal"] = {"asset": "assets/knob_pedal.png", "size": [256, 256],
                          "axis_center": [round(cxo, 2), round(cyo, 2)],
                          "axis_offset_from_center_px": round(math.hypot(cxo - 127.5, cyo - 127.5), 3),
                          "source": "knob_tenebrae_flat_v2.png"}

    # knob_console_brass
    im = Image.open(PEDAL / "knob_console_brass.png").convert("RGBA")
    a = np.asarray(im, dtype=np.float32)[..., 3]
    cx, cy = alpha_bbox_center(a)
    half = 1004.0
    box = (int(round(cx - half)), int(round(cy - half)),
           int(round(cx + half)), int(round(cy + half)))
    out = im.crop(box).resize((256, 256), Image.LANCZOS)
    oa = np.asarray(out, dtype=np.float32)[..., 3]
    oa[oa < 8] = 0
    out.putalpha(Image.fromarray(np.clip(oa, 0, 255).astype(np.uint8), mode="L"))
    out = recenter_rgba_sprite(out)
    out.save(ASSETS / "knob_console_brass.png", optimize=True)
    cxo, cyo = alpha_bbox_center(np.asarray(out)[..., 3])
    info["knob_console_brass"] = {"asset": "assets/knob_console_brass.png", "size": [256, 256],
                                  "axis_center": [round(cxo, 2), round(cyo, 2)],
                                  "axis_offset_from_center_px": round(math.hypot(cxo - 127.5, cyo - 127.5), 3),
                                  "source": "knob_console_brass.png"}

    # toggle_harmony_3pos: TENEBRA-style complete 256x256 sprites sharing one
    # fixed hinge/nut centre (128,128).  RAW<->LOCK crossfades through ADAPT.
    sheet = load_rgba_native(PEDAL / "toggle_register_3pos.png")
    sh, sw = sheet.shape[:2]
    cols = (sheet[..., 3] > 8).sum(axis=0)
    runs: list[tuple[int, int]] = []
    start = None
    for x in range(sw + 1):
        on = x < sw and cols[x] > 0
        if on and start is None:
            start = x
        elif not on and start is not None:
            if x - start > 100:
                runs.append((start, x - 1))
            start = None
    if len(runs) != 3:
        raise RuntimeError(f"expected 3 harmony toggle sprites, found {runs}")
    fw, fh = 256, 256
    scale_t = 128.0 / (sw / 3.0)  # same physical size as the old 128-px frame
    atlas = Image.new("RGBA", (fw * 3, fh), (0, 0, 0, 0))
    harmony_audit = []
    for i, (x0, x1) in enumerate(runs):
        crop = largest_alpha_component(sheet[:, x0:x1 + 1])
        ys, xs = np.where(crop[..., 3] > 8)
        crop = crop[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        ch, cw = crop.shape[:2]
        mask = crop[..., 3] > 8
        dist = ndi.distance_transform_edt(mask)
        nut_cy, nut_cx = (float(v) for v in np.unravel_index(np.argmax(dist), dist.shape))
        nw, nh = max(1, round(cw * scale_t)), max(1, round(ch * scale_t))
        resized = premultiplied_resize(crop, (nw, nh))
        out = np.zeros((fh, fw, 4), dtype=np.float64)
        ox = int(round(128.0 - nut_cx * scale_t))
        oy = int(round(128.0 - nut_cy * scale_t))
        sx0, sy0 = max(0, -ox), max(0, -oy)
        dx0, dy0 = max(0, ox), max(0, oy)
        ww = min(nw - sx0, fw - dx0)
        hh = min(nh - sy0, fh - dy0)
        out[dy0:dy0 + hh, dx0:dx0 + ww] = resized[sy0:sy0 + hh, sx0:sx0 + ww]
        out = np.stack([ndi.shift(out[..., c], (0.5, 0.5), order=1, mode="constant")
                        for c in range(4)], axis=2)
        a = out[..., 3]
        a[a < 8] = 0.0
        filled = ndi.binary_fill_holes(a > 128)
        a[filled & ~(a > 128)] = 255.0
        out[..., 3] = a
        fr = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGBA")
        fr = tint_brass_asset(fr, 0.42, PALETTE["honey_amber"])
        fa = np.asarray(fr, dtype=np.float32)[..., 3]
        fa[fa < 8] = 0
        fr.putalpha(Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8), mode="L"))
        atlas.paste(fr, (i * fw, 0))
        d2 = ndi.distance_transform_edt(fa > 8)
        cy2, cx2 = (float(v) for v in np.unravel_index(np.argmax(d2), d2.shape))
        harmony_audit.append({"state": ["RAW", "ADAPT", "LOCK"][i],
                              "nut_centre_256": [round(cx2, 3), round(cy2, 3)],
                              "nut_centre_error_px": round(float(np.hypot(cx2 - 128.0, cy2 - 128.0)), 3)})
    atlas.save(ASSETS / "toggle_harmony_3pos.png", optimize=True)
    info["toggle_harmony_3pos"] = {
        "asset": "assets/toggle_harmony_3pos.png",
        "atlas": [fw * 3, fh], "frame_size": [fw, fh], "frames": 3,
        "labels": ["RAW", "ADAPT", "LOCK"],
        "source": "toggle_register_3pos.png",
        "hinge": [128.0, 128.0],
        "source_to_sprite_scale": round(scale_t, 6),
        "nut_alignment_error": round(max(a["nut_centre_error_px"] for a in harmony_audit), 3),
        "states": harmony_audit,
    }

    # voicing labels highlight: exact baked glyph masks from vespera_frame_v1.png
    # re-lit in honey/ivory with a soft glow (frame 160x48, core 128x32 at 16,8).
    v1_img = load_rgba_native(PEDAL / "vespera_frame_v1.png")
    vboxes = detect_voicing_label_boxes(v1_img)
    hfw, hfh = 160, 48
    h_atlas = Image.new("RGBA", (hfw * 3, hfh), (0, 0, 0, 0))
    v_audit = {}
    for i, name in enumerate(("PIANO", "CELLO", "ORGAN")):
        sx, sy, sw_box, sh_box = vboxes[name]
        pad_x = int(round(sw_box * 0.125))
        pad_y = int(round(sh_box * 0.25))
        cx0, cy0 = sx - pad_x, sy - pad_y
        cx1, cy1 = sx + sw_box + pad_x, sy + sh_box + pad_y
        crop = v1_img[cy0:cy1, cx0:cx1, :3].mean(axis=2).astype(np.float64)
        hp = crop - ndi.gaussian_filter(crop, 12.0)
        glyph = np.where(hp > 6.0, np.clip((hp - 6.0) / 16.0, 0.0, 1.0), 0.0)
        gm = Image.fromarray(np.clip(glyph * 255.0, 0, 255).astype(np.uint8), mode="L")
        core = np.asarray(gm.resize((hfw, hfh), Image.LANCZOS), dtype=np.float64) / 255.0
        glow = ndi.gaussian_filter(core, 2.0)
        alpha = np.clip(core + glow * 0.55, 0.0, 1.0)
        core_col = np.array(hex_rgb(PALETTE["pearl_champagne"]), dtype=np.float64)
        glow_col = np.array(hex_rgb(PALETTE["honey_amber"]), dtype=np.float64)
        mix = np.clip(core / np.maximum(alpha, 1e-6), 0.0, 1.0)[..., None]
        rgb = glow_col[None, None, :] * (1.0 - mix) + core_col[None, None, :] * mix
        rgba = np.concatenate([np.clip(rgb, 0, 255), (alpha * 255.0)[..., None]], axis=2)
        fr = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), mode="RGBA")
        h_atlas.paste(fr, (i * hfw, 0))
        v_audit[name] = {"source_box": [sx, sy, sw_box, sh_box],
                         "glyph_pixels": int((core > 0.25).sum()),
                         "max_alpha": int(round(float(alpha.max() * 255.0)))}
    h_atlas.save(ASSETS / "voicing_labels_highlight.png", optimize=True)
    info["voicing_labels_highlight"] = {
        "asset": "assets/voicing_labels_highlight.png",
        "atlas": [hfw * 3, hfh], "frame_size": [hfw, hfh], "frames": 3,
        "core_rect_in_frame": [16, 8, 128, 32],
        "labels": ["PIANO", "CELLO", "ORGAN"], "audit": v_audit,
    }

    # switch_ab_2pos: 2 halves -> 2 frames 128x128
    im = Image.open(PEDAL / "switch_ab_2pos.png").convert("RGBA")
    w, h = im.size
    fw, fh = 128, 128
    atlas = Image.new("RGBA", (fw * 2, fh), (0, 0, 0, 0))
    for i in range(2):
        x0 = int(round(i * w / 2.0))
        x1 = int(round((i + 1) * w / 2.0))
        fr = im.crop((x0, 0, x1, h)).resize((fw, fh), Image.LANCZOS)
        fa = np.asarray(fr, dtype=np.float32)[..., 3]
        fa[fa < 8] = 0
        fr.putalpha(Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8), mode="L"))
        atlas.paste(fr, (i * fw, 0))
    atlas.save(ASSETS / "switch_ab_2pos.png", optimize=True)
    info["switch_ab_2pos"] = {"asset": "assets/switch_ab_2pos.png",
                              "atlas": [fw * 2, fh], "frame_size": [fw, fh], "frames": 2,
                              "labels": ["A", "B"], "source": "switch_ab_2pos.png"}

    # fs_button: keep/clean existing asset, centered 256x256.
    fs = Image.open(ASSETS / "fs_button.png").convert("RGBA")
    fa = np.asarray(fs, dtype=np.float32)[..., 3]
    fa[fa < 8] = 0
    fs.putalpha(Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8), mode="L"))
    fs = recenter_rgba_sprite(fs)
    fs.save(ASSETS / "fs_button.png", optimize=True)
    cxo, cyo = alpha_bbox_center(np.asarray(fs)[..., 3])
    info["fs_button"] = {"asset": "assets/fs_button.png", "size": [256, 256],
                         "axis_center": [round(cxo, 2), round(cyo, 2)],
                         "axis_offset_from_center_px": round(math.hypot(cxo - 127.5, cyo - 127.5), 3),
                         "source": "existing assets/fs_button.png (alpha noise cleaned)"}

    # 5B1 polish: tight 128x128 icons (content fills the square) so C++ draws
    # them at their exact layout bbox. Undo/Redo are taken from the sibling
    # TENEBRA/APHELION project and recolored to the common antique brass.
    brass = hex_rgb(PALETTE["antique_brass"])
    ivory = hex_rgb(PALETTE["aged_ivory"])
    sibling_undo = ROOT.parent / "vst_tenebrae" / "assets" / "icon_undo.png"
    sibling_redo = ROOT.parent / "vst_tenebrae" / "assets" / "icon_redo.png"
    undo_src = Image.open(sibling_undo if sibling_undo.exists() else ASSETS / "icon_undo.png")
    redo_src = Image.open(sibling_redo if sibling_redo.exists() else ASSETS / "icon_redo.png")
    tight_icon_rgba(undo_src, 128, brass, square=False).save(ASSETS / "icon_undo.png", optimize=True)
    tight_icon_rgba(redo_src, 128, brass, square=False).save(ASSETS / "icon_redo.png", optimize=True)

    # Crisp high-resolution vector re-render for Save/Gear/MixLock (16x
    # supersampling at 1024 px, then 8x downsample) - fixes soft upscaled icons.
    S = 16
    N = 64 * S

    def render_vector(name: str, draw_fn) -> None:
        img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        draw_fn(d)
        tight_icon_rgba(img, 256, square=True).save(ASSETS / name, optimize=True)

    def draw_save_icon(d):
        d.rounded_rectangle([12 * S, 12 * S, 52 * S, 52 * S], radius=4 * S,
                            outline=ivory + (255,), width=3 * S)
        d.rectangle([22 * S, 12 * S, 42 * S, 26 * S], outline=ivory + (255,), width=2 * S)
        d.rectangle([20 * S, 34 * S, 44 * S, 52 * S], outline=ivory + (255,), width=2 * S)

    def draw_gear_icon(d):
        cx = cy = 32 * S
        for k in range(8):
            ang = k * math.pi / 4.0
            x0 = cx + 14 * S * math.cos(ang)
            y0 = cy + 14 * S * math.sin(ang)
            x1 = cx + 22 * S * math.cos(ang)
            y1 = cy + 22 * S * math.sin(ang)
            d.line([(x0, y0), (x1, y1)], fill=brass + (255,), width=5 * S)
        d.ellipse([16 * S, 16 * S, 48 * S, 48 * S], outline=brass + (255,), width=4 * S)
        d.ellipse([26 * S, 26 * S, 38 * S, 38 * S], fill=brass + (255,))

    def draw_mixlock_icon(d):
        d.arc([20 * S, 8 * S, 44 * S, 34 * S], 180, 360, fill=brass + (255,), width=4 * S)
        d.line([(20 * S, 21 * S), (20 * S, 28 * S)], fill=brass + (255,), width=4 * S)
        d.line([(44 * S, 21 * S), (44 * S, 28 * S)], fill=brass + (255,), width=4 * S)
        d.rounded_rectangle([14 * S, 27 * S, 50 * S, 54 * S], radius=4 * S,
                            outline=ivory + (255,), width=3 * S)
        pts = []
        for i in range(33):
            x = 19 * S + i * (26 * S / 32.0)
            y = 41 * S - 4 * S * math.sin(i * math.pi / 4.0)
            pts.append((x, y))
        d.line(pts, fill=brass + (255,), width=2 * S)

    render_vector("icon_save.png", draw_save_icon)
    render_vector("icon_gear.png", draw_gear_icon)
    render_vector("icon_mixlock.png", draw_mixlock_icon)
    # Lock glyphs: native tight pixels from TENEBRA/APHELION originals (keep
    # exact original 84x91 / 91x111 aspect; C++ blits centred at 60% opacity (40% transparency)).
    for name in ("icon_lock_closed.png", "icon_lock_open.png"):
        sib = ROOT.parent / "vst_tenebrae" / "assets" / name
        src = Image.open(sib if sib.exists() else ASSETS / name)
        tight_icon_rgba(src, None).save(ASSETS / name, optimize=True)

    info["icons"] = {
        "undo": "assets/icon_undo.png", "redo": "assets/icon_redo.png",
        "save": "assets/icon_save.png", "gear": "assets/icon_gear.png",
        "mix_lock": "assets/icon_mixlock.png",
        "source_undo_redo": "sibling vst_tenebrae/aphelion glyphs, recolored to antique_brass",
        "size": [128, 128], "tight_content": True,
    }
    return info


# --------------------------------------------------------------------------
# 5. layout.json / advanced_layout.json
# --------------------------------------------------------------------------
def canvas_from_source(x: float, y: float, tr: dict[str, Any]) -> list[float]:
    return [round(tr["px"] + x * tr["scale"], 2), round(tr["py"] + y * tr["scale"], 2)]


def build_layout(reg: dict[str, dict[str, Any]], reg_info: dict[str, Any],
                 tr: dict[str, Any], top: dict[str, Any], meters: dict[str, Any],
                 bottom: dict[str, Any], fholes: dict[str, Any], voicing: dict[str, Any],
                 pedal_assets: dict[str, Any], console_info: dict[str, Any],
                 sprites: dict[str, Any]) -> dict[str, Any]:
    scale = tr["scale"]
    px, py = tr["px"], tr["py"]
    size = tr["size_canvas"]
    opaque = [round(px + SRC_OPAQUE_BBOX[0] * scale, 2), round(py + SRC_OPAQUE_BBOX[1] * scale, 2),
              round((SRC_OPAQUE_BBOX[2] - SRC_OPAQUE_BBOX[0]) * scale, 2),
              round((SRC_OPAQUE_BBOX[3] - SRC_OPAQUE_BBOX[1]) * scale, 2)]

    # Transform f-hole polygons to normalized and canvas coordinates.
    fh_out = {}
    for name, fh in fholes.items():
        polys_norm = []
        polys_canvas = []
        for poly in fh["polygons_source"]:
            pn = [[round(x / SOURCE_SIZE, 5), round(y / SOURCE_SIZE, 5)] for x, y in poly]
            pc = [[round(px + x * scale, 2), round(py + y * scale, 2)] for x, y in poly]
            polys_norm.append(pn)
            polys_canvas.append(pc)
        x0, y0, w0, h0 = fh["bbox_source"]
        fh_out[name] = {
            **fh,
            "bbox_canvas": [round(px + x0 * scale, 2), round(py + y0 * scale, 2),
                            round(w0 * scale, 2), round(h0 * scale, 2)],
            "centroid_canvas": canvas_from_source(*fh["centroid_source"], tr),
            "polygons_normalized": polys_norm,
            "polygons_canvas": polys_canvas,
        }

    # Voicing points/labels in canvas coordinates.
    vc = canvas_from_source(*SRC_VOICING, tr)
    vpoints = {}
    for name, item in voicing["points"].items():
        pt = canvas_from_source(*item["source_point"], tr)
        sx, sy, sw_box, sh_box = voicing["label_boxes_source"][name]
        lx = round(px + sx * scale, 2)
        ly = round(py + sy * scale, 2)
        lw = round(sw_box * scale, 2)
        lh = round(sh_box * scale, 2)
        lc = [round(lx + lw * 0.5, 2), round(ly + lh * 0.5, 2)]
        vpoints[name] = {
            **item,
            "canvas_point": pt,
            "label_center_canvas": lc,
            "label_rect_canvas": [lx, ly, lw, lh],
            "label_source_rect": [sx, sy, sw_box, sh_box],
        }
    voicing_out = {
        **voicing,
        "center_canvas": vc,
        "points": vpoints,
    }

    knobs_canvas = []
    for (pid, label, sx, sy), det in zip(SRC_KNOBS, tr["knobs"]):
        cx, cy = canvas_from_source(sx, sy, tr)
        knobs_canvas.append({
            "id": pid, "display_name": reg[pid]["display_name"], "label": label,
            "center_canvas": [cx, cy], "center_source": [sx, sy],
            "detected_center_canvas": det["canvas"],
            "radius_canvas": det["radius_canvas"],
            "sprite": "assets/knob_pedal.png",
            "sprite_diameter_canvas": 56.0,
            "value_range": [reg[pid]["min"], reg[pid]["max"]],
            "default_value": reg[pid]["default_value"],
        })

    harmony_canvas = canvas_from_source(*SRC_HARMONY, tr)
    leds = {}
    for name, (sx, sy, d) in SRC_LEDS.items():
        c = canvas_from_source(sx, sy, tr)
        leds[name] = {"center_source": [sx, sy], "center_canvas": c,
                      "diameter_source": d, "diameter_canvas": round(d * scale, 2),
                      "color": PALETTE["honey_amber"] if name == "CHAMBER" else PALETTE["pearl_champagne"]}
    footswitches = {}
    for name, (sx, sy, d) in SRC_FOOTSWITCHES.items():
        c = canvas_from_source(sx, sy, tr)
        footswitches[name] = {"center_source": [sx, sy], "center_canvas": c,
                              "diameter_source": d, "diameter_canvas": round(d * scale, 2),
                              "sprite": "assets/fs_button.png",
                              "param": "CORE_CHAMBER_ON" if name == "CHAMBER" else "CORE_AETHER_ON"}

    palette_pairs = [
        ("aged_ivory", "obsidian_graphite", "primary text on console"),
        ("antique_brass", "obsidian_graphite", "secondary brass labels on console"),
        ("honey_amber", "obsidian_graphite", "LED / meter accent on console"),
        ("obsidian_graphite", "aged_ivory", "inverse text on ivory capsule"),
        ("obsidian_graphite", "antique_brass", "inverse text on brass button"),
    ]
    wcag = []
    for fg, bg, usage in palette_pairs:
        ratio = contrast_ratio(hex_rgb(PALETTE[fg]), hex_rgb(PALETTE[bg]))
        wcag.append({"fg": fg, "bg": bg, "usage": usage, "ratio": ratio,
                     "wcag_aa_normal": bool(ratio >= 4.5),
                     "wcag_aa_large": bool(ratio >= 3.0)})

    return {
        "schema": "vespera.ui.layout/5a",
        "iteration": "5a",
        "canvas": {"width": W, "height": H, "aspect": "4:3",
                   "scales_percent": [85, 100, 115, 130, 150],
                   "fixed_window": True, "resizable": False,
                   "transform_policy": "setSize only; no setTransform"},
        "registration": reg_info,
        "background": {
            **console_info,
            "clean_source": "user/pedal/console_plate_clean.jpeg",
            "hall_source": "user/pedal/background_v1.jpeg",
            "hall_blend_default": 0.0,
            "hall_blend_switchable_flag": "--hall-blend",
            "hall_blend_3way_candidates": [0.0, 0.10, 0.16],
            "hall_mask": "radial ellipse 300x290 px centred on (480,360), feathered, "
                         "protects FEDOROV/top (y<100), IN/OUT columns (x<180, x>780), bottom (y>685)",
        },
        "pedal": {
            "source": "user/pedal/vespera_frame_v1.png",
            "source_size": SOURCE_SIZE,
            "scale": round(scale, 6),
            "canvas_square_rect": [round(px, 3), round(py, 3), round(size, 3), round(size, 3)],
            "opaque_bbox_canvas": opaque,
            "plate_size": [PLATE_SIZE, PLATE_SIZE],
            "plates": pedal_assets["stages"],
            "alpha_mask": pedal_assets["alpha_mask"],
            "led_unification": pedal_assets["led_unification"],
            "fholes": fh_out,
            "voicing": voicing_out,
            "knob_detection": tr["knobs"],
            "knob_fit_rms_px": tr["fit_rms_px"],
            "knob_fit_max_px": tr["fit_max_px"],
        },
        "controls": {
            "main_knobs": knobs_canvas,
            "harmony": {
                "id": "CORE_HARMONY", "display_name": reg["CORE_HARMONY"]["display_name"],
                "center_canvas": harmony_canvas, "center_source": list(SRC_HARMONY),
                "sprite": "assets/toggle_harmony_3pos.png",
                "sprite_atlas": sprites["toggle_harmony_3pos"]["atlas"],
                "frame_size": sprites["toggle_harmony_3pos"]["frame_size"],
                "labels": ["RAW", "ADAPT", "LOCK"],
                "hinge_sprite": sprites["toggle_harmony_3pos"]["hinge"],
                "nut_alignment_error": sprites["toggle_harmony_3pos"]["nut_alignment_error"],
                "animation": "55 ms crossfade RAW<->LOCK through ADAPT; snap adjacent",
                "draw_rect_canvas": [round(harmony_canvas[0] - 51.5, 2),
                                     round(harmony_canvas[1] - 51.5, 2), 103.0, 103.0],
                "draw_size_canvas": 103.0,
            },
            "voicing": {
                "id": "CORE_VOICING", "display_name": reg["CORE_VOICING"]["display_name"],
                "center_canvas": vc, "center_source": list(SRC_VOICING),
                "sprite": "assets/knob_pedal.png", "sprite_diameter_canvas": 44.0,
                "labels": ["PIANO", "CELLO", "ORGAN"],
                "angles": vpoints,
                "highlight_sprite": "assets/voicing_labels_highlight.png",
                "highlight_atlas": sprites["voicing_labels_highlight"]["atlas"],
                "highlight_frame_size": sprites["voicing_labels_highlight"]["frame_size"],
            },
            "footswitches": footswitches,
            "leds": leds,
        },
        "top": top,
        "meters": meters,
        "bottom": bottom,
        "palette": {
            "colors": PALETTE,
            "semantics": {
                "obsidian_graphite": "console / panel background",
                "antique_brass": "bezels, hairline borders, secondary labels",
                "aged_ivory": "primary typography and readouts",
                "honey_amber": "CHAMBER LED, IN meter fill, amber highlights",
                "pearl_champagne": "AETHER LED and champagne highlights",
                "meter_gold": "lit segmented meter fill",
            },
            "wcag_contrast_pairs": wcag,
        },
        "about_overlay": {
            "trigger": "FEDOROV wordmark click zone",
            "trigger_bbox": top["about"]["bbox"],
            "current_version": "0.6.2",
            "target_version": "1.0.0",
            "title": "VESPERA",
            "subtitle": "by FEDOROV",
            "description": "Luthier Resonator \u00b7 ML Sympathetic Harp \u00b7 Bright Stretch Reverb",
            "specs": [
                "4 DSP Modules \u00b7 Embedded VesperaHarmNet (9,222 params)",
                "48 Parameters \u00b7 15 Factory Presets \u00b7 True Stereo",
            ],
            "footer": "v0.6.2  \u00b7  GNU GPLv3  \u00b7  C++20 / JUCE 7 / SSE2",
            "lines": [
                "Luthier Resonator \u00b7 ML Sympathetic Harp \u00b7 Bright Stretch Reverb",
                "4 DSP Modules \u00b7 Embedded VesperaHarmNet (9,222 params)",
                "48 Parameters \u00b7 15 Factory Presets \u00b7 True Stereo",
            ],
        },
        "sprites": sprites,
        "param_display_names": {pid: spec["display_name"] for pid, spec in reg.items()},
    }


def build_advanced_layout(reg: dict[str, dict[str, Any]], layout: dict[str, Any]) -> dict[str, Any]:
    tabs_spec = [
        ("tab1", "I. WARMTH & CHAMBER",
         ["ADV_INPUT_TRIM", "ADV_HAMMER_ATTACK", "ADV_TRIODE_BIAS", "ADV_OPTO_SUSTAIN",
          "ADV_BODY_SIZE", "ADV_BODY_DAMPING", "ADV_FHOLE_AIR", "ADV_FEEDBACK_BLOOM"],
         4, 2, ["WARMTH", "CHAMBER"], "none"),
        ("tab2", "II. SYMPATHETIC STRINGS",
         ["ADV_STR_MODE", "ADV_STR_DECAY", "ADV_STR_BRIGHTNESS", "ADV_STR_INHARMONICITY",
          "ADV_STR_DETUNE", "ADV_STR_CHAMBER_SEND", "ADV_STR_SWELL_MS", "ADV_STR_OCTAVE_SPAN"],
         4, 2, ["STRINGS", "CHAMBER"], "none"),
        ("tab3", "III. AETHER REVERB",
         ["ADV_AETH_TRANSIENT_CUT", "ADV_AETH_LOW_DECAY", "ADV_AETH_AIR_FREQ", "ADV_AETH_CFWR_SHIMMER",
          "ADV_AETH_DISPERSION", "ADV_AETH_PREDELAY_MS", "ADV_AETH_DAMPER_DEPTH", "ADV_AETH_MOD_DEPTH"],
         4, 2, ["STRETCH", "SHEEN", "PEDAL"], "none"),
        ("tab4", "IV. ML HARMONY BRAIN",
         ["ADV_ML_ADAPT_SPEED", "ADV_ML_ADAPT_DEPTH", "ADV_ML_ENTROPY_GUARD",
          "ADV_ML_CHORD_SENS", "ADV_ML_DAMPER_HOLD_MS", "ADV_ML_SCALE_BIAS"],
         3, 2, ["STRINGS", "PEDAL"], "chroma_astrolabe"),
        ("tab5", "V. STAGE & MIDI",
         ["ADV_SOUNDBOARD_WIDTH", "ADV_SUB_ANCHOR_HZ", "ADV_OPTO_POSITION",
          "ADV_AETHER_LATCH", "ADV_ROUTING_MODE", "SYS_MIDI_CHANNEL"],
         3, 2, ["CHAMBER", "PEDAL"], "midi_cc_learn_map"),
    ]
    tab_centers = [96.0, 288.0, 480.0, 672.0, 864.0]
    drawer_top = 360.0
    right_panel = [598.0, 410.0, 336.0, 270.0]
    # Full-width 4x2 grid for tabs I-III (no placeholder paintings on the right).
    cols4 = [132.0, 364.0, 596.0, 828.0]
    cols3 = [116.0, 297.0, 478.0]
    rows = [486.0, 610.0]
    tabs_out = []
    controls_out = []
    for i, (tid, title, ids, ncols, nrows, spot, panel) in enumerate(tabs_spec):
        cx = tab_centers[i]
        tab_rect = [round(cx - 96.0, 2), 360.0, 192.0, 38.0]
        cols = cols4 if ncols == 4 else cols3
        centers = [[cols[c], rows[r]] for r in range(nrows) for c in range(ncols)]
        tabs_out.append({
            "id": tid, "index": i, "title": title, "rect": tab_rect,
            "label_rect": [round(cx - 88.0, 2), 368.0, 176.0, 22.0],
            "center_x": cx, "active_default": i == 3,
            "spotlight_controls": spot,
            "right_panel": panel,
        })
        for j, pid in enumerate(ids):
            spec = reg[pid]
            ccx, ccy = centers[j]
            if ncols == 4:
                label_rect = [round(ccx - 68, 2), round(ccy - 54, 2), 136, 14]
                value_rect = [round(ccx - 60, 2), round(ccy + 42, 2), 120, 14]
            else:
                label_rect = [round(ccx - 60, 2), round(ccy - 54, 2), 120, 14]
                value_rect = [round(ccx - 52, 2), round(ccy + 42, 2), 104, 14]
            controls_out.append({
                "id": pid, "display_name": spec["display_name"],
                "type": spec["type"], "range": spec["range"], "default": spec["default"],
                "min": spec["min"], "max": spec["max"], "default_value": spec["default_value"],
                "log": bool(spec["log"]), "skew": spec["skew"], "choices": spec["choices"],
                "tab": tid, "tab_index": i,
                "center": [ccx, ccy],
                "knob_radius": 25.0,
                "knob_sprite": "assets/knob_console_brass.png",
                "label_rect": label_rect,
                "value_rect": value_rect,
                "spotlight": spec["display_name"].upper() in spot or any(s in spec["display_name"].upper() for s in spot),
            })
    paintings: list[dict[str, Any]] = []
    about = {
        "rect": [230.0, 150.0, 500.0, 420.0],
        "title_rect": [270.0, 176.0, 420.0, 44.0],
        "subtitle_rect": [270.0, 224.0, 420.0, 22.0],
        "divider_rect": [300.0, 264.0, 360.0, 1.0],
        "description_rect": [250.0, 282.0, 460.0, 24.0],
        "spec_rects": [[250.0, 326.0, 460.0, 20.0], [250.0, 354.0, 460.0, 20.0]],
        "specs": [
            "4 DSP Modules \u00b7 Embedded VesperaHarmNet (9,222 params)",
            "48 Parameters \u00b7 15 Factory Presets \u00b7 True Stereo",
        ],
        "footer_rect": [250.0, 462.0, 460.0, 20.0],
        "close_rect": [440.0, 510.0, 80.0, 28.0],
        "current_version": "0.6.2",
        "target_version": "1.0.0",
        "title": "VESPERA",
        "subtitle": "by FEDOROV",
        "description": "Luthier Resonator \u00b7 ML Sympathetic Harp \u00b7 Bright Stretch Reverb",
        "footer": "v0.6.2  \u00b7  GNU GPLv3  \u00b7  C++20 / JUCE 7 / SSE2",
        "close_label": "Close",
    }
    # Contrast pairs
    pal = layout["palette"]["colors"]
    pairs = [
        ("aged_ivory", "graphite_panel", "drawer body text"),
        ("antique_brass", "graphite_panel", "drawer section labels"),
        ("honey_amber", "graphite_panel", "active tab / astrolabe accent"),
        ("obsidian_graphite", "aged_ivory", "light capsule text"),
    ]
    wcag = []
    for fg, bg, usage in pairs:
        r = contrast_ratio(hex_rgb(pal[fg]), hex_rgb(pal[bg]))
        wcag.append({"fg": fg, "bg": bg, "usage": usage, "ratio": r,
                     "wcag_aa_normal": bool(r >= 4.5), "wcag_aa_large": bool(r >= 3.0)})

    # 36/36 parity check against frozen registry.
    adv_ids = [c["id"] for c in controls_out]
    expected = [pid for pid in reg if pid.startswith("ADV_")] + ["SYS_MIDI_CHANNEL"]
    matched = sorted(adv_ids) == sorted(expected) and len(adv_ids) == 36 and len(set(adv_ids)) == 36
    return {
        "schema": "vespera.ui.advanced_layout/5a",
        "iteration": "5a",
        "canvas": layout["canvas"],
        "drawer": {
            "top_y": drawer_top,
            "rect": [0.0, drawer_top, float(W), float(H - drawer_top)],
            "slide_ms": 170,
            "buffered_slide": True,
            "top_line": [0.0, drawer_top, float(W), 1.0],
            "spotlight": {
                "type": "feathered SpotlightOverlay",
                "upper_rect": [0.0, 0.0, float(W), drawer_top],
                "feather_px": 48.0,
                "targets": ["IN/OUT meters", "top console controls", "visible upper half of pedal"],
            },
        },
        "tabs": tabs_out,
        "tab_row": {"y": 360.0, "height": 38.0, "separator_y": 399.0,
                    "centers_x": tab_centers},
        "content_rect": [24.0, 410.0, 912.0, 270.0],
        "controls": controls_out,
        "grids": {
            "tabs_I_III": {"cols": 4, "rows": 2, "col_centers_x": cols4,
                           "row_centers_y": rows, "knob_radius": 25.0,
                           "arc_inner_radius": 29.0, "arc_outer_radius": 33.0,
                           "full_width": True, "right_panel": "none"},
            "tabs_IV_V": {"cols": 3, "rows": 2, "col_centers_x": cols3,
                          "row_centers_y": rows, "knob_radius": 25.0,
                          "arc_inner_radius": 29.0, "arc_outer_radius": 33.0,
                          "right_panel": ["chroma_astrolabe", "midi_cc_learn_map"]},
        },
        "right_panel": {
            "rect": right_panel,
            "chroma_astrolabe": {
                "tab": "tab4",
                "title_rect": [646.0, 400.0, 240.0, 20.0],
                "glass_rect": [616.0, 426.0, 300.0, 204.0],
                "compass_center": [766.0, 524.0],
                "compass_radius": 84.0,
                "compass_inner_radius": 66.0,
                "note_ring_radius": 75.0,
                "note_medallion_radius": 9.0,
                "hub_radius": 30.0,
                "notes": ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"],
                "note_angle_step_deg": 30.0,
                "note_zero_deg_from_top_clockwise": 0.0,
                "entropy_rect": [616.0, 638.0, 64.0, 36.0],
                "key_lock_rect": [700.0, 638.0, 132.0, 36.0],
                "damper_rect": [852.0, 638.0, 64.0, 36.0],
                "telemetry_contract": {
                    "chroma": "float chroma[12] in 0..1",
                    "key_index": "int 0..11 (C..B)",
                    "entropy": "float 0..1 spectral entropy",
                    "key_lock": "bool CORE_HARMONY == LOCK",
                    "damper_armed": "bool chord-change / damper gate",
                },
            },
            "midi_cc_learn_map": {
                "tab": "tab5",
                "title_rect": [650.0, 400.0, 232.0, 20.0],
                "table_rect": [610.0, 432.0, 314.0, 170.0],
                "header_rect": [610.0, 439.0, 314.0, 16.0],
                "columns": ["CC", "PARAMETER", "VALUE"],
                "column_x": [610.0, 662.0, 858.0],
                "row_height": 18.0,
                "visible_rows": 8,
                "hint_rect": [610.0, 606.0, 314.0, 16.0],
                "clear_selected_rect": [610.0, 630.0, 150.0, 26.0],
                "clear_all_rect": [774.0, 630.0, 150.0, 26.0],
                "default_test_mappings": [[1, "CORE_WARMTH"], [11, "CORE_CHAMBER"], [13, "CORE_STRETCH"]],
                "rows": [
                    {"cc": 1, "param": "CORE_WARMTH"}, {"cc": 11, "param": "CORE_CHAMBER"},
                    {"cc": 12, "param": "CORE_STRINGS"}, {"cc": 13, "param": "CORE_STRETCH"},
                    {"cc": 14, "param": "CORE_SHEEN"}, {"cc": 15, "param": "CORE_PEDAL"},
                    {"cc": 16, "param": "SYS_MIX"}, {"cc": 17, "param": "SYS_OUTPUT"},
                    {"cc": 20, "param": "CORE_HARMONY"}, {"cc": 21, "param": "CORE_VOICING"},
                ],
                "rt_safe": "fixed 128-entry atomic table, no allocation/mutex in processBlock",
            },
        },
        "paintings": paintings,
        "about_overlay": about,
        "param_display_names": {pid: spec["display_name"] for pid, spec in reg.items()},
        "parameter_registry_parity": {
            "expected_count": 36, "actual_count": len(adv_ids),
            "unique_count": len(set(adv_ids)), "matched": bool(matched),
            "ids": adv_ids,
            "missing": sorted(set(expected) - set(adv_ids)),
            "extra": sorted(set(adv_ids) - set(expected)),
        },
        "palette_contrast": wcag,
    }


# --------------------------------------------------------------------------
# 6. 15 factory presets (Init + 14 from iter_1a_dsp_rfc.md section 5)
# --------------------------------------------------------------------------
def build_presets(reg: dict[str, dict[str, Any]]) -> dict[str, Any]:
    defaults = {pid: float(spec["default_value"]) for pid, spec in reg.items()}
    # helper: start from Init defaults, override per RFC table.
    def P(**kw):
        d = dict(defaults)
        d.update({k: float(v) for k, v in kw.items()})
        return d

    def base_common(d, **kw):
        d.update({k: float(v) for k, v in kw.items()})
        return d

    presets = []
    presets.append({
        "index": 0, "id": "Init", "name": "Init", "category": "Init",
        "description": "Neutral factory initialisation (all 48 registry defaults).",
        "params": P(),
    })

    specs = [
        ("P01_Rachmaninoff_Concert_Grand", "Rachmaninoff Concert Grand", "Amp-less Grand Baritone",
         "Reference concert grand in Drop C#/F.",
         dict(CORE_VOICING=0, CORE_WARMTH=55, CORE_CHAMBER=45, CORE_STRINGS=40, CORE_STRETCH=2.7,
              CORE_SHEEN=35, CORE_PEDAL=45, CORE_HARMONY=1, ADV_HAMMER_ATTACK=30,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=35, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=45,
              ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=10, ADV_STR_MODE=0, ADV_STR_SWELL_MS=15,
              ADV_STR_DECAY=2.8, ADV_STR_BRIGHTNESS=4500, ADV_STR_INHARMONICITY=25,
              ADV_STR_DETUNE=2.5, ADV_STR_CHAMBER_SEND=65, ADV_STR_OCTAVE_SPAN=1,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=70, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1, ADV_AETHER_LATCH=0, ADV_ROUTING_MODE=0)),
        ("P02_Intimate_Felt_Upright", "Intimate Felt Upright", "Amp-less Grand Baritone",
         "Intimate quiet sustain, soft hammer felt.",
         dict(CORE_VOICING=0, CORE_WARMTH=65, CORE_CHAMBER=25, CORE_STRINGS=20, CORE_STRETCH=1.0,
              CORE_SHEEN=10, CORE_PEDAL=25, CORE_HARMONY=1, ADV_HAMMER_ATTACK=80,
              ADV_TRIODE_BIAS=40, ADV_OPTO_SUSTAIN=25, ADV_BODY_SIZE=0.96, ADV_BODY_DAMPING=55,
              ADV_FHOLE_AIR=40, ADV_FEEDBACK_BLOOM=5, ADV_STR_MODE=0, ADV_STR_SWELL_MS=15,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=50, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
        ("P03_Iron_Bell_Bass", "Iron Bell Bass", "Amp-less Grand Baritone",
         "Monumental octave riffs, T2 and C2-G2 fifths.",
         dict(CORE_VOICING=0, CORE_WARMTH=60, CORE_CHAMBER=55, CORE_STRINGS=50, CORE_STRETCH=1.3,
              CORE_SHEEN=30, CORE_PEDAL=35, CORE_HARMONY=1, ADV_HAMMER_ATTACK=35,
              ADV_TRIODE_BIAS=55, ADV_OPTO_SUSTAIN=40, ADV_BODY_SIZE=1.05, ADV_BODY_DAMPING=40,
              ADV_FHOLE_AIR=60, ADV_FEEDBACK_BLOOM=25, ADV_STR_MODE=0, ADV_STR_OCTAVE_SPAN=0,
              ADV_STR_SWELL_MS=15, ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=70,
              ADV_SUB_ANCHOR_HZ=110, ADV_OPTO_POSITION=1)),
        ("P04_Romantic_Nocturne", "Romantic Nocturne", "Amp-less Grand Baritone",
         "Long wave, active auto-pedal.",
         dict(CORE_VOICING=0, CORE_WARMTH=50, CORE_CHAMBER=50, CORE_STRINGS=40, CORE_STRETCH=3.6,
              CORE_SHEEN=45, CORE_PEDAL=40, CORE_HARMONY=1, ADV_HAMMER_ATTACK=35,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=45, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=45,
              ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=15, ADV_STR_MODE=0, ADV_STR_SWELL_MS=25,
              ADV_AETH_DAMPER_DEPTH=70, ADV_SOUNDBOARD_WIDTH=60, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
        ("P05_Solo_Cello_Cantilena", "Solo Cello Cantilena", "Cello & Vocal Cantilena",
         "Bowed cantilena, A0 82-104 Hz, ~22 ms attack.",
         dict(CORE_VOICING=1, CORE_WARMTH=70, CORE_CHAMBER=60, CORE_STRINGS=45, CORE_STRETCH=2.2,
              CORE_SHEEN=30, CORE_PEDAL=45, CORE_HARMONY=1, ADV_HAMMER_ATTACK=45,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=45, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=42,
              ADV_FHOLE_AIR=65, ADV_FEEDBACK_BLOOM=15, ADV_STR_MODE=1, ADV_STR_SWELL_MS=45,
              ADV_STR_DECAY=3.2, ADV_STR_BRIGHTNESS=4200, ADV_STR_INHARMONICITY=20,
              ADV_STR_DETUNE=2.0, ADV_STR_CHAMBER_SEND=65, ADV_STR_OCTAVE_SPAN=1,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=65, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
        ("P06_Opera_Bass_Baritone", "Opera Bass-Baritone", "Cello & Vocal Cantilena",
         "Chest resonance ~500 Hz + singer's formant ~2.8 kHz.",
         dict(CORE_VOICING=1, CORE_WARMTH=75, CORE_CHAMBER=55, CORE_STRINGS=40, CORE_STRETCH=1.7,
              CORE_SHEEN=45, CORE_PEDAL=35, CORE_HARMONY=1, ADV_HAMMER_ATTACK=40,
              ADV_TRIODE_BIAS=65, ADV_OPTO_SUSTAIN=55, ADV_BODY_SIZE=1.02, ADV_BODY_DAMPING=45,
              ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=15, ADV_STR_MODE=1, ADV_STR_SWELL_MS=60,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=60, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
        ("P07_Chamber_Strings_Trio", "Chamber Strings Trio", "Cello & Vocal Cantilena",
         "Cello ensemble with phase decorrelation.",
         dict(CORE_VOICING=1, CORE_WARMTH=55, CORE_CHAMBER=65, CORE_STRINGS=45, CORE_STRETCH=2.2,
              CORE_SHEEN=35, CORE_PEDAL=40, CORE_HARMONY=1, ADV_HAMMER_ATTACK=40,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=45, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=42,
              ADV_FHOLE_AIR=60, ADV_FEEDBACK_BLOOM=15, ADV_STR_MODE=1, ADV_STR_SWELL_MS=45,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=60, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
        ("P08_Cathedral_Principal_8_4", "Cathedral Principal 8'+4'", "Cathedral Organ & Drone",
         "Even organ sustain, EDT ~4.2 s.",
         dict(CORE_VOICING=2, CORE_WARMTH=60, CORE_CHAMBER=55, CORE_STRINGS=35, CORE_STRETCH=5.0,
              CORE_SHEEN=35, CORE_PEDAL=40, CORE_HARMONY=1, ADV_HAMMER_ATTACK=35,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=60, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=40,
              ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=20, ADV_STR_MODE=2, ADV_STR_SWELL_MS=15,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=65, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
        ("P09_Notre_Dame_Mixture", "Notre-Dame Mixture", "Cathedral Organ & Drone",
         "Bright organ shimmer, inverted T60(f).",
         dict(CORE_VOICING=2, CORE_WARMTH=55, CORE_CHAMBER=50, CORE_STRINGS=35, CORE_STRETCH=5.6,
              CORE_SHEEN=75, CORE_PEDAL=40, CORE_HARMONY=1, ADV_HAMMER_ATTACK=35,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=55, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=40,
              ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=20, ADV_STR_MODE=2, ADV_STR_SWELL_MS=15,
              ADV_AETH_CFWR_SHIMMER=60, ADV_AETH_AIR_FREQ=2400, ADV_AETH_DAMPER_DEPTH=65,
              ADV_SOUNDBOARD_WIDTH=60, ADV_SUB_ANCHOR_HZ=110, ADV_OPTO_POSITION=1)),
        ("P10_Sub_Bass_Liturgy_Drone", "Sub-Bass Liturgy Drone", "Cathedral Organ & Drone",
         "Extreme drone, clean low end without boom.",
         dict(CORE_VOICING=2, CORE_WARMTH=55, CORE_CHAMBER=40, CORE_STRINGS=30, CORE_STRETCH=8.8,
              CORE_SHEEN=25, CORE_PEDAL=40, CORE_HARMONY=1, ADV_HAMMER_ATTACK=35,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=50, ADV_BODY_SIZE=0.98, ADV_BODY_DAMPING=50,
              ADV_FHOLE_AIR=50, ADV_FEEDBACK_BLOOM=15, ADV_STR_MODE=2, ADV_STR_SWELL_MS=30,
              ADV_AETH_LOW_DECAY=0.55, ADV_AETH_DAMPER_DEPTH=65, ADV_ML_ENTROPY_GUARD=80,
              ADV_SOUNDBOARD_WIDTH=55, ADV_SUB_ANCHOR_HZ=110, ADV_OPTO_POSITION=1)),
        ("P11_Silk_Plate_Bloom", "Silk Plate Bloom", "Bright Stretch Aether",
         "Maximum plate dispersion, viscous stretch.",
         dict(CORE_VOICING=0, CORE_WARMTH=40, CORE_CHAMBER=40, CORE_STRINGS=35, CORE_STRETCH=4.0,
              CORE_SHEEN=55, CORE_PEDAL=40, CORE_HARMONY=1, ADV_HAMMER_ATTACK=35,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=30, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=50,
              ADV_FHOLE_AIR=45, ADV_FEEDBACK_BLOOM=5, ADV_STR_MODE=0, ADV_STR_SWELL_MS=15,
              ADV_AETH_DISPERSION=100, ADV_AETH_TRANSIENT_CUT=100, ADV_AETH_PREDELAY_MS=24,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=65, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
        ("P12_Crystal_Halo_No_Shimmer", "Crystal Halo (No Shimmer)", "Bright Stretch Aether",
         "Airy halo via band-limited CFWR-ADAA1, no crystalline artefacts.",
         dict(CORE_VOICING=0, CORE_WARMTH=35, CORE_CHAMBER=40, CORE_STRINGS=40, CORE_STRETCH=3.4,
              CORE_SHEEN=85, CORE_PEDAL=40, CORE_HARMONY=1, ADV_HAMMER_ATTACK=35,
              ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=30, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=45,
              ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=10, ADV_STR_MODE=0, ADV_STR_SWELL_MS=15,
              ADV_AETH_CFWR_SHIMMER=80, ADV_AETH_AIR_FREQ=2800, ADV_AETH_DAMPER_DEPTH=65,
              ADV_SOUNDBOARD_WIDTH=70, ADV_SUB_ANCHOR_HZ=110, ADV_OPTO_POSITION=1)),
        ("P13_Dark_Cathedral_Lead", "Dark Cathedral Lead", "TENEBRAE -> VESPERA Hybrid",
         "Dense triode drive, readable lead over the mix.",
         dict(CORE_VOICING=0, CORE_WARMTH=80, CORE_CHAMBER=45, CORE_STRINGS=30, CORE_STRETCH=2.7,
              CORE_SHEEN=40, CORE_PEDAL=45, CORE_HARMONY=1, ADV_HAMMER_ATTACK=30,
              ADV_TRIODE_BIAS=60, ADV_OPTO_SUSTAIN=45, ADV_BODY_SIZE=1.0, ADV_BODY_DAMPING=45,
              ADV_FHOLE_AIR=50, ADV_FEEDBACK_BLOOM=20, ADV_STR_MODE=0, ADV_STR_SWELL_MS=15,
              ADV_AETH_DISPERSION=70, ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=65,
              ADV_SUB_ANCHOR_HZ=110, ADV_OPTO_POSITION=1)),
        ("P14_Monolith_Baritone_Wall", "Monolith Baritone Wall", "TENEBRAE -> VESPERA Hybrid",
         "Monumental wall, wide stereo, singing feedback.",
         dict(CORE_VOICING=1, CORE_WARMTH=65, CORE_CHAMBER=70, CORE_STRINGS=55, CORE_STRETCH=3.8,
              CORE_SHEEN=50, CORE_PEDAL=40, CORE_HARMONY=2, ADV_HAMMER_ATTACK=40,
              ADV_TRIODE_BIAS=55, ADV_OPTO_SUSTAIN=45, ADV_BODY_SIZE=1.05, ADV_BODY_DAMPING=40,
              ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=45, ADV_STR_MODE=1, ADV_STR_SWELL_MS=45,
              ADV_AETH_DAMPER_DEPTH=65, ADV_SOUNDBOARD_WIDTH=72, ADV_SUB_ANCHOR_HZ=110,
              ADV_OPTO_POSITION=1)),
    ]
    for idx, (pid, name, category, desc, overrides) in enumerate(specs, start=1):
        d = P(**overrides)
        presets.append({"index": idx, "id": pid, "name": name, "category": category,
                        "description": desc, "params": d})

    # Validate ranges and uniqueness.
    errors = []
    for pr in presets:
        for pid, val in pr["params"].items():
            spec = reg[pid]
            v = float(val)
            if not (spec["min"] - 1e-6 <= v <= spec["max"] + 1e-6):
                errors.append(f"{pr['id']}:{pid}={v} outside [{spec['min']},{spec['max']}]")
            if spec["type"] in ("Choice", "Bool"):
                if abs(v - round(v)) > 1e-6:
                    errors.append(f"{pr['id']}:{pid}={v} not integer choice")
                if not (0 <= int(round(v)) < max(1, len(spec["choices"]))):
                    errors.append(f"{pr['id']}:{pid}={v} choice out of range")
        if len(pr["params"]) != 48:
            errors.append(f"{pr['id']}: expected 48 params, got {len(pr['params'])}")
    signatures = []
    for pr in presets:
        signatures.append(tuple(round(float(pr["params"][pid]), 4) for pid in sorted(reg)))
    unique = len(set(signatures)) == len(signatures)
    if not unique:
        errors.append("duplicate preset parameter vectors detected")
    return {
        "schema": "vespera.presets/5a",
        "iteration": "5a",
        "count": len(presets),
        "factory_count": len(presets) - 1,
        "categories": ["Init", "Amp-less Grand Baritone", "Cello & Vocal Cantilena",
                       "Cathedral Organ & Drone", "Bright Stretch Aether",
                       "TENEBRAE -> VESPERA Hybrid"],
        "unique": bool(unique),
        "validation_errors": errors,
        "presets": presets,
    }


# --------------------------------------------------------------------------
# 7. offscreen mockups (Pillow only, no vision)
# --------------------------------------------------------------------------
def paste_rgba(dst: Image.Image, src: Image.Image, xy, size=None):
    if size is not None:
        src = src.resize((int(round(size[0])), int(round(size[1]))), Image.LANCZOS)
    x, y = int(round(xy[0])), int(round(xy[1]))
    dst.alpha_composite(src, (x, y)) if dst.mode == "RGBA" else dst.paste(src, (x, y), src)


def load_pedal_canvas(layout: dict[str, Any], stage_index: int = 1,
                      with_alpha: bool = True) -> Image.Image:
    ped = layout["pedal"]
    rect = ped["canvas_square_rect"]
    size = int(round(rect[2]))
    plate = Image.open(ROOT / ped["plates"][stage_index - 1]["asset"]).convert("RGB")
    plate = plate.resize((size, size), Image.LANCZOS)
    if with_alpha:
        alpha = Image.open(ROOT / ped["alpha_mask"]["asset"]).convert("L").resize((size, size), Image.LANCZOS)
        plate.putalpha(alpha)
    return plate


def draw_top_ui(img: Image.Image, layout: dict[str, Any], preset_name: str,
                ab_state: str = "A"):
    d = ImageDraw.Draw(img)
    top = layout["top"]
    # FEDOROV is baked in console_plate.jpg; nothing redrawn here.
    # preset selector: no frames/fills, just name + arrows (5B1 polish)
    cap = top["preset_capsule"]
    ox, oy, ow, oh = [int(round(v)) for v in cap["outer_rect"]]
    d.text((ox + 44, oy + 5), preset_name, font=font("UISans-Regular.ttf", 15),
           fill=hex_rgb(PALETTE["aged_ivory"]))
    la = cap["left_arrow_center"]
    ra = cap["right_arrow_center"]
    # left arrow points LEFT, right arrow points RIGHT
    d.polygon([(la[0] - 5, la[1]), (la[0] + 5, la[1] - 6), (la[0] + 5, la[1] + 6)],
              fill=hex_rgb(PALETTE["antique_brass"]))
    d.polygon([(ra[0] + 5, ra[1]), (ra[0] - 5, ra[1] - 6), (ra[0] - 5, ra[1] + 6)],
              fill=hex_rgb(PALETTE["antique_brass"]))
    # ROI-placed vector icons
    icon_map = {"save": "icon_save.png", "undo": "icon_undo.png", "redo": "icon_redo.png",
                "gear": "icon_gear.png", "mix_lock": "icon_mixlock.png"}
    for ic in top["icons"]:
        p = ASSETS / icon_map[ic["id"]]
        if p.exists():
            bw, bh = ic["bbox"][2], ic["bbox"][3]
            im = Image.open(p).convert("RGBA").resize((int(round(bw)), int(round(bh))), Image.LANCZOS)
            cx, cy = ic["center"]
            img.paste(im, (int(round(cx - bw / 2)), int(round(cy - bh / 2))), im)
    # A/B switch between baked A and B letters (left column)
    sw = top["ab_switch"]
    cx, cy = sw["center"]
    sw_im = Image.open(ASSETS / "switch_ab_2pos.png").convert("RGBA")
    fr = sw_im.crop((0 if ab_state == "A" else 128, 0, 128 if ab_state == "A" else 256, 128))
    ab_size = int(round(sw.get("draw_size_canvas", 42.0)))
    fr = fr.resize((ab_size, ab_size), Image.LANCZOS)
    img.paste(fr, (int(round(cx - ab_size / 2)), int(round(cy - ab_size / 2))), fr)


def draw_meters(img: Image.Image, layout: dict[str, Any], lit: bool,
                levels: dict[str, float] | None = None):
    d = ImageDraw.Draw(img, "RGBA")
    meters = layout["meters"]
    scale = meters["db_scale"]
    db_to_y = {e["db"]: e["y"] for e in scale}

    def y_for_db(db: float) -> float:
        pts = sorted(db_to_y.items(), key=lambda kv: kv[1])
        if db <= pts[-1][0]:
            (d0, y0), (d1, y1) = pts[-2], pts[-1]
        elif db >= pts[0][0]:
            (d0, y0), (d1, y1) = pts[0], pts[1]
        else:
            for (d0, y0), (d1, y1) in zip(pts, pts[1:]):
                if d0 <= db <= d1:
                    break
        return y0 + (db - d0) * (y1 - y0) / (d1 - d0)

    for key, mname in (("in", "in"), ("out", "out")):
        m = meters[mname]
        fx, fy, fw, fh = m["frame_rect"]
        d.rounded_rectangle([fx, fy, fx + fw, fy + fh], radius=7,
                            outline=hex_rgb(PALETTE["antique_brass"]) + (200,), width=2)
        # labels on both sides
        for e in scale:
            txt = f"{e['db']:+d}" if e["db"] > 0 else f"{e['db']}"
            for lx in (fx - 31, fx + fw + 6):
                d.text((lx, e["y"] - 6), txt, font=font("UISans-Regular.ttf", 9),
                       fill=hex_rgb(PALETTE["aged_ivory"]) + (210,))
        for ch in ("L", "R"):
            gx, gy, gw, gh = m["grooves"][ch]
            d.rectangle([gx - 1, gy - 1, gx + gw, gy + gh], fill=(12, 10, 9, 255))
            if lit:
                lvl = (levels or {}).get(f"{mname}_{ch}", -18.0)
                ytop = int(round(y_for_db(lvl)))
                y0 = max(gy, min(gy + gh, ytop))
                col = hex_rgb(PALETTE["meter_gold"])
                # segmented fill
                for yy in range(y0, gy + gh, 4):
                    d.rectangle([gx, yy, gx + gw - 1, min(yy + 2, gy + gh - 1)], fill=col + (255,))
            # faint unlit segments
            for yy in range(gy, gy + gh, 4):
                d.line([(gx, yy), (gx + gw - 1, yy)], fill=(70, 58, 40, 90))
    # IN/OUT titles
    d.text((86, 168), "IN", font=font("EBGaramond12-Bold.ttf", 17),
           fill=hex_rgb(PALETTE["aged_ivory"]))
    d.text((848, 168), "OUT", font=font("EBGaramond12-Bold.ttf", 17),
           fill=hex_rgb(PALETTE["aged_ivory"]))


def draw_bottom_ui(img: Image.Image, layout: dict[str, Any]):
    d = ImageDraw.Draw(img, "RGBA")
    bot = layout["bottom"]
    for key, label in (("mix", "MIX"), ("out", "OUT")):
        j = bot[key]
        cx, cy = j["center"]
        kd = int(round(j["knob_diameter_canvas"]))
        ks = Image.open(ASSETS / "knob_console_brass.png").convert("RGBA").resize((kd, kd), Image.LANCZOS)
        img.alpha_composite(ks, (int(round(cx - kd / 2)), int(round(cy - kd / 2))))
    ml = bot["mix_lock"]
    lw, lh = ml["bbox"][2], ml["bbox"][3]
    im = Image.open(ASSETS / "icon_lock_closed.png").convert("RGBA")
    im = im.resize((int(round(lw)), int(round(lh))), Image.LANCZOS)
    img.paste(im, (int(round(ml["center"][0] - lw / 2)), int(round(ml["center"][1] - lh / 2))), im)
    ah = bot["advanced_handle"]
    d = ImageDraw.Draw(img)
    d.polygon([tuple(p) for p in ah["polygon"]], fill=(26, 22, 18),
              outline=hex_rgb(PALETTE["antique_brass"]))
    tr = ah["text_rect"]
    d.text((tr[0], tr[1] - 2), "ADVANCED", font=font("UISans-Bold.ttf", 12),
           fill=hex_rgb(PALETTE["aged_ivory"]))


def draw_strings(img: Image.Image, layout: dict[str, Any], seed: int = 7,
                 energy: float = 1.0):
    """Draw thin vibrating golden strings strictly inside f-hole masks."""
    ped = layout["pedal"]
    fholes = ped["fholes"]
    rect = ped["canvas_square_rect"]
    px, py, size, _ = rect
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    rng = np.random.default_rng(seed)
    for name in ("left", "right"):
        fh = fholes[name]
        bx, by, bw, bh = fh["bbox_canvas"]
        n_strings = 6
        for k in range(n_strings):
            x = bx + bw * (k + 0.5) / n_strings
            phase = rng.uniform(0, 2 * np.pi)
            amp = (1.2 + 1.8 * energy) * rng.uniform(0.6, 1.0)
            pts = []
            for j in range(0, 21):
                yy = by + 4 + (bh - 8) * j / 20.0
                xx = x + amp * math.sin(phase + j * 0.65) * (0.3 + 0.7 * math.sin(math.pi * j / 20.0))
                pts.append((xx, yy))
            od.line(pts, fill=(244, 208, 154, 235), width=1)
    # clip overlay to f-hole polygons via mask
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    for name in ("left", "right"):
        for poly in fholes[name]["polygons_canvas"]:
            md.polygon([tuple(p) for p in poly], fill=255)
    r, g, b, a = overlay.split()
    a = Image.composite(a, Image.new("L", img.size, 0), mask)
    overlay = Image.merge("RGBA", (r, g, b, a))
    img.paste(overlay, (0, 0), overlay)


def render_main_console(layout: dict[str, Any], active: bool = False,
                        preset_name: str = "Init", ab_state: str = "A") -> Image.Image:
    bg = Image.open(ASSETS / "console_plate.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
    img = bg.convert("RGBA")
    draw_top_ui(img, layout, preset_name, ab_state)
    draw_meters(img, layout, lit=active,
                levels={"in_L": -12.0, "in_R": -9.0, "out_L": -6.0, "out_R": -3.0} if active else None)
    draw_bottom_ui(img, layout)
    # pedal plate
    stage = 4 if active else 1   # glow_v3 vs v1
    plate = load_pedal_canvas(layout, stage_index=stage, with_alpha=True)
    rect = layout["pedal"]["canvas_square_rect"]
    img.alpha_composite(plate, (int(round(rect[0])), int(round(rect[1]))))
    # controls on pedal
    for kn in layout["controls"]["main_knobs"]:
        cx, cy = kn["center_canvas"]
        kd = int(round(kn.get("sprite_diameter_canvas", 56.0)))
        ks = Image.open(ASSETS / "knob_pedal.png").convert("RGBA").resize((kd, kd), Image.LANCZOS)
        img.alpha_composite(ks, (int(round(cx - kd / 2)), int(round(cy - kd / 2))))
        d = ImageDraw.Draw(img)
        d.text((cx - 26, cy + 28), kn["label"], font=font("UISans-Bold.ttf", 8),
               fill=hex_rgb(PALETTE["aged_ivory"]) + (220,))
    # harmony toggle
    h = layout["controls"]["harmony"]
    hx, hy = h["center_canvas"]
    at = Image.open(ASSETS / "toggle_harmony_3pos.png").convert("RGBA")
    fw, fh = h["frame_size"]
    fr = at.crop((fw * 1, 0, fw * 2, fh)).resize((int(h["draw_rect_canvas"][2]),
                                                  int(h["draw_rect_canvas"][3])), Image.LANCZOS)
    img.alpha_composite(fr, (int(round(h["draw_rect_canvas"][0])), int(round(h["draw_rect_canvas"][1]))))
    # voicing knob + active mode word highlight (default PIANO = 0)
    v = layout["controls"]["voicing"]
    vx, vy = v["center_canvas"]
    vk = Image.open(ASSETS / "knob_pedal.png").convert("RGBA").resize((44, 44), Image.LANCZOS)
    img.alpha_composite(vk, (int(round(vx - 22)), int(round(vy - 22))))
    vh = Image.open(ASSETS / "voicing_labels_highlight.png").convert("RGBA")
    hfw, hfh = v["highlight_frame_size"]
    active_voicing = 0
    lr = v["angles"][v["labels"][active_voicing]]["label_rect_canvas"]
    hx = lr[0] - lr[2] * 0.125
    hy = lr[1] - lr[3] * 0.25
    hw = lr[2] * 1.25
    hh = lr[3] * 1.5
    hfr = vh.crop((hfw * active_voicing, 0, hfw * (active_voicing + 1), hfh))
    hfr = hfr.resize((int(round(hw)), int(round(hh))), Image.LANCZOS)
    img.alpha_composite(hfr, (int(round(hx)), int(round(hy))))
    # footswitches
    for name, fs in layout["controls"]["footswitches"].items():
        cx, cy = fs["center_canvas"]
        d = fs["diameter_canvas"]
        fb = Image.open(ASSETS / "fs_button.png").convert("RGBA").resize((int(round(d)), int(round(d))), Image.LANCZOS)
        img.alpha_composite(fb, (int(round(cx - d / 2)), int(round(cy - d / 2))))
    # LEDs
    for name, led in layout["controls"]["leds"].items():
        cx, cy = led["center_canvas"]
        r = led["diameter_canvas"] / 2.0
        glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        if active:
            col = hex_rgb(PALETTE["honey_amber"]) if name == "CHAMBER" else hex_rgb(PALETTE["pearl_champagne"])
            for rr, alpha in ((r * 2.0, 35), (r * 1.45, 80), (r * 1.05, 190)):
                gd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col + (alpha,))
            gd.ellipse([cx - r * 0.65, cy - r * 0.65, cx + r * 0.65, cy + r * 0.65],
                       fill=(255, 245, 220, 235))
        else:
            gd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(38, 33, 28, 220),
                       outline=(90, 76, 55, 220), width=1)
        img.alpha_composite(glow)
    return img.convert("RGB")


def draw_painting(img: Image.Image, rect, variant: int = 0):
    """Procedural chiaroscuro panel using background_v1 crops as source texture."""
    x, y, w, h = [int(round(v)) for v in rect]
    bg = Image.open(PEDAL / "background_v1.jpeg").convert("RGB")
    bw, bh = bg.size
    cw, ch = int(bw * 0.42), int(bh * 0.42)
    x0 = int((bw - cw) * (0.12 + 0.17 * (variant % 3)))
    y0 = int((bh - ch) * (0.18 + 0.11 * (variant % 2)))
    crop = bg.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.LANCZOS)
    arr = np.asarray(crop, dtype=np.float32)
    # warm vignette
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vig = np.clip(1.15 - 0.55 * r, 0.25, 1.1)[..., None]
    arr = np.clip(arr * vig * np.array([1.08, 0.94, 0.78]), 0, 255).astype(np.uint8)
    img.paste(Image.fromarray(arr, mode="RGB"), (x, y))
    d = ImageDraw.Draw(img)
    d.rectangle([x, y, x + w, y + h], outline=hex_rgb(PALETTE["brass_dark"]), width=2)


def render_advanced_drawer(layout: dict[str, Any], adv: dict[str, Any],
                           tab_index: int, active: bool = True) -> Image.Image:
    base = render_main_console(layout, active=active, preset_name="Rachmaninoff Concert Grand", ab_state="A")
    img = base.convert("RGBA")
    top_y = int(adv["drawer"]["top_y"])
    # SpotlightOverlay: soft lighten of upper console/pedal area
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None]
    spot = 1.0 - smoothstep(top_y - 48.0, top_y, yy)
    arr = np.clip(arr * (1.0 + 0.16 * spot[..., None]) + 10.0 * spot[..., None], 0, 255)
    img = Image.fromarray(arr.astype(np.uint8), mode="RGB").convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    # drawer body
    d.rectangle([0, top_y, W, H], fill=(21, 19, 17, 248))
    d.line([(0, top_y), (W, top_y)], fill=hex_rgb(PALETTE["antique_brass"]) + (220,), width=2)
    d.line([(24, 399), (936, 399)], fill=hex_rgb(PALETTE["antique_brass"]) + (120,), width=1)
    # tabs
    for t in adv["tabs"]:
        x, y, w, h = t["rect"]
        active_t = t["index"] == tab_index
        d.rounded_rectangle([x, y, x + w, y + h], radius=5,
                            fill=(45, 37, 28, 255) if active_t else (27, 24, 21, 220),
                            outline=hex_rgb(PALETTE["antique_brass"]) if active_t else (95, 80, 60, 180),
                            width=2 if active_t else 1)
        col = hex_rgb(PALETTE["honey_amber"]) if active_t else hex_rgb(PALETTE["aged_ivory"])
        d.text((x + 8, y + 5), t["title"], font=font("UISans-Bold.ttf", 9), fill=col)
    # controls for active tab
    ctrls = [c for c in adv["controls"] if c["tab_index"] == tab_index]
    for c in ctrls:
        cx, cy = c["center"]
        r = c["knob_radius"]
        ks = Image.open(ASSETS / "knob_console_brass.png").convert("RGBA").resize((int(2 * r), int(2 * r)), Image.LANCZOS)
        img.alpha_composite(ks, (int(round(cx - r)), int(round(cy - r))))
        d = ImageDraw.Draw(img, "RGBA")
        lr = c["label_rect"]
        d.text((lr[0], lr[1]), c["display_name"].upper(), font=font("UISans-Bold.ttf", 8),
               fill=hex_rgb(PALETTE["aged_ivory"]))
        vr = c["value_rect"]
        val = c["default_value"]
        if c["type"] == "Choice":
            idx = int(round(val))
            txt = c["choices"][idx] if idx < len(c["choices"]) else str(val)
        elif c["type"] == "Bool":
            txt = "ON" if val >= 0.5 else "OFF"
        else:
            txt = f"{val:.2f}".rstrip("0").rstrip(".") if abs(val) < 10 else f"{val:.0f}"
            txt += (" " + c["skew"].split("/")[0].strip()) if "/" in c["skew"] else ""
        d.text((vr[0], vr[1]), txt, font=font("UISans-Regular.ttf", 9),
               fill=hex_rgb(PALETTE["honey_amber"]))
    # right panel only on tabs IV/V (tabs I-III use full-width 4x2 grid)
    if tab_index < 3:
        pass
    elif tab_index == 3:
        rp = adv["right_panel"]["rect"]
        rx, ry, rw, rh = rp
        d.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=7, fill=(20, 17, 14, 255),
                            outline=hex_rgb(PALETTE["antique_brass"]) + (190,), width=2)
        ca = adv["right_panel"]["chroma_astrolabe"]
        tr = ca["title_rect"]
        d.rectangle([tr[0] - 4, ry - 2, tr[0] + tr[2] + 4, ry + 2], fill=(21, 18, 15, 255))
        d.text((tr[0] + 22, tr[1] + 2), "CHROMA ASTROLABE", font=font("UISans-Bold.ttf", 10),
               fill=(222, 195, 139))
        ccx, ccy = ca["compass_center"]
        R = ca["compass_radius"]
        Ri = ca["compass_inner_radius"]
        RN = ca["note_ring_radius"]
        glass = ca["glass_rect"]
        d.rounded_rectangle([glass[0], glass[1], glass[0] + glass[2], glass[1] + glass[3]],
                            radius=5, fill=(26, 21, 16, 255),
                            outline=hex_rgb(PALETTE["antique_brass"]) + (150,), width=1)
        d.ellipse([ccx - R, ccy - R, ccx + R, ccy + R], fill=(145, 114, 68, 255),
                  outline=hex_rgb(PALETTE["antique_brass"]), width=2)
        d.ellipse([ccx - Ri, ccy - Ri, ccx + Ri, ccy + Ri], fill=(23, 19, 15, 255),
                  outline=hex_rgb(PALETTE["brass_dark"]), width=1)
        hub = ca["hub_radius"]
        d.ellipse([ccx - hub, ccy - hub, ccx + hub, ccy + hub], fill=(35, 28, 20),
                  outline=hex_rgb(PALETTE["antique_brass"]), width=2)
        rng = np.random.default_rng(42)
        chroma = rng.uniform(0.15, 0.95, size=12)
        chroma[0] = 0.95; chroma[4] = 0.8; chroma[7] = 0.85
        nr = ca["note_medallion_radius"]
        for i, note in enumerate(ca["notes"]):
            ang = math.radians(i * 30.0 - 90.0)
            nx = ccx + RN * math.cos(ang)
            ny = ccy + RN * math.sin(ang)
            d.ellipse([nx - nr, ny - nr, nx + nr, ny + nr],
                      fill=(38, 29, 18, 255),
                      outline=hex_rgb(PALETTE["antique_brass"]), width=1)
            d.text((nx - 5, ny - 5), note, font=font("UISans-Bold.ttf", 7),
                   fill=hex_rgb(PALETTE["aged_ivory"]))
            L = Ri * (0.20 + 0.62 * chroma[i])
            d.line([(ccx, ccy), (ccx + L * math.cos(ang), ccy + L * math.sin(ang))],
                   fill=hex_rgb(PALETTE["honey_amber"]) + (150,), width=2)
        d.text((ccx - 14, ccy - 8), "C#", font=font("EBGaramond12-Bold.ttf", 15),
               fill=hex_rgb(PALETTE["aged_ivory"]))
        er = ca["entropy_rect"]; kl = ca["key_lock_rect"]; dm = ca["damper_rect"]
        d.text((er[0] + 2, er[1] + 2), "H 0.24", font=font("UISans-Regular.ttf", 11),
               fill=(237, 225, 203))
        d.text((er[0] + 2, er[1] + 24), "ENTROPY", font=font("UISans-Bold.ttf", 7),
               fill=(155, 142, 123))
        d.rounded_rectangle([kl[0] + 14, kl[1] + 7, kl[0] + kl[2] - 14, kl[1] + 14],
                            radius=3, fill=(42, 36, 28, 255),
                            outline=hex_rgb(PALETTE["brass_dark"]), width=1)
        d.ellipse([kl[0] + 94, kl[1] + 7, kl[0] + 102, kl[1] + 15],
                  fill=hex_rgb(PALETTE["honey_amber"]))
        d.text((kl[0] + 44, kl[1] + 24), "KEY LOCK", font=font("UISans-Bold.ttf", 7),
               fill=(155, 142, 123))
        d.ellipse([dm[0] + 20, dm[1] + 1, dm[0] + 36, dm[1] + 17],
                  fill=hex_rgb(PALETTE["honey_amber"]),
                  outline=hex_rgb(PALETTE["antique_brass"]), width=1)
        d.text((dm[0] + 12, dm[1] + 24), "DAMPER", font=font("UISans-Bold.ttf", 7),
               fill=(155, 142, 123))
    else:
        rp = adv["right_panel"]["rect"]
        rx, ry, rw, rh = rp
        d.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=7, fill=(20, 17, 14, 255),
                            outline=hex_rgb(PALETTE["antique_brass"]) + (190,), width=2)
        mm = adv["right_panel"]["midi_cc_learn_map"]
        tr = mm["title_rect"]
        d.rectangle([tr[0] - 4, ry - 2, tr[0] + tr[2] + 4, ry + 2], fill=(21, 18, 15, 255))
        d.text((tr[0] + 44, tr[1] + 2), "MIDI CC LEARN MAP", font=font("UISans-Bold.ttf", 10),
               fill=(222, 195, 139))
        hdr = mm.get("header_rect", [610.0, 439.0, 314.0, 16.0])
        for ci, col in enumerate(mm["columns"]):
            d.text((mm["column_x"][ci], hdr[1] + 1), col, font=font("UISans-Bold.ttf", 8),
                   fill=(166, 150, 124))
        rows_top = hdr[1] + hdr[3] + 3
        for ri, row in enumerate(mm["rows"][:8]):
            yy = rows_top + ri * mm["row_height"]
            if ri % 2 == 1:
                d.rectangle([mm["column_x"][0] - 4, yy - 2, 924, yy + 14], fill=(255, 255, 255, 7))
            d.text((mm["column_x"][0], yy), f"CC {row['cc']}", font=font("UISans-Regular.ttf", 9),
                   fill=hex_rgb(PALETTE["aged_ivory"]))
            d.text((mm["column_x"][1], yy), row["param"], font=font("UISans-Regular.ttf", 8),
                   fill=hex_rgb(PALETTE["aged_ivory"]))
            d.text((mm["column_x"][2], yy), "0.50", font=font("UISans-Regular.ttf", 9),
                   fill=hex_rgb(PALETTE["aged_ivory"]))
        d.text((mm["hint_rect"][0], mm["hint_rect"][1]), "Right-click any knob: MIDI Learn (CC)",
               font=font("UISans-Regular.ttf", 8), fill=(224, 211, 185))
        for rr, label in ((mm["clear_selected_rect"], "Clear Selected"),
                          (mm["clear_all_rect"], "Clear All")):
            d.rounded_rectangle([rr[0], rr[1], rr[0] + rr[2], rr[1] + rr[3]], radius=5,
                                fill=(42, 36, 28, 255),
                                outline=hex_rgb(PALETTE["antique_brass"]), width=1)
            d.text((rr[0] + 26, rr[1] + 6), label, font=font("UISans-Bold.ttf", 8),
                   fill=hex_rgb(PALETTE["aged_ivory"]))
    return img.convert("RGB")


def render_mockups(layout: dict[str, Any], adv: dict[str, Any]):
    # 1) 2x2 states collage
    p1 = render_main_console(layout, active=False, preset_name="Init", ab_state="A")
    p2 = render_main_console(layout, active=True, preset_name="Rachmaninoff Concert Grand", ab_state="A")
    p3 = render_advanced_drawer(layout, adv, tab_index=3, active=True)
    p4 = render_advanced_drawer(layout, adv, tab_index=0, active=True)
    collage = Image.new("RGB", (W * 2, H * 2), (10, 9, 8))
    for i, (im, cap) in enumerate(((p1, "IDLE: pedal v1 + unlit LEDs"),
                                   (p2, "ACTIVE: CHAMBER + AETHER, glow_v3, live meters + strings"),
                                   (p3, "ADVANCED IV: ML HARMONY BRAIN + Chroma Astrolabe + Spotlight"),
                                   (p4, "ADVANCED I: WARMTH & CHAMBER 4x2 brass mini-knobs"))):
        x = (i % 2) * W
        y = (i // 2) * H
        collage.paste(im, (x, y))
        d = ImageDraw.Draw(collage)
        d.rectangle([x + 6, y + H - 24, x + 430, y + H - 6], fill=(15, 13, 11))
        d.text((x + 12, y + H - 22), cap, font=font("UISans-Bold.ttf", 10),
               fill=hex_rgb(PALETTE["aged_ivory"]))
    collage.save(PLOTS / "ui_mockup_console_states_2x2_5a.png", optimize=True)

    # 2) hall blend 3-way
    clean = np.asarray(Image.open(PEDAL / "console_plate_clean.jpeg").convert("RGB").resize((W, H), Image.LANCZOS),
                       dtype=np.float32)
    bg = np.asarray(Image.open(PEDAL / "background_v1.jpeg").convert("RGB").resize((W, H), Image.LANCZOS),
                    dtype=np.float32)
    panels = []
    for amount in (0.0, 0.10, 0.16):
        blended = blend_hall(clean, bg, amount)
        img = Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
        # ghost the pedal so the hall blend behind the central zone is visible
        plate = load_pedal_canvas(layout, stage_index=1, with_alpha=True)
        pr, pg, pb, pa = plate.split()
        pa = pa.point(lambda v: int(v * 0.22))
        plate = Image.merge("RGBA", (pr, pg, pb, pa))
        rect = layout["pedal"]["canvas_square_rect"]
        img.alpha_composite(plate, (int(round(rect[0])), int(round(rect[1]))))
        im = img.convert("RGB").resize((640, 480), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([8, 8, 176, 32], fill=(15, 13, 11))
        d.text((14, 12), f"HALL BLEND {int(round(amount * 100))}%", font=font("UISans-Bold.ttf", 13),
               fill=hex_rgb(PALETTE["aged_ivory"]))
        panels.append(im)
    strip = Image.new("RGB", (640 * 3, 480), (10, 9, 8))
    for i, im in enumerate(panels):
        strip.paste(im, (i * 640, 0))
    strip.save(PLOTS / "console_hall_blend_3way_5a.png", optimize=True)

    # 3) 5-stage LED unified strip + f-hole masks + voicing angles
    strip_w = 1600
    strip_h = 700
    canvas = Image.new("RGB", (strip_w, strip_h), (12, 11, 10))
    d = ImageDraw.Draw(canvas)
    for i, st in enumerate(layout["pedal"]["plates"]):
        plate = Image.open(ROOT / st["asset"]).convert("RGB").resize((300, 300), Image.LANCZOS)
        alpha = Image.open(ROOT / layout["pedal"]["alpha_mask"]["asset"]).convert("L").resize((300, 300), Image.LANCZOS)
        plate.putalpha(alpha)
        x = i * 320 + 10
        canvas.paste(plate, (x, 30), plate)
        d.text((x + 10, 8), st["stage"], font=font("UISans-Bold.ttf", 14),
               fill=hex_rgb(PALETTE["aged_ivory"]))
    # bottom-left: f-hole mask overlay on glow_v4 plate
    base = Image.open(ROOT / layout["pedal"]["plates"][4]["asset"]).convert("RGB").resize((340, 340), Image.LANCZOS)
    canvas.paste(base, (20, 345))
    md = ImageDraw.Draw(canvas)
    for name, col in (("left", (90, 220, 255)), ("right", (255, 170, 70))):
        for poly in layout["pedal"]["fholes"][name]["polygons_source"]:
            pts = [(20 + x / SOURCE_SIZE * 340, 345 + y / SOURCE_SIZE * 340) for x, y in poly]
            md.line(pts + [pts[0]], fill=col, width=2)
    d.text((30, 325), "f-hole masks from glow_v4 - v1", font=font("UISans-Bold.ttf", 11),
           fill=hex_rgb(PALETTE["aged_ivory"]))
    # bottom-right: voicing angles diagram
    v = layout["pedal"]["voicing"]
    vc = v["center_canvas"]
    # scale canvas coords into the right diagram box
    ox, oy, sc = 470.0, 360.0, 1.55
    dcx = ox + (vc[0] - 560.0) * sc
    dcy = oy + (vc[1] - 270.0) * sc
    md.ellipse([dcx - 30, dcy - 30, dcx + 30, dcy + 30], outline=hex_rgb(PALETTE["antique_brass"]), width=2)
    for name, pt in v["points"].items():
        px = ox + (pt["canvas_point"][0] - 560.0) * sc
        py = oy + (pt["canvas_point"][1] - 270.0) * sc
        md.line([(dcx, dcy), (px, py)], fill=hex_rgb(PALETTE["honey_amber"]), width=2)
        md.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(240, 230, 200))
        ang = pt["angle_deg_from_top_clockwise"]
        md.text((px + 8, py - 8), f"{name} {ang:+.1f} deg", font=font("UISans-Bold.ttf", 10),
                fill=hex_rgb(PALETTE["aged_ivory"]))
    d.text((470, 325), "VOICING angles from hole centre (1532.0, 1024.5)",
           font=font("UISans-Bold.ttf", 11), fill=hex_rgb(PALETTE["aged_ivory"]))
    canvas.save(PLOTS / "pedal_5stage_led_and_fholes_5a.png", optimize=True)


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hall-blend", type=float, default=0.0,
                    help="0..1 soft concert-hall blend behind the central pedal (default 0.0 clean)")
    args = ap.parse_args()
    ASSETS.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)

    reg = load_registry()

    clean_path = PEDAL / "console_plate_clean.jpeg"
    ref_path = PEDAL / "vespera_plugin_reference.jpeg"
    reg_info = register_clean_to_reference(clean_path, ref_path)

    clean960 = load_rgb960(clean_path)
    ref960 = load_rgb960(ref_path)

    tr = detect_pedal_transform(ref960)
    top = extract_top_elements(ref960, clean960)
    meters = extract_meters(ref960, clean960)
    bottom = extract_bottom(clean960, ref960)

    v1 = load_rgba_native(PEDAL / "vespera_frame_v1.png")
    g4 = load_rgba_native(PEDAL / "vespera_frame_glow_v4.png")
    fholes = extract_fholes(v1, g4)
    voicing = compute_voicing(v1)

    console_info = generate_console_plate(args.hall_blend)
    pedal_assets = generate_pedal_assets(v1, g4)
    sprites = generate_sprites()

    layout = build_layout(reg, reg_info, tr, top, meters, bottom, fholes, voicing,
                          pedal_assets, console_info, sprites)
    adv = build_advanced_layout(reg, layout)
    presets = build_presets(reg)

    (ASSETS / "layout.json").write_text(json.dumps(layout, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    (ASSETS / "advanced_layout.json").write_text(json.dumps(adv, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    (ASSETS / "presets_5a.json").write_text(json.dumps(presets, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")

    render_mockups(layout, adv)

    total_bytes = sum(p.stat().st_size for p in ASSETS.rglob("*") if p.is_file())
    summary = {
        "iteration": "5a",
        "script": "src/scripts/calibrate_ui_5a.py",
        "registration": reg_info,
        "pedal_transform": {"scale": round(tr["scale"], 6), "px": round(tr["px"], 3),
                            "py": round(tr["py"], 3), "size": round(tr["size_canvas"], 3),
                            "fit_rms_px": tr["fit_rms_px"], "fit_max_px": tr["fit_max_px"]},
        "voicing_angles": {k: v["angle_deg_from_top_clockwise"] for k, v in voicing["points"].items()},
        "fhole_areas_source": {k: v["area_source_px"] for k, v in fholes.items()},
        "led_checks": pedal_assets["led_unification"]["checks"],
        "assets_total_bytes": total_bytes,
        "assets_budget_bytes": ASSET_BUDGET,
        "assets_within_budget": bool(total_bytes <= ASSET_BUDGET),
        "layout_json_bytes": (ASSETS / "layout.json").stat().st_size,
        "advanced_layout_json_bytes": (ASSETS / "advanced_layout.json").stat().st_size,
        "presets_count": presets["count"],
        "presets_unique": presets["unique"],
        "presets_errors": presets["validation_errors"],
        "advanced_parity": adv["parameter_registry_parity"]["matched"],
        "mockups": [
            "docs/iterations/iter_5a/plots/ui_mockup_console_states_2x2_5a.png",
            "docs/iterations/iter_5a/plots/console_hall_blend_3way_5a.png",
            "docs/iterations/iter_5a/plots/pedal_5stage_led_and_fholes_5a.png",
        ],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
