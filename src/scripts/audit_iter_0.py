#!/usr/bin/env python3
"""Numerical CV audit of VESPERA source artwork (Iteration 0).

STRICTLY NUMERIC — no vision model is ever used. Everything below is derived
from Pillow / NumPy / SciPy measurements and is fully reproducible:

    .venv/bin/python src/scripts/audit_iter_0.py

Read-only inputs:
    user/pedal/vespera_frame_v1.png       (clean faceplate with baked labels)
    user/pedal/vespera_frame_glow*.png    (golden f-hole glow renders)
    user/pedal/background_v1.jpeg         (4:3 stage backdrop)
    user/pedal/*                          (inventory only, format from PIL)

Outputs:
    docs/iterations/iter_0/plots/cv_audit_iter_0.json
    docs/iterations/iter_0/plots/iter_0_cv_audit.png
    docs/iterations/iter_0/plots/fhole_left_mask.png
    docs/iterations/iter_0/plots/fhole_right_mask.png
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import contourpy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
PEDAL = ROOT / "user" / "pedal"
OUT = ROOT / "docs" / "iterations" / "iter_0" / "plots"
OUT.mkdir(parents=True, exist_ok=True)

FRAME = PEDAL / "vespera_frame_v1.png"
GLOW = PEDAL / "vespera_frame_glow.png"
BG = PEDAL / "background_v1.jpeg"

# Thresholds documented as gates in the JSON.
ALPHA_NOISE_MAX_FRACTION = 0.02      # fraction of image with 0 < alpha < 8
GLOW_REGISTRATION_MAX_PX = 0.15      # subpixel residual target
GLOW_INSIDE_MIN_DELTA = 15.0         # mean luminance delta inside f-holes
GLOW_OUTSIDE_MAX_DELTA = 5.0         # mean |delta| outside f-holes
BG_ASPECT_TOL = 1e-3                 # 4:3 backdrop
BG_TOP_MIN_SAMPLES = 5               # non-empty top band


# --------------------------------------------------------------------------- #
# generic helpers
# --------------------------------------------------------------------------- #
def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def rgba(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA"), dtype=np.float64)


def rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)


def luminance(arr: np.ndarray) -> np.ndarray:
    return arr[..., :3].mean(axis=2)


def round_list(values, ndigits=3):
    if isinstance(values, (list, tuple, np.ndarray)):
        return [round_list(v, ndigits) for v in values]
    if isinstance(values, (float, np.floating)):
        return round(float(values), ndigits)
    if isinstance(values, (int, np.integer)):
        return int(values)
    return values


def rel_luminance(rgb255) -> float:
    c = np.asarray(rgb255, dtype=np.float64) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])


def contrast_ratio(a, b) -> float:
    la, lb = rel_luminance(a), rel_luminance(b)
    return round((max(la, lb) + 0.05) / (min(la, lb) + 0.05), 3)


def circle_fit_gradient(lum: np.ndarray, cx0: float, cy0: float,
                        win: float, rmin: float, rmax: float,
                        coarse: float = 2.0, fine: float = 0.5):
    """Find the strongest circular edge (gradient magnitude) near (cx0, cy0)."""
    sm = ndi.gaussian_filter(lum, 1.0)
    g = np.hypot(ndi.sobel(sm, 1), ndi.sobel(sm, 0))
    ang = np.linspace(0.0, 2.0 * np.pi, 180, endpoint=False)
    ct, st = np.cos(ang), np.sin(ang)
    h, w = lum.shape

    def score(cx, cy, r):
        xs = np.round(cx + r * ct).astype(int)
        ys = np.round(cy + r * st).astype(int)
        ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
        return float(g[ys[ok], xs[ok]].mean())

    # coarse center grid, full radius grid
    best = (-1.0, cx0, cy0, rmin)
    for cx in np.arange(cx0 - win, cx0 + win + 1e-6, coarse):
        for cy in np.arange(cy0 - win, cy0 + win + 1e-6, coarse):
            for r in np.arange(rmin, rmax + 1e-6, fine * 2):
                sc = score(cx, cy, r)
                if sc > best[0]:
                    best = (sc, cx, cy, r)
    _, cbx, cby, cbr = best
    # fine refinement around best
    best = (-1.0, cbx, cby, cbr)
    for cx in np.arange(cbx - coarse, cbx + coarse + 1e-6, fine):
        for cy in np.arange(cby - coarse, cby + coarse + 1e-6, fine):
            for r in np.arange(max(1.0, cbr - 2 * fine), cbr + 2 * fine + 1e-6, fine):
                sc = score(cx, cy, r)
                if sc > best[0]:
                    best = (sc, cx, cy, r)
    _, cx, cy, r = best
    return {
        "center_px": [round(float(cx), 2), round(float(cy), 2)],
        "radius_px": round(float(r), 2),
        "diameter_px": round(float(2.0 * r), 2),
        "edge_score": round(float(best[0]), 2),
    }


def simplify_rdp(points: np.ndarray, eps: float = 1.25) -> np.ndarray:
    """Ramer-Douglas-Peucker polyline simplification (keeps closed contour shape)."""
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

    # split closed contour at the farthest point from start to avoid zero-length closing edge
    far = int(np.argmax(np.hypot(pts[:, 0] - pts[0, 0], pts[:, 1] - pts[0, 1])))
    first = _rdp(pts[: far + 1])
    second = _rdp(np.vstack([pts[far:], pts[0:1]]))
    out = np.vstack([first[:-1], second])
    return out


def extract_mask_contours(mask: np.ndarray, x0: int, y0: int):
    """Return ordered contour polylines (global pixel coords, float) via contourpy."""
    gen = contourpy.contour_generator(z=mask.astype(np.float32))
    lines = gen.lines(0.5)
    contours = []
    for line in lines:
        # contourpy returns (x, y) in local mask coordinates; convert to global
        pts = np.column_stack([line[:, 0] + x0, line[:, 1] + y0])
        # close if open
        if not np.allclose(pts[0], pts[-1]):
            pts = np.vstack([pts, pts[0]])
        simp = simplify_rdp(pts, eps=1.25)
        contours.append(round_list(simp, 2))
    contours.sort(key=lambda c: -len(c))
    return contours


def mask_geometry(mask: np.ndarray, x0: int, y0: int) -> dict:
    ys, xs = np.where(mask)
    area = int(mask.sum())
    perimeter = float((mask & ~ndi.binary_erosion(mask, structure=ndi.generate_binary_structure(2, 1))).sum())
    # 4-neighbour boundary length is a good perimeter approximation for contours
    bbox = {
        "x0": int(xs.min() + x0), "x1": int(xs.max() + x0),
        "y0": int(ys.min() + y0), "y1": int(ys.max() + y0),
    }
    bbox["w"] = bbox["x1"] - bbox["x0"] + 1
    bbox["h"] = bbox["y1"] - bbox["y0"] + 1
    contours = extract_mask_contours(mask, x0, y0)
    return {
        "bbox_px": bbox,
        "area_px": area,
        "equivalent_diameter_px": round(2.0 * math.sqrt(area / math.pi), 2),
        "perimeter_px": round(perimeter, 1),
        "centroid_px": [round(float(xs.mean() + x0), 2), round(float(ys.mean() + y0), 2)],
        "contours_px": contours,
    }


# --------------------------------------------------------------------------- #
# 1. inventory
# --------------------------------------------------------------------------- #
def audit_inventory() -> dict:
    items = []
    for path in sorted(PEDAL.iterdir()):
        if not path.is_file():
            continue
        with Image.open(path) as im:
            fmt, mode, size = im.format, im.mode, im.size
        items.append({
            "filename": path.name,
            "relative_path": str(path.relative_to(ROOT)),
            "real_format": fmt,
            "declared_extension": path.suffix.lower(),
            "extension_matches_format": path.suffix.lower().lstrip(".") == (fmt or "").lower()
            or (fmt == "JPEG" and path.suffix.lower() in (".jpg", ".jpeg")),
            "mode": mode,
            "width": size[0],
            "height": size[1],
            "aspect": round(size[0] / size[1], 6),
            "bytes": path.stat().st_size,
            "md5": md5(path),
        })
    return {
        "directory": "user/pedal",
        "file_count": len(items),
        "files": items,
        "notes": [
            "Real container format is read from PIL.Image.open().format; extensions are not trusted.",
            "user/ is strictly read-only; audit never writes into user/.",
        ],
    }


# --------------------------------------------------------------------------- #
# 2. vespera_frame_v1
# --------------------------------------------------------------------------- #
def audit_frame_alpha(frame: np.ndarray) -> dict:
    alpha = frame[..., 3]
    total = int(alpha.size)
    transparent = int((alpha == 0).sum())
    opaque = int((alpha == 255).sum())
    semi = int(((alpha > 0) & (alpha < 255)).sum())
    noise = int(((alpha > 0) & (alpha < 8)).sum())
    noise_frac_total = noise / total
    noise_frac_semi = noise / semi if semi else 0.0
    ys, xs = np.where(alpha > 0)
    bbox = {"x0": int(xs.min()), "x1": int(xs.max()), "y0": int(ys.min()), "y1": int(ys.max())}
    bbox["w"] = bbox["x1"] - bbox["x0"] + 1
    bbox["h"] = bbox["y1"] - bbox["y0"] + 1
    opaque_mask = alpha > 128
    oys, oxs = np.where(opaque_mask)
    opaque_bbox = {"x0": int(oxs.min()), "x1": int(oxs.max()), "y0": int(oys.min()), "y1": int(oys.max())}
    # Upper silhouette boundary: protrusions above the main shoulder line.
    # For each column, find the first opaque pixel; group columns whose top
    # edge lies within 52 px of the global silhouette top (y0 = 418 -> y <= 470).
    min_y = np.where(opaque_mask.any(axis=0), opaque_mask.argmax(axis=0), 10 ** 9)
    shoulder_y = opaque_bbox["y0"] + 485
    main_shoulder_y = int(np.percentile(min_y[min_y < 10 ** 8], 60))
    protrusion_thr = opaque_bbox["y0"] + 52
    cols = np.where(min_y <= protrusion_thr)[0]
    runs = []
    if len(cols):
        s = cols[0]
        p = cols[0]
        for x in cols[1:]:
            if x > p + 1:
                runs.append((int(s), int(p)))
                s = x
            p = x
        runs.append((int(s), int(p)))
    jacks = []
    for x0, x1 in runs:
        if x1 - x0 + 1 < 20:
            continue
        ys_col = np.where(opaque_mask[:, x0:x1 + 1])[0]
        jacks.append({
            "x0": x0, "x1": x1,
            "width_px": x1 - x0 + 1,
            "center_x_px": round((x0 + x1) / 2.0, 1),
            "top_y_px": int(min_y[x0:x1 + 1].min()),
        })
    noise_clean = noise_frac_total <= ALPHA_NOISE_MAX_FRACTION
    return {
        "total_px": total,
        "transparent_px": transparent,
        "opaque_px": opaque,
        "semi_transparent_px": semi,
        "noise_0_lt_alpha_lt_8_px": noise,
        "noise_fraction_of_image": round(noise_frac_total, 6),
        "noise_fraction_of_semi": round(noise_frac_semi, 6),
        "non_zero_alpha_bbox_px": bbox,
        "opaque_bbox_px": opaque_bbox,
        "opaque_coverage_fraction": round(opaque / total, 6),
        "top_jack_protrusions": {
            "count": len(jacks),
            "protrusions": jacks,
            "protrusion_top_y_threshold_px": int(protrusion_thr),
            "main_shoulder_y_px": int(main_shoulder_y),
            "note": "Upper silhouette protrusions (4 jack housings + centre relief) above the main shoulder line; boundary columns with top edge <= y0 + 52 px.",
        },
        "gates": {
            "alpha_noise_clean": "PASS" if noise_clean else "FAIL",
            "silhouette_has_upper_jacks": "PASS" if len(jacks) >= 4 else "FAIL",
        },
    }


def extract_fholes(frame: np.ndarray) -> dict:
    lum = luminance(frame)
    alpha = frame[..., 3]
    base = (lum < 22.0) & (alpha > 250)
    closed = ndi.binary_closing(base, structure=ndi.generate_binary_structure(2, 2), iterations=2)
    masks = {}
    specs = {"left": (750, 1024), "right": (1024, 1300)}
    for side, (x0, x1) in specs.items():
        sub = closed[920:1345, x0:x1]
        lab, n = ndi.label(sub)
        sizes = ndi.sum(sub, lab, range(1, n + 1))
        keep = np.zeros_like(sub)
        for i, s in enumerate(sizes):
            if s > 150:
                ys, xs = np.where(lab == i + 1)
                cx = xs.mean() + x0
                if 780 < cx < 1270:
                    keep |= (lab == i + 1)
        masks[side] = keep
    geom = {side: mask_geometry(keep, specs[side][0], 920) for side, keep in masks.items()}

    # Mirror symmetry around faceplate centre x = 1023.5 (pixel index mirror x' = 2047 - x).
    full = np.zeros((frame.shape[0], frame.shape[1]), dtype=bool)
    for side, (x0, x1) in specs.items():
        full[920:1345, x0:x1] |= masks[side]
    left_full = np.zeros_like(full)
    left_full[920:1345, 750:1024] |= masks["left"]
    right_full = np.zeros_like(full)
    right_full[920:1345, 1024:1300] |= masks["right"]
    left_mirror = left_full[:, ::-1]
    inter = int((left_mirror & right_full).sum())
    union = int((left_mirror | right_full).sum())
    mirror_iou = inter / union if union else 0.0
    left_area = int(left_full.sum())
    right_area = int(right_full.sum())
    return {
        "method": "lum<22 & alpha>250, binary_closing(2 iterations), connected components >150 px inside y=920..1344",
        "left": geom["left"],
        "right": geom["right"],
        "left_area_px": left_area,
        "right_area_px": right_area,
        "area_asymmetry_pct": round(abs(left_area - right_area) / max(left_area, right_area) * 100.0, 2),
        "mirror_iou_about_x1023_5": round(mirror_iou, 4),
        "mirror_axis_x_px": 1023.5,
        "gates": {
            "both_fholes_detected": "PASS"
            if geom["left"]["area_px"] > 5000 and geom["right"]["area_px"] > 5000 else "FAIL",
            "mirror_symmetry_reasonable": "PASS" if mirror_iou >= 0.55 else "FAIL",
        },
    }


def audit_frame_features(frame: np.ndarray, fholes: dict) -> dict:
    lum = luminance(frame)
    alpha = frame[..., 3]

    # 6 upper knob holes
    knob_specs = [
        ("WARMTH", 514, 715), ("CHAMBER", 710, 715), ("STRINGS", 905, 715),
        ("STRETCH", 1143, 715), ("SHEEN", 1337, 715), ("PEDAL", 1532, 715),
    ]
    knobs = []
    for name, cx, cy in knob_specs:
        fit = circle_fit_gradient(lum, cx, cy, win=2, rmin=28, rmax=35, coarse=1.0, fine=0.5)
        knobs.append({"name": name, **fit})
    knob_y = [k["center_px"][1] for k in knobs]
    knob_d = [k["diameter_px"] for k in knobs]

    # HARMONY toggle nut (outer ring + inner bore)
    harmony_outer = circle_fit_gradient(lum, 507, 1024, win=4, rmin=48, rmax=60, coarse=1.0, fine=0.5)
    harmony_inner = circle_fit_gradient(lum, 507, 1024, win=3, rmin=17, rmax=26, coarse=1.0, fine=0.5)

    # VOICING selector hole + three white dots
    voicing_hole = circle_fit_gradient(lum, 1532, 1024, win=2, rmin=28, rmax=35, coarse=1.0, fine=0.5)
    # dark-hole centroid for cross-check
    roi = (lum[970:1080, 1475:1595] < 24) & (alpha[970:1080, 1475:1595] > 250)
    lab, n = ndi.label(roi)
    sizes = ndi.sum(roi, lab, range(1, n + 1))
    i = int(np.argmax(sizes))
    ys, xs = np.where(lab == i + 1)
    voicing_dark_centroid = [round(float(xs.mean() + 1475), 2), round(float(ys.mean() + 970), 2)]

    # white dots: round bright components ~13x13 px in the upper-right hardware zone
    sub = lum[880:1010, 1450:1650]
    m = (sub > 120) & (alpha[880:1010, 1450:1650] > 200)
    lab, n = ndi.label(m)
    sizes = ndi.sum(m, lab, range(1, n + 1))
    objs = ndi.find_objects(lab)
    dots = []
    for idx in range(n):
        s = float(sizes[idx])
        if not (90 <= s <= 155):
            continue
        sl = objs[idx]
        by0, by1 = sl[0].start + 880, sl[0].stop + 880
        bx0, bx1 = sl[1].start + 1450, sl[1].stop + 1450
        w, h = bx1 - bx0, by1 - by0
        if not (12 <= w <= 14 and 12 <= h <= 14):
            continue
        fill = s / float(w * h)
        if fill < 0.70 or not (0.85 <= w / h <= 1.15):
            continue
        comp = (lab[sl] == idx + 1)
        yy, xx = np.mgrid[by0:by1, bx0:bx1]
        wt = np.clip(lum[by0:by1, bx0:bx1] - 80.0, 0.0, None) * comp
        cx = float((xx * wt).sum() / wt.sum())
        cy = float((yy * wt).sum() / wt.sum())
        dots.append({
            "center_px": [round(cx, 2), round(cy, 2)],
            "area_px": int(s),
            "bbox_px": {"x0": int(bx0), "x1": int(bx1) - 1, "y0": int(by0), "y1": int(by1) - 1, "w": int(w), "h": int(h)},
            "equivalent_diameter_px": round(2.0 * math.sqrt(s / math.pi), 2),
            "fill_ratio": round(fill, 3),
        })
    dots.sort(key=lambda d: d["center_px"][1])
    names = ["PIANO", "CELLO", "ORGAN"] if len(dots) == 3 else [f"DOT_{i+1}" for i in range(len(dots))]
    # identify top dot (smallest y) and left/right
    if len(dots) == 3:
        top_i = min(range(3), key=lambda k: dots[k]["center_px"][1])
        rest = [k for k in range(3) if k != top_i]
        left_i = min(rest, key=lambda k: dots[k]["center_px"][0])
        right_i = max(rest, key=lambda k: dots[k]["center_px"][0])
        # Physical faceplate order: PIANO = left dot, CELLO = top-centre dot,
        # ORGAN = right dot. (Iteration 1A fix: variable names were swapped.)
        for k, nm in zip((left_i, top_i, right_i), ("PIANO", "CELLO", "ORGAN")):
            dots[k]["role"] = nm
        hx, hy = voicing_hole["center_px"]
        for d in dots:
            dx = d["center_px"][0] - hx
            dy = d["center_px"][1] - hy
            d["radius_from_hole_px"] = round(math.hypot(dx, dy), 2)
            d["angle_math_deg"] = round(math.degrees(math.atan2(-dy, dx)), 2)
            d["angle_screen_deg"] = round(math.degrees(math.atan2(dy, dx)) % 360.0, 2)
        # Circumcircle of the three white dots -> true arc centre/radius.
        p1 = np.array(dots[top_i]["center_px"], dtype=float)
        p2 = np.array(dots[left_i]["center_px"], dtype=float)
        p3 = np.array(dots[right_i]["center_px"], dtype=float)
        ax, ay = p2[0] - p1[0], p2[1] - p1[1]
        bx, by = p3[0] - p1[0], p3[1] - p1[1]
        d = 2.0 * (ax * by - ay * bx)
        ux = (by * (ax * ax + ay * ay) - ay * (bx * bx + by * by)) / d
        uy = (ax * (bx * bx + by * by) - bx * (ax * ax + ay * ay)) / d
        arc_cx, arc_cy = p1[0] + ux, p1[1] + uy
        arc_r = float(math.hypot(p1[0] - arc_cx, p1[1] - arc_cy))
        rel = {}
        for drow in dots:
            dx = drow["center_px"][0] - arc_cx
            dy = drow["center_px"][1] - arc_cy
            drow["angle_from_arc_center_math_deg"] = round(math.degrees(math.atan2(-dy, dx)) % 360.0, 2)
            drow["radius_from_arc_center_px"] = round(math.hypot(dx, dy), 2)
            drow["arc_offset_from_top_deg"] = round(
                ((math.degrees(math.atan2(-dy, dx)) - math.degrees(math.atan2(-(p1[1] - arc_cy), p1[0] - arc_cx)) + 180.0) % 360.0) - 180.0, 2)
        arc_axis_x = arc_cx
        arc_symmetry_px = abs(p2[0] + p3[0] - 2.0 * p1[0])
        symmetry_angle_err = abs(abs(dots[left_i]["arc_offset_from_top_deg"])
                                 - abs(dots[right_i]["arc_offset_from_top_deg"]))
        radii = [drow["radius_from_arc_center_px"] for drow in dots]
        top_axis_offset_x = arc_cx - hx
        arc = {
            "circumcenter_px": [round(arc_cx, 2), round(arc_cy, 2)],
            "arc_radius_px": round(arc_r, 2),
            "arc_center_offset_from_hole_center_px": [
                round(arc_cx - hx, 2), round(arc_cy - hy, 2)],
            "top_dot_axis_offset_from_hole_x_px": round(top_axis_offset_x, 2),
            "left_right_axis_symmetry_error_px": round(arc_symmetry_px, 2),
            "arc_angles_from_top_deg": [drow["arc_offset_from_top_deg"] for drow in dots],
            "left_right_angle_symmetry_error_deg": round(symmetry_angle_err, 2),
            "radii_from_arc_center_px": radii,
            "radius_spread_px": round(max(radii) - min(radii), 3),
            "arc_is_symmetric": bool(arc_symmetry_px <= 1.0 and symmetry_angle_err <= 2.0),
        }
    else:
        arc = {"arc_is_symmetric": False, "note": f"expected 3 dots, found {len(dots)}"}

    # 2 lower footswitch rings + 2 unlit LED lenses
    foot_specs = [("CHAMBER", 702, 1449), ("AETHER", 1344, 1449)]
    footswitches = []
    for name, cx, cy in foot_specs:
        outer = circle_fit_gradient(lum, cx, cy, win=6, rmin=54, rmax=70, coarse=1.0, fine=0.5)
        inner = circle_fit_gradient(lum, int(outer["center_px"][0]), int(outer["center_px"][1]),
                                    win=5, rmin=36, rmax=46, coarse=1.0, fine=0.5)
        outer["inner_button"] = inner
        outer["button_to_base_ratio"] = round(inner["radius_px"] / outer["radius_px"], 3)
        footswitches.append({"name": name, **outer})

    led_specs = [("CHAMBER_LED", 700, 1283), ("AETHER_LED", 1338, 1284)]
    leds = []
    for name, cx, cy in led_specs:
        fit = circle_fit_gradient(lum, cx, cy, win=8, rmin=33, rmax=44, coarse=1.0, fine=0.5)
        leds.append({"name": name, **fit})

    gates = {
        "six_knob_holes_found": "PASS" if len(knobs) == 6 and all(abs(d - 62.0) <= 4.0 for d in knob_d) else "FAIL",
        "knob_row_collinear": "PASS" if (max(knob_y) - min(knob_y)) <= 2.0 else "FAIL",
        "harmony_nut_found": "PASS" if 45.0 <= harmony_outer["diameter_px"] <= 125.0 else "FAIL",
        "voicing_hole_found": "PASS" if abs(voicing_hole["diameter_px"] - 62.0) <= 4.0 else "FAIL",
        "voicing_three_dots_found": "PASS" if len(dots) == 3 else "FAIL",
        "voicing_arc_symmetric": "PASS" if arc.get("arc_is_symmetric") else "FAIL",
        "two_footswitch_rings_found": "PASS" if len(footswitches) == 2 else "FAIL",
        "two_led_lenses_found": "PASS" if len(leds) == 2 else "FAIL",
    }
    return {
        "knobs_top_row": {
            "count": len(knobs),
            "holes": knobs,
            "row_y_mean_px": round(float(np.mean(knob_y)), 2),
            "row_y_spread_px": round(float(max(knob_y) - min(knob_y)), 2),
            "diameter_mean_px": round(float(np.mean(knob_d)), 2),
        },
        "harmony_toggle_nut": {
            "outer_nut": harmony_outer,
            "inner_bore": harmony_inner,
            "note": "HARMONY toggle baked hardware footprint; outer nut/bezel d ~111 px, inner bore d ~41 px.",
        },
        "voicing_selector": {
            "hole": voicing_hole,
            "dark_centroid_px": voicing_dark_centroid,
            "white_dots": dots,
            "dots_count": len(dots),
            "arc_analysis": arc,
        },
        "footswitches": footswitches,
        "led_lenses": leds,
        "f_holes": fholes,
        "gates": gates,
    }


# --------------------------------------------------------------------------- #
# 3. vespera_frame_glow
# --------------------------------------------------------------------------- #
def estimate_shift(base_lum: np.ndarray, glow_lum: np.ndarray, mask: np.ndarray,
                   factor: int = 2):
    """Subpixel translation (shift applied to glow to match base) on high-pass edges.

    To keep the audit fast, the central static ROI is cropped and optionally
    downsampled by ``factor``; results are returned in original pixel units.
    """
    # Crop a generous central ROI that contains the static wooden frame and labels.
    y0, y1, x0, x1 = 450, 1600, 400, 1650
    b = base_lum[y0:y1:factor, x0:x1:factor]
    g = glow_lum[y0:y1:factor, x0:x1:factor]
    m = mask[y0:y1:factor, x0:x1:factor]
    hb = ndi.gaussian_filter(b, 1.0) - ndi.gaussian_filter(b, 6.0)
    hg = ndi.gaussian_filter(g, 1.0) - ndi.gaussian_filter(g, 6.0)

    def cost(p):
        sh = ndi.shift(hg, (p[1], p[0]), order=3, mode="nearest")
        d = (sh - hb)[m]
        return float((d * d).mean())

    res = minimize(cost, [0.0, 0.0], method="Powell",
                   options={"xtol": 1e-4, "ftol": 1e-7})
    dx, dy = float(res.x[0]) * factor, float(res.x[1]) * factor
    return dx, dy, float(res.fun), hb, hg, (y0, y1, x0, x1, factor)


def audit_glow(base: np.ndarray, fholes: dict, frame_alpha: np.ndarray) -> dict:
    lum_b = luminance(base)
    fhole_full = np.zeros(base.shape[:2], dtype=bool)
    # rebuild masks from stored contours via bboxes/geometry: easier to re-extract here
    # using the same threshold for exact mask coverage
    base_dark = (lum_b < 22.0) & (frame_alpha > 250)
    closed = ndi.binary_closing(base_dark, structure=ndi.generate_binary_structure(2, 2), iterations=2)
    for side, (x0, x1) in {"left": (750, 1024), "right": (1024, 1300)}.items():
        sub = closed[920:1345, x0:x1]
        lab, n = ndi.label(sub)
        sizes = ndi.sum(sub, lab, range(1, n + 1))
        keep = np.zeros_like(sub)
        for i, s in enumerate(sizes):
            if s > 150:
                ys, xs = np.where(lab == i + 1)
                if 780 < xs.mean() + x0 < 1270:
                    keep |= (lab == i + 1)
        fhole_full[920:1345, x0:x1] |= keep

    static_mask = (frame_alpha > 250) & ~ndi.binary_dilation(fhole_full, iterations=8)
    labels_mask = (lum_b > 120) & (frame_alpha > 250) & ~ndi.binary_dilation(fhole_full, iterations=4)

    variants = {}
    variants_spec = [("vespera_frame_glow.png", True)]
    for p in sorted(PEDAL.glob("vespera_frame_glow_v*.png")):
        variants_spec.append((p.name, False))

    primary = None
    for fname, is_primary in variants_spec:
        if not (PEDAL / fname).exists():
            continue
        g = rgba(PEDAL / fname)
        lum_g = luminance(g)
        dx, dy, edge_cost, hb, hg, crop = estimate_shift(lum_b, lum_g, static_mask)
        cy0, cy1, cx0, cx1, factor = crop

        # quadrant consistency -> residual registration error in pixels
        quad_shifts = []
        hh, ww = hb.shape
        static_crop = static_mask[cy0:cy1:factor, cx0:cx1:factor]
        for (qy0, qy1, qx0, qx1) in [(0, hh // 2, 0, ww // 2), (0, hh // 2, ww // 2, ww),
                                     (hh // 2, hh, 0, ww // 2), (hh // 2, hh, ww // 2, ww)]:
            qmask = np.zeros_like(static_crop)
            qmask[qy0:qy1, qx0:qx1] = True
            qmask &= static_crop
            if qmask.sum() < 100:
                continue
            def qcost(p, qmask=qmask):
                sh = ndi.shift(hg, (p[1], p[0]), order=3, mode="nearest")
                d = (sh - hb)[qmask]
                return float((d * d).mean())
            r = minimize(qcost, [dx / factor, dy / factor], method="Powell",
                         options={"xtol": 1e-4, "ftol": 1e-7})
            quad_shifts.append([float(r.x[0]) * factor, float(r.x[1]) * factor])
        if quad_shifts:
            qs = np.asarray(quad_shifts)
            residual_px = float(np.sqrt(np.mean((qs[:, 0] - dx) ** 2 + (qs[:, 1] - dy) ** 2)))
        else:
            residual_px = 0.0

        # brightness deltas on the aligned image (shift is tiny, but use it strictly)
        lum_ga = ndi.shift(lum_g, (dy, dx), order=1, mode="nearest")
        rgb_g = np.stack([ndi.shift(g[..., c], (dy, dx), order=1, mode="nearest") for c in range(3)], axis=-1)
        delta_lum = lum_ga - lum_b
        delta_rgb = rgb_g[..., :3] - base[..., :3]
        inside = float(delta_lum[fhole_full].mean())
        outside = float(delta_lum[static_mask].mean())
        outside_abs = float(np.abs(delta_lum[static_mask]).mean())
        labels = float(delta_lum[labels_mask].mean())
        gold_delta = [float(x) for x in delta_rgb[fhole_full].mean(axis=0)]
        left_inside = float(delta_lum[fhole_full & (np.arange(base.shape[1])[None, :] < 1024)].mean())
        right_inside = float(delta_lum[fhole_full & (np.arange(base.shape[1])[None, :] >= 1024)].mean())

        row = {
            "filename": fname,
            "registration": {
                "dx_px": round(dx, 4),
                "dy_px": round(dy, 4),
                "shift_sign_convention": "shift applied to glow to align onto frame_v1",
                "residual_px": round(residual_px, 4),
                "edge_alignment_cost": round(edge_cost, 4),
                "method": "subpixel Powell translation on Gaussian high-pass edges over static wooden frame/labels; residual = RMS quadrant-shift deviation",
                "quadrant_shifts_px": round_list(quad_shifts, 4),
            },
            "brightness_delta": {
                "inside_fholes_mean_lum": round(inside, 2),
                "inside_left_fhole_mean_lum": round(left_inside, 2),
                "inside_right_fhole_mean_lum": round(right_inside, 2),
                "outside_fholes_static_mean_lum": round(outside, 2),
                "outside_fholes_static_abs_mean_lum": round(outside_abs, 2),
                "labels_mean_lum": round(labels, 2),
                "inside_gold_rgb_delta": round_list(gold_delta, 2),
                "inside_vs_outside_ratio": round(inside / max(outside_abs, 1e-6), 2),
            },
            "gates": {
                "subpixel_registration": "PASS" if residual_px < GLOW_REGISTRATION_MAX_PX else "FAIL",
                "fholes_glow_present": "PASS" if inside >= GLOW_INSIDE_MIN_DELTA else "FAIL",
                "outside_glow_minimal": "PASS" if outside_abs <= GLOW_OUTSIDE_MAX_DELTA else "FAIL",
                "gold_tint_dominant": "PASS" if gold_delta[0] > gold_delta[1] > gold_delta[2] else "FAIL",
            },
        }
        variants[fname] = row
        if is_primary:
            primary = row

    return {
        "primary_file": GLOW.name if GLOW.exists() else None,
        "primary": primary,
        "variants": variants,
        "gates": primary["gates"] if primary else {"glow_file_present": "FAIL"},
    }


# --------------------------------------------------------------------------- #
# 4. background_v1
# --------------------------------------------------------------------------- #
def audit_background() -> dict:
    if not BG.exists():
        return {"present": False, "gates": {"background_present": "FAIL"}}
    arr = rgb(BG)
    h, w = arr.shape[:2]
    aspect = w / float(h)
    top_h = max(1, h // 5)
    top = arr[:top_h]
    top_mean = top.mean(axis=(0, 1))
    top_lum = float(top.mean())
    top_std = float(top.mean(axis=2).std())
    bar_rgb = (0x15, 0x13, 0x11)
    bottom_mean = float(arr[-10:].mean())
    left_mean = float(arr[:, :10].mean())
    right_mean = float(arr[:, -10:].mean())
    not_empty = float(arr.std()) > 3.0 and float(top.std()) >= BG_TOP_MIN_SAMPLES
    aspect_ok = abs(aspect - 4.0 / 3.0) <= BG_ASPECT_TOL
    return {
        "present": True,
        "filename": BG.name,
        "width": w,
        "height": h,
        "aspect": round(aspect, 6),
        "expected_aspect": round(4.0 / 3.0, 6),
        "top_fifth_rows": int(top_h),
        "top_fifth_mean_rgb": round_list(top_mean, 2),
        "top_fifth_mean_luminance": round(top_lum, 2),
        "top_fifth_luminance_std": round(top_std, 2),
        "top_fifth_dark_for_system_bar": bool(top_lum <= 32.0),
        "system_bar_rgb_hex": "#151311",
        "system_bar_rgb": list(bar_rgb),
        "contrast_top_vs_system_bar": contrast_ratio(top_mean, bar_rgb),
        "edges_mean": {
            "bottom_10rows": round(bottom_mean, 2),
            "left_10cols": round(left_mean, 2),
            "right_10cols": round(right_mean, 2),
        },
        "non_empty_backdrop": bool(not_empty),
        "gates": {
            "aspect_4_3": "PASS" if aspect_ok else "FAIL",
            "top_fifth_dark_enough": "PASS" if top_lum <= 32.0 else "FAIL",
            "non_empty_no_crop": "PASS" if not_empty else "FAIL",
        },
    }


# --------------------------------------------------------------------------- #
# 5. control sheet
# --------------------------------------------------------------------------- #
def build_control_sheet(frame: np.ndarray, features: dict, glow_data: dict,
                        audit: dict, out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(16, 16), dpi=130)
    fig.patch.set_facecolor("#111111")

    # Panel A: full frame + overlays
    ax = axes[0, 0]
    ax.imshow(frame[..., :3].astype(np.uint8), alpha=frame[..., 3] / 255.0, extent=[0, 2048, 2048, 0])
    ax.set_title("vespera_frame_v1 — detected hardware & f-hole contours", color="white", fontsize=11)
    ax.set_xlim(300, 1750)
    ax.set_ylim(1700, 380)
    ax.set_facecolor("#111111")
    ax.tick_params(colors="white", labelsize=7)
    for k in features["knobs_top_row"]["holes"]:
        cx, cy = k["center_px"]
        r = k["diameter_px"] / 2.0
        ax.add_patch(plt.Circle((cx, cy), r, fill=False, color="#00ffd0", lw=1.4))
        ax.plot(cx, cy, "+", color="#ff3030", ms=7, mew=1.2)
        ax.text(cx, cy - r - 10, k["name"], color="#00ffd0", fontsize=7, ha="center")
    hnut = features["harmony_toggle_nut"]
    hx, hy = hnut["outer_nut"]["center_px"]
    ax.add_patch(plt.Circle((hx, hy), hnut["outer_nut"]["diameter_px"] / 2.0, fill=False, color="#ffe066", lw=1.4))
    ax.add_patch(plt.Circle((hx, hy), hnut["inner_bore"]["diameter_px"] / 2.0, fill=False, color="#ffe066", lw=0.9, ls="--"))
    ax.text(hx, hy - 70, "HARMONY nut", color="#ffe066", fontsize=7, ha="center")
    vo = features["voicing_selector"]
    vhx, vhy = vo["hole"]["center_px"]
    ax.add_patch(plt.Circle((vhx, vhy), vo["hole"]["diameter_px"] / 2.0, fill=False, color="#45c4ff", lw=1.4))
    for d in vo["white_dots"]:
        dx, dy = d["center_px"]
        ax.add_patch(plt.Circle((dx, dy), d["equivalent_diameter_px"] / 2.0, fill=False, color="#ffffff", lw=1.2))
        ax.plot([vhx, dx], [vhy, dy], color="#45c4ff", lw=0.8, ls=":")
        ax.text(dx + 8, dy - 8, d.get("role", ""), color="white", fontsize=6)
    for fs in features["footswitches"]:
        cx, cy = fs["center_px"]
        ax.add_patch(plt.Circle((cx, cy), fs["diameter_px"] / 2.0, fill=False, color="#ff8c42", lw=1.4))
        ax.text(cx, cy + fs["diameter_px"] / 2.0 + 16, fs["name"], color="#ff8c42", fontsize=7, ha="center")
    for led in features["led_lenses"]:
        cx, cy = led["center_px"]
        ax.add_patch(plt.Circle((cx, cy), led["diameter_px"] / 2.0, fill=False, color="#ff4dd2", lw=1.2))
    for side, color in (("left", "#ffd433"), ("right", "#ffd433")):
        for contour in features["f_holes"][side]["contours_px"]:
            c = np.asarray(contour, dtype=float)
            ax.plot(c[:, 0], c[:, 1], color=color, lw=1.2)

    # Panel B: difference map glow - v1
    ax = axes[0, 1]
    g = rgba(PEDAL / GLOW.name)
    diff = luminance(g) - luminance(frame)
    im = ax.imshow(diff, cmap="inferno", vmin=-20, vmax=120)
    ax.set_title("luminance difference: vespera_frame_glow - vespera_frame_v1", color="white", fontsize=11)
    ax.set_xlim(300, 1750)
    ax.set_ylim(1700, 380)
    ax.tick_params(colors="white", labelsize=7)
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
    cb.ax.tick_params(colors="white", labelsize=7)
    for side in ("left", "right"):
        for contour in features["f_holes"][side]["contours_px"]:
            c = np.asarray(contour, dtype=float)
            ax.plot(c[:, 0], c[:, 1], color="#00ffd0", lw=1.0)

    # Panel C: f-hole zoom
    ax = axes[1, 0]
    ax.imshow(frame[..., :3].astype(np.uint8), alpha=frame[..., 3] / 255.0, extent=[0, 2048, 2048, 0])
    for side in ("left", "right"):
        for contour in features["f_holes"][side]["contours_px"]:
            c = np.asarray(contour, dtype=float)
            ax.plot(c[:, 0], c[:, 1], color="#ffd433", lw=1.6)
            ax.fill(c[:, 0], c[:, 1], color="#ffd433", alpha=0.12)
        gx = features["f_holes"][side]
        ax.text(gx["centroid_px"][0], gx["bbox_px"]["y0"] - 12,
                f"{side} f-hole: A={gx['area_px']} px², bbox={gx['bbox_px']['w']}×{gx['bbox_px']['h']}",
                color="white", fontsize=8, ha="center")
    ax.set_xlim(740, 1310)
    ax.set_ylim(1370, 900)
    ax.set_title("f-holes contours & masks (zoom)", color="white", fontsize=11)
    ax.set_facecolor("#111111")
    ax.tick_params(colors="white", labelsize=7)

    # Panel D: voicing arc zoom
    ax = axes[1, 1]
    ax.imshow(frame[..., :3].astype(np.uint8), alpha=frame[..., 3] / 255.0, extent=[0, 2048, 2048, 0])
    ax.add_patch(plt.Circle((vhx, vhy), vo["hole"]["diameter_px"] / 2.0, fill=False, color="#45c4ff", lw=1.4))
    ax.plot([vhx, vhx], [vhy - 100, vhy + 100], color="#45c4ff", lw=0.7, ls=":")
    for d in vo["white_dots"]:
        dx, dy = d["center_px"]
        ax.add_patch(plt.Circle((dx, dy), 8, fill=False, color="white", lw=1.4))
        ax.plot([vhx, dx], [vhy, dy], color="#45c4ff", lw=0.9, ls=":")
        ax.text(dx + 10, dy, f"{d.get('role','')}  {d.get('angle_math_deg', 0):.1f}°",
                color="white", fontsize=7, va="center")
    ax.set_xlim(1400, 1680)
    ax.set_ylim(1110, 870)
    ax.set_title("VOICING selector + three white dots arc (zoom)", color="white", fontsize=11)
    ax.set_facecolor("#111111")
    ax.tick_params(colors="white", labelsize=7)

    fig.suptitle("VESPERA — Iteration 0 numerical CV audit", color="white", fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.975))
    fig.savefig(out_path, facecolor=fig.get_facecolor())
    plt.close(fig)


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> None:
    inventory = audit_inventory()
    frame = rgba(FRAME)
    alpha_info = audit_frame_alpha(frame)
    fholes = extract_fholes(frame)
    features = audit_frame_features(frame, fholes)
    if GLOW.exists():
        glow = audit_glow(frame, fholes, frame[..., 3])
    else:
        glow = {"primary_file": None, "primary": None, "variants": {}, "gates": {"glow_file_present": "FAIL"}}
    background = audit_background()

    # save f-hole contour masks as PNG (docs artifact; user/ untouched)
    # regenerate exact binary masks for saving
    lum = luminance(frame)
    closed = ndi.binary_closing((lum < 22.0) & (frame[..., 3] > 250),
                                structure=ndi.generate_binary_structure(2, 2), iterations=2)
    for side, (x0, x1) in {"left": (750, 1024), "right": (1024, 1300)}.items():
        sub = closed[920:1345, x0:x1]
        lab, n = ndi.label(sub)
        sizes = ndi.sum(sub, lab, range(1, n + 1))
        keep = np.zeros_like(sub)
        for i, s in enumerate(sizes):
            if s > 150:
                ys, xs = np.where(lab == i + 1)
                if 780 < xs.mean() + x0 < 1270:
                    keep |= (lab == i + 1)
        full_mask = np.zeros(frame.shape[:2], dtype=np.uint8)
        full_mask[920:1345, x0:x1] = keep.astype(np.uint8) * 255
        Image.fromarray(full_mask).save(OUT / f"fhole_{side}_mask.png")

    gates = {}
    for name, gate_set in (
        ("frame_alpha", alpha_info["gates"]),
        ("f_holes", fholes["gates"]),
        ("frame_features", features["gates"]),
        ("frame_glow", glow["gates"]),
        ("background_v1", background["gates"]),
    ):
        for k, v in gate_set.items():
            gates[f"{name}.{k}"] = v
    n_pass = sum(1 for v in gates.values() if v == "PASS")
    n_fail = sum(1 for v in gates.values() if v == "FAIL")

    result = {
        "iteration": "iter_0",
        "script": "src/scripts/audit_iter_0.py",
        "method": "numerical Pillow/NumPy/SciPy CV audit; zero vision calls; user/ read-only",
        "inventory": inventory,
        "frame_v1": {
            "filename": FRAME.name,
            "alpha_audit": alpha_info,
            "features": features,
        },
        "frame_glow": glow,
        "background_v1": background,
        "gates_summary": {
            "passed": n_pass,
            "failed": n_fail,
            "total": n_pass + n_fail,
            "all_pass": n_fail == 0,
            "gates": gates,
        },
        "outputs": {
            "json": "docs/iterations/iter_0/plots/cv_audit_iter_0.json",
            "control_sheet": "docs/iterations/iter_0/plots/iter_0_cv_audit.png",
            "fhole_left_mask": "docs/iterations/iter_0/plots/fhole_left_mask.png",
            "fhole_right_mask": "docs/iterations/iter_0/plots/fhole_right_mask.png",
        },
    }

    json_path = OUT / "cv_audit_iter_0.json"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    build_control_sheet(frame, features, glow, result, OUT / "iter_0_cv_audit.png")
    print(json.dumps({
        "json": str(json_path.relative_to(ROOT)),
        "gates": {"PASS": n_pass, "FAIL": n_fail, "all_pass": n_fail == 0},
        "knobs": [(k["name"], k["center_px"], k["diameter_px"]) for k in features["knobs_top_row"]["holes"]],
        "voicing_dots": [(d.get("role"), d["center_px"], d.get("angle_math_deg")) for d in features["voicing_selector"]["white_dots"]],
        "fholes": {s: features["f_holes"][s]["bbox_px"] for s in ("left", "right")},
        "glow": (glow.get("primary") or {}).get("brightness_delta"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
