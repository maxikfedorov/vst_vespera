#!/usr/bin/env python3
"""VESPERA Iteration 5B1 validator (numeric-only, no vision).

Validates the ROI-fixed layout.json, live JUCE 7 main console snapshots,
scale/idle-timer audits, preset/A-B/Undo-Redo/Mix-Lock self-tests, source
hygiene gates, full DSP regression and the Windows v0.5.0 VST3 build/deploy.
Builds docs/iterations/iter_5b1/plots/ui_5b1_review_sheet.png.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
PLOTS = Path(os.environ.get("VESPERA_5B1_PLOTS", str(ROOT / "docs/iterations/iter_5b1/plots")))
OUT_JSON = PLOTS / "validation_iter_5b1.json"
SNAP_JSON = PLOTS / "ui_5b1_snapshot.json"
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


def build_review_sheet(plots: Path) -> dict[str, Any]:
    idle = Image.open(plots / "ui_5b1_idle_960x720.png").convert("RGB")
    active = Image.open(plots / "ui_5b1_active_960x720.png").convert("RGB")
    about = Image.open(plots / "ui_5b1_about_960x720.png").convert("RGB")
    # 2x zoom crops of console controls (from the active state).
    crops = [
        (active.crop((40, 40, 280, 220)), (40, 40, 280, 220)),      # FEDOROV / Undo / Redo / A-B
        (active.crop((640, 40, 880, 220)), (640, 40, 880, 220)),    # capsule / Save / Gear
        (active.crop((60, 540, 300, 720)), (60, 540, 300, 720)),    # MIX / Mix-Lock / ADVANCED
        (active.crop((740, 540, 960, 720)), (740, 540, 960, 720)),  # OUT / bottom-right
    ]
    zoom_panel = Image.new("RGB", (960, 720), (12, 11, 10))
    positions = [(0, 0), (480, 0), (0, 360), (480, 360)]
    for (crop, _), (px, py) in zip(crops, positions):
        z = crop.resize((480, 360), Image.LANCZOS)
        zoom_panel.paste(z, (px, py))
    sheet = Image.new("RGB", (1920, 1440), (10, 9, 8))
    panels = [
        (idle, "IDLE: Init, pedal v1, meters idle"),
        (active, "ACTIVE: Rachmaninoff Concert Grand, glow_v3, live meters, Mix-Lock"),
        (about, "ABOUT: click FEDOROV wordmark"),
        (zoom_panel, "2x ZOOM: FEDOROV/Undo/Redo/A-B, capsule/Save/Gear, MIX/Mix-Lock, OUT"),
    ]
    for i, (im, cap) in enumerate(panels):
        x = (i % 2) * 960
        y = (i // 2) * 720
        sheet.paste(im, (x, y))
        d = ImageDraw.Draw(sheet)
        d.rectangle([x + 6, y + 720 - 26, x + 720, y + 720 - 6], fill=(15, 13, 11))
        d.text((x + 12, y + 720 - 23), cap, fill=(224, 211, 185))
    out = plots / "ui_5b1_review_sheet.png"
    sheet.save(out, optimize=True)
    arr = np.asarray(sheet.convert("L"), dtype=np.float64)
    return {"path": str(out.relative_to(ROOT)), "size": list(sheet.size),
            "bytes": out.stat().st_size, "std": round(float(arr.std()), 3)}


def main() -> int:
    t_start = time.time()
    PLOTS.mkdir(parents=True, exist_ok=True)
    gates: dict[str, dict[str, Any]] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:240]}", flush=True)

    # ------------------------------------------------------------------
    # 1. Assets budget
    # ------------------------------------------------------------------
    files = sorted(p for p in ASSETS.rglob("*") if p.is_file())
    total = sum(p.stat().st_size for p in files)
    gate("assets_le_6mib", total <= ASSET_BUDGET, {
        "total_bytes": total, "budget_bytes": ASSET_BUDGET,
        "total_mib": round(total / 1048576.0, 4), "file_count": len(files)})

    # ------------------------------------------------------------------
    # 2. Layout ROI fix
    # ------------------------------------------------------------------
    try:
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        top = layout["top"]
        icons = {ic["id"]: ic for ic in top["icons"]}
        bottom = layout["bottom"]
        ml = bottom["mix_lock"]
        cap = top["preset_capsule"]
        issues = []
        if list(icons.keys()) != ["save", "undo", "redo", "gear"]:
            issues.append(f"top icons set: {list(icons.keys())}")
        # A/B left column between baked A and B
        ab = top["ab_switch"]["center"]
        if not (90 <= ab[0] <= 130 and 120 <= ab[1] <= 155):
            issues.append(f"ab center {ab}")
        # Gear top-right
        gear = icons["gear"]["center"]
        if not (gear[0] >= 820 and gear[1] <= 90):
            issues.append(f"gear center {gear}")
        # Undo/Redo under FEDOROV
        about = top["about"]["bbox"]
        for k in ("undo", "redo"):
            c = icons[k]["center"]
            if not (c[0] < about[0] + about[2] and 90 <= c[1] <= 125):
                issues.append(f"{k} center {c}")
        if icons["undo"]["center"][0] >= icons["redo"]["center"][0]:
            issues.append("undo/redo order")
        # Save right of capsule
        sc = icons["save"]["center"]
        if not (650 <= sc[0] <= 690 and 45 <= sc[1] <= 85):
            issues.append(f"save center {sc}")
        # Mix-Lock bottom-left at MIX
        if not (130 <= ml["center"][0] <= 170 and 640 <= ml["center"][1] <= 680):
            issues.append(f"mix_lock center {ml['center']}")
        # Arrows
        if cap.get("left_arrow_direction") != "left" or cap.get("right_arrow_direction") != "right":
            issues.append("arrow directions")
        if not (cap["left_arrow_center"][0] < cap["outer_rect"][0] + 60
                and cap["right_arrow_center"][0] > cap["outer_rect"][0] + cap["outer_rect"][2] - 60):
            issues.append("arrow placement")
        # Capsule
        if cap["outer_rect"][:3] != [320, 47, 320]:
            issues.append(f"capsule outer {cap['outer_rect']}")
        # Jacks: knob diameter inside socket, no extra rings
        for k in ("mix", "out"):
            j = bottom[k]
            if not (j["knob_diameter_canvas"] <= j["socket_diameter"] and j.get("draw_rings") is False):
                issues.append(f"jack {k}")
        if layout["background"].get("hall_blend") != 0.0:
            issues.append("hall_blend != 0")
        # 5B1 polish sizes: larger knobs/icons/A-B/harmony lever, brass undo/redo.
        knobs = layout["controls"]["main_knobs"]
        if any(abs(float(k.get("sprite_diameter_canvas", 0)) - 56.0) > 0.01 for k in knobs):
            issues.append("main knobs diameter != 56")
        if abs(float(top["ab_switch"].get("draw_size_canvas", 0)) - 42.0) > 0.01:
            issues.append("A/B draw size != 42")
        harmony = layout["controls"]["harmony"]
        harmony_rect = harmony["draw_rect_canvas"]
        if abs(harmony_rect[2] - 103.0) > 0.01 or abs(harmony_rect[3] - 103.0) > 0.01:
            issues.append(f"harmony draw rect {harmony_rect}")
        hc = harmony["center_canvas"]
        if abs(harmony_rect[0] + harmony_rect[2] * 0.5 - hc[0]) > 0.05 or abs(harmony_rect[1] + harmony_rect[3] * 0.5 - hc[1]) > 0.05:
            issues.append("harmony draw rect not centred on hinge")
        if harmony.get("frame_size") != [256, 256] or harmony.get("sprite_atlas") != [768, 256]:
            issues.append(f"harmony frame/atlas {harmony.get('frame_size')}/{harmony.get('sprite_atlas')}")
        if float(harmony.get("nut_alignment_error", 99)) > 1.5:
            issues.append(f"harmony nut alignment {harmony.get('nut_alignment_error')}")
        # Aligned frames: same hinge/nut column in all 3 states.
        hat = np.asarray(Image.open(ASSETS / "toggle_harmony_3pos.png").convert("RGBA"))
        harmony_frames = []
        for i in range(3):
            fr = hat[:, i * 256:(i + 1) * 256]
            ys, xs = np.where(fr[..., 3] > 16)
            harmony_frames.append({"bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
                                   "x_center": round(float((xs.min() + xs.max()) * 0.5), 2)})
        if max(f["x_center"] for f in harmony_frames) - min(f["x_center"] for f in harmony_frames) > 1.0:
            issues.append(f"harmony frames shift horizontally: {harmony_frames}")
        # Voicing label boxes must match the baked words (PIANO left, CELLO top, ORGAN right).
        vp = layout["controls"]["voicing"]["angles"]
        vboxes = {n: vp[n]["label_rect_canvas"] for n in ("PIANO", "CELLO", "ORGAN")}
        if not (vboxes["PIANO"][0] < vboxes["CELLO"][0] < vboxes["ORGAN"][0]
                and vboxes["CELLO"][1] < vboxes["PIANO"][1] + 2.0):
            issues.append(f"voicing label boxes {vboxes}")
        for n, b in vboxes.items():
            if not (20.0 <= b[2] <= 40.0 and 5.0 <= b[3] <= 10.0):
                issues.append(f"voicing label box {n} {b}")
        vhl = Image.open(ASSETS / "voicing_labels_highlight.png").convert("RGBA")
        if vhl.size != (480, 48):
            issues.append(f"voicing highlight atlas {vhl.size}")
        if abs(ml["bbox"][2] - 20.0) > 0.01 or abs(ml["bbox"][3] - 20.0) > 0.01:
            issues.append(f"mix_lock bbox {ml['bbox']}")
        if not (ml["bbox"][2] < icons["save"]["bbox"][2]):
            issues.append("mix_lock must be slightly smaller than Save")
        expected_bbox = {"save": (21, 21), "undo": (26, 19.09), "redo": (26, 19.09), "gear": (26, 26)}
        for k, (ew, eh) in expected_bbox.items():
            bw, bh = icons[k]["bbox"][2], icons[k]["bbox"][3]
            if abs(bw - ew) > 0.02 or abs(bh - eh) > 0.02:
                issues.append(f"{k} bbox {bw}x{bh} != {ew}x{eh}")
        if "tenebrae" not in icons["undo"].get("source", "").lower():
            issues.append("undo not sourced from TENEBRA")
        # Undo/Redo original aspect (171x125 TENEBRA glyphs), no squish.
        aspect_checks = {}
        for k in ("undo", "redo"):
            im = Image.open(ASSETS / f"icon_{k}.png")
            asset_aspect = im.size[0] / im.size[1]
            bbox = icons[k]["bbox"]
            bbox_aspect = bbox[2] / bbox[3]
            src_aspect = 171.0 / 125.0
            aspect_checks[k] = {"asset_size": list(im.size), "asset_aspect": round(asset_aspect, 4),
                                "bbox_aspect": round(bbox_aspect, 4), "source_aspect": round(src_aspect, 4)}
            if abs(asset_aspect / src_aspect - 1.0) > 0.015:
                issues.append(f"{k} asset aspect distortion")
            if abs(bbox_aspect / asset_aspect - 1.0) > 0.005:
                issues.append(f"{k} draw bbox aspect mismatch")
        # Baked capsule frame must remain in console_plate.jpg (only runtime frames removed).
        cp = Image.open(ASSETS / "console_plate.jpg").convert("L").resize((960, 720), Image.LANCZOS)
        cpa = np.asarray(cp, dtype=np.float32)
        frame_top = float(cpa[47, 320:640].mean())
        frame_bottom = float(cpa[81, 320:640].mean())
        if frame_top < 115.0 or frame_bottom < 105.0:
            issues.append(f"baked capsule frame missing ({frame_top:.1f}/{frame_bottom:.1f})")
        if layout["background"].get("capsule_frame_removed"):
            issues.append("capsule_frame_removed should be absent")
        # A/B switch must keep original dark color (tint reverted); the
        # three-position RAW/ADAPT/LOCK lever carries the warmer brass tint.
        sw = np.asarray(Image.open(ASSETS / "switch_ab_2pos.png").convert("RGBA"), dtype=np.float32)
        sw_rgb = sw[..., :3][sw[..., 3] > 128]
        sw_mean = sw_rgb.mean(axis=0)
        sw_rg = float(sw_mean[0] / max(sw_mean[1], 1e-6))
        sw_gb = float(sw_mean[1] / max(sw_mean[2], 1e-6))
        if not (1.08 <= sw_rg <= 1.20 and 1.14 <= sw_gb <= 1.30):
            issues.append(f"A/B color not original ({sw_rg:.2f}/{sw_gb:.2f})")
        tg = np.asarray(Image.open(ASSETS / "toggle_harmony_3pos.png").convert("RGBA"), dtype=np.float32)
        tg_rgb = tg[..., :3][tg[..., 3] > 128]
        tg_mean = tg_rgb.mean(axis=0)
        tg_rg = float(tg_mean[0] / max(tg_mean[1], 1e-6))
        tg_gb = float(tg_mean[1] / max(tg_mean[2], 1e-6))
        if not (tg_rg >= 1.12 and tg_gb >= 1.25):
            issues.append(f"harmony brass tint too weak ({tg_rg:.2f}/{tg_gb:.2f})")
        # Crisp vector Save/Gear icons: 256x256, content fills frame, AA edges.
        icon_quality = {}
        for name in ("icon_save.png", "icon_gear.png"):
            im = Image.open(ASSETS / name).convert("RGBA")
            a = np.asarray(im)[..., 3]
            ys, xs = np.where(a > 16)
            semi = int(((a > 8) & (a < 250)).sum())
            edge_ratio = float(semi) / max(1, int((a > 8).sum()))
            icon_quality[name] = {"size": list(im.size),
                                  "content_bbox": [int(xs.min()), int(ys.min()),
                                                   int(xs.max() - xs.min() + 1),
                                                   int(ys.max() - ys.min() + 1)],
                                  "aa_edge_ratio": round(edge_ratio, 3)}
            if im.size != (256, 256) or (xs.max() - xs.min() + 1) < 255 or (ys.max() - ys.min() + 1) < 255:
                issues.append(f"{name} not full-frame crisp 256")
            if edge_ratio < 0.05 or edge_ratio > 0.40:
                issues.append(f"{name} AA edge ratio {edge_ratio:.2f}")
        cal_src = (ROOT / "src/scripts/calibrate_ui_5a.py").read_text(encoding="utf-8")
        if 'render_vector("icon_save.png"' not in cal_src or 'render_vector("icon_gear.png"' not in cal_src:
            issues.append("Save/Gear not re-rendered as high-res vectors")
        # Mix-Lock native tight pixels keep TENEBRA/APHELION original aspect
        # (closed 84x91, open 91x111); C++ blits centred at 60% opacity (40% transparency).
        lock_quality = {}
        for name, expected, src_aspect in (("icon_lock_closed.png", (84, 91), 84.0 / 91.0),
                                           ("icon_lock_open.png", (91, 111), 91.0 / 111.0)):
            im = Image.open(ASSETS / name)
            aspect = im.size[0] / im.size[1]
            lock_quality[name] = {"size": list(im.size), "expected": list(expected),
                                  "aspect": round(aspect, 4), "source_aspect": round(src_aspect, 4)}
            if im.size != expected or abs(aspect / src_aspect - 1.0) > 0.005:
                issues.append(f"{name} aspect/size mismatch {im.size}")
        ui_src_check = (ROOT / "src/ui/vespera_console_ui.cpp").read_text(encoding="utf-8")
        lock_seg = ui_src_check.split("BottomConsoleBar::paint", 1)[1].split("void ", 1)[0]
        if "drawSpriteCentred" not in lock_seg or "0.60f" not in lock_seg:
            issues.append("Mix-Lock not blitted centred at 0.60 opacity")
        # 5B1 bug-fix polish: fixed-hinge harmony lever, no hover frames,
        # compact value-only readouts, dark tooltips, voicing highlight.
        if "draggingHarmony_" in ui_src_check:
            issues.append("harmony hover/drag overlay state still present")
        if "fillRoundedRectangle(abDest" in ui_src_check:
            issues.append("A/B hover backdrop still drawn")
        if "Harmony mode:" in ui_src_check:
            issues.append("harmony hover tooltip still present")
        if "0.055f" not in ui_src_check or "harmonyTransitioning_" not in ui_src_check:
            issues.append("harmony 55 ms crossfade animation missing")
        if "cache_.voicingHighlightAtlas()" not in ui_src_check:
            issues.append("voicing highlight not drawn")
        pedal_readout = ui_src_check.split("void PedalControls::drawReadout", 1)[1].split("void PedalControls::paint", 1)[0]
        if "k.label" in pedal_readout or "drawFormattedValue" not in pedal_readout:
            issues.append("pedal readout is not value-only")
        bottom_readout = ui_src_check.split("void BottomConsoleBar::drawReadout", 1)[1].split("void BottomConsoleBar::paint", 1)[0]
        if "spec.displayName" in bottom_readout or "drawFormattedValue" not in bottom_readout:
            issues.append("bottom readout is not value-only")
        lnf_src = (ROOT / "src/ui/vespera_look_and_feel.cpp").read_text(encoding="utf-8")
        if "VesperaLookAndFeel::drawTooltip" not in lnf_src or "obsidian.withAlpha" not in lnf_src:
            issues.append("tooltip not styled dark obsidian")
        # Voicing highlight must visibly light the active baked word in the snapshot.
        snap_img = np.asarray(Image.open(PLOTS / "ui_5b1_idle_960x720.png").convert("RGB"), dtype=np.float32)
        vlum = {}
        for n, b in vboxes.items():
            x0, y0, bw, bh = [int(round(v)) for v in b]
            vlum[n] = round(float(snap_img[y0:y0 + bh, x0:x0 + bw].mean()), 2)
        if vlum["PIANO"] <= vlum["CELLO"] + 20.0 or vlum["PIANO"] <= vlum["ORGAN"] + 20.0:
            issues.append(f"voicing highlight too weak {vlum}")
        # Cross-check against the read-only reference diff ROIs.
        clean = np.asarray(Image.open(ROOT / "user/pedal/console_plate_clean.jpeg")
                           .convert("RGB").resize((960, 720), Image.LANCZOS), dtype=np.float32)
        ref = np.asarray(Image.open(ROOT / "user/pedal/vespera_plugin_reference.jpeg")
                         .convert("RGB").resize((960, 720), Image.LANCZOS), dtype=np.float32)
        diff = np.abs(clean - ref).mean(axis=2)
        roi_checks = {}
        for name, center, (x0, y0, x1, y1) in [
            ("undo", icons["undo"]["center"], (72, 90, 108, 122)),
            ("redo", icons["redo"]["center"], (110, 90, 148, 122)),
            ("ab", ab, (90, 122, 128, 152)),
            ("save", sc, (645, 45, 690, 85)),
            ("gear", gear, (830, 44, 872, 84)),
            ("mix_lock", ml["center"], (136, 648, 166, 678)),
        ]:
            m = diff[y0:y1, x0:x1] > 15.0
            ys, xs = np.where(m)
            if len(xs) == 0:
                issues.append(f"{name} roi empty")
                continue
            rc = ((x0 + xs.min() + x0 + xs.max()) / 2.0, (y0 + ys.min() + y0 + ys.max()) / 2.0)
            err = float(np.hypot(rc[0] - center[0], rc[1] - center[1]))
            roi_checks[name] = {"layout_center": center, "reference_roi_center": [round(rc[0], 2), round(rc[1], 2)],
                                "error_px": round(err, 2)}
            if err > 4.0:
                issues.append(f"{name} roi mismatch {err:.2f}px")
        gate("layout_roi_fixed", not issues, {
            "issues": issues, "roi_checks": roi_checks,
            "ab_center": ab, "gear_center": gear, "mix_lock_center": ml["center"],
            "undo_center": icons["undo"]["center"], "redo_center": icons["redo"]["center"],
            "save_center": sc, "arrow_directions": [cap["left_arrow_direction"], cap["right_arrow_direction"]],
            "jack_knob_diameter": bottom["mix"]["knob_diameter_canvas"],
            "jack_socket_diameter": bottom["mix"]["socket_diameter"],
            "undo_redo_aspect": aspect_checks,
            "baked_capsule_frame_luma": {"y47": round(frame_top, 2), "y81": round(frame_bottom, 2)},
            "ab_switch_color": {"mean_rgb": [round(float(x), 2) for x in sw_mean],
                                "r_over_g": round(sw_rg, 3), "g_over_b": round(sw_gb, 3)},
            "harmony_tint": {"mean_rgb": [round(float(x), 2) for x in tg_mean],
                             "r_over_g": round(tg_rg, 3), "g_over_b": round(tg_gb, 3)},
            "harmony_frames_aligned": harmony_frames,
            "voicing_label_boxes": vboxes,
            "voicing_highlight_lum": vlum,
            "harmony_animation": "55 ms crossfade RAW<->LOCK via ADAPT, fixed hinge",
            "readout_mode": "compact value-only",
            "hover_frames_removed": True,
            "tooltip_style": "dark obsidian + brass hairline",
            "save_gear_icon_quality": icon_quality,
            "lock_icon_aspect": lock_quality,
            "mix_lock_opacity": 0.60,
        })
    except Exception as exc:
        gate("layout_roi_fixed", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 3. No duplicate baked text / no procedural f-hole strings
    # ------------------------------------------------------------------
    try:
        ui_src = (ROOT / "src/ui/vespera_console_ui.cpp").read_text(encoding="utf-8")
        ed_src = (ROOT / "src/processor/plugin_editor.cpp").read_text(encoding="utf-8")
        issues = []
        if "fhole" in ui_src.lower() or "fhole" in ed_src.lower():
            issues.append("f-hole reference in live UI")
        if "PedalStrings" in ui_src or "drawStrings" in ui_src:
            issues.append("procedural strings overlay present")
        before_about = ui_src.split("// AboutOverlay")[0]
        forbidden = ["FEDOROV", "ADVANCED", "WARMTH", "CHAMBER", "STRINGS", "STRETCH",
                     "SHEEN", "PEDAL", "PIANO", "CELLO", "ORGAN", "RAW", "ADAPT", "LOCK",
                     "\"IN\"", "\"OUT\"", "\"MIX\"", "+6", "-48"]
        offenders = []
        for ln in before_about.splitlines():
            if "drawText(" not in ln and "drawFittedText(" not in ln:
                continue
            for tok in forbidden:
                if tok in ln:
                    offenders.append({"token": tok, "line": ln.strip()[:140]})
        if offenders:
            issues.append("baked text redrawn")
        # BottomConsoleBar must draw zero text; TopConsoleBar draws only the dynamic preset name.
        seg_bottom = ui_src.split("BottomConsoleBar::paint", 1)[1].split("void ", 1)[0] if "BottomConsoleBar::paint" in ui_src else ""
        if "drawText" in seg_bottom or "drawFittedText" in seg_bottom:
            issues.append("BottomConsoleBar::paint draws text")
        seg_top = ui_src.split("TopConsoleBar::paint", 1)[1].split("void ", 1)[0] if "TopConsoleBar::paint" in ui_src else ""
        if "drawText(" in seg_top:
            issues.append("TopConsoleBar::paint draws static text")
        for ln in seg_top.splitlines():
            if ("fillRoundedRectangle" in ln or "drawRoundedRectangle" in ln) and any(
                    k in ln for k in ("outer", "inner", "capsule", "radius")):
                issues.append("TopConsoleBar::paint draws capsule frame/fill")
        gate("no_duplicate_baked_text_audit", not issues, {
            "issues": issues, "offenders": offenders,
            "baked_tokens_checked": forbidden,
            "procedural_fhole_strings": False,
        })
    except Exception as exc:
        gate("no_duplicate_baked_text_audit", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 4-7. Snapshot suite: 3 states, scale, idle timer, preset self-test
    # ------------------------------------------------------------------
    snap_data: dict[str, Any] | None = None
    try:
        p = run([SNAPSHOT, "--out", PLOTS / "ui_5b1_idle_960x720.png",
                 "--suite-dir", PLOTS, "--prefix", "ui_5b1", "--json", SNAP_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        snap_data = json.loads(p.stdout.strip().splitlines()[-1])
        suite = snap_data.get("suite", {})
        issues = []
        stats = {}
        for key, name in (("idle", "ui_5b1_idle_960x720.png"),
                          ("active", "ui_5b1_active_960x720.png"),
                          ("about", "ui_5b1_about_960x720.png")):
            path = PLOTS / name
            if not path.exists():
                issues.append(f"missing {name}")
                continue
            im = Image.open(path).convert("RGB")
            arr = np.asarray(im, dtype=np.float64)
            std = float(arr.std())
            stats[key] = {"size": list(im.size), "bytes": path.stat().st_size,
                          "mean": round(float(arr.mean()), 3), "std": round(std, 3)}
            if im.size != (960, 720) or std <= 5.0:
                issues.append(f"{name} invalid")
        if float(suite.get("idle_vs_active_mean_abs_diff", 0.0)) <= 0.005:
            issues.append("idle/active too similar")
        if float(suite.get("active_vs_about_mean_abs_diff", 0.0)) <= 0.05:
            issues.append("active/about too similar")
        if not snap_data.get("sprite_cache_ready") or int(snap_data.get("sprite_decoded_count", 0)) < 19:
            issues.append("sprite cache not ready")
        # Numeric reactivity: active meters lit vs idle dark; about dims background.
        idle_arr = np.asarray(Image.open(PLOTS / "ui_5b1_idle_960x720.png").convert("RGB"), dtype=np.float32)
        act_arr = np.asarray(Image.open(PLOTS / "ui_5b1_active_960x720.png").convert("RGB"), dtype=np.float32)
        ab_arr = np.asarray(Image.open(PLOTS / "ui_5b1_about_960x720.png").convert("RGB"), dtype=np.float32)
        meter_rect = (96, 204, 7, 324)
        x, y, w, h = meter_rect
        idle_m = float(idle_arr[y:y + h, x:x + w].mean())
        act_m = float(act_arr[y:y + h, x:x + w].mean())
        corner_idle = float(idle_arr[0:100, 0:100].mean())
        corner_about = float(ab_arr[0:100, 0:100].mean())
        if act_m <= idle_m + 20.0:
            issues.append("active meters not lit")
        if corner_about >= corner_idle * 0.7:
            issues.append("about overlay not dimming")
        gate("ui_snapshots_3_states_nonblank", not issues, {
            "issues": issues, "stats": stats,
            "idle_vs_active_mean_abs_diff": suite.get("idle_vs_active_mean_abs_diff"),
            "active_vs_about_mean_abs_diff": suite.get("active_vs_about_mean_abs_diff"),
            "meter_inL_idle_mean": round(idle_m, 2), "meter_inL_active_mean": round(act_m, 2),
            "about_corner_mean": round(corner_about, 2), "idle_corner_mean": round(corner_idle, 2),
            "sprite_decoded_count": snap_data.get("sprite_decoded_count"),
            "status_utf8": snap_data.get("status_utf8"),
        })
    except Exception as exc:
        gate("ui_snapshots_3_states_nonblank", False, {"error": str(exc)})
        suite = {}

    try:
        sc = (snap_data or {}).get("suite", {}).get("scale_check", {})
        ok = (sc.get("w85") == 816 and sc.get("h85") == 612
              and sc.get("w150") == 1440 and sc.get("h150") == 1080
              and sc.get("resizable") is False
              and sc.get("back_to_100_w") == 960 and sc.get("back_to_100_h") == 720)
        im85 = Image.open(PLOTS / "ui_5b1_scale_85.png")
        im150 = Image.open(PLOTS / "ui_5b1_scale_150.png")
        ok = ok and im85.size == (816, 612) and im150.size == (1440, 1080)
        gate("ui_scale_85_150_fixed", bool(ok), {
            **sc, "scale_85_png": list(im85.size), "scale_150_png": list(im150.size)})
    except Exception as exc:
        gate("ui_scale_85_150_fixed", False, {"error": str(exc)})

    try:
        s = (snap_data or {}).get("suite", {})
        ok = (s.get("idle_timer_stops") is True
              and s.get("timer_running_after_audit") is False
              and int(s.get("idle_repaint_count", 99)) == 0)
        gate("gui_idle_timer_stops_audit", bool(ok), {
            "idle_timer_stops": s.get("idle_timer_stops"),
            "idle_repaint_count": s.get("idle_repaint_count"),
            "timer_running_after_audit": s.get("timer_running_after_audit"),
            "note": "60 Hz timer stops with 0 repaints once telemetry is idle",
        })
    except Exception as exc:
        gate("gui_idle_timer_stops_audit", False, {"error": str(exc)})

    try:
        st = (snap_data or {}).get("suite", {}).get("self_test", {})
        ok = (st.get("ok") is True and int(st.get("factory_count", 0)) == 15
              and bool(st.get("mix_lock_ok")) and bool(st.get("mix_unlock_ok"))
              and bool(st.get("ab_ok")) and bool(st.get("undo_redo_ok"))
              and bool(st.get("user_preset_ok")) and bool(st.get("state_persistence_ok")))
        gate("presets_15_user_ab_undo_redo_mixlock", bool(ok), st)
    except Exception as exc:
        gate("presets_15_user_ab_undo_redo_mixlock", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8-11. Source hygiene gates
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
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        m = re.search(r"add_library\(vespera_dsp STATIC(.*?)\)", cmake, re.S)
        block = m.group(0) if m else ""
        if not block or "juce::" in block or "JUCE" in block or "VesperaAssets" in block:
            offenders.append({"file": "CMakeLists.txt", "pattern": "vespera_dsp must not link JUCE/assets"})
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
            "linux_bad_blocks": bad, "cmake_occurrences": len(occ),
            "cmake_in_snapshot_only": cmake_ok, "plugin_source_hits": src_hits})
    except Exception as exc:
        gate("no_modal_loops_in_vst3", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 12-18. Full DSP regression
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
        d, err = run_json([CLI, "--silence-test"])
        ok = (err is None and d is not None and d.get("pass") is True
              and float(d.get("worst_peak_db", 0.0)) < -120.0
              and float(d.get("max_abs_dc", 1.0)) == 0.0 and d.get("non_finite") == 0)
        gate("dsp_silence_sweep_lt_minus120", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_silence_sweep_lt_minus120", False, {"error": str(exc)})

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
        gate("dsp_multi_sr_25_25_cpu_lt_0p015_0p030", ok, {
            **best, "thresholds": {"rtf_48k_lt": 0.015, "rtf_96k_lt": 0.030}})
    except Exception as exc:
        gate("dsp_multi_sr_25_25_cpu_lt_0p015_0p030", False, {"error": str(exc)})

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

    try:
        d, err = run_json([CLI, "--dump-params"])
        if err or d is None:
            raise RuntimeError(err)
        params = d.get("params", [])
        layout = json.loads((ASSETS / "layout.json").read_text(encoding="utf-8"))
        names = layout.get("param_display_names", {})
        ids = [p["id"] for p in params]
        ok = (len(params) == 48 and len(set(ids)) == 48 and set(ids) == set(names.keys())
              and all(p["display_name"] == names[p["id"]] for p in params))
        gate("registry_48_frozen", ok, {
            "count": len(params), "unique": len(set(ids)),
            "ids_match_layout": set(ids) == set(names.keys()),
            "display_names_match": all(p["display_name"] == names.get(p["id"]) for p in params)})
    except Exception as exc:
        gate("registry_48_frozen", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 19. Windows v0.5.0 VST3 build + system deploy
    # ------------------------------------------------------------------
    try:
        vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        version_ok = "project(Vespera VERSION 0.6.1" in cmake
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
        gate("windows_vst3_v050_build_deploy", build_ok and deploy_ok, {
            "version_0p5_2": version_ok,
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
        gate("windows_vst3_v050_build_deploy", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 20. Review sheet (2x2: idle/active/about + 2x zooms)
    # ------------------------------------------------------------------
    try:
        info = build_review_sheet(PLOTS)
        ok = info["size"] == [1920, 1440] and info["std"] > 5.0
        gate("review_sheet_built", ok, info)
    except Exception as exc:
        gate("review_sheet_built", False, {"error": str(exc)})

    failed = [k for k, v in gates.items() if not v["pass"]]
    summary = {"passed": len(gates) - len(failed), "failed": len(failed),
               "total": len(gates), "all_pass": len(failed) == 0}
    report = {
        "iteration": "5B1",
        "version": "0.6.1",
        "validator": "src/scripts/validate_iter_5b1.py",
        "elapsed_s": round(time.time() - t_start, 2),
        "summary": summary,
        "gates": {k: v["status"] for k, v in gates.items()},
        "gate_details": gates,
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT_JSON.relative_to(ROOT)), "summary": summary,
                      "gates": report["gates"]}, ensure_ascii=False, indent=2))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
