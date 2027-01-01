#!/usr/bin/env python3
"""VESPERA Iterations 7C / 7C.2 - deterministic UI asset build (numeric, no vision).

Reads user/ strictly read-only and generates:
  assets/icon_copy.png              (64x64 RGBA, rasterised from 21-iconoir-copy.svg)
  assets/pedal_shadow.png           (1536x1536 RGBA, deep AO + cast shadow, light 135 deg)
  assets/knob_pedal_shadow.png      (384x384 RGBA, 96x96 canvas window)
  assets/knob_brass_shadow.png      (384x384 RGBA, 96x96 canvas window)
  assets/advanced_word_glow.png     (232x80 RGBA, zero alpha on all 4 borders)
  assets/advanced_word_mask.png     (232x80 RGBA, glyph mask)
  assets/fedorov_logo_glow.png      (314x90 RGBA, zero alpha on all 4 borders)
  assets/fedorov_logo_mask.png      (314x90 RGBA, glyph mask)
  assets/harmony_labels_highlight.png (324x120 RGBA, 3 frames of 108x120 for RAW/ADAPT/LOCK)
and writes layout.json / advanced_layout.json nodes for 7C and 7C.2.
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
PLATE_PER_CANVAS = 1536.0 / 810.087  # canvas pixel -> plate pixel
SHADOW_RGB = (8, 6, 4)
KNOB_WINDOW = 96  # canvas px window for knob shadows (96x96)
KNOB_ASSET = 384  # 4 px per canvas px
KNOB_SPRITE_DIAMETER = 56.0  # main knob shadow source diameter (canvas px)

# 7C.2 deeper pedal shadow (light top-left ~135 deg).
PEDAL_AO_OFFSET = (2.0, 3.0)
PEDAL_AO_SIGMA = 5.0
PEDAL_AO_ALPHA = 0.78
PEDAL_CAST_OFFSET = (14.0, 18.0)
PEDAL_CAST_SIGMA = 12.0
PEDAL_CAST_ALPHA = 0.62
# 7C.2 knob shadows ~10% stronger.
KNOB_AO_OFFSET = (0.8, 1.2)
KNOB_AO_SIGMA = 2.5
KNOB_AO_ALPHA = 0.50
KNOB_CAST_OFFSET = (3.0, 4.2)
KNOB_CAST_SIGMA = 2.0
KNOB_CAST_ALPHA = 0.40

ADV_REGION = [423, 680, 116, 40]  # canvas rect with >=12 px padding around word
ADV_SIZE = (232, 80)  # @2x canvas

# 7C.2 FEDOROV wordmark hover glow + mask (canvas rect -> 2x asset).
FED_TEXT_RECT = [55, 56, 109, 17]
FED_REGION = [31, 42, 157, 45]
FED_SIZE = (314, 90)  # @2x canvas

# 7C.2 HARMONY labels (RAW / ADAPT / LOCK) 3-frame atlas, zero alpha at frame borders.
HARMONY_REGION = [294, 326, 54, 60]  # canvas rect around the 3 baked labels
HARMONY_FRAME = (108, 120)  # @2x canvas
HARMONY_WORDS = [
    ("RAW", [304.3, 334.9, 326.6, 343.7]),
    ("ADAPT", [303.5, 351.3, 337.2, 360.0]),
    ("LOCK", [304.5, 367.6, 330.9, 376.4]),
]

ABOUT_OVERLAY_7C2 = {
    "rect": [120.0, 56.0, 720.0, 608.0],
    "title_rect": [152.0, 74.0, 656.0, 52.0],
    "subtitle_rect": [152.0, 128.0, 656.0, 24.0],
    "divider_rect": [180.0, 160.0, 600.0, 1.0],
    "sound_heading_rect": [156.0, 174.0, 648.0, 24.0],
    "sound_title_rects": [[156.0, 208.0, 186.0, 44.0],
                          [156.0, 282.0, 186.0, 44.0],
                          [156.0, 356.0, 186.0, 44.0]],
    "sound_body_rects": [[352.0, 206.0, 456.0, 68.0],
                         [352.0, 280.0, 456.0, 68.0],
                         [352.0, 354.0, 456.0, 68.0]],
    "aesthetic_heading_rect": [156.0, 436.0, 648.0, 24.0],
    "aesthetic_text_rect": [156.0, 466.0, 648.0, 96.0],
    "footer_rect": [156.0, 618.0, 480.0, 28.0],
    "close_rect": [724.0, 614.0, 84.0, 32.0],
    "title": "VESPERA",
    "subtitle": "LUTHIER RESONATOR & AETHER  \u00b7  by FEDOROV",
    "sound_heading": "THE SOUND",
    "sound_entries": [
        {"title": "WARMTH & CHAMBER",
         "body": "Warm valve density and a living wooden soundboard with three voices: Piano, Cello, Organ."},
        {"title": "STRINGS & HARMONY",
         "body": "Twenty-four sympathetic strings with an adaptive ear that sing along with your chords, like the sustain pedal of a grand piano."},
        {"title": "AETHER",
         "body": "A viscous, crystalline, seamless stretch of the wave without granular dust, and a smart damper that clears the tail when the harmony changes."},
    ],
    "aesthetic_heading": "THE AESTHETIC",
    "aesthetic_text": "A homage to late Russian Romanticism and the poetics of Rachmaninoff, the chiaroscuro of Rembrandt, a luthier's workshop of dark flamed walnut and aged brass, and the acoustic silence of a conservatory hall at dusk.",
    "footer": "VESPERA v1.0.0  \u00b7  FEDOROV  \u00b7  GNU GPLv3",
    "close_label": "Close",
    "current_version": "1.0.0",
    "target_version": "1.0.0",
}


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
    ys, xs = np.where(alpha > 8.0)
    bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    cx = float(xs.mean()) if len(xs) else 0.0
    cy = float(ys.mean()) if len(ys) else 0.0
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
    return Image.fromarray(out, mode="RGBA")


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
    m_ao = ndi.shift(mask, (PEDAL_AO_OFFSET[1] * PLATE_PER_CANVAS,
                            PEDAL_AO_OFFSET[0] * PLATE_PER_CANVAS),
                     order=1, mode="constant", cval=0.0)
    a_ao = ndi.gaussian_filter(m_ao, PEDAL_AO_SIGMA * PLATE_PER_CANVAS) * PEDAL_AO_ALPHA
    m_cast = ndi.shift(mask, (PEDAL_CAST_OFFSET[1] * PLATE_PER_CANVAS,
                              PEDAL_CAST_OFFSET[0] * PLATE_PER_CANVAS),
                       order=1, mode="constant", cval=0.0)
    a_cast = ndi.gaussian_filter(m_cast, PEDAL_CAST_SIGMA * PLATE_PER_CANVAS) * PEDAL_CAST_ALPHA
    alpha = _screen(a_ao, a_cast)
    alpha = _ensure_border_zero(alpha, 2)
    img = _rgba_from_alpha(alpha)
    img.save(ASSETS / "pedal_shadow.png", optimize=True)

    ring = ndi.binary_dilation(mask > 0.5, iterations=60) & ~(mask > 0.5)
    yy, xx = np.mgrid[0:PLATE_SIZE, 0:PLATE_SIZE]
    ys, xs = np.where(mask > 0.5)
    cy, cx = float(ys.mean()), float(xs.mean())
    br = ring & (xx > cx + 40) & (yy > cy + 40)
    tl = ring & (xx < cx - 40) & (yy < cy - 40)
    mean_br = float(alpha[br].mean())
    mean_tl = float(alpha[tl].mean())
    border_max = int(max(alpha[0, :].max(), alpha[-1, :].max(),
                         alpha[:, 0].max(), alpha[:, -1].max()) * 255.0)
    return {
        "asset": "assets/pedal_shadow.png", "size": [PLATE_SIZE, PLATE_SIZE],
        "bytes": (ASSETS / "pedal_shadow.png").stat().st_size,
        "offset_ao_canvas": list(PEDAL_AO_OFFSET), "sigma_ao_canvas": PEDAL_AO_SIGMA,
        "alpha_ao": PEDAL_AO_ALPHA,
        "offset_cast_canvas": list(PEDAL_CAST_OFFSET), "sigma_cast_canvas": PEDAL_CAST_SIGMA,
        "alpha_cast": PEDAL_CAST_ALPHA,
        "mean_alpha_bottom_right_ring": round(mean_br, 5),
        "mean_alpha_top_left_ring": round(mean_tl, 5),
        "directional_ratio_br_tl": round(mean_br / max(mean_tl, 1e-6), 3),
        "max_alpha": int(round(float(alpha.max()) * 255.0)),
        "border_max_alpha": border_max,
        "unclipped_border": border_max == 0,
    }


def build_knob_shadow(name: str, src_asset: str, sprite_diameter_canvas: float) -> dict:
    src = Image.open(ASSETS / src_asset).convert("RGBA")
    win = KNOB_ASSET  # 384
    sil = np.zeros((win, win), dtype=np.float64)
    target_px = int(round(sprite_diameter_canvas / KNOB_WINDOW * win))
    a = src.getchannel("A").resize((target_px, target_px), Image.LANCZOS)
    arr = np.asarray(a, dtype=np.float64) / 255.0
    o = (win - target_px) // 2
    sil[o:o + target_px, o:o + target_px] = arr
    scale = win / float(KNOB_WINDOW)
    m_ao = ndi.shift(sil, (KNOB_AO_OFFSET[1] * scale, KNOB_AO_OFFSET[0] * scale),
                     order=1, mode="constant", cval=0.0)
    a_ao = ndi.gaussian_filter(m_ao, KNOB_AO_SIGMA * scale) * KNOB_AO_ALPHA
    m_cast = ndi.shift(sil, (KNOB_CAST_OFFSET[1] * scale, KNOB_CAST_OFFSET[0] * scale),
                       order=1, mode="constant", cval=0.0)
    a_cast = ndi.gaussian_filter(m_cast, KNOB_CAST_SIGMA * scale) * KNOB_CAST_ALPHA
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
    border_max = int(max(alpha[0, :].max(), alpha[-1, :].max(),
                         alpha[:, 0].max(), alpha[:, -1].max()) * 255.0)
    return {
        "asset": f"assets/{name}", "size": [win, win],
        "canvas_window": [KNOB_WINDOW, KNOB_WINDOW],
        "source_silhouette": f"assets/{src_asset}",
        "sprite_diameter_canvas": sprite_diameter_canvas,
        "bytes": (ASSETS / name).stat().st_size,
        "offset_ao_canvas": list(KNOB_AO_OFFSET), "sigma_ao_canvas": KNOB_AO_SIGMA,
        "alpha_ao": KNOB_AO_ALPHA,
        "offset_cast_canvas": list(KNOB_CAST_OFFSET), "sigma_cast_canvas": KNOB_CAST_SIGMA,
        "alpha_cast": KNOB_CAST_ALPHA,
        "mean_alpha_bottom_right": round(mean_br, 5),
        "mean_alpha_top_left": round(mean_tl, 5),
        "directional_ratio_br_tl": round(mean_br / max(mean_tl, 1e-6), 3),
        "max_alpha": int(round(float(alpha.max()) * 255.0)),
        "border_max_alpha": border_max,
    }


# --------------------------------------------------------------------------
# 3. ADVANCED word glow + glyph mask
# --------------------------------------------------------------------------
def _glow_rgba(core: np.ndarray, sigmas_asset: tuple[float, ...],
               window_pad: int, guard: int) -> tuple[np.ndarray, np.ndarray]:
    glow = (ndi.gaussian_filter(core, sigmas_asset[0])
            + 0.5 * ndi.gaussian_filter(core, sigmas_asset[1])
            + 0.25 * ndi.gaussian_filter(core, sigmas_asset[2]))
    h, w = glow.shape
    pad = max(2, min(window_pad, h // 3, w // 3))
    wy = np.ones(h)
    wx = np.ones(w)
    ramp = np.linspace(0.0, 1.0, pad)
    ramp = ramp * ramp * (3.0 - 2.0 * ramp)
    wy[:pad] = ramp
    wy[-pad:] = ramp[::-1]
    wx[:pad] = ramp
    wx[-pad:] = ramp[::-1]
    glow = glow * wy[:, None] * wx[None, :]
    glow = _ensure_border_zero(glow, max(3, guard - 2))
    glow /= max(float(glow.max()), 1e-9)
    glow = _ensure_border_zero(glow, guard)
    return glow, core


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
    roi = np.zeros_like(glyph_full)
    rx0 = int(round((447 - 1) * sx))
    ry0 = int(round((694 - 1) * sy))
    rx1 = int(round((447 + 67 + 1) * sx))
    ry1 = int(round((694 + 13 + 1) * sy))
    roi[ry0:ry1, rx0:rx1] = 1.0
    glyph = (glyph_full * roi)[y0:y1, x0:x1]
    g_img = Image.fromarray(np.clip(glyph * 255.0, 0, 255).astype(np.uint8), mode="L")
    core = np.asarray(g_img.resize(ADV_SIZE, Image.LANCZOS), dtype=np.float64) / 255.0
    s = 2.0
    glow, core = _glow_rgba(core, (1.5 * s, 4.0 * s, 7.0 * s), 20, 8)
    h, w = glow.shape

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
    Image.fromarray(np.clip(rgba_mask, 0, 255).astype(np.uint8), mode="RGBA").save(
        ASSETS / "advanced_word_mask.png", optimize=True)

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
# 4. FEDOROV wordmark hover glow + glyph mask
# --------------------------------------------------------------------------
def build_fedorov_logo() -> dict:
    src = Image.open(PEDAL / "console_plate_clean.jpeg").convert("L").resize(
        (CONSOLE_W, CONSOLE_H), Image.LANCZOS)
    lum = np.asarray(src, dtype=np.float64)
    sx = CONSOLE_W / float(W)
    sy = CONSOLE_H / float(H)
    x0 = int(round(FED_REGION[0] * sx))
    y0 = int(round(FED_REGION[1] * sy))
    x1 = int(round((FED_REGION[0] + FED_REGION[2]) * sx))
    y1 = int(round((FED_REGION[1] + FED_REGION[3]) * sy))
    hp_full = lum - ndi.gaussian_filter(lum, 10.0)
    glyph_full = np.where(hp_full > 8.0, np.clip((hp_full - 8.0) / 40.0, 0.0, 1.0), 0.0)
    roi = np.zeros_like(glyph_full)
    rx0 = int(round((FED_TEXT_RECT[0] - 1) * sx))
    ry0 = int(round((FED_TEXT_RECT[1] - 1) * sy))
    rx1 = int(round((FED_TEXT_RECT[0] + FED_TEXT_RECT[2] + 1) * sx))
    ry1 = int(round((FED_TEXT_RECT[1] + FED_TEXT_RECT[3] + 1) * sy))
    roi[ry0:ry1, rx0:rx1] = 1.0
    glyph = (glyph_full * roi)[y0:y1, x0:x1]
    g_img = Image.fromarray(np.clip(glyph * 255.0, 0, 255).astype(np.uint8), mode="L")
    core = np.asarray(g_img.resize(FED_SIZE, Image.LANCZOS), dtype=np.float64) / 255.0
    s = 2.0
    glow, core = _glow_rgba(core, (1.4 * s, 3.6 * s, 6.5 * s), 22, 8)
    h, w = glow.shape

    honey = np.array(hex_rgb("#E9B872"), dtype=np.float64)
    champagne = np.array(hex_rgb("#F2E3C2"), dtype=np.float64)
    mix = np.clip(ndi.gaussian_filter(core, 2.0) / max(float(core.max()), 1e-9), 0.0, 1.0)[..., None]
    rgb_glow = honey[None, None, :] * (1.0 - mix) + champagne[None, None, :] * mix
    alpha_glow = np.clip(glow * 0.86, 0.0, 1.0)
    rgba_glow = np.concatenate([rgb_glow, (alpha_glow * 255.0)[..., None]], axis=2)
    Image.fromarray(np.clip(rgba_glow, 0, 255).astype(np.uint8), mode="RGBA").save(
        ASSETS / "fedorov_logo_glow.png", optimize=True)

    mask_col = np.array(hex_rgb("#F4DFB4"), dtype=np.float64)
    core_col = np.array(hex_rgb("#FCE7B8"), dtype=np.float64)
    cm = np.clip(core / max(float(core.max()), 1e-9), 0.0, 1.0)[..., None]
    rgb_mask = mask_col[None, None, :] * (1.0 - cm) + core_col[None, None, :] * cm
    alpha_mask = _ensure_border_zero(np.clip(core, 0.0, 1.0), 3)
    rgba_mask = np.concatenate([rgb_mask, (alpha_mask * 255.0)[..., None]], axis=2)
    Image.fromarray(np.clip(rgba_mask, 0, 255).astype(np.uint8), mode="RGBA").save(
        ASSETS / "fedorov_logo_mask.png", optimize=True)

    border_max = int(max(alpha_glow[0, :].max(), alpha_glow[-1, :].max(),
                         alpha_glow[:, 0].max(), alpha_glow[:, -1].max()) * 255.0)
    mask_border = int(max(alpha_mask[0, :].max(), alpha_mask[-1, :].max(),
                          alpha_mask[:, 0].max(), alpha_mask[:, -1].max()) * 255.0)
    return {
        "glow_asset": "assets/fedorov_logo_glow.png",
        "mask_asset": "assets/fedorov_logo_mask.png",
        "canvas_rect": FED_REGION, "asset_size": [FED_SIZE[0], FED_SIZE[1]],
        "text_rect": FED_TEXT_RECT,
        "source_box_2304": [x0, y0, x1 - x0, y1 - y0],
        "glow_border_max_alpha": border_max,
        "mask_border_max_alpha": mask_border,
        "glow_max_alpha": int(round(float(alpha_glow.max()) * 255.0)),
        "mask_max_alpha": int(round(float(alpha_mask.max()) * 255.0)),
        "glyph_pixels": int((core > 0.25).sum()),
        "glow_bytes": (ASSETS / "fedorov_logo_glow.png").stat().st_size,
        "mask_bytes": (ASSETS / "fedorov_logo_mask.png").stat().st_size,
        "glow_mean_center": round(float(alpha_glow[h // 3:2 * h // 3, w // 3:2 * w // 3].mean()), 5),
    }


# --------------------------------------------------------------------------
# 5. HARMONY labels highlight atlas (3 frames: RAW / ADAPT / LOCK)
# --------------------------------------------------------------------------
def build_harmony_labels() -> dict:
    layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
    rx, ry, rw, rh = layout["pedal"]["canvas_square_rect"]
    src_img = Image.open(PEDAL / "vespera_frame_v1.png").convert("L")
    lum = np.asarray(src_img, dtype=np.float64)
    src_w, src_h = src_img.size

    def canvas_to_px(x: float, y: float) -> tuple[float, float]:
        return (x - rx) / rw * src_w, (y - ry) / rh * src_h

    # Sample the full atlas region from the clean pedal art onto the 2x asset grid.
    r0x, r0y = canvas_to_px(HARMONY_REGION[0], HARMONY_REGION[1])
    r1x, r1y = canvas_to_px(HARMONY_REGION[0] + HARMONY_REGION[2],
                            HARMONY_REGION[1] + HARMONY_REGION[3])
    ix0, iy0 = int(math.floor(r0x)), int(math.floor(r0y))
    ix1, iy1 = int(math.ceil(r1x)), int(math.ceil(r1y))
    region = Image.fromarray(np.clip(lum[iy0:iy1, ix0:ix1], 0, 255).astype(np.uint8), mode="L")
    region_core = np.asarray(region.resize(HARMONY_FRAME, Image.LANCZOS), dtype=np.float64) / 255.0

    fw, fh = HARMONY_FRAME
    frames_rgba = []
    frame_audits = []
    for word, bbox in HARMONY_WORDS:
        mask = np.zeros_like(region_core)
        # Place soft glyph mask from the exact tight word bbox in canvas coordinates.
        bx0 = (bbox[0] - HARMONY_REGION[0]) / HARMONY_REGION[2] * fw
        by0 = (bbox[1] - HARMONY_REGION[1]) / HARMONY_REGION[3] * fh
        bx1 = (bbox[2] - HARMONY_REGION[0]) / HARMONY_REGION[2] * fw
        by1 = (bbox[3] - HARMONY_REGION[1]) / HARMONY_REGION[3] * fh
        x0i, y0i = max(0, int(math.floor(bx0)) - 1), max(0, int(math.floor(by0)) - 1)
        x1i, y1i = min(fw, int(math.ceil(bx1)) + 1), min(fh, int(math.ceil(by1)) + 1)
        lum_asset = region_core[y0i:y1i, x0i:x1i] * 255.0
        soft = np.clip((lum_asset - 115.0) / 75.0, 0.0, 1.0)
        mask[y0i:y1i, x0i:x1i] = soft
        mask = _ensure_border_zero(mask, 2)

        s = 2.0
        glow, core = _glow_rgba(mask, (1.0 * s, 2.8 * s, 5.0 * s), 14, 8)
        # Combine soft amber halo with crisp champagne-ivory glyph core.
        honey = np.array(hex_rgb("#E9B872"), dtype=np.float64)
        core_col = np.array(hex_rgb("#FCE7B8"), dtype=np.float64)
        c_norm = np.clip(core / max(float(core.max()), 1e-9), 0.0, 1.0)[..., None]
        rgb = honey[None, None, :] * (1.0 - c_norm) + core_col[None, None, :] * c_norm
        a_glow = glow * 0.80
        a_core = np.clip(core, 0.0, 1.0) * 0.96
        alpha = 1.0 - (1.0 - a_glow) * (1.0 - a_core)
        alpha = _ensure_border_zero(alpha, 8)
        rgba = np.concatenate([rgb, (np.clip(alpha, 0.0, 1.0) * 255.0)[..., None]], axis=2)
        frames_rgba.append(np.clip(rgba, 0, 255).astype(np.uint8))
        border_max = int(max(alpha[0, :].max(), alpha[-1, :].max(),
                             alpha[:, 0].max(), alpha[:, -1].max()) * 255.0)
        frame_audits.append({
            "word": word,
            "bbox_canvas": bbox,
            "glyph_pixels": int((core > 0.25).sum()),
            "max_alpha": int(round(float(alpha.max()) * 255.0)),
            "border_max_alpha": border_max,
            "core_max_alpha_px": int(round(float(a_core.max()) * 255.0)),
            "glow_max_alpha_px": int(round(float(a_glow.max()) * 255.0)),
        })

    atlas = np.concatenate(frames_rgba, axis=1)
    Image.fromarray(atlas, mode="RGBA").save(ASSETS / "harmony_labels_highlight.png",
                                             optimize=True)
    return {
        "asset": "assets/harmony_labels_highlight.png",
        "canvas_rect": HARMONY_REGION,
        "atlas_size": [fw * 3, fh],
        "frame_size": [fw, fh],
        "frames": frame_audits,
        "bytes": (ASSETS / "harmony_labels_highlight.png").stat().st_size,
    }


# --------------------------------------------------------------------------
# 6. layout.json / advanced_layout.json 7C + 7C.2 nodes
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
    about = top.setdefault("about", {})
    about["hover_rect"] = FED_REGION
    about["glow_asset"] = "assets/fedorov_logo_glow.png"
    about["mask_asset"] = "assets/fedorov_logo_mask.png"
    about["asset_size"] = [FED_SIZE[0], FED_SIZE[1]]
    ah = data.setdefault("bottom", {}).setdefault("advanced_handle", {})
    ah["glow_rect"] = ADV_REGION
    ah["glow_asset"] = "assets/advanced_word_glow.png"
    ah["mask_asset"] = "assets/advanced_word_mask.png"
    ah["glow_asset_size"] = [ADV_SIZE[0], ADV_SIZE[1]]
    harmony = data.setdefault("controls", {}).setdefault("harmony", {})
    harmony["highlight_rect"] = HARMONY_REGION
    harmony["highlight_asset"] = "assets/harmony_labels_highlight.png"
    harmony["highlight_atlas"] = [HARMONY_FRAME[0] * 3, HARMONY_FRAME[1]]
    harmony["highlight_frame_size"] = [HARMONY_FRAME[0], HARMONY_FRAME[1]]
    harmony["word_rects"] = [[w[1][0], w[1][1], round(w[1][2] - w[1][0], 2), round(w[1][3] - w[1][1], 2)] for w in HARMONY_WORDS]
    data["effects_7c"] = {
        "directional_light_deg": 135,
        "pedal_shadow": "assets/pedal_shadow.png",
        "knob_pedal_shadow": "assets/knob_pedal_shadow.png",
        "knob_brass_shadow": "assets/knob_brass_shadow.png",
        "knob_shadow_canvas_window": [KNOB_WINDOW, KNOB_WINDOW],
        "halo_outer_radius_canvas": 42.0,
        "halo_outer_offset_canvas": 14.0,
        "halo_falloff_k": 3.4,
        "halo_core_intensity_hover": 0.34,
        "halo_core_intensity_drag": 0.42,
        "halo_gold_hover": 0.30,
        "halo_gold_drag": 0.38,
        "voicing_shadow_scale": 44.0 / KNOB_SPRITE_DIAMETER,
        "halo_final_scale": 0.40,
        "halo_brass_scale": 0.25,
    }
    data["effects_7c2"] = {
        "fedorov_logo": {
            "hover_rect": FED_REGION,
            "glow_asset": "assets/fedorov_logo_glow.png",
            "mask_asset": "assets/fedorov_logo_mask.png",
            "asset_size": [FED_SIZE[0], FED_SIZE[1]],
            "tooltip": "About VESPERA",
        },
        "harmony_labels": {
            "rect": HARMONY_REGION,
            "asset": "assets/harmony_labels_highlight.png",
            "atlas_size": [HARMONY_FRAME[0] * 3, HARMONY_FRAME[1]],
            "frame_size": [HARMONY_FRAME[0], HARMONY_FRAME[1]],
            "labels": ["RAW", "ADAPT", "LOCK"],
        },
        "preset_browser": {
            "rect": [260.0, 92.0, 440.0, 340.0],
            "left_width": 148.0,
            "corner_radius": 10.0,
            "background": "#161310",
            "border_outer": "#C5A265",
            "border_inner": "#8C6A3F",
            "anchor": "centered_below_preset_capsule",
            "categories": ["All", "Grand Baritone", "Cello & Vocal",
                           "Cathedral Organ", "Bright Aether", "Hybrid", "User"],
        },
        "settings_popover": {
            "rect": [632.0, 92.0, 282.0, 376.0],
            "corner_radius": 10.0,
            "background": "#161310",
            "border_outer": "#C5A265",
            "border_inner": "#8C6A3F",
            "anchor": "right_aligned_under_gear",
            "ui_scales": [85, 100, 115, 130, 150],
            "scale_buttons": {
                "rect": [648.0, 146.0, 250.0, 26.0],
                "button_size": [46.0, 26.0],
                "gap": 5.0,
                "corner_radius": 4.8,
                "font_size": 11.8,
                "label_font_size": 11.5,
                "layout": "dedicated_full_width_row_below_label",
            },
        },
    }
    # Update legacy layout.json about_overlay copy (no dev jargon).
    about_root = {
        "trigger": "FEDOROV wordmark click zone",
        "trigger_bbox": [47, 48, 125, 33],
        "current_version": "1.0.0",
        "target_version": "1.0.0",
        "title": ABOUT_OVERLAY_7C2["title"],
        "subtitle": ABOUT_OVERLAY_7C2["subtitle"],
        "description": ABOUT_OVERLAY_7C2["aesthetic_text"],
        "specs": [e["title"] + " - " + e["body"] for e in ABOUT_OVERLAY_7C2["sound_entries"][:2]],
        "footer": ABOUT_OVERLAY_7C2["footer"],
        "lines": [ABOUT_OVERLAY_7C2["subtitle"], ABOUT_OVERLAY_7C2["aesthetic_text"]],
    }
    data["about_overlay"] = about_root
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    ap = ASSETS / "advanced_layout.json"
    adata = json.loads(ap.read_text(encoding="utf-8"))
    adata["about_overlay"] = dict(ABOUT_OVERLAY_7C2)
    ap.write_text(json.dumps(adata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "layout_json_bytes": p.stat().st_size,
        "advanced_layout_json_bytes": ap.stat().st_size,
    }


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    audit = {
        "icon_copy": build_icon_copy(),
        "pedal_shadow": build_pedal_shadow(),
        "knob_pedal_shadow": build_knob_shadow("knob_pedal_shadow.png", "knob_pedal.png", 56.0),
        "knob_brass_shadow": build_knob_shadow("knob_brass_shadow.png",
                                               "knob_console_brass.png", 44.0),
        "advanced_word": build_advanced_word(),
        "fedorov_logo": build_fedorov_logo(),
        "harmony_labels": build_harmony_labels(),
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
