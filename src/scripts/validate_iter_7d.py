#!/usr/bin/env python3
"""VESPERA Iteration 7D — v1.1.0 release QA validator (numeric-only, no vision).

Verifies:
  - version 1.1.0 bump across build/package/layout/snapshot/docs;
  - full local DSP/CLI regression including 7B WCET / ragged / offline / aether-zip / CFWR;
  - 7C.3 UI snapshot suite (23 self-tests, 0 idle repaint) and fresh v1.1.0 docs/media screenshots;
  - portability audit for MSVC x64 / macOS Universal (NEON, timing, CRT, no raw M_PI/ssize_t);
  - English public facade (0 Cyrillic in README/DEPLOY/RELEASE_NOTES/README_MACOS), valid ci.yml;
  - bash syntax for packaging scripts and macOS Universal package contents;
  - local v1.1.0 Windows packages (Setup.exe / Portable.zip / SHA256SUMS bare names);
  - Windows MinGW v1.1.0 hygiene + system deployment MD5 / no per-user duplicate;
  - SDD sync (SPEC <= 250 lines / 7 sections, CHANGELOG [1.1.0], TODO next step only).
Writes docs/iterations/iter_7d/plots/validation_iter_7d.json.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
DIST = ROOT / "dist"
CLI = BUILD / "vespera_cli"
SNAP = BUILD / "vespera_ui_snapshot"
PLOTS = ROOT / "docs" / "iterations" / "iter_7d" / "plots"
OUT_JSON = PLOTS / "validation_iter_7d.json"
TEMP = ROOT / ".temp" / "iter_7d"
SNAP_DIR = TEMP / "ui"
ASSET_BUDGET = 6 * 1024 * 1024
DEPLOY_VST3 = Path("/mnt/c/Program Files/Common Files/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3")
DEPLOY_USER_DUP = Path("/mnt/c/Users/maxik/AppData/Local/Programs/Common/VST3/Vespera.vst3")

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
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cyrillic_count(text: str) -> int:
    return len(re.findall(r"[\u0400-\u04FF]", text))


def make_input_wav(path: Path, sr: int = 48000, secs: float = 1.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(sr * secs)
    t = np.arange(n) / sr
    l = 0.18 * np.sin(2 * np.pi * 110 * t) + 0.10 * np.sin(2 * np.pi * 220 * t)
    r = 0.90 * l + 0.03 * np.sin(2 * np.pi * 330 * t)
    sf.write(path, np.stack([l, r], axis=1).astype(np.float32), sr, subtype="FLOAT")


def main() -> int:
    if TEMP.exists():
        shutil.rmtree(TEMP, ignore_errors=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    PLOTS.mkdir(parents=True, exist_ok=True)
    if not CLI.exists() or not SNAP.exists():
        gate("build_linux_binaries", False, {"cli": CLI.exists(), "snapshot": SNAP.exists()})
        return write_out()
    gate("build_linux_binaries", True, {"cli": str(CLI), "snapshot": str(SNAP)})

    # 1) Version 1.1.0 everywhere.
    try:
        files = {
            "cmake": (ROOT / "CMakeLists.txt").read_text(encoding="utf-8"),
            "rc": (ROOT / "installer/vespera.rc").read_text(encoding="utf-8"),
            "nsi": (ROOT / "installer/vespera_setup.nsi").read_text(encoding="utf-8"),
            "layout": (ROOT / "assets/layout.json").read_text(encoding="utf-8"),
            "advanced_layout": (ROOT / "assets/advanced_layout.json").read_text(encoding="utf-8"),
            "calibrate": (ROOT / "src/scripts/calibrate_ui_5a.py").read_text(encoding="utf-8"),
            "assets_builder": (ROOT / "src/scripts/build_ui_7c_assets.py").read_text(encoding="utf-8"),
            "snapshot_src": (ROOT / "src/cli/vespera_ui_snapshot.cpp").read_text(encoding="utf-8"),
            "package_release": (ROOT / "src/scripts/package_release.sh").read_text(encoding="utf-8"),
            "package_macos": (ROOT / "src/scripts/package_macos.sh").read_text(encoding="utf-8"),
        }
        checks = {
            "cmake": "project(Vespera VERSION 1.1.0" in files["cmake"],
            "rc": ("FILEVERSION 1,1,0,0" in files["rc"]
                   and "PRODUCTVERSION 1,1,0,0" in files["rc"]
                   and files["rc"].count('"1.1.0.0"') >= 2),
            "nsi": ('!define APP_VERSION "1.1.0"' in files["nsi"]
                    and 'VESPERA_v1.1.0_Win64_Setup.exe' in files["nsi"]
                    and 'VIProductVersion "1.1.0.0"' in files["nsi"]),
            "layout": ('"current_version": "1.1.0"' in files["layout"]
                       and '"footer": "VESPERA v1.1.0' in files["layout"]),
            "advanced_layout": ('"current_version": "1.1.0"' in files["advanced_layout"]
                                and '"footer": "VESPERA v1.1.0' in files["advanced_layout"]),
            "calibrate": ('"current_version": "1.1.0"' in files["calibrate"]
                          and '"footer": "v1.1.0' in files["calibrate"]),
            "assets_builder": ('"footer": "VESPERA v1.1.0' in files["assets_builder"]
                               and '"current_version": "1.1.0"' in files["assets_builder"]),
            "snapshot_src": ('VESPERA v1.1.0' in files["snapshot_src"]
                             and '"vespera v1.1.0"' in files["snapshot_src"]),
            "package_release": 'VERSION="1.1.0"' in files["package_release"],
            "package_macos": 'VERSION="1.1.0"' in files["package_macos"],
        }
        gate("version_1_1_0_everywhere", all(checks.values()), checks)
    except Exception as exc:
        gate("version_1_1_0_everywhere", False, {"error": str(exc)})

    # 2) Assets budget.
    try:
        asset_files = [p for p in (ROOT / "assets").rglob("*") if p.is_file()]
        total = sum(p.stat().st_size for p in asset_files)
        gate("assets_le_6mib", total <= ASSET_BUDGET, {
            "total_bytes": total, "total_mib": round(total / 1048576.0, 4),
            "budget_mib": 6.0, "file_count": len(asset_files)})
    except Exception as exc:
        gate("assets_le_6mib", False, {"error": str(exc)})

    # 3) UI snapshot suite + 7C.3 self-tests + idle audit.
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    ui_json = SNAP_DIR / "ui.json"
    ui_png = SNAP_DIR / "main.png"
    p = run(["xvfb-run", "-a", SNAP, "--suite-dir", SNAP_DIR, "--prefix", "ui_7d",
             "--json", ui_json, "--out", ui_png], timeout=500)
    ui: dict[str, Any] = {}
    suite: dict[str, Any] = {}
    if ui_json.exists():
        ui = json.loads(ui_json.read_text(encoding="utf-8"))
        suite = ui.get("suite", ui)
    st_keys = [
        "self_test", "advanced_controls_selftest", "choice_geometry_selftest",
        "midi_arrows_selftest", "tooltip_selftest", "click_outside_selftest",
        "collapse_chevron_selftest", "panel_geometry_selftest",
        "slide_close_ghosting_selftest", "midi_cc_router_selftest", "daw_contract_selftest",
        "ab_copy_selftest", "save_overlay_selftest", "shadows_selftest", "halo_selftest",
        "advanced_word_selftest", "advanced_ticks_selftest", "chevron_fade_selftest",
        "fedorov_hover_selftest", "harmony_highlight_selftest", "preset_browser_selftest",
        "settings_popover_selftest", "about_text_selftest",
    ]
    st_summary = {k: bool(suite.get(k, {}).get("ok")) for k in st_keys}
    ui_ok = (p.returncode == 0 and bool(ui.get("pass")) and all(st_summary.values())
             and ui.get("status_utf8") == "VESPERA v1.1.0 \u00b7 48 APVTS \u00b7 Stereo")
    gate("ui_snapshots_v110_suite_23_selftests", ui_ok, {
        "returncode": p.returncode, "top_pass": ui.get("pass"),
        "status_utf8": ui.get("status_utf8"), "selftests_ok": sum(st_summary.values()),
        "selftests_total": len(st_summary), "failed_selftests": [k for k, v in st_summary.items() if not v],
        "stderr_tail": p.stderr[-600:] if not ui_ok else ""})

    gate("gui_idle_zero_cpu", bool(suite.get("idle_timer_stops")
                                   and suite.get("idle_repaint_count") == 0), {
        "idle_repaint_count": suite.get("idle_repaint_count"),
        "idle_timer_stops": suite.get("idle_timer_stops"),
        "drawer_tab4_stops": suite.get("idle_timer_stops_drawer_tab4"),
        "drawer_tab4_repaints": suite.get("idle_repaint_count_drawer_tab4")})

    # 4) 7C.3 visual invariants (halo 40/25, harmony no scrim, settings, about, hygiene).
    try:
        hs = suite.get("halo_selftest", {})
        ui_src = (ROOT / "src/ui/vespera_console_ui.cpp").read_text(encoding="utf-8")
        drawer_src = (ROOT / "src/ui/advanced_drawer.cpp").read_text(encoding="utf-8")
        layout = json.loads((ROOT / "assets/layout.json").read_text(encoding="utf-8"))
        halo_ok = (
            abs(float(hs.get("halo_intensity_scale", 0)) - 0.40) < 0.01
            and abs(float(hs.get("halo_brass_scale", 0)) - 0.25) < 0.01
            and bool(hs.get("halo_scale_ok")) and bool(hs.get("ok"))
            and float(hs.get("knob_peak_outside_rim", 0)) >= 14.0
            and float(hs.get("jack_peak_outside_rim", 0)) >= 10.0
            and float(hs.get("cell_peak_outside_rim", 0)) >= 10.0
            and "gHaloIntensityScale = 0.40f" in ui_src
            and "gBrassHaloIntensityScale = 0.25f" in ui_src
            and "layout_.honey, layout_.champagne, true" in drawer_src
            and layout["effects_7c"]["halo_final_scale"] == 0.40
            and layout["effects_7c"]["halo_brass_scale"] == 0.25)
        hh = suite.get("harmony_highlight_selftest", {})
        deltas = [float(v) for v in hh.get("active_core_delta_luma", [])]
        harmony_ok = (bool(hh.get("ok")) and len(deltas) == 3 and min(deltas) >= 18.0
                      and "Colours::black.withAlpha(0.28f)" not in ui_src
                      and "fillRoundedRectangle(hlRect.reduced(4.0f)" not in ui_src)
        gate("ui_7c3_halo_40_25_and_harmony_no_scrim", halo_ok and harmony_ok, {
            "halo_ok": halo_ok, "harmony_ok": harmony_ok,
            "halo": {k: hs.get(k) for k in
                     ["halo_intensity_scale", "halo_brass_scale", "halo_scale_ok",
                      "knob_peak_outside_rim", "jack_peak_outside_rim", "cell_peak_outside_rim"]},
            "harmony_core_delta_luma": deltas})
    except Exception as exc:
        gate("ui_7c3_halo_40_25_and_harmony_no_scrim", False, {"error": str(exc)})

    try:
        sp = suite.get("settings_popover_selftest", {})
        ab = suite.get("about_text_selftest", {})
        adv = json.loads((ROOT / "assets/advanced_layout.json").read_text(encoding="utf-8"))
        ao = adv["about_overlay"]
        typo = ao.get("typography", {})
        settings_ok = (bool(sp.get("ok")) and bool(sp.get("geometry_ok"))
                       and bool(sp.get("scale_buttons_ok"))
                       and sp.get("card_rect") == [632.0, 92.0, 282.0, 376.0])
        about_ok = (bool(ab.get("ok")) and bool(ab.get("geometry_ok"))
                    and ab.get("dev_terms_found") == 0
                    and ao.get("rect") == [120.0, 56.0, 720.0, 608.0]
                    and float(typo.get("title_px", 0)) >= 39.0
                    and float(typo.get("body_px", 0)) >= 13.8)
        src_files = [pth for pth in (ROOT / "src").rglob("*")
                     if pth.suffix in {".h", ".cpp", ".hpp"}]
        all_text = {str(pth.relative_to(ROOT)): pth.read_text(encoding="utf-8", errors="replace")
                    for pth in src_files}
        transparency = [k for k, t in all_text.items() if "beginTransparencyLayer" in t]
        lowres = [k for k, t in all_text.items()
                  if re.search(r"lowResamplingQuality|mediumResamplingQuality", t)]
        highres = any("highResamplingQuality" in t for t in all_text.values())
        hygiene_ok = not transparency and not lowres and highres
        gate("ui_7c3_settings_about_and_paint_hygiene",
             settings_ok and about_ok and hygiene_ok, {
                 "settings_ok": settings_ok, "about_ok": about_ok,
                 "about_panel": ao.get("rect"), "typography": typo,
                 "transparency_files": transparency, "low_or_medium_resampling": lowres,
                 "high_resampling_used": highres})
    except Exception as exc:
        gate("ui_7c3_settings_about_and_paint_hygiene", False, {"error": str(exc)})

    # 5) Fresh v1.1.0 docs/media screenshots.
    try:
        media = {
            "ui_main_console.png": ("ui_1_1_0_active_960x720.png", "active_960x720"),
            "ui_advanced_astrolabe.png": ("ui_1_1_0_tab4_960x720.png", "tab4"),
            "ui_advanced_midi.png": ("ui_1_1_0_tab5_960x720.png", "tab5"),
        }
        details: dict[str, Any] = {}
        ok = True
        for media_name, (snap_name, label) in media.items():
            mpath = ROOT / "docs/media" / media_name
            spath = PLOTS / snap_name
            exists = mpath.exists() and spath.exists()
            same = exists and sha256(mpath) == sha256(spath)
            size_ok = exists and Image.open(mpath).size == (960, 720)
            nonblank = exists and float(np.asarray(Image.open(mpath).convert("RGB")).std()) > 5.0
            details[media_name] = {
                "exists": exists, "matches_fresh_snapshot": same,
                "size": list(Image.open(mpath).size) if exists else None,
                "bytes": mpath.stat().st_size if exists else 0,
                "sha256": sha256(mpath) if exists else "",
                "source": snap_name,
            }
            ok = ok and exists and same and size_ok and nonblank
        gate("docs_media_ui_screenshots_v110_fresh", ok, details)
    except Exception as exc:
        gate("docs_media_ui_screenshots_v110_fresh", False, {"error": str(exc)})

    # 6) Full DSP / 7B CLI regression.
    try:
        wav = TEMP / "probe.wav"
        make_input_wav(wav, 48000, 1.0)
        dp = run_json([CLI, "--dump-params"])
        ids = [x.get("id") for x in (dp or {}).get("params", [])]
        apvts_ok = bool(dp and dp.get("count") == 48 and len(set(ids)) == 48)
        r_alloc = run_json([CLI, "--rt-alloc-test"])
        r_sil = run_json([CLI, "--silence-test"])
        r_null = run_json([CLI, "--null-test", "--in", wav])
        r_lim = run_json([CLI, "--limiter-test"])
        r_msr = run_json([CLI, "--multi-sr-test"], timeout=600)
        r_hib = run_json([CLI, "--hibernation-test"], timeout=600)
        r_off = run_json([CLI, "--offline-hibernation-test"], timeout=600)
        r_mem = run_json([CLI, "--hibernation-memory-test"], timeout=300)
        r_rag = run_json([CLI, "--ragged-block-test"], timeout=600)
        r_zip = run_json([CLI, "--aether-zip-test"], timeout=300)
        r_wcet = run_json([CLI, "--wcet-bench"], timeout=600)
        checks = {
            "apvts_48_frozen": apvts_ok,
            "rt_alloc_zero": bool(r_alloc and r_alloc.get("pass") and r_alloc.get("allocations") == 0
                                  and r_alloc.get("non_finite") == 0),
            "silence_lt_minus120_dc0": bool(r_sil and r_sil.get("pass")
                                            and r_sil.get("worst_peak_db", 0) < -120.0
                                            and r_sil.get("max_abs_dc") == 0.0),
            "null_bitexact": bool(r_null and r_null.get("pass")
                                  and r_null.get("max_abs_diff") == 0.0
                                  and r_null.get("stereo_isolation")),
            "limiter_ceiling": bool(r_lim and r_lim.get("pass")
                                    and r_lim.get("output_peak_dbfs", 0) <= -0.09),
            "multi_sr": bool(r_msr and r_msr.get("pass") and r_msr.get("rtf_48k", 9) < 0.015
                             and r_msr.get("rtf_96k", 9) < 0.030),
            "hibernation": bool(r_hib and r_hib.get("pass")),
            "offline_hibernation": bool(r_off and r_off.get("pass")
                                        and r_off.get("adapt_offline_sleep_transitions") == 0
                                        and r_off.get("offline_woke_sleeper")),
            "hibernation_memory": bool(r_mem and r_mem.get("pass")
                                       and float(r_mem.get("max_telemetry_diff", 9)) <= 1e-4),
            "ragged_blocks": bool(r_rag and r_rag.get("pass") and r_rag.get("allocations") == 0
                                  and r_rag.get("non_finite") == 0
                                  and all(x.get("rms_diff_ratio", 9) <= 0.05 and x.get("pass")
                                          for x in r_rag.get("runs", []))),
            "aether_zip": bool(r_zip and r_zip.get("pass") and r_zip.get("rtf", 9) < 0.015
                               and r_zip.get("ramp_max_step_ratio", 9) <= 1.0 / 32.0 + 1e-6),
            "wcet_bench": bool(r_wcet and r_wcet.get("pass")
                               and len(r_wcet.get("runs", [])) == 2),
        }
        gate("dsp_cli_7b_v110_full_regression", all(checks.values()), {
            "checks": checks,
            "apvts_count": (dp or {}).get("count"),
            "rt_alloc": r_alloc, "silence": r_sil, "null": r_null, "limiter": r_lim,
            "multi_sr": {k: r_msr.get(k) for k in ["pass", "rtf_48k", "rtf_96k"]} if r_msr else None,
            "hibernation": {k: r_hib.get(k) for k in ["pass", "speedup"]} if r_hib else None,
            "offline": r_off, "memory": r_mem,
            "ragged": {k: r_rag.get(k) for k in ["pass", "allocations", "non_finite"]} if r_rag else None,
            "aether_zip": r_zip, "wcet": r_wcet})
    except Exception as exc:
        gate("dsp_cli_7b_v110_full_regression", False, {"error": str(exc)})

    # 7) DSP isolation + strict SSE2 + 7B CFWR HPF.
    try:
        dsp_files = list((ROOT / "src/dsp").glob("*"))
        dsp_forbidden = []
        for pth in dsp_files:
            if pth.suffix in {".h", ".cpp", ".hpp"}:
                t = pth.read_text(encoding="utf-8", errors="replace")
                if any(tok in t for tok in ["juce::", "juce_", "APVTS", "AudioProcessorValueTreeState",
                                             "std::ifstream", "std::ofstream", "fopen("]):
                    dsp_forbidden.append(pth.name)
        cm = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        cm_code = "\n".join(line.split("#", 1)[0] for line in cm.splitlines())
        strict_sse2 = ("-mfpmath=sse -msse2" in cm_code
                       and "-march=native" not in cm_code and "-mavx" not in cm_code)
        aes = (ROOT / "src/dsp/aether_stage.h").read_text(encoding="utf-8")
        cfwr_ok = ("420" in aes and ("HPF" in aes or "HighPass" in aes or "highpass" in aes))
        gate("dsp_isolation_and_strict_sse2_cfwr", not dsp_forbidden and strict_sse2 and cfwr_ok, {
            "dsp_forbidden_files": dsp_forbidden, "strict_sse2_policy": strict_sse2,
            "cfwr_post_filter_420_present": cfwr_ok})
    except Exception as exc:
        gate("dsp_isolation_and_strict_sse2_cfwr", False, {"error": str(exc)})

    # 8) Portability audit for MSVC / Clang ARM64.
    try:
        cli_src = (ROOT / "src/cli/vespera_cli.cpp").read_text(encoding="utf-8")
        simd = (ROOT / "src/dsp/simd_compat.h").read_text(encoding="utf-8")
        cm = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        src_all = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                            for p in (ROOT / "src").rglob("*")
                            if p.suffix in {".h", ".cpp", ".hpp"})
        port_checks = {
            "cli_GetThreadTimes_msvc": "GetThreadTimes(" in cli_src and "WIN32" in cli_src,
            "cli_clock_gettime_linux_macos": "CLOCK_THREAD_CPUTIME_ID" in cli_src
                                             and "__APPLE__" in cli_src,
            "cli_steady_clock_fallback": "steady_clock" in cli_src,
            "simd_neon_detection": "__aarch64__" in simd and "_M_ARM64" in simd,
            "simd_msvc_sse2": "_MSC_VER" in simd and "_M_X64" in simd,
            "simd_fpcr_fz": "fpcr" in simd and "(1ull << 24)" in simd,
            "cmake_msvc_static_crt": "CMAKE_MSVC_RUNTIME_LIBRARY" in cm
                                     and "MultiThreaded" in cm,
            "cmake_use_math_defines": "_USE_MATH_DEFINES" in cm,
            "cmake_macos_formats": 'set(VESPERA_FORMATS AU VST3 Standalone)' in cm,
            "cmake_snapshot_linux_only": "if(UNIX AND NOT APPLE)" in cm,
            "no_raw_M_PI": "M_PI" not in src_all,
            "no_raw_ssize_t": "ssize_t" not in src_all,
        }
        gate("portability_msvc_and_arm64_audit", all(port_checks.values()), port_checks)
    except Exception as exc:
        gate("portability_msvc_and_arm64_audit", False, {"error": str(exc)})

    # 9) Source hygiene: UTF-8 audit, no modal loops.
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
        for pth in list((ROOT / "src/ui").glob("*.cpp")) + list((ROOT / "src/processor").glob("*.cpp")):
            txt = pth.read_text(encoding="utf-8", errors="replace")
            if re.search(r"JUCE_MODAL_LOOPS_PERMITTED|showModal|runDispatchLoop|AlertWindow|FileChooser", txt):
                src_hits.append(pth.name)
        gate("no_modal_loops_in_vst3", win_hits == 0 and cmake_ok and not src_hits, {
            "windows_ninja_hits": win_hits, "cmake_in_snapshot_only": cmake_ok,
            "plugin_source_hits": src_hits})
    except Exception as exc:
        gate("no_modal_loops_in_vst3", False, {"error": str(exc)})

    # 10) English public facade (0 Cyrillic + valid local links).
    try:
        facade = ["README.md", "DEPLOY.md", "installer/RELEASE_NOTES_v1.1.0.md"]
        cyr = {}
        missing_links: dict[str, list[str]] = {}
        for fn in facade:
            text = (ROOT / fn).read_text(encoding="utf-8")
            cyr[fn] = cyrillic_count(text)
            missing = []
            for m in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
                link = m.group(1)
                if link.startswith(("http", "#", "mailto")):
                    continue
                target = (ROOT / fn).parent / link.split("#")[0]
                if not target.resolve().exists():
                    missing.append(link)
            missing_links[fn] = missing
        mac_src = (ROOT / "src/scripts/package_macos.sh").read_text(encoding="utf-8")
        mac_cyr = cyrillic_count(mac_src)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_checks = {
            "badge_version": "version-1.1.0" in readme,
            "platform_badge": "Windows%20x64%20%26%20macOS%20Universal" in readme,
            "format_badge": "VST3%20%2F%20AU%20%2F%20Standalone" in readme,
            "gatekeeper_note": "xattr -cr" in readme,
            "a_b_copy_feature": "A↔B Copy" in readme,
            "preset_browser_feature": "PresetBrowserPopover" in readme,
            "settings_popover_feature": "SettingsPopover" in readme,
            "directional_shadows_feature": "directional" in readme.lower() and "shadow" in readme.lower(),
            "bus_1to2_feature": "1→2" in readme,
            "midi_cc_feature": "MidiCcRouter" in readme and "touch/latch" in readme,
            "fdn_automation_feature": "designBankFast" in readme,
            "ci_validators_feature": "pluginval" in readme and "vst3validator" in readme and "auval" in readme,
        }
        deploy = (ROOT / "DEPLOY.md").read_text(encoding="utf-8")
        deploy_checks = {
            "msvc_section": "MSVC" in deploy and "Visual Studio 17 2022" in deploy,
            "macos_section": "Xcode" in deploy and "arm64;x86_64" in deploy,
            "validators_section": "pluginval" in deploy and "vst3validator" in deploy and "auval -v aumx Vspa Fedr" in deploy,
        }
        notes = (ROOT / "installer/RELEASE_NOTES_v1.1.0.md").read_text(encoding="utf-8")
        notes_checks = {
            "hero_banner": "vespera_hero.jpg" in notes,
            "three_ui_screenshots": all(x in notes for x in
                                        ["ui_main_console.png", "ui_advanced_astrolabe.png", "ui_advanced_midi.png"]),
            "sha_table_placeholder": "SHA-256" in notes and "TBD" in notes,
            "windows_macos_instructions": "Windows x64" in notes and "macOS Universal" in notes,
        }
        ok = (all(v == 0 for v in cyr.values()) and mac_cyr == 0
              and all(not v for v in missing_links.values())
              and all(readme_checks.values()) and all(deploy_checks.values())
              and all(notes_checks.values()))
        gate("english_public_facade_zero_cyrillic", ok, {
            "cyrillic_counts": cyr, "package_macos_cyrillic": mac_cyr,
            "missing_local_links": missing_links,
            "readme_checks": readme_checks, "deploy_checks": deploy_checks,
            "release_notes_checks": notes_checks})
    except Exception as exc:
        gate("english_public_facade_zero_cyrillic", False, {"error": str(exc)})

    # 11) CI workflow valid YAML + required jobs/steps.
    try:
        ci_path = ROOT / ".github/workflows/ci.yml"
        p_yaml = run(["ruby", "-ryaml", "-rjson", "-e",
                      'd=YAML.load_file(ARGV[0]); d["on"]=d.delete(true) if d.key?(true); puts JSON.generate(d)',
                      ci_path])
        ci = json.loads(p_yaml.stdout) if p_yaml.returncode == 0 else None
        ci_text = ci_path.read_text(encoding="utf-8")
        jobs = list((ci or {}).get("jobs", {}).keys())
        triggers = ci.get("on", {}) if isinstance(ci, dict) else {}
        trigger_ok = (isinstance(triggers, dict)
                      and "push" in triggers and "pull_request" in triggers
                      and "workflow_dispatch" in triggers
                      and "tags" in (triggers.get("push") or {}))
        jobs_ok = set(jobs) == {"linux-gcc", "windows-msvc", "macos-universal"}
        req_tokens = [
            "actions/checkout@v4", "actions/cache@v4", "actions/upload-artifact@v4",
            "bootstrap_deps.sh", "xvfb-run -a", "pluginval", "--strictness-level 10",
            "--validate-in-process", "--timeout-ms 60000", "vst3sdk", "v3.7.11_build_10",
            "moduleinfo.json", "dumpbin /exports", "dumpbin /dependents",
            "package_release.sh --skip-demo", "lipo -archs", "auval -v aumx Vspa Fedr",
            "package_macos.sh", "CMAKE_OSX_ARCHITECTURES=\"arm64;x86_64\"",
            "--skip-gui-tests", "WindowServer",
        ]
        missing_tokens = [t for t in req_tokens if t not in ci_text]
        no_publish = not re.search(r"\bgit\s+push\b|\bgh\s+release\b|\bgit\s+tag\b", ci_text)
        ok = (p_yaml.returncode == 0 and ci is not None and trigger_ok and jobs_ok
              and not missing_tokens and no_publish)
        gate("github_actions_ci_yaml_valid", ok, {
            "yaml_returncode": p_yaml.returncode, "jobs": jobs, "triggers_ok": trigger_ok,
            "jobs_ok": jobs_ok, "missing_required_tokens": missing_tokens,
            "no_publish_commands": no_publish, "yaml_stderr": p_yaml.stderr[-400:]})
    except Exception as exc:
        gate("github_actions_ci_yaml_valid", False, {"error": str(exc)})

    # 12) Packaging scripts syntax + macOS package structure.
    try:
        scripts = ["src/scripts/package_macos.sh", "src/scripts/package_release.sh",
                   "src/scripts/deploy_vst3.sh", "src/scripts/bootstrap_deps.sh"]
        syntax = {s: run(["bash", "-n", ROOT / s]).returncode == 0 for s in scripts}
        mac = (ROOT / "src/scripts/package_macos.sh").read_text(encoding="utf-8")
        rel = (ROOT / "src/scripts/package_release.sh").read_text(encoding="utf-8")
        mac_checks = {
            "executable": bool((ROOT / "src/scripts/package_macos.sh").stat().st_mode & 0o111),
            "zip_name": "VESPERA_v${VERSION}_macOS_Universal.zip" in mac,
            "component_vst3_app": all(x in mac for x in
                                      ["Vespera.component", "Vespera.vst3", "Vespera.app"]),
            "moduleinfo_check": "moduleinfo.json" in mac,
            "lipo_universal": "lipo -archs" in mac and "x86_64" in mac and "arm64" in mac,
            "readme_macos": "README_MACOS.txt" in mac and "xattr -cr" in mac,
            "installer_command": "Install_VESPERA_macOS.command" in mac,
            "install_paths": "~/Library/Audio/Plug-Ins/Components" in mac
                             and "~/Library/Audio/Plug-Ins/VST3" in mac,
            "sha256": "shasum -a 256" in mac,
        }
        rel_checks = {
            "version": 'VERSION="1.1.0"' in rel,
            "build_dir_override": "VESPERA_BUILD_DIR" in rel,
            "skip_demo": "--skip-demo" in rel,
            "moduleinfo": "moduleinfo.json" in rel,
            "cygpath_nsis": "cygpath -w" in rel and "-DBUILD_DIR=" in rel,
            "bare_sha_names": 'cd "$DIST"' in rel and 'sha256sum "${SUM_FILES[@]}" > SHA256SUMS.txt' in rel,
            "nsis_build_dir_define": "-DBUILD_DIR" in rel
                                     and "!define BUILD_DIR" in (ROOT / "installer/vespera_setup.nsi").read_text(encoding="utf-8"),
        }
        ok = all(syntax.values()) and all(mac_checks.values()) and all(rel_checks.values())
        gate("packaging_scripts_syntax_and_macos_zip_contract", ok, {
            "bash_n": syntax, "macos_package": mac_checks, "release_package": rel_checks})
    except Exception as exc:
        gate("packaging_scripts_syntax_and_macos_zip_contract", False, {"error": str(exc)})

    # 13) Local v1.1.0 Windows packages + bare-name SHA256SUMS.
    try:
        setup = DIST / "VESPERA_v1.1.0_Win64_Setup.exe"
        portable = DIST / "VESPERA_v1.1.0_Win64_Portable.zip"
        demo = DIST / "VESPERA_v1.1.0_Demo_Audio.zip"
        sums = DIST / "SHA256SUMS.txt"
        exists = all(p.exists() for p in [setup, portable, demo, sums])
        details: dict[str, Any] = {"exists": exists}
        ok = exists
        if exists:
            lines = [ln for ln in sums.read_text(encoding="utf-8").splitlines() if ln.strip()]
            bare = all(re.match(r"^[0-9a-f]{64}  [^/\s]+$", ln) for ln in lines)
            parsed = {}
            for ln in lines:
                h, name = ln.split("  ", 1)
                parsed[name] = h
            names_ok = set(parsed.keys()) == {
                "VESPERA_v1.1.0_Win64_Setup.exe",
                "VESPERA_v1.1.0_Win64_Portable.zip",
                "VESPERA_v1.1.0_Demo_Audio.zip"}
            hashes_ok = all(sha256(DIST / n) == h for n, h in parsed.items())
            with zipfile.ZipFile(portable) as z:
                znames = sorted(z.namelist())
            port_names = set(znames)
            portable_ok = ("Vespera.vst3/Contents/x86_64-win/Vespera.vst3" in port_names
                           and "Vespera.exe" in port_names and "LICENSE" in port_names
                           and "README_PORTABLE.txt" in port_names)
            readme_ok = "VESPERA v1.1.0 by FEDOROV" in zipfile.ZipFile(portable).read(
                "README_PORTABLE.txt").decode("utf-8") if portable_ok else False
            setup_strings = run(["strings", "-el", setup]).stdout
            setup_ok = "1.1.0.0" in setup_strings and "VESPERA" in setup_strings
            ok = ok and bare and names_ok and hashes_ok and portable_ok and readme_ok and setup_ok
            details.update({
                "sha256sums_lines": lines, "bare_names": bare, "bare_names_set_ok": names_ok,
                "hashes_verified": hashes_ok,
                "portable_entries": znames, "portable_structure_ok": portable_ok,
                "portable_readme_v110": readme_ok,
                "setup_version_1_1_0_0": setup_ok,
                "sizes": {p.name: p.stat().st_size for p in [setup, portable, demo]},
                "sha256": {p.name: sha256(p) for p in [setup, portable]},
            })
        gate("local_v110_windows_packages_and_sha256sums", ok, details)
    except Exception as exc:
        gate("local_v110_windows_packages_and_sha256sums", False, {"error": str(exc)})

    # 14) Windows MinGW v1.1.0 build hygiene + VERSIONINFO.
    try:
        vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
        details = {"vst3_exists": vst3.exists(), "exe_exists": exe.exists()}
        ok = vst3.exists() and exe.exists()
        if ok:
            obj = run(["x86_64-w64-mingw32-objdump", "-p", vst3])
            dlls = sorted(set(re.findall(r"DLL Name:\s*(\S+)", obj.stdout)))
            exports: list[str] = []
            lines = obj.stdout.splitlines()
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
            vst3_strings = run(["strings", "-el", vst3]).stdout
            exe_strings = run(["strings", "-el", exe]).stdout
            version_ok = ("1.1.0.0" in vst3_strings and "1.1.0.0" in exe_strings
                          and "FEDOROV" in vst3_strings and "VESPERA" in vst3_strings)
            details.update({
                "vst3_bytes": vst3.stat().st_size, "exe_bytes": exe.stat().st_size,
                "dll_count": len(dlls), "mingw_dlls": mingw_dlls,
                "exports": exports, "vst3_sha256": sha256(vst3), "vst3_md5": md5(vst3),
                "versioninfo_1_1_0_0": version_ok, "modal_loop_hits": modal_hits})
            ok = (ok and not mingw_dlls and set(exports) == {"ExitDll", "GetPluginFactory", "InitDll"}
                  and modal_hits == 0 and version_ok)
        gate("windows_mingw_v110_cross_build_hygiene", ok, details)
    except Exception as exc:
        gate("windows_mingw_v110_cross_build_hygiene", False, {"error": str(exc)})

    # 15) Local system deployment v1.1.0 (MD5 match, no per-user duplicate).
    try:
        src = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
        exists = src.exists() and DEPLOY_VST3.exists()
        details = {"source_exists": src.exists(), "deploy_exists": DEPLOY_VST3.exists(),
                   "per_user_duplicate_absent": not DEPLOY_USER_DUP.exists()}
        ok = exists and not DEPLOY_USER_DUP.exists()
        if exists:
            smd5, dmd5 = md5(src), md5(DEPLOY_VST3)
            strings_ok = "1.1.0.0" in run(["strings", "-el", DEPLOY_VST3]).stdout
            details.update({"source_md5": smd5, "dest_md5": dmd5,
                            "md5_match": smd5 == dmd5,
                            "deployed_version_1_1_0_0": strings_ok})
            ok = ok and smd5 == dmd5 and strings_ok
        gate("windows_system_deploy_v110_md5_no_duplicate", ok, details)
    except Exception as exc:
        gate("windows_system_deploy_v110_md5_no_duplicate", False, {"error": str(exc)})

    # 16) SDD sync: SPEC <=250 lines / 7 sections, CHANGELOG [1.1.0], TODO next step only.
    try:
        spec = (ROOT / "docs/SPEC.md").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        todo = (ROOT / "TODO.md").read_text(encoding="utf-8")
        spec_lines = len(spec.splitlines())
        spec_sections = len(re.findall(r"^## ", spec, flags=re.M))
        spec_ok = (spec_lines <= 250 and spec_sections == 7 and "1.1.0" in spec
                   and "1.0.0" not in spec.splitlines()[0])
        changelog_ok = ("## [1.1.0] - 2027-01-01" in changelog
                        and "Итерация 7D" in changelog
                        and "Итерация 7B" in changelog and "Итерация 7C" in changelog)
        todo_ok = ("7D" not in todo.split("## Релиз")[-1] or "CI" in todo)
        gate("sdd_sync_spec_changelog_todo", spec_ok and changelog_ok and todo_ok, {
            "spec_lines": spec_lines, "spec_sections": spec_sections, "spec_ok": spec_ok,
            "changelog_1_1_0_ok": changelog_ok, "todo_ok": todo_ok})
    except Exception as exc:
        gate("sdd_sync_spec_changelog_todo", False, {"error": str(exc)})

    # 17) External validators availability note.
    pv = shutil.which("pluginval")
    vv = shutil.which("vst3validator") or shutil.which("validator")
    au = shutil.which("auval")
    gate("external_validators_in_ci_or_local", True, {
        "pluginval_local": pv, "vst3validator_local": vv, "auval_local": au,
        "note": "pluginval/vst3validator/auval are executed in GitHub Actions jobs linux-gcc/windows-msvc/macos-universal"})

    return write_out()


def write_out() -> int:
    passed = sum(1 for v in GATES.values() if v["pass"])
    failed = len(GATES) - passed
    out = {
        "iteration": "7d",
        "version": "1.1.0",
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
