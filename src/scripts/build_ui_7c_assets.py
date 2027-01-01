#!/usr/bin/env python3
"""VESPERA Iteration 7C - deterministic UI asset build (numeric, no vision).

Reads user/ strictly read-only and generates:
  assets/icon_copy.png          (64x64 RGBA, rasterised from 21-iconoir-copy.svg)
  assets/pedal_shadow.png       (1536x1536 RGBA, AO + cast shadow, light 135 deg)
  assets/knob_pedal_shadow.png  (384x384 RGBA, 96x96 canvas window)
  assets/knob_brass_shadow.png  (384x384 RGBA, 96x96 canvas window)
  assets/advanced_word_glow.png (232x80 RGBA, zero alpha on all 4 borders)
  assets/advanced_word_mask.png (232x80 RGBA, glyph mask)
and writes the layout.json 7C geometry nodes (top.ab_copy, bottom.advanced_handle.glow_rect).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[2]
PEDAL = ROOT / "user" / "pedal"
ASSETS = ROOT / "assets"

W, H = 960, 720
PLATE_SIZE = 1536
CONSOLE_W, CONSOLE_H = 2304, 1728
CANVAS_PER_PLATE = 810.087 / 1536.0  # plate pixel -> canvas pixel
SHADOW_RGB = (8, 6, 4)
KNOB_WINDOW = 96  # canvas px window for knob shadows (96x96)
KNOB_ASSET = 384  # 4 px per canvas px

ADV_REGION = [423, 680, 116, 40]  # canvas rect with >=12 px padding around word
ADV_SIZE = (232, 80)  # @2x canvas


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


# --------------------------------------------------------------------------
# 1. SVG copy icon -> 64x64 RGBA PNG
# --------------------------------------------------------------------------
def _parse_svg_path(d: str) -> list[list[tuple[float, float]]]:
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtZz]|-?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
    i = 0
    subpaths: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    x = y = 0.0
    start = (0.0, 0.0)
    cmd = ""
    while i < len(tokens):
        t = tokens[i]
        if re.match(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                if cur:
                    cur.append(start)
                    subpaths.append(cur)
                    cur = []
                x, y = start
                continue
        def num() -> float:
            nonlocal i
            v = float(tokens[i])
            i += 1
            return v
        if cmd == "M":
            if cur:
                subpaths.append(cur)
            x, y = num(), num()
            start = (x, y)
            cur = [(x, y)]
            cmd = "L"
        elif cmd == "L":
            x, y = num(), num()
            cur.append((x, y))
        elif cmd == "H":
            x = num()
            cur.append((x, y))
        elif cmd == "V":
            y = num()
            cur.append((x, y))
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = num(), num(), num(), num(), num(), num()
            p0 = (x, y)
            for k in range(1, 17):
                t01 = k / 16.0
                mt = 1.0 - t01
                px = mt**3 * p0[0] + 3 * mt**2 * t01 * x1 + 3 * mt * t01**2 * x2 + t01**3 * x3
                py = mt**3 * p0[1] + 3 * mt**2 * t01 * y1 + 3 * mt * t01**2 * y2 + t01**3 * y3
                cur.append((px, py))
            x, y = x3, y3
        else:
            raise RuntimeError(f"unsupported SVG command {cmd}")
    if cur:
        subpaths.append(cur)
    return subpaths


def build_icon_copy() -> dict:
    svg_path = PEDAL / "21-iconoir-copy.svg"
    svg = svg_path.read_text(encoding="utf-8")
    vb = re.search(r'viewBox="([\d.\s]+)"', svg)
    vx, vy, vw, vh = [float(v) for v in vb.group(1).split()]
    stroke_w = float(re.search(r'stroke-width="([\d.]+)"', svg).group(1))
    paths = re.findall(r'<path[^>]*\sd="([^"]+)"', svg)

    out = 64
    ss = 8
    N = out * ss  # 512
    scale = N / vw
    mask = Image.new("L", (N, N), 0)
    draw = ImageDraw.Draw(mask)
    sw = max(1, int(round(stroke_w * scale)))
    rad = sw / 2.0
    for d in paths:
        for poly in _parse_svg_path(d):
            pts = [((px - vx) * scale, (py - vy) * scale) for px, py in poly]
            if len(pts) >= 2:
                draw.line(pts, fill=255, width=sw, joint="curve")
            for px, py in pts:
                draw.ellipse([px - rad, py - rad, px + rad, py + rad], fill=255)
    alpha = np.asarray(mask.resize((out, out), Image.LANCZOS), dtype=np.float32)
    alpha[alpha < 8.0] = 0.0
    # Safe-area glyph (48x48 centered) check.
    ys, xs = np.where(alpha > 8.0)
    bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    cx = float(xs.mean()) if len(xs) else 0.0
    cy = float(ys.mean()) if len(ys) else 0.0
    # Subtle antique-brass gradient: champagne top-left -> brass bottom-right.
    yy, xx = np.mgrid[0:out, 0:out].astype(np.float32)
    t = np.clip((xx + yy) / (2.0 * (out - 1)), 0.0, 1.0)
    c0 = np.array(hex_rgb("#D8BF8A"), dtype=np.float32)
    c1 = np.array(hex_rgb("#C5A265"), dtype=np.float32)
    rgb = c0[None, None, :] * (1.0 - t[..., None]) + c1[None, None, :] * t[..., None]
    rgba = np.concatenate([rgb, alpha[..., None]], axis=2)
    Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), mode="RGBA").save(
        ASSETS / "icon_copy.png", optimize=True)
    return {
        "asset": "assets/icon_copy.png", "size": [out, out],
        "source": "user/pedal/21-iconoir-copy.svg", "svg_paths": len(paths),
        "stroke_width_viewbox": stroke_w,
        "glyph_bbox": bbox, "centroid_px": [round(cx, 2), round(cy, 2)],
        "centroid_offset_px": round(math.hypot(cx - 31.5, cy - 31.5), 3),
        "max_alpha": int(alpha.max()),
        "transparent_border": bool(alpha[0, :].max() == 0 and alpha[-1, :].max() == 0
                                   and alpha[:, 0].max() == 0 and alpha[:, -1].max() == 0),
    }


# --------------------------------------------------------------------------
# 2. Baked directional shadows (light from top-left, 135 deg)
# --------------------------------------------------------------------------
def _screen(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return 1.0 - (1.0 - a) * (1.0 - b)


def _rgba_from_alpha(alpha: np.ndarray, rgb=SHADOW_RGB) -> Image.Image:
    a = np.clip(alpha, 0.0, 1.0)
    out = np.zeros((a.shape[0], a.shape[1], 4), dtype=np.uint8)
    out[..., 0] = rgb[0]
    out[..., 1] = rgb[1]
    out[..., 2] = rgb[2]
    out[..., 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    img = Image.fromarray(out, mode="RGBA")
    return img


def _ensure_border_zero(alpha: np.ndarray, border: int = 2) -> np.ndarray:
    out = alpha.copy()
    out[:border, :] = 0.0
    out[-border:, :] = 0.0
    out[:, :border] = 0.0
    out[:, -border:] = 0.0
    return out


def build_pedal_shadow() -> dict:
    mask_img = Image.open(ASSETS / "pedal_alpha_mask.png").convert("L")
    if mask_img.size != (PLATE_SIZE, PLATE_SIZE):
        mask_img = mask_img.resize((PLATE_SIZE, PLATE_SIZE), Image.LANCZOS)
    mask = np.asarray(mask_img, dtype=np.float64) / 255.0
    # AO: narrow contour shadow, (+1,+2) canvas -> plate px, sigma 5 canvas -> plate.
    m_ao = ndi.shift(mask, (2.0 * CANVAS_PER_PLATE, 1.0 * CANVAS_PER_PLATE),
                     order=1, mode="constant", cval=0.0)
    a_ao = ndi.gaussian_filter(m_ao, 5.0 * CANVAS_PER_PLATE) * 0.40
    # Cast: elongated silhouette shifted (+10,+13) canvas, sigma 10 canvas.
    m_cast = ndi.shift(mask, (10.0 * CANVAS_PER_PLATE, 13.0 * CANVAS_PER_PLATE),
                       order=1, mode="constant", cval=0.0)
    a_cast = ndi.gaussian_filter(m_cast, 10.0 * CANVAS_PER_PLATE) * 0.34
    alpha = _screen(a_ao, a_cast)
    alpha = _ensure_border_zero(alpha, 2)
    img = _rgba_from_alpha(alpha)
    img.save(ASSETS / "pedal_shadow.png", optimize=True)

    # Numeric directional audit around the silhouette contour.
    ring = ndi.binary_dilation(mask > 0.5, iterations=60) & ~(mask > 0.5)
    yy, xx = np.mgrid[0:PLATE_SIZE, 0:PLATE_SIZE]
    # shift relative to silhouette centre
    ys, xs = np.where(mask > 0.5)
    cy, cx = float(ys.mean()), float(xs.mean())
    br = ring & (xx > cx + 40) & (yy > cy + 40)
    tl = ring & (xx < cx - 40) & (yy < cy - 40)
    mean_br = float(alpha[br].mean())
    mean_tl = float(alpha[tl].mean())
    return {
        "asset": "assets/pedal_shadow.png", "size": [PLATE_SIZE, PLATE_SIZE],
        "bytes": (ASSETS / "pedal_shadow.png").stat().st_size,
        "offset_ao_canvas": [1.0, 2.0], "sigma_ao_canvas": 5.0, "alpha_ao": 0.40,
        "offset_cast_canvas": [10.0, 13.0], "sigma_cast_canvas": 10.0, "alpha_cast": 0.34,
        "mean_alpha_bottom_right_ring": round(mean_br, 5),
        "mean_alpha_top_left_ring": round(mean_tl, 5),
        "directional_ratio_br_tl": round(mean_br / max(mean_tl, 1e-6), 3),
        "max_alpha": int(round(float(alpha.max()) * 255.0)),
    }


def build_knob_shadow(name: str, src_asset: str, sprite_diameter_canvas: float) -> dict:
    src = Image.open(ASSETS / src_asset).convert("RGBA")
    # Build the silhouette on the 96x96 canvas window at 4 px/canvas.
    win = KNOB_ASSET  # 384
    sil = np.zeros((win, win), dtype=np.float64)
    target_px = int(round(sprite_diameter_canvas / KNOB_WINDOW * win))
    a = src.getchannel("A").resize((target_px, target_px), Image.LANCZOS)
    arr = np.asarray(a, dtype=np.float64) / 255.0
    o = (win - target_px) // 2
    sil[o:o + target_px, o:o + target_px] = arr
    scale = win / float(KNOB_WINDOW)
    m_ao = ndi.shift(sil, (1.2 * scale, 0.8 * scale), order=1, mode="constant", cval=0.0)
    a_ao = ndi.gaussian_filter(m_ao, 2.5 * scale) * 0.45
    m_cast = ndi.shift(sil, (4.2 * scale, 3.0 * scale), order=1, mode="constant", cval=0.0)
    a_cast = ndi.gaussian_filter(m_cast, 2.0 * scale) * 0.36
    alpha = _screen(a_ao, a_cast)
    alpha = _ensure_border_zero(alpha, 2)
    img = _rgba_from_alpha(alpha)
    img.save(ASSETS / name, optimize=True)
    c = win / 2.0
    yy, xx = np.mgrid[0:win, 0:win]
    ring = (np.hypot(xx - c, yy - c) > sprite_diameter_canvas * 0.5 * scale + 2) & \
           (np.hypot(xx - c, yy - c) < sprite_diameter_canvas * 0.5 * scale + 26)
    br = ring & (xx > c + 6) & (yy > c + 6)
    tl = ring & (xx < c - 6) & (yy < c - 6)
    mean_br = float(alpha[br].mean())
    mean_tl = float(alpha[tl].mean())
    return {
        "asset": f"assets/{name}", "size": [win, win],
        "canvas_window": [KNOB_WINDOW, KNOB_WINDOW],
        "source_silhouette": f"assets/{src_asset}",
        "sprite_diameter_canvas": sprite_diameter_canvas,
        "bytes": (ASSETS / name).stat().st_size,
        "offset_ao_canvas": [0.8, 1.2], "sigma_ao_canvas": 2.5, "alpha_ao": 0.45,
        "offset_cast_canvas": [3.0, 4.2], "sigma_cast_canvas": 2.0, "alpha_cast": 0.36,
        "mean_alpha_bottom_right": round(mean_br, 5),
        "mean_alpha_top_left": round(mean_tl, 5),
        "directional_ratio_br_tl": round(mean_br / max(mean_tl, 1e-6), 3),
        "max_alpha": int(round(float(alpha.max()) * 255.0)),
    }


# --------------------------------------------------------------------------
# 3. ADVANCED word glow + glyph mask
# --------------------------------------------------------------------------
def build_advanced_word() -> dict:
    src = Image.open(PEDAL / "console_plate_clean.jpeg").convert("L").resize(
        (CONSOLE_W, CONSOLE_H), Image.LANCZOS)
    lum = np.asarray(src, dtype=np.float64)
    sx = CONSOLE_W / float(W)
    sy = CONSOLE_H / float(H)
    x0 = int(round(ADV_REGION[0] * sx))
    y0 = int(round(ADV_REGION[1] * sy))
    x1 = int(round((ADV_REGION[0] + ADV_REGION[2]) * sx))
    y1 = int(round((ADV_REGION[1] + ADV_REGION[3]) * sy))
    hp_full = lum - ndi.gaussian_filter(lum, 10.0)
    glyph_full = np.where(hp_full > 8.0, np.clip((hp_full - 8.0) / 40.0, 0.0, 1.0), 0.0)
    # Isolate the baked word strictly inside text_rect [447,694,67,13] (+1 px slack)
    # so nearby trapezoid/console engravings never leak into the glyph mask.
    roi = np.zeros_like(glyph_full)
    rx0 = int(round((447 - 1) * sx))
    ry0 = int(round((694 - 1) * sy))
    rx1 = int(round((447 + 67 + 1) * sx))
    ry1 = int(round((694 + 13 + 1) * sy))
    roi[ry0:ry1, rx0:rx1] = 1.0
    glyph = (glyph_full * roi)[y0:y1, x0:x1]
    # Convert to 2x-canvas asset grid (232x80).
    g_img = Image.fromarray(np.clip(glyph * 255.0, 0, 255).astype(np.uint8), mode="L")
    core = np.asarray(g_img.resize(ADV_SIZE, Image.LANCZOS), dtype=np.float64) / 255.0
    # Normal spread: sigma in 2x-canvas pixels (2x canvas sigma).
    s = 2.0
    glow = (ndi.gaussian_filter(core, 1.5 * s)
            + 0.5 * ndi.gaussian_filter(core, 4.0 * s)
            + 0.25 * ndi.gaussian_filter(core, 7.0 * s))
    # Force a smooth window to exact zero at all 4 borders (padding >= 12 canvas = 24 px).
    h, w = glow.shape
    pad = 20
    wy = np.ones(h)
    wx = np.ones(w)
    ramp = np.linspace(0.0, 1.0, pad)
    ramp = ramp * ramp * (3.0 - 2.0 * ramp)
    wy[:pad] = ramp
    wy[-pad:] = ramp[::-1]
    wx[:pad] = ramp
    wx[-pad:] = ramp[::-1]
    glow = glow * wy[:, None] * wx[None, :]
    glow = _ensure_border_zero(glow, 3)
    glow /= max(float(glow.max()), 1e-9)
    # Zero a wider guard band so 2:1 high-resampling at 1x cannot bleed into borders.
    glow = _ensure_border_zero(glow, 8)

    honey = np.array(hex_rgb("#E9B872"), dtype=np.float64)
    champagne = np.array(hex_rgb("#F2E3C2"), dtype=np.float64)
    mix = np.clip(ndi.gaussian_filter(core, 2.0) / max(float(core.max()), 1e-9), 0.0, 1.0)[..., None]
    rgb_glow = honey[None, None, :] * (1.0 - mix) + champagne[None, None, :] * mix
    alpha_glow = np.clip(glow * 0.86, 0.0, 1.0)
    rgba_glow = np.concatenate([rgb_glow, (alpha_glow * 255.0)[..., None]], axis=2)
    Image.fromarray(np.clip(rgba_glow, 0, 255).astype(np.uint8), mode="RGBA").save(
        ASSETS / "advanced_word_glow.png", optimize=True)

    mask_col = np.array(hex_rgb("#F4DFB4"), dtype=np.float64)
    core_col = np.array(hex_rgb("#FCE7B8"), dtype=np.float64)
    cm = np.clip(core / max(float(core.max()), 1e-9), 0.0, 1.0)[..., None]
    rgb_mask = mask_col[None, None, :] * (1.0 - cm) + core_col[None, None, :] * cm
    alpha_mask = _ensure_border_zero(np.clip(core, 0.0, 1.0), 3)
    rgba_mask = np.concatenate([rgb_mask, (alpha_mask * 255.0)[..., None]], axis=2)
    m_img = Image.fromarray(np.clip(rgba_mask, 0, 255).astype(np.uint8), mode="RGBA")
    m_img.save(ASSETS / "advanced_word_mask.png", optimize=True)

    # Numeric audit: border alpha is exactly zero on all 4 edges.
    border_max = int(max(alpha_glow[0, :].max(), alpha_glow[-1, :].max(),
                         alpha_glow[:, 0].max(), alpha_glow[:, -1].max()) * 255.0)
    return {
        "glow_asset": "assets/advanced_word_glow.png",
        "mask_asset": "assets/advanced_word_mask.png",
        "canvas_rect": ADV_REGION, "asset_size": [ADV_SIZE[0], ADV_SIZE[1]],
        "source_box_2304": [x0, y0, x1 - x0, y1 - y0],
        "glow_border_max_alpha": border_max,
        "glow_max_alpha": int(round(float(alpha_glow.max()) * 255.0)),
        "mask_max_alpha": int(round(float(alpha_mask.max()) * 255.0)),
        "glyph_pixels": int((core > 0.25).sum()),
        "glow_bytes": (ASSETS / "advanced_word_glow.png").stat().st_size,
        "mask_bytes": (ASSETS / "advanced_word_mask.png").stat().st_size,
        "glow_mean_center": round(float(alpha_glow[h // 3:2 * h // 3, w // 3:2 * w // 3].mean()), 5),
        "glow_mean_border_ring": round(float(alpha_glow[:4, :].mean()), 5),
    }


# --------------------------------------------------------------------------
# 4. layout.json 7C nodes
# --------------------------------------------------------------------------
def update_layout() -> dict:
    p = ASSETS / "layout.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    top = data.setdefault("top", {})
    top["ab_copy"] = {
        "bbox": [142, 126.5, 18, 18],
        "click_zone": [138, 122, 26, 27],
        "center": [151, 135.5],
        "asset": "assets/icon_copy.png",
        "tooltip": {"active_a": "Copy A \u2192 B", "active_b": "Copy B \u2192 A"},
        "flash_ms": 180,
    }
    ah = data.setdefault("bottom", {}).setdefault("advanced_handle", {})
    ah["glow_rect"] = ADV_REGION
    ah["glow_asset"] = "assets/advanced_word_glow.png"
    ah["mask_asset"] = "assets/advanced_word_mask.png"
    ah["glow_asset_size"] = [ADV_SIZE[0], ADV_SIZE[1]]
    data.setdefault("effects_7c", {
        "directional_light_deg": 135,
        "pedal_shadow": "assets/pedal_shadow.png",
        "knob_pedal_shadow": "assets/knob_pedal_shadow.png",
        "knob_brass_shadow": "assets/knob_brass_shadow.png",
        "knob_shadow_canvas_window": [KNOB_WINDOW, KNOB_WINDOW],
        "halo_outer_radius_canvas": 38.0,
    })
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"layout_json_bytes": p.stat().st_size}


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    audit = {
        "icon_copy": build_icon_copy(),
        "pedal_shadow": build_pedal_shadow(),
        "knob_pedal_shadow": build_knob_shadow("knob_pedal_shadow.png", "knob_pedal.png", 56.0),
        "knob_brass_shadow": build_knob_shadow("knob_brass_shadow.png",
                                               "knob_console_brass.png", 44.0),
        "advanced_word": build_advanced_word(),
        "layout": update_layout(),
    }
    files = [p for p in ASSETS.rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    audit["assets_total_bytes"] = total
    audit["assets_total_mib"] = round(total / 1048576.0, 4)
    audit["assets_within_budget"] = bool(total <= 6 * 1024 * 1024)
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
