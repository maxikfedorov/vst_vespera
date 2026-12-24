#!/usr/bin/env python3
"""VESPERA Iteration 5A validator.

Numeric-only (no vision). Validates UI calibration assets, layout contracts,
advanced layout 36/36 parity, 15 factory presets through production
./build_linux/vespera_cli on real DI tracks, and offscreen mockups.

Outputs:
  docs/iterations/iter_5a/plots/validation_iter_5a.json
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import vespera_eval as ve  # noqa: E402

ASSETS = ROOT / "assets"
PLOTS = ROOT / "docs/iterations/iter_5a/plots"
OUT_JSON = PLOTS / "validation_iter_5a.json"
DATA = ROOT / "data/iter_5a"
TMP = DATA / "tmp"
CLI = ROOT / "build_linux" / "vespera_cli"
PEDAL = ROOT / "user/pedal"
MY_DI = ROOT / "user/gtr_audio/my_di"
SR = 48000
ASSET_BUDGET = 6 * 1024 * 1024

TRACKS = [
    ("G1_20_rach", "G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav"),
    ("G2_tsvetok_melody", "G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav"),
]
PEAK_LIMIT_DBFS = -0.09
DC_LIMIT_DBFS = -70.0
SHARP_LIMIT = 1.80
COLOR_LIMIT_DB = 1.5
SIDE120_LIMIT_DB = -40.0


def run(cmd: list[Any]) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True)


def run_json(cmd: list[Any]):
    p = run(cmd)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), None
    except Exception as exc:
        return None, f"json parse: {exc}; stdout={p.stdout[:300]}"


def dbv(v: float) -> float:
    return float(20.0 * math.log10(max(abs(float(v)), 1e-30)))


def load_registry() -> dict[str, dict[str, Any]]:
    d, err = run_json([CLI, "--dump-params"])
    if err or d is None:
        raise RuntimeError(f"--dump-params failed: {err}")
    return {p["id"]: p for p in d["params"]}


def load_di(name: str, max_s: float = 12.0):
    data, sr = sf.read(str(MY_DI / name), always_2d=True, dtype="float64")
    amp = np.max(np.abs(data), axis=1)
    idx = np.where(amp > 10.0 ** (-60.0 / 20.0))[0]
    t0 = max(0.0, idx[0] / sr - 0.2) if len(idx) else 0.0
    t1 = min(len(data) / sr, idx[-1] / sr + 0.8) if len(idx) else len(data) / sr
    dur = min(max_s, t1 - t0)
    tc = 0.5 * (t0 + t1)
    a = max(0.0, min(tc - dur / 2.0, t1 - dur))
    seg = data[int(round(a * sr)):int(round((a + dur) * sr))]
    if seg.shape[1] == 1:
        seg = np.repeat(seg, 2, axis=1)
    seg = seg[:, :2]
    peak = float(np.max(np.abs(seg)))
    if peak > 0:
        seg = seg * (10.0 ** (-6.0 / 20.0) / peak)
    return seg, int(sr)


def write_wav(x: np.ndarray, sr: int, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.asarray(x, dtype=np.float32), int(sr), subtype="FLOAT")


def params_to_args(params: dict[str, float]) -> list[str]:
    out: list[str] = []
    for k in sorted(params):
        v = float(params[k])
        if abs(v - round(v)) < 1e-9:
            txt = str(int(round(v)))
        else:
            txt = f"{v:.6f}".rstrip("0").rstrip(".")
        out += ["--param", f"{k}={txt}"]
    return out


def main() -> int:
    t0 = time.time()
    TMP.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)
    gates: dict[str, dict[str, Any]] = {}
    details: dict[str, Any] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]):
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:260]}", flush=True)

    reg = load_registry()
    layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
    adv = json.loads((ASSETS / "advanced_layout.json").read_text(encoding="utf-8"))
    presets = json.loads((ASSETS / "presets_5a.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # 1. Asset budget
    # ------------------------------------------------------------------
    files = sorted(p for p in ASSETS.rglob("*") if p.is_file())
    total = sum(p.stat().st_size for p in files)
    by_file = {str(p.relative_to(ROOT)): p.stat().st_size for p in files}
    gate("assets_budget_le_6mib", total <= ASSET_BUDGET, {
        "total_bytes": total, "budget_bytes": ASSET_BUDGET,
        "budget_mib": round(ASSET_BUDGET / (1024 * 1024), 3),
        "total_mib": round(total / (1024 * 1024), 4),
        "file_count": len(files), "files": by_file,
    })

    # ------------------------------------------------------------------
    # 2. Registration clean plate <-> reference
    # ------------------------------------------------------------------
    regd = layout.get("registration", {})
    residual = float(regd.get("residual_px", 999.0))
    gate("registration_residual_lt_0p15px", residual < 0.15, {
        "residual_px": residual, "dx_px": regd.get("dx_px"), "dy_px": regd.get("dy_px"),
        "threshold_px": 0.15, "clean_real_format": regd.get("clean_real_format"),
        "reference_real_format": regd.get("reference_real_format"),
        "loss_before": regd.get("loss_before"), "loss_after": regd.get("loss_after"),
    })

    # ------------------------------------------------------------------
    # 3. Five pedal plates + shared alpha + unified LED lenses
    # ------------------------------------------------------------------
    try:
        ped = layout["pedal"]
        plates = ped["plates"]
        plate_size = ped.get("plate_size", [1210, 1210])
        plate_checks = []
        ok_plates = len(plates) == 5
        for st in plates:
            p = ROOT / st["asset"]
            im = Image.open(p)
            fmt = im.format
            ok = (fmt == "JPEG" and list(im.size) == list(plate_size) and im.mode == "RGB")
            ok_plates = ok_plates and ok
            plate_checks.append({"stage": st["stage"], "format": fmt, "size": list(im.size),
                                 "mode": im.mode, "bytes": p.stat().st_size, "ok": ok})
        alpha_path = ROOT / ped["alpha_mask"]["asset"]
        aim = Image.open(alpha_path)
        aa = np.asarray(aim, dtype=np.uint8)
        noise_after = int(((aa > 0) & (aa < 8)).sum())
        ok_alpha = (aim.format == "PNG" and list(aim.size) == list(plate_size)
                    and aim.mode == "L" and noise_after == 0)
        # Independent LED lens check on the produced plates.
        sx = float(plate_size[0]) / 2048.0
        led_indep = {}
        for name, (cx, cy, d) in {"CHAMBER": (703.0, 1289.0, 66.0),
                                  "AETHER": (1344.5, 1289.0, 67.0)}.items():
            pcx, pcy, pr = cx * sx, cy * sx, (d / 2.0 - 4.0) * sx
            yy, xx = np.ogrid[0:plate_size[1], 0:plate_size[0]]
            mask = (xx - pcx) ** 2 + (yy - pcy) ** 2 <= pr ** 2
            means = []
            for st in plates:
                arr = np.asarray(Image.open(ROOT / st["asset"]).convert("RGB"), dtype=np.float32)
                means.append(arr[mask].mean(axis=0))
            arrv = np.array(means)
            diff = float(np.max(np.abs(arrv - arrv[0])))
            led_indep[name] = {"stage_means": [round(float(x), 2) for x in arrv.mean(axis=1)],
                               "max_abs_diff": round(diff, 3)}
        ok_led = all(v["max_abs_diff"] < 1.0 for v in led_indep.values())
        gate("pedal_plates_5_led_unified", bool(ok_plates and ok_alpha and ok_led), {
            "plates": plate_checks, "alpha_mask": {
                "format": aim.format, "size": list(aim.size), "mode": aim.mode,
                "noise_px_after": noise_after,
                "noise_px_before": ped["alpha_mask"].get("noise_px_before"),
            },
            "led_independent": led_indep,
            "led_threshold_max_abs_diff": 1.0,
        })
    except Exception as exc:
        gate("pedal_plates_5_led_unified", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4. f-hole masks from glow_v4 - v1
    # ------------------------------------------------------------------
    try:
        v1 = np.asarray(Image.open(PEDAL / "vespera_frame_v1.png").convert("RGBA"), dtype=np.float32)
        g4 = np.asarray(Image.open(PEDAL / "vespera_frame_glow_v4.png").convert("RGBA"), dtype=np.float32)
        diff = (g4[..., :3] - v1[..., :3]).mean(axis=2)
        m = diff > 60.0
        from scipy import ndimage as ndi
        m = ndi.binary_fill_holes(ndi.binary_closing(ndi.binary_opening(m, iterations=1), iterations=2))
        lab, n = ndi.label(m)
        comps = []
        for i in range(1, n + 1):
            ys, xs = np.where(lab == i)
            if len(xs) > 5000:
                comps.append((len(xs), int(xs.mean()), int(ys.mean())))
        comps.sort(reverse=True)
        recomputed = {"left": min(comps[:3], key=lambda c: c[1]),
                      "right": max(comps[:3], key=lambda c: c[1])}
        fh = layout["pedal"]["fholes"]
        checks = {}
        ok_fh = True
        for name in ("left", "right"):
            stored = fh[name]
            area_stored = int(stored["area_source_px"])
            area_rec = int(recomputed[name][0])
            ok = (area_stored > 5000 and abs(area_stored - area_rec) <= 5
                  and len(stored["polygons_source"]) >= 1
                  and "glow_v4 - v1" in stored["source"]
                  and stored["threshold_diff"] == 60.0)
            ok_fh = ok_fh and ok
            checks[name] = {"area_stored": area_stored, "area_recomputed": area_rec,
                            "bbox_source": stored["bbox_source"],
                            "centroid_source": stored["centroid_source"],
                            "polygon_count": len(stored["polygons_source"]), "ok": ok}
        gate("fhole_masks_from_glow_v4_minus_v1", ok_fh, {
            "source": "glow_v4 - v1 RGB mean difference > 60", "checks": checks,
        })
    except Exception as exc:
        gate("fhole_masks_from_glow_v4_minus_v1", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 5. VOICING angles
    # ------------------------------------------------------------------
    try:
        v = layout["pedal"]["voicing"]
        cx, cy = v["center_source"]
        src_pts = {"PIANO": (1482.22, 962.05), "CELLO": (1536.38, 938.92),
                   "ORGAN": (1590.13, 962.32)}
        checks = {}
        ok_v = True
        for name, (x, y) in src_pts.items():
            ang = math.degrees(math.atan2(x - cx, -(y - cy)))
            stored = float(v["points"][name]["angle_deg_from_top_clockwise"])
            err = abs(ang - stored)
            ok = err < 0.05 and "label_rect_canvas" in v["points"][name]
            ok_v = ok_v and ok
            checks[name] = {"computed_deg": round(ang, 3), "stored_deg": stored,
                            "error_deg": round(err, 4),
                            "label_rect_canvas": v["points"][name].get("label_rect_canvas")}
        ok_order = (checks["PIANO"]["stored_deg"] < 0 < checks["CELLO"]["stored_deg"]
                    < checks["ORGAN"]["stored_deg"])
        ok_v = ok_v and ok_order
        gate("voicing_angles_correct", ok_v, {
            "center_source": [cx, cy], "order": ["PIANO", "CELLO", "ORGAN"],
            "angles": checks, "left_top_right_order": ok_order,
        })
    except Exception as exc:
        gate("voicing_angles_correct", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 6. Main layout contract
    # ------------------------------------------------------------------
    try:
        issues = []
        if layout.get("schema") != "vespera.ui.layout/5a":
            issues.append("schema")
        if layout["canvas"]["width"] != 960 or layout["canvas"]["height"] != 720:
            issues.append("canvas size")
        if layout["canvas"]["scales_percent"] != [85, 100, 115, 130, 150]:
            issues.append("scales")
        knobs = layout["controls"]["main_knobs"]
        if len(knobs) != 6 or [k["id"] for k in knobs] != [
                "CORE_WARMTH", "CORE_CHAMBER", "CORE_STRINGS", "CORE_STRETCH", "CORE_SHEEN", "CORE_PEDAL"]:
            issues.append("6 main knobs")
        all_icons = list(layout["top"]["icons"])
        if "mix_lock" in layout.get("bottom", {}):
            all_icons.append(layout["bottom"]["mix_lock"])
        if len(all_icons) != 5:
            issues.append("5 icons")
        for ic in all_icons:
            if not (0 < ic["center"][0] < 960 and 0 < ic["center"][1] < 720):
                issues.append("icon out of canvas")
        # meters
        db = layout["meters"]["db_scale"]
        if [e["db"] for e in db] != [6, 0, -6, -12, -24, -48]:
            issues.append("db ticks order")
        ys = [e["y"] for e in db]
        if not all(ys[i] < ys[i + 1] for i in range(len(ys) - 1)):
            issues.append("db y not increasing")
        for mname in ("in", "out"):
            for ch in ("L", "R"):
                g = layout["meters"][mname]["grooves"][ch]
                if not (g[2] > 2 and g[3] > 100):
                    issues.append(f"groove {mname}_{ch}")
        for key in ("mix", "out"):
            if layout["bottom"][key]["socket_diameter"] <= 0:
                issues.append(f"bottom {key}")
        if len(layout["bottom"]["advanced_handle"]["polygon"]) != 4:
            issues.append("advanced trapezoid")
        # palette WCAG
        wcag = layout["palette"]["wcag_contrast_pairs"]
        if not wcag or not all(p["wcag_aa_normal"] for p in wcag):
            issues.append("wcag pairs")
        if len(layout.get("param_display_names", {})) != 48:
            issues.append("param_display_names 48")
        gate("layout_json_contract", not issues, {
            "issues": issues,
            "canvas": layout["canvas"],
            "pedal_rect": layout["pedal"]["canvas_square_rect"],
            "knob_centers": {k["id"]: k["center_canvas"] for k in knobs},
            "meter_db_scale": db,
            "meter_grooves": {m: layout["meters"][m]["grooves"] for m in ("in", "out")},
            "bottom_jacks": {k: {"center": layout["bottom"][k]["center"],
                                 "diameter": layout["bottom"][k]["socket_diameter"]}
                             for k in ("mix", "out")},
            "advanced_handle": layout["bottom"]["advanced_handle"],
            "wcag_min_ratio": min(p["ratio"] for p in wcag) if wcag else None,
        })
    except Exception as exc:
        gate("layout_json_contract", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 7. Advanced layout 36/36 + tabs + panels + about + contrast
    # ------------------------------------------------------------------
    try:
        issues = []
        if adv.get("schema") != "vespera.ui.advanced_layout/5a":
            issues.append("schema")
        tabs = adv.get("tabs", [])
        if len(tabs) != 5:
            issues.append("5 tabs")
        ctrls = adv.get("controls", [])
        ids = [c["id"] for c in ctrls]
        expected = sorted([pid for pid in reg if pid.startswith("ADV_")] + ["SYS_MIDI_CHANNEL"])
        if sorted(ids) != expected or len(ids) != 36 or len(set(ids)) != 36:
            issues.append("36/36 registry parity")
        counts = {t["id"]: sum(1 for c in ctrls if c["tab"] == t["id"]) for t in tabs}
        if counts != {"tab1": 8, "tab2": 8, "tab3": 8, "tab4": 6, "tab5": 6}:
            issues.append(f"tab counts {counts}")
        for c in ctrls:
            if c["display_name"] != reg[c["id"]]["display_name"]:
                issues.append(f"display name {c['id']}")
            cx, cy = c["center"]
            if not (0 < cx < 960 and 360 < cy < 720):
                issues.append(f"control out of drawer {c['id']}")
            if c["type"] != reg[c["id"]]["type"]:
                issues.append(f"type {c['id']}")
        for t in tabs:
            for key in ("rect", "label_rect"):
                r = t[key]
                if not (r[0] >= 0 and r[0] + r[2] <= 960 and r[1] >= 360 and r[1] + r[3] <= 720):
                    issues.append(f"tab rect {t['id']} {key}")
        rp = adv.get("right_panel", {})
        if "chroma_astrolabe" not in rp or "midi_cc_learn_map" not in rp:
            issues.append("right panels")
        ca = rp.get("chroma_astrolabe", {})
        if len(ca.get("notes", [])) != 12 or len(set(ca.get("notes", []))) != 12:
            issues.append("astrolabe 12 notes")
        if adv.get("paintings", []) != []:
            issues.append("placeholder paintings must be removed (5B2 full-width tabs I-III)")
        panel_map = {t["id"]: t.get("right_panel") for t in tabs}
        if [panel_map.get(k) for k in ("tab1", "tab2", "tab3", "tab4", "tab5")] != [
                "none", "none", "none", "chroma_astrolabe", "midi_cc_learn_map"]:
            issues.append(f"right_panel map {panel_map}")
        g13 = adv.get("grids", {}).get("tabs_I_III", {})
        g45 = adv.get("grids", {}).get("tabs_IV_V", {})
        cols13 = g13.get("col_centers_x", [])
        if not (len(cols13) == 4 and cols13[0] < 170 and cols13[-1] > 780 and g13.get("full_width") is True):
            issues.append(f"tabs I-III not full-width 4x2: {cols13}")
        for c in ctrls:
            cx = c["center"][0]
            if c["tab_index"] < 3 and not (90 <= cx <= 870):
                issues.append(f"full-width control {c['id']} x={cx}")
            if c["tab_index"] >= 3 and cx >= 560:
                issues.append(f"tab IV/V control overlaps right panel: {c['id']} x={cx}")
        ab = adv.get("about_overlay", {})
        if ab.get("current_version") != "0.6.4" or ab.get("target_version") != "1.0.0":
            issues.append("about versions")
        if ab.get("title") != "VESPERA" or ab.get("subtitle") != "by FEDOROV":
            issues.append("about title/subtitle")
        if "Iteration" in json.dumps(ab, ensure_ascii=False) or "Target release" in json.dumps(ab, ensure_ascii=False):
            issues.append("about dev jargon present")
        wcag = adv.get("palette_contrast", [])
        if not wcag or not all(p["wcag_aa_normal"] for p in wcag):
            issues.append("advanced wcag")
        if len(adv.get("param_display_names", {})) != 48:
            issues.append("advanced param_display_names 48")
        if adv["drawer"]["top_y"] != 360 or adv["drawer"]["slide_ms"] != 170:
            issues.append("drawer geometry")
        gate("advanced_layout_36_of_36", not issues, {
            "issues": issues, "tab_control_counts": counts,
            "parity": adv["parameter_registry_parity"],
            "chroma_notes": ca.get("notes"),
            "paintings": len(adv.get("paintings", [])),
            "right_panel_map": panel_map if 'panel_map' in locals() else {},
            "grids": adv.get("grids", {}),
            "about_versions": [ab.get("current_version"), ab.get("target_version")],
            "wcag_min_ratio": min(p["ratio"] for p in wcag) if wcag else None,
        })
    except Exception as exc:
        gate("advanced_layout_36_of_36", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8. Presets schema, ranges and uniqueness
    # ------------------------------------------------------------------
    try:
        issues = []
        plist = presets.get("presets", [])
        if len(plist) != 15:
            issues.append(f"count={len(plist)}")
        if plist[0]["id"] != "Init":
            issues.append("first preset not Init")
        if len(plist) - 1 != 14:
            issues.append("factory count != 14")
        cats = {}
        sigs = []
        for pr in plist:
            cats[pr["category"]] = cats.get(pr["category"], 0) + 1
            params = pr["params"]
            if len(params) != 48 or set(params) != set(reg):
                issues.append(f"{pr['id']}: param set")
            for pid, val in params.items():
                spec = reg[pid]
                v = float(val)
                if not (spec["min"] - 1e-6 <= v <= spec["max"] + 1e-6):
                    issues.append(f"{pr['id']}:{pid} out of range")
                if spec["type"] in ("Choice", "Bool"):
                    if abs(v - round(v)) > 1e-6 or not (0 <= int(round(v)) < max(1, len(spec["choices"]))):
                        issues.append(f"{pr['id']}:{pid} bad choice")
            sigs.append(tuple(round(float(params[pid]), 4) for pid in sorted(reg)))
        if len(set(sigs)) != len(sigs):
            issues.append("duplicate presets")
        expected_cats = {"Init": 1, "Amp-less Grand Baritone": 4, "Cello & Vocal Cantilena": 3,
                         "Cathedral Organ & Drone": 3, "Bright Stretch Aether": 2,
                         "TENEBRAE -> VESPERA Hybrid": 2}
        if cats != expected_cats:
            issues.append(f"categories={cats}")
        gate("presets_schema_15_unique_in_ranges", not issues, {
            "issues": issues, "count": len(plist), "factory_count": len(plist) - 1,
            "categories": cats, "unique": len(set(sigs)) == len(sigs),
        })
    except Exception as exc:
        gate("presets_schema_15_unique_in_ranges", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 9. Run all 15 presets through production CLI on 2 real DI tracks
    # ------------------------------------------------------------------
    try:
        di = {k: load_di(fn) for k, fn in TRACKS}
        cases = {}
        worst = {"peak_dbfs": -999.0, "dc_dbfs": -999.0, "sharpness": 0.0,
                 "coloration_db": 0.0, "side120_db": -999.0}
        all_ok = True
        failures = []
        for pr in presets["presets"]:
            pid = pr["id"]
            params = pr["params"]
            for clip, _ in TRACKS:
                x, sr = di[clip]
                pin = TMP / f"{pid}_{clip}_in.wav"
                pout = TMP / f"{pid}_{clip}_out.wav"
                write_wav(x, sr, pin)
                d, err = run_json([CLI, "--in", pin, "--out", pout, *params_to_args(params)])
                if err or d is None:
                    raise RuntimeError(f"CLI failed {pid}/{clip}: {err}")
                y, sro = sf.read(str(pout), always_2d=True, dtype="float64")
                y = np.asarray(y, dtype=np.float64)[:, :2]
                nonfinite = int(np.sum(~np.isfinite(y)))
                peak = dbv(float(np.max(np.abs(y)))) if y.size else -999.0
                dc = dbv(float(np.max(np.abs(np.mean(y, axis=0))))) if y.size else -999.0
                mc = ve.mono_compat_1_3_oct(y[:, 0], y[:, 1], sro)
                col = float(mc["spectral_coloration_max_db"])
                side120 = float(mc["side_to_mid_below_120hz_db"])
                sharp = float(ve.sharpness_din(y.mean(axis=1), sro))
                ok = (nonfinite == 0 and peak <= PEAK_LIMIT_DBFS and dc < DC_LIMIT_DBFS
                      and sharp < SHARP_LIMIT and col < COLOR_LIMIT_DB and side120 <= SIDE120_LIMIT_DB)
                if not ok:
                    all_ok = False
                    failures.append(f"{pid}/{clip}: peak={peak:.3f} dc={dc:.2f} sharp={sharp:.3f} "
                                    f"col={col:.3f} side120={side120:.3f} nf={nonfinite}")
                worst["peak_dbfs"] = max(worst["peak_dbfs"], peak)
                worst["dc_dbfs"] = max(worst["dc_dbfs"], dc)
                worst["sharpness"] = max(worst["sharpness"], sharp)
                worst["coloration_db"] = max(worst["coloration_db"], col)
                worst["side120_db"] = max(worst["side120_db"], side120)
                cases[f"{pid}:{clip}"] = {
                    "non_finite": nonfinite,
                    "peak_dbfs": round(peak, 3),
                    "dc_dbfs": round(dc, 3),
                    "sharpness_acum": round(sharp, 4),
                    "coloration_db": round(col, 4),
                    "side_below_120hz_db": round(side120, 3),
                    "pass": bool(ok),
                }
        gate("presets_cli_15_on_2_tracks_all_gates", all_ok, {
            "case_count": len(cases), "failed_count": len(failures),
            "failures": failures[:20],
            "thresholds": {"non_finite": 0, "peak_le_dbfs": PEAK_LIMIT_DBFS,
                           "dc_lt_dbfs": DC_LIMIT_DBFS, "sharpness_lt": SHARP_LIMIT,
                           "coloration_lt_db": COLOR_LIMIT_DB, "side120_le_db": SIDE120_LIMIT_DB},
            "worst": {k: round(v, 4) for k, v in worst.items()},
            "cases": cases,
        })
    except Exception as exc:
        gate("presets_cli_15_on_2_tracks_all_gates", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 10. Sprites + icons
    # ------------------------------------------------------------------
    try:
        issues = []
        sp = layout.get("sprites", {})
        for key in ("knob_pedal", "knob_console_brass", "fs_button"):
            off = float(sp.get(key, {}).get("axis_offset_from_center_px", 999.0))
            if off >= 0.5:
                issues.append(f"{key} axis offset {off}")
        if sp.get("toggle_harmony_3pos", {}).get("frames") != 3:
            issues.append("harmony frames")
        if sp.get("switch_ab_2pos", {}).get("frames") != 2:
            issues.append("ab frames")
        icon_paths = ["icon_undo.png", "icon_redo.png", "icon_save.png",
                      "icon_gear.png", "icon_mixlock.png"]
        expected_icon_sizes = {"icon_undo.png": (128, 94), "icon_redo.png": (128, 94),
                               "icon_save.png": (256, 256), "icon_gear.png": (256, 256),
                               "icon_mixlock.png": (256, 256)}
        for p in icon_paths:
            fp = ASSETS / p
            if not fp.exists():
                issues.append(f"missing {p}")
            else:
                im = Image.open(fp)
                if list(im.size) != list(expected_icon_sizes[p]) or im.mode != "RGBA":
                    issues.append(f"bad icon {p}")
        gate("sprites_centered_5_icons", not issues, {
            "issues": issues,
            "axis_offsets_px": {k: sp.get(k, {}).get("axis_offset_from_center_px")
                                for k in ("knob_pedal", "knob_console_brass", "fs_button")},
            "toggle_frames": sp.get("toggle_harmony_3pos", {}).get("frames"),
            "ab_frames": sp.get("switch_ab_2pos", {}).get("frames"),
            "icons": icon_paths,
        })
    except Exception as exc:
        gate("sprites_centered_5_icons", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 11. Mockups exist + numerical content checks
    # ------------------------------------------------------------------
    try:
        issues = []
        expected = {
            "ui_mockup_console_states_2x2_5a.png": (1920, 1440),
            "console_hall_blend_3way_5a.png": (1920, 480),
            "pedal_5stage_led_and_fholes_5a.png": (1600, 700),
        }
        info = {}
        for fn, size in expected.items():
            p = PLOTS / fn
            if not p.exists():
                issues.append(f"missing {fn}")
                continue
            im = Image.open(p)
            arr = np.asarray(im.convert("RGB"), dtype=np.float32)
            if list(im.size) != list(size) or float(arr.std()) < 5.0:
                issues.append(f"bad image {fn}")
            info[fn] = {"size": list(im.size), "format": im.format,
                        "bytes": p.stat().st_size, "std": round(float(arr.std()), 2)}
        # 3-way blend must differ between 0% / 10% / 16% panels.
        bp = PLOTS / "console_hall_blend_3way_5a.png"
        if bp.exists():
            arr = np.asarray(Image.open(bp).convert("RGB"), dtype=np.float32)
            p0 = arr[:, 0:640]; p10 = arr[:, 640:1280]; p16 = arr[:, 1280:1920]
            d01 = float(np.abs(p10 - p0).mean())
            d02 = float(np.abs(p16 - p0).mean())
            info["hall_blend_panel_diffs"] = {"10_vs_0": round(d01, 4), "16_vs_0": round(d02, 4)}
            if not (d01 > 0.05 and d02 > d01):
                issues.append("hall blend panels do not increase monotonically")
        gate("mockups_3_png_numeric_checks", not issues, {"issues": issues, "files": info})
    except Exception as exc:
        gate("mockups_3_png_numeric_checks", False, {"error": str(exc)})

    passed = sum(1 for g in gates.values() if g["pass"])
    summary = {"passed": passed, "failed": len(gates) - passed, "total": len(gates),
               "all_pass": passed == len(gates)}
    result = {
        "iteration": "5a",
        "script": "src/scripts/validate_iter_5a.py",
        "elapsed_s": round(time.time() - t0, 2),
        "summary": summary,
        "gates": gates,
    }
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"summary": summary, "elapsed_s": result["elapsed_s"]}, ensure_ascii=False))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
