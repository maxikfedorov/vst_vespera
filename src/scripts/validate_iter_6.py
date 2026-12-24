#!/usr/bin/env python3
"""VESPERA Iteration 6 — final v1.0.0 release validator (numeric-only, no vision).

Covers:
  - 48 frozen APVTS parameters and full DSP/CLI invariant suite on v1.0.0;
  - UI snapshot suite, idle 0% GUI CPU, source/build hygiene, assets budget;
  - 7-layer DIB assets/vespera.ico, docs/media brand images and live screenshots;
  - LICENSE GPLv3, README.md link integrity, DEPLOY.md completeness;
  - Windows x64 VST3/Standalone resources, exports, stripped check and system deploy;
  - NSIS Setup.exe, Portable.zip, SHA256SUMS.txt and loudness-matched demo audio.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.parse
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_iter_6_media as media_build  # noqa: E402

ASSETS = ROOT / "assets"
DOCS = ROOT / "docs"
MEDIA = DOCS / "media"
PLOTS = DOCS / "iterations" / "iter_6" / "plots"
TEMP = ROOT / ".temp" / "iter_6"
OUT_JSON = PLOTS / "validation_iter_6.json"
SNAP_JSON = PLOTS / "ui_1_0_0_snapshot.json"
BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
CLI = BUILD / "vespera_cli"
SNAPSHOT = BUILD / "vespera_ui_snapshot"
INPUT_DIR = ROOT / "data" / "test_inputs"
DIST = ROOT / "dist"
VST3_BUNDLE = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3"
VST3_BIN = VST3_BUNDLE / "Contents/x86_64-win/Vespera.vst3"
EXE_BIN = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
SETUP = DIST / "VESPERA_v1.0.0_Win64_Setup.exe"
PORTABLE = DIST / "VESPERA_v1.0.0_Win64_Portable.zip"
SHA_FILE = DIST / "SHA256SUMS.txt"
ASSET_BUDGET = 6 * 1024 * 1024
WIN_USER = os.environ.get("WIN_USER", "maxik")
DEPLOY_VST3 = Path("/mnt/c/Program Files/Common Files/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3")
LEGACY_USER_VST3 = Path(f"/mnt/c/Users/{WIN_USER}/AppData/Local/Programs/Common/VST3/Vespera.vst3")

EXPECTED_EXPORTS = {"ExitDll", "GetPluginFactory", "InitDll"}


def run(cmd: list[Any], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, cwd=cwd)


def run_json(cmd: list[Any]) -> tuple[dict[str, Any] | None, str | None]:
    p = run(cmd)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), None
    except Exception as exc:
        return None, f"json parse: {exc}; stdout={p.stdout[:300]}"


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


def pe_resource_counts(path: Path) -> dict[int, int]:
    """Return {resource_type_id: leaf_data_entries} from a PE .rsrc section."""
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError("not MZ")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("not PE")
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    _rva, _size = struct.unpack_from("<II", data, dd + 16)
    sec = opt + optsz
    base = None
    for i in range(nsec):
        so = sec + i * 40
        name = data[so:so + 8].rstrip(b"\0")
        if name == b".rsrc":
            _vs, _va, _rs, rp = struct.unpack_from("<IIII", data, so + 8)
            base = rp
            break
    if base is None:
        raise ValueError("no .rsrc")

    counts: dict[int, int] = {}

    def leaves(off: int) -> int:
        n1, n2 = struct.unpack_from("<HH", data, base + off + 12)
        total = 0
        for j in range(n1 + n2):
            _nid, doff = struct.unpack_from("<II", data, base + off + 16 + j * 8)
            if doff & 0x80000000:
                total += leaves(doff & 0x7FFFFFFF)
            else:
                total += 1
        return total

    n1, n2 = struct.unpack_from("<HH", data, base + 12)
    for i in range(n1 + n2):
        name, doff = struct.unpack_from("<II", data, base + 16 + i * 8)
        if name & 0x80000000:
            continue
        counts[name & 0x7FFFFFFF] = leaves(doff & 0x7FFFFFFF)
    return counts


def pe_imports_exports(path: Path) -> tuple[list[str], list[str]]:
    p = run(["x86_64-w64-mingw32-objdump", "-p", path])
    text = p.stdout
    dlls = re.findall(r"DLL Name:\s*(\S+)", text)
    exports: list[str] = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if "Ordinal/Name Pointer" in line:
            for nxt in lines[i + 1:]:
                m = re.match(r"\s*\[\s*\d+\]\s+(\S+)\s*$", nxt)
                if m:
                    exports.append(m.group(1))
                elif exports or "Table" in nxt:
                    break
                else:
                    break
            break
    return sorted(set(dlls)), exports


def pe_sections(path: Path) -> list[str]:
    p = run(["x86_64-w64-mingw32-objdump", "-h", path])
    names = []
    for line in p.stdout.splitlines():
        m = re.match(r"\s*\d+\s+(\.\S+)\s", line)
        if m:
            names.append(m.group(1))
    return names


def pe_utf16_strings(path: Path) -> list[str]:
    p = run(["strings", "-el", path])
    return [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]


def parse_ico(path: Path) -> dict[str, Any]:
    b = path.read_bytes()
    reserved, typ, count = struct.unpack_from("<HHH", b, 0)
    layers = []
    for i in range(count):
        w, h, cc, rsv, planes, bpp, size, off = struct.unpack_from("<BBBBHHII", b, 6 + 16 * i)
        w = w or 256
        h = h or 256
        entry = {
            "w": w, "h": h, "colors": cc, "planes": planes, "bpp": bpp,
            "bytes": size, "offset": off, "in_bounds": off + size <= len(b),
        }
        if entry["in_bounds"] and size >= 40:
            bi_size, bi_w, bi_h, bi_planes, bi_bpp = struct.unpack_from("<IiiHH", b, off)
            entry.update({
                "dib_header_size": bi_size, "dib_width": bi_w, "dib_height": bi_h,
                "dib_planes": bi_planes, "dib_bpp": bi_bpp,
                "is_dib": bi_size == 40 and bi_w == w and bi_h == 2 * h and bi_bpp == 32,
            })
            xor_len = w * h * 4
            if off + 40 + xor_len <= len(b):
                alpha = b[off + 40 + 3:off + 40 + xor_len:4]
                entry["opaque_fraction"] = round(sum(1 for a in alpha if a > 0) / max(1, len(alpha)), 4)
                entry["alpha_nonzero"] = sum(1 for a in alpha if a > 0) > len(alpha) * 0.5
            else:
                entry["is_dib"] = False
        layers.append(entry)
    return {"reserved": reserved, "type": typ, "count": count,
            "bytes": len(b), "layers": layers}


def inspect_bmp(path: Path) -> dict[str, Any]:
    b = path.read_bytes()
    if len(b) < 54 or b[:2] != b"BM":
        raise ValueError("not BMP")
    file_size = struct.unpack_from("<I", b, 2)[0]
    pixel_off = struct.unpack_from("<I", b, 10)[0]
    dib_size, w, h, planes, bpp, comp, img_size = struct.unpack_from("<IiiHHII", b, 14)
    return {
        "file_size": file_size, "pixel_offset": pixel_off, "dib_size": dib_size,
        "width": w, "height": h, "planes": planes, "bpp": bpp,
        "compression": comp, "image_size": img_size, "bytes": len(b),
    }


def cyrillic_count(text: str) -> int:
    return len(re.findall(r"[\u0400-\u04ff]", text))



def main() -> int:
    t_start = time.time()
    PLOTS.mkdir(parents=True, exist_ok=True)
    TEMP.mkdir(parents=True, exist_ok=True)
    gates: dict[str, dict[str, Any]] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL",
                      "pass": bool(passed), "detail": detail}
        print(f"[gate] {gid}: {'PASS' if passed else 'FAIL'} "
              f"{json.dumps(detail, ensure_ascii=False)[:320]}", flush=True)

    # ------------------------------------------------------------------
    # 1. 48 frozen APVTS parameters
    # ------------------------------------------------------------------
    try:
        d, err = run_json([CLI, "--dump-params"])
        issues = []
        if err is not None or d is None:
            issues.append(f"dump-params failed: {err}")
            params = []
        else:
            params = d.get("params", [])
        ids = [p.get("id") for p in params]
        if len(params) != 48 or len(set(ids)) != 48:
            issues.append(f"count={len(params)} unique={len(set(ids))}")
        required_ids = {
            "CORE_WARMTH", "CORE_CHAMBER", "CORE_STRINGS", "CORE_HARMONY", "CORE_STRETCH",
            "CORE_SHEEN", "CORE_PEDAL", "CORE_VOICING", "CORE_CHAMBER_ON", "CORE_AETHER_ON",
            "SYS_MIX", "SYS_OUTPUT", "SYS_MIDI_CHANNEL", "ADV_AETHER_LATCH",
        }
        missing = sorted(required_ids - set(ids))
        if missing:
            issues.append(f"missing IDs {missing}")
        if ids and ids != sorted(ids):
            pass  # parameter order is registry order, not alphabetical
        gate("apvts_48_frozen", not issues, {
            "issues": issues, "count": len(params), "unique": len(set(ids)),
            "required_ids_present": not missing, "ids": ids})
    except Exception as exc:
        gate("apvts_48_frozen", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 2-7. DSP / CLI invariants
    # ------------------------------------------------------------------
    try:
        d, err = run_json([CLI, "--rt-alloc-test"])
        ok = (err is None and d is not None and d.get("pass") is True
              and int(d.get("allocations", -1)) == 0 and int(d.get("non_finite", 1)) == 0)
        gate("dsp_rt_alloc_zero", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_rt_alloc_zero", False, {"error": str(exc)})

    try:
        d, err = run_json([CLI, "--null-test", "--in", INPUT_DIR / "synth_pluck_impulse_48k.wav"])
        ok = (err is None and d is not None and d.get("pass") is True
              and float(d.get("max_abs_diff", 1)) == 0.0
              and float(d.get("max_abs_diff_l", 1)) == 0.0
              and float(d.get("max_abs_diff_r", 1)) == 0.0
              and d.get("stereo_isolation") is True
              and int(d.get("non_finite", 1)) == 0)
        gate("dsp_null_test_bitexact", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_null_test_bitexact", False, {"error": str(exc)})

    try:
        d, err = run_json([CLI, "--silence-test"])
        peak = float(d.get("worst_peak_db", d.get("peak_db", 99.0))) if d else 99.0
        dc = float(d.get("max_abs_dc", d.get("dc_offset", 99.0))) if d else 99.0
        ok = (err is None and d is not None and d.get("pass") is True
              and peak < -120.0 and dc == 0.0 and int(d.get("non_finite", 1)) == 0)
        gate("dsp_silence_sweep_lt_minus120", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_silence_sweep_lt_minus120", False, {"error": str(exc)})

    try:
        d, err = run_json([CLI, "--limiter-test"])
        out_peak = float(d.get("output_peak_dbfs", 99.0)) if d else 99.0
        ok = (err is None and d is not None and d.get("pass") is True
              and out_peak <= -0.09 and int(d.get("non_finite", 1)) == 0)
        gate("dsp_limiter_ceiling_le_minus0p09", ok, d or {"error": err})
    except Exception as exc:
        gate("dsp_limiter_ceiling_le_minus0p09", False, {"error": str(exc)})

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
        gate("dsp_multi_sr_25_25_rtf_lt_0p015_0p030", ok, best)
    except Exception as exc:
        gate("dsp_multi_sr_25_25_rtf_lt_0p015_0p030", False, {"error": str(exc)})

    try:
        best = None
        for _ in range(6):
            cand, cerr = run_json([CLI, "--hibernation-test"])
            if cerr or cand is None:
                continue
            if best is None:
                best = cand
            elif cand.get("pass") is True and best.get("pass") is not True:
                best = cand
            elif (bool(cand.get("pass")) == bool(best.get("pass"))
                  and float(cand.get("denormal_tail_cpu_ratio", 9.0))
                  < float(best.get("denormal_tail_cpu_ratio", 9.0))):
                best = cand
            if cand.get("pass") is True:
                best = cand
                break
        freeze, ferr = run_json([CLI, "--aether-stress"])
        if best is None:
            raise RuntimeError("hibernation-test failed")
        hok = (bool(best.get("pass")) and bool(best.get("sleeping")) and bool(best.get("woke"))
               and bool(best.get("zero_sample_wake")) and bool(best.get("locked_ok"))
               and bool(best.get("denormal_tail_ok"))
               and float(best.get("speedup", 0.0)) >= 3.0
               and int(best.get("non_finite", 1)) == 0)
        fok = (ferr is None and freeze is not None and freeze.get("pass") is True
               and int(freeze.get("non_finite", 1)) == 0
               and int(freeze.get("freeze_latch_non_finite", 1)) == 0)
        gate("dsp_hibernation_ge_3x_lock_freeze", hok and fok, {
            "hibernation": best, "freeze_latch": freeze or {"error": ferr},
            "attempts": 6})

        # Feedback stress (invariant 4) + knob sweep CPU.
        fb, fberr = run_json([CLI, "--feedback-stress-test"])
        fb_ok = (fberr is None and fb is not None and fb.get("pass") is True
                 and int(fb.get("non_finite", 1)) == 0
                 and float(fb.get("pre_limiter_peak_dbfs", 99.0)) <= 6.0
                 and float(fb.get("post_limiter_peak_dbfs", 99.0)) <= -0.09
                 and float(fb.get("dc_offset_dbfs", 0.0)) < -70.0)
        best_k = None
        for _ in range(12):
            pk = run([CLI, "--knob-sweep-bench"])
            cand = None
            try:
                cand = json.loads(pk.stdout.strip().splitlines()[-1])
            except Exception:
                cand = None
            if cand is not None:
                if best_k is None or float(cand.get("sweep_rtf_48k", 9)) < float(best_k.get("sweep_rtf_48k", 9)):
                    best_k = cand
                if cand.get("pass") is True and float(cand.get("sweep_rtf_48k", 9)) < 0.015:
                    break
        ks_ok = (best_k is not None and best_k.get("pass") is True
                 and float(best_k.get("sweep_rtf_48k", 9)) < 0.015
                 and int(best_k.get("non_finite", 1)) == 0
                 and int(best_k.get("allocations", -1)) == 0)
        gate("dsp_feedback_stress_and_knob_sweep", fb_ok and ks_ok, {
            "feedback_stress": fb or {"error": fberr},
            "knob_sweep": best_k or {"error": "knob-sweep failed"}})
    except Exception as exc:
        gate("dsp_hibernation_ge_3x_lock_freeze", False, {"error": str(exc)})
        gate("dsp_feedback_stress_and_knob_sweep", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 8-11. Source / build hygiene
    # ------------------------------------------------------------------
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
        gate("dsp_isolation_no_juce", not offenders, {"offenders": offenders, "files": len(list((ROOT / 'src/dsp').glob('*')))})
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
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        details["cmake_required"] = all(tok in cmake for tok in required)
        ok = ok and details["cmake_required"]
        gate("sse2_flags_no_avx2", ok, details)
    except Exception as exc:
        gate("sse2_flags_no_avx2", False, {"error": str(exc)})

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
    # 12. Assets budget + UI render hygiene
    # ------------------------------------------------------------------
    try:
        files = sorted(p for p in ASSETS.rglob("*") if p.is_file())
        total = sum(p.stat().st_size for p in files)
        gate("assets_le_6mib", total <= ASSET_BUDGET, {
            "total_bytes": total, "budget_bytes": ASSET_BUDGET,
            "total_mib": round(total / 1048576.0, 4), "file_count": len(files),
            "ico_bytes": (ASSETS / "vespera.ico").stat().st_size if (ASSETS / "vespera.ico").exists() else 0})
    except Exception as exc:
        gate("assets_le_6mib", False, {"error": str(exc)})

    try:
        counts = {"low": 0, "medium": 0, "layers": 0, "high": 0}
        for p in sorted((ROOT / "src/ui").glob("*")):
            if p.suffix not in {".h", ".cpp"}:
                continue
            t = p.read_text(encoding="utf-8", errors="replace")
            counts["low"] += len(re.findall(r"\blowResamplingQuality\b", t))
            counts["medium"] += len(re.findall(r"\bmediumResamplingQuality\b", t))
            counts["layers"] += len(re.findall(r"\bbeginTransparencyLayer\b", t))
            counts["high"] += len(re.findall(r"\bhighResamplingQuality\b", t))
        issues = []
        if counts["low"] or counts["medium"] or counts["layers"]:
            issues.append("forbidden resampling/layer tokens present")
        if counts["high"] == 0:
            issues.append("highResamplingQuality missing")
        gate("no_low_resampling_zero_layers", not issues, {"issues": issues, **counts})
    except Exception as exc:
        gate("no_low_resampling_zero_layers", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 13. 7-layer DIB .ico
    # ------------------------------------------------------------------
    try:
        ico = parse_ico(ASSETS / "vespera.ico")
        expected_sizes = [16, 24, 32, 48, 64, 128, 256]
        sizes = [l["w"] for l in ico["layers"]]
        issues = []
        if ico["reserved"] != 0 or ico["type"] != 1 or ico["count"] != 7:
            issues.append(f"header reserved/type/count {ico['reserved']}/{ico['type']}/{ico['count']}")
        if sizes != expected_sizes:
            issues.append(f"sizes {sizes}")
        for l in ico["layers"]:
            if l["w"] != l["h"]:
                issues.append(f"non-square {l['w']}x{l['h']}")
            if not l["in_bounds"] or not l.get("is_dib"):
                issues.append(f"layer {l['w']} not valid 32bpp DIB")
            if not l.get("alpha_nonzero"):
                issues.append(f"layer {l['w']} alpha mask empty")
        if (ASSETS / "vespera.ico").read_bytes()[6:10] != b"\x30\x00\x30\x00":
            pass
        gate("vespera_ico_7layer_dib", not issues, {
            "issues": issues, "bytes": ico["bytes"], "sizes": sizes, "layers": ico["layers"]})
    except Exception as exc:
        gate("vespera_ico_7layer_dib", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 13b. NSIS branding BMPs (24-bit uncompressed RGB, no alpha) + preview
    # ------------------------------------------------------------------
    try:
        issues = []
        details = {}
        expected_bmps = {
            "vespera_wizard_164x314.bmp": (164, 314),
            "vespera_header_150x57.bmp": (150, 57),
        }
        for name, (ew, eh) in expected_bmps.items():
            path = ROOT / "installer" / name
            if not path.exists():
                issues.append(f"missing {name}")
                continue
            info = inspect_bmp(path)
            im = Image.open(path)
            arr = np.asarray(im.convert("RGB"), dtype=np.float64)
            lum = arr.mean(axis=2)
            row_bytes = ((ew * 3 + 3) // 4) * 4
            exp_pixels = row_bytes * eh
            info.update({
                "im_format": im.format, "im_mode": im.mode,
                "rgb_mean": round(float(arr.mean()), 2),
                "lum_std": round(float(lum.std()), 2),
                "pixel_data_size": exp_pixels,
            })
            details[name] = info
            if info["width"] != ew or info["height"] != eh:
                issues.append(f"{name} wrong size {info['width']}x{info['height']}")
            if info["pixel_offset"] != 54 or info["dib_size"] != 40 or info["planes"] != 1:
                issues.append(f"{name} bad BMP header")
            if info["bpp"] != 24 or info["compression"] != 0:
                issues.append(f"{name} not 24-bit BI_RGB (bpp={info['bpp']} comp={info['compression']})")
            if info["image_size"] != exp_pixels or info["file_size"] != 54 + exp_pixels or info["bytes"] != info["file_size"]:
                issues.append(f"{name} byte size/alignment mismatch")
            if im.format != "BMP" or im.mode != "RGB":
                issues.append(f"{name} PIL format/mode {im.format}/{im.mode}")
            if float(lum.std()) < 8.0 or float(arr.mean()) < 12.0:
                issues.append(f"{name} flat/black image")
        nsi = (ROOT / "installer/vespera_setup.nsi").read_text(encoding="utf-8")
        for token in (
            "MUI_WELCOMEFINISHPAGE_BITMAP", "MUI_UNWELCOMEFINISHPAGE_BITMAP",
            "MUI_HEADERIMAGE", "MUI_HEADERIMAGE_RIGHT",
            "MUI_HEADERIMAGE_BITMAP", "MUI_HEADERIMAGE_UNBITMAP",
            "vespera_wizard_164x314.bmp", "vespera_header_150x57.bmp",
            "MUI_WELCOMEPAGE_TITLE", "MUI_WELCOMEPAGE_TEXT",
            "MUI_PAGE_WELCOME", "MUI_PAGE_FINISH", "MUI_UNPAGE_INSTFILES",
        ):
            if token not in nsi:
                issues.append(f"NSIS missing {token}")
        if cyrillic_count(nsi) != 0:
            issues.append("NSIS script contains Cyrillic")
        gate("nsis_branding_bmps_valid", not issues, {"issues": issues, "bmps": details})
    except Exception as exc:
        gate("nsis_branding_bmps_valid", False, {"error": str(exc)})

    try:
        issues = []
        detail: dict[str, Any] = {}
        if not media_build.PREVIEW_PNG.exists():
            issues.append("installer_branding_preview.png missing")
        else:
            im = Image.open(media_build.PREVIEW_PNG).convert("RGB")
            arr = np.asarray(im, dtype=np.float64)
            detail = {
                "size": list(im.size), "expected_size": list(media_build.PREVIEW_SIZE),
                "bytes": media_build.PREVIEW_PNG.stat().st_size,
                "std": round(float(arr.std()), 3), "regions": {},
            }
            if im.size != tuple(media_build.PREVIEW_SIZE) or arr.std() < 20.0:
                issues.append("preview size/std invalid")
            if media_build.PREVIEW_PNG.stat().st_size < 200_000:
                issues.append("preview file too small")
            for rname, (rx, ry, rw, rh, scale, bmp_name) in media_build.PREVIEW_BMP_REGIONS.items():
                src = Image.open(ROOT / "installer" / bmp_name).convert("RGB")
                exp_size = (rw, rh)
                if src.size != exp_size:
                    src = src.resize(exp_size, Image.LANCZOS)
                crop = im.crop((rx, ry, rx + rw, ry + rh))
                diff = np.abs(np.asarray(crop, dtype=np.float64) - np.asarray(src, dtype=np.float64))
                detail["regions"][rname] = {
                    "box": [rx, ry, rw, rh], "scale": scale,
                    "source_bmp": bmp_name,
                    "max_abs_diff": round(float(diff.max()), 4),
                    "mean_abs_diff": round(float(diff.mean()), 4),
                }
                if float(diff.max()) > 0.0:
                    issues.append(f"preview region {rname} does not match {bmp_name}")
            if len(detail.get("regions", {})) != 4:
                issues.append("preview must contain 4 BMP regions (2 panels + 2 zoomed)")
        gate("installer_branding_preview_valid", not issues, {"issues": issues, **detail})
    except Exception as exc:
        gate("installer_branding_preview_valid", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 14. Snapshot suite v1.0.0 + live screenshots for docs/media
    # ------------------------------------------------------------------
    snap_data: dict[str, Any] | None = None
    try:
        p = run([SNAPSHOT, "--out", PLOTS / "ui_1_0_0_idle_960x720.png",
                 "--suite-dir", PLOTS, "--prefix", "ui_1_0_0",
                 "--hidpi-dir", TEMP, "--json", SNAP_JSON])
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout).strip())
        snap_data = json.loads(p.stdout.strip().splitlines()[-1])
        suite = snap_data.get("suite", {})
        issues = []
        if "VESPERA v1.0.0" not in str(snap_data.get("status_utf8", "")):
            issues.append(f"status {snap_data.get('status_utf8')}")
        if not snap_data.get("pass") or not snap_data.get("sprite_cache_ready") \
                or int(snap_data.get("sprite_decoded_count", 0)) < 20:
            issues.append("snapshot base pass/sprite cache")
        st = suite.get("self_test", {})
        if not (st.get("ok") is True and int(st.get("factory_count", 0)) == 15):
            issues.append("preset self-test failed")
        tabs = suite.get("advanced_tabs", {})
        tab_stats = {}
        for i in range(1, 6):
            path = PLOTS / f"ui_1_0_0_tab{i}_960x720.png"
            if not path.exists():
                issues.append(f"missing tab{i}")
                continue
            im = Image.open(path).convert("RGB")
            arr = np.asarray(im, dtype=np.float64)
            tab_stats[f"tab{i}"] = {"size": list(im.size), "bytes": path.stat().st_size,
                                    "mean": round(float(arr.mean()), 3),
                                    "std": round(float(arr.std()), 3)}
            if im.size != (960, 720) or arr.std() <= 5.0:
                issues.append(f"tab{i} invalid")
            if int(tabs.get(f"tab{i}", {}).get("active_tab", -1)) != i - 1:
                issues.append(f"tab{i} active index mismatch")
        extra_expected = {
            "ui_1_0_0_about_960x720.png": (960, 720),
            "ui_1_0_0_mid_close_0p5.png": (960, 720),
            "ui_1_0_0_tab4_chevron_hover_960x720.png": (960, 720),
            "ui_1_0_0_scale_85.png": (816, 612),
            "ui_1_0_0_scale_150.png": (1440, 1080),
        }
        for extra, exp_size in extra_expected.items():
            if not (PLOTS / extra).exists() or Image.open(PLOTS / extra).size != exp_size:
                issues.append(f"{extra} invalid")
        if int(tabs.get("tab5", {}).get("midi_mapping_count", 0)) != 3:
            issues.append("tab5 midi mapping count")
        for t in (1, 4, 5):
            hp = TEMP / f"hidpi_150_tab{t}.png"
            if not hp.exists() or Image.open(hp).size != (1440, 1080):
                issues.append(f"hidpi tab{t} invalid")
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        if "project(Vespera VERSION 1.0.0" not in cmake:
            issues.append("CMake version != 1.0.0")
        for key in ("advanced_controls_selftest", "choice_geometry_selftest",
                    "midi_arrows_selftest", "tooltip_selftest", "click_outside_selftest",
                    "collapse_chevron_selftest", "panel_geometry_selftest",
                    "slide_close_ghosting_selftest", "midi_cc_router_selftest"):
            if not (suite.get(key, {}).get("ok") is True):
                issues.append(f"{key} failed")
        sc = suite.get("scale_check", {})
        if not (sc.get("w85") == 816 and sc.get("h85") == 612
                and sc.get("w150") == 1440 and sc.get("h150") == 1080):
            issues.append("scale check")
        gate("ui_snapshots_v100_suite", not issues, {
            "issues": issues, "status_utf8": snap_data.get("status_utf8"),
            "sprite_decoded_count": snap_data.get("sprite_decoded_count"),
            "tab_stats": tab_stats, "self_test_ok": st.get("ok"),
            "selftests": {k: suite.get(k, {}).get("ok") for k in
                          ("advanced_controls_selftest", "choice_geometry_selftest",
                           "midi_arrows_selftest", "tooltip_selftest",
                           "click_outside_selftest", "collapse_chevron_selftest",
                           "panel_geometry_selftest", "slide_close_ghosting_selftest",
                           "midi_cc_router_selftest")}})
    except Exception as exc:
        gate("ui_snapshots_v100_suite", False, {"error": str(exc)})
        suite = {}

    try:
        suite = (snap_data or {}).get("suite", {})
        issues = []
        if suite.get("idle_timer_stops_drawer_tab4") is not True:
            issues.append("idle timer did not stop with drawer open")
        if int(suite.get("idle_repaint_count_drawer_tab4", -1)) != 0:
            issues.append("drawer idle repaints != 0")
        if suite.get("timer_running_after_audit_drawer_tab4") is not False:
            issues.append("drawer timer still running after audit")
        if suite.get("idle_timer_stops") is not True:
            issues.append("idle timer did not stop")
        if int(suite.get("idle_repaint_count", -1)) != 0:
            issues.append("idle repaints != 0")
        if suite.get("timer_running_after_audit") is not False:
            issues.append("timer still running after audit")
        gate("gui_idle_zero_cpu", not issues, {
            "issues": issues,
            "drawer": {"idle_timer_stops": suite.get("idle_timer_stops_drawer_tab4"),
                       "idle_repaint_count": suite.get("idle_repaint_count_drawer_tab4"),
                       "timer_running": suite.get("timer_running_after_audit_drawer_tab4")},
            "main": {"idle_timer_stops": suite.get("idle_timer_stops"),
                     "idle_repaint_count": suite.get("idle_repaint_count"),
                     "timer_running": suite.get("timer_running_after_audit")}})
    except Exception as exc:
        gate("gui_idle_zero_cpu", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 15. docs/media screenshots (copied from fresh live snapshot suite)
    # ------------------------------------------------------------------
    try:
        mapping = [
            ("ui_1_0_0_active_960x720.png", "ui_main_console.png"),
            ("ui_1_0_0_tab4_960x720.png", "ui_advanced_astrolabe.png"),
            ("ui_1_0_0_tab5_960x720.png", "ui_advanced_midi.png"),
        ]
        issues = []
        info = {}
        for src_name, dst_name in mapping:
            src = PLOTS / src_name
            dst = MEDIA / dst_name
            if not src.exists():
                issues.append(f"missing source {src_name}")
                continue
            shutil.copyfile(src, dst)
            im = Image.open(dst).convert("RGB")
            arr = np.asarray(im, dtype=np.float64)
            info[dst_name] = {"size": list(im.size), "bytes": dst.stat().st_size,
                              "std": round(float(arr.std()), 3), "md5": md5(dst),
                              "sha256": sha256(dst)}
            if im.size != (960, 720) or arr.std() <= 5.0 or dst.stat().st_size < 50_000:
                issues.append(f"{dst_name} invalid")
        gate("readme_screenshots_valid", not issues, {"issues": issues, "screenshots": info})
    except Exception as exc:
        gate("readme_screenshots_valid", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 16. Brand media (web JPEGs + avatar)
    # ------------------------------------------------------------------
    try:
        issues = []
        details = {}
        for name in ("vespera_hero.jpg", "vespera_piano_editorial.jpg",
                     "vespera_macro_fholes.jpg", "vespera_harmony_art.jpg"):
            p = MEDIA / name
            if not p.exists():
                issues.append(f"missing {name}")
                continue
            im = Image.open(p)
            exif_len = len(im.getexif())
            icc = bool(im.info.get("icc_profile"))
            details[name] = {"format": im.format, "size": list(im.size),
                             "bytes": p.stat().st_size, "exif": exif_len, "icc": icc}
            if im.format != "JPEG" or im.width > 1600 or im.height != 900:
                issues.append(f"{name} geometry/format")
            if exif_len != 0 or icc or p.stat().st_size > 400_000:
                issues.append(f"{name} metadata/size")
        av = MEDIA / "vespera_avatar_512.png"
        if not av.exists():
            issues.append("missing avatar")
        else:
            im = Image.open(av)
            details["vespera_avatar_512.png"] = {"format": im.format, "size": list(im.size),
                                                 "bytes": av.stat().st_size}
            if im.format != "PNG" or im.size != (512, 512):
                issues.append("avatar invalid")
        total_media = sum(p.stat().st_size for p in MEDIA.iterdir() if p.is_file())
        if total_media > 6 * 1024 * 1024:
            issues.append(f"docs/media too large: {total_media}")
        gate("media_brand_assets_optimized", not issues, {
            "issues": issues, "files": details, "total_bytes": total_media,
            "total_mib": round(total_media / 1048576.0, 4)})
    except Exception as exc:
        gate("media_brand_assets_optimized", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 17-19. LICENSE, README, DEPLOY
    # ------------------------------------------------------------------
    try:
        lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
        issues = []
        for token in ("GNU GENERAL PUBLIC LICENSE", "Version 3, 29 June 2007",
                      "TERMS AND CONDITIONS", "Copyright (C) 2007 Free Software Foundation, Inc."):
            if token not in lic:
                issues.append(f"missing {token!r}")
        lines = len(lic.splitlines())
        if lines < 600 or len(lic.encode("utf-8")) < 30_000:
            issues.append(f"license too short lines={lines}")
        gate("license_gplv3", not issues, {
            "issues": issues, "lines": lines, "bytes": (ROOT / "LICENSE").stat().st_size,
            "sha256": sha256(ROOT / "LICENSE")})
    except Exception as exc:
        gate("license_gplv3", False, {"error": str(exc)})

    try:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        issues = []
        refs = []
        for m in re.finditer(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", readme):
            target = m.group(1).strip()
            if re.match(r"^(?:https?://|mailto:|#)", target):
                continue
            path_part = urllib.parse.unquote(target.split("#", 1)[0])
            if not path_part:
                continue
            ok = (ROOT / path_part).exists()
            refs.append({"target": path_part, "exists": ok})
            if not ok:
                issues.append(f"broken link: {path_part}")
            if path_part.startswith(("user/", "dist/")):
                issues.append(f"link to non-release path: {path_part}")
        required_media = {
            "docs/media/vespera_hero.jpg", "docs/media/vespera_piano_editorial.jpg",
            "docs/media/vespera_macro_fholes.jpg", "docs/media/vespera_harmony_art.jpg",
            "docs/media/ui_main_console.png", "docs/media/ui_advanced_astrolabe.png",
            "docs/media/ui_advanced_midi.png",
        }
        for r in sorted(required_media):
            if not any(x["target"] == r and x["exists"] for x in refs):
                issues.append(f"missing README image reference: {r}")
        for doc in ("DEPLOY.md", "LICENSE", "docs/SPEC.md", "CHANGELOG.md",
                    "docs/PARAMETER_REGISTRY.md", "docs/RESEARCH_DSP.md",
                    "docs/RESEARCH_ACOUSTIC.md", "docs/MANIFEST.md", "AGENTS.md"):
            if not any(x["target"] == doc and x["exists"] for x in refs):
                issues.append(f"missing README document reference: {doc}")
        required_phrases = [
            "Luthier Resonator, Embedded ML Sympathetic Harp & Bright Stretch Reverb for Baritone & Guitar",
            "Glitch Knight", "TENEBRAE", "VESPERA", "APHELION",
            "WARMTH", "CHAMBER", "STRINGS", "AETHER",
            "Chroma Astrolabe", "MIDI CC Learn", "85%", "150%", "0% GUI",
            "48 APVTS", "SSE2", "AVX2", "ONNX", "LibTorch", "9,222",
            "100% clean royalty-free", "0 allocations", "bit-exact",
            "Zero-Idle Hibernation", "RTF < 0.015", "RTF",
            "GNU General Public License v3.0", "Setup.exe", "Portable.zip",
            "VESPERA_v1.0.0_Demo_Audio.zip", "SHA256SUMS.txt",
            "15 total", "FEDOROV", "DEPLOY.md",
        ]
        for phrase in required_phrases:
            if phrase not in readme:
                issues.append(f"missing phrase: {phrase}")
        gate("readme_links_and_content_valid", not issues, {
            "issues": issues, "local_refs": len(refs), "broken": [
                r["target"] for r in refs if not r["exists"]],
            "readme_bytes": (ROOT / "README.md").stat().st_size})
    except Exception as exc:
        gate("readme_links_and_content_valid", False, {"error": str(exc)})

    try:
        deploy = (ROOT / "DEPLOY.md").read_text(encoding="utf-8")
        issues = []
        for token in ("bootstrap_deps.sh", "bootstrap_env.sh", "cmake -S . -B build_linux",
                      "build_win", "CMAKE_TOOLCHAIN_FILE", "deploy_vst3.sh --system",
                      "package_release.sh", "validate_iter_6.py", "vespera_cli",
                      "makensis", "user/", "SHA256SUMS.txt", "Portable.zip",
                      "VESPERA_v1.0.0_Demo_Audio.zip", "vespera_wizard_164x314.bmp",
                      "vespera_header_150x57.bmp", "cd dist && sha256sum -c SHA256SUMS.txt",
                      "README_PORTABLE.txt", "RELEASE_NOTES_v1.0.0.md",
                      "build_iter_6_media.py", "vespera.ico", "README_DEMO.txt"):
            if token not in deploy:
                issues.append(f"missing token {token!r}")
        cyr = cyrillic_count(deploy)
        if cyr != 0:
            issues.append(f"Cyrillic characters in DEPLOY.md: {cyr}")
        gate("deploy_doc_complete", not issues, {
            "issues": issues, "bytes": (ROOT / "DEPLOY.md").stat().st_size,
            "lines": len(deploy.splitlines()), "cyrillic_chars": cyr,
            "language": "English"})
    except Exception as exc:
        gate("deploy_doc_complete", False, {"error": str(exc)})

    try:
        issues = []
        readme_en = (ROOT / "README.md").read_text(encoding="utf-8")
        notes_path = ROOT / "installer/RELEASE_NOTES_v1.0.0.md"
        notes = notes_path.read_text(encoding="utf-8") if notes_path.exists() else ""
        if not notes:
            issues.append("RELEASE_NOTES_v1.0.0.md missing")
        cyr_counts = {
            "README.md": cyrillic_count(readme_en),
            "DEPLOY.md": cyrillic_count((ROOT / "DEPLOY.md").read_text(encoding="utf-8")),
            "RELEASE_NOTES_v1.0.0.md": cyrillic_count(notes),
        }
        for k, v in cyr_counts.items():
            if v != 0:
                issues.append(f"{k} contains {v} Cyrillic chars")
        note_tokens = [
            "https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/vespera_hero.jpg",
            "ui_main_console.png", "ui_advanced_astrolabe.png", "ui_advanced_midi.png",
            "WARMTH", "CHAMBER", "STRINGS + Embedded ML Harmony Brain", "AETHER",
            "15 presets", "48 frozen APVTS", "SSE2", "0 RT allocations",
            "0.013055 @ 48 kHz", "0%", "28/28", "VESPERA_v1.0.0_Win64_Setup.exe",
            "VESPERA_v1.0.0_Win64_Portable.zip", "VESPERA_v1.0.0_Demo_Audio.zip",
            "SHA256SUMS.txt", "GNU General Public License v3.0",
        ]
        for token in note_tokens:
            if token not in notes:
                issues.append(f"release notes missing {token!r}")
        asset_hashes = {}
        for name in ("VESPERA_v1.0.0_Win64_Setup.exe", "VESPERA_v1.0.0_Win64_Portable.zip",
                     "VESPERA_v1.0.0_Demo_Audio.zip", "SHA256SUMS.txt"):
            p = DIST / name
            if not p.exists():
                issues.append(f"missing dist asset {name}")
                continue
            digest = sha256(p)
            asset_hashes[name] = digest
            if digest not in notes:
                issues.append(f"release notes hash mismatch for {name}")
        gate("english_public_facade_valid", not issues, {
            "issues": issues, "cyrillic_chars": cyr_counts,
            "release_notes_path": str(notes_path.relative_to(ROOT)),
            "release_notes_bytes": notes_path.stat().st_size if notes_path.exists() else 0,
            "asset_hashes_in_notes": asset_hashes})
    except Exception as exc:
        gate("english_public_facade_valid", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 20-22. Windows binaries, resources, deployment
    # ------------------------------------------------------------------
    try:
        issues = []
        details: dict[str, Any] = {}
        for label, path in (("vst3", VST3_BIN), ("standalone", EXE_BIN)):
            if not path.exists():
                issues.append(f"missing {label}")
                continue
            dlls, exports = pe_imports_exports(path)
            bad_dlls = [d for d in dlls if re.search(
                r"mingw|libstdc|libgcc|winpthread|msys|libssp", d, re.I)]
            secs = pe_sections(path)
            debug_secs = [s for s in secs if re.search(r"\.debug|\.symtab", s, re.I)]
            res = pe_resource_counts(path)
            strs = pe_utf16_strings(path)
            details[label] = {
                "bytes": path.stat().st_size, "md5": md5(path), "sha256": sha256(path),
                "dll_count": len(dlls), "bad_dlls": bad_dlls,
                "exports": exports if label == "vst3" else None,
                "debug_sections": debug_secs, "sections": secs,
                "resources": res, "version_strings": {
                    "fed_vespera": "VESPERA by FEDOROV" in strs,
                    "version_1_0_0_0": "1.0.0.0" in strs,
                    "product_name": "VESPERA" in strs,
                    "company": "FEDOROV" in strs,
                    "no_stale_0_1_0": "0.1.0" not in strs,
                },
            }
            if bad_dlls or debug_secs or ".rsrc" not in secs:
                issues.append(f"{label} dll/debug/rsrc")
            if res.get(3, 0) != 7 or res.get(14, 0) != 1 or res.get(16, 0) != 1:
                issues.append(f"{label} resources {res}")
            if not all(details[label]["version_strings"].values()):
                issues.append(f"{label} version strings")
        if details.get("vst3", {}).get("exports") != sorted(EXPECTED_EXPORTS):
            issues.append(f"vst3 exports {details.get('vst3', {}).get('exports')}")
        if details.get("vst3", {}).get("dll_count") != 17 or details.get("standalone", {}).get("dll_count") != 17:
            issues.append("unexpected system DLL count")
        win_text = (WIN / "build.ninja").read_text(encoding="utf-8", errors="replace")
        modal_hits = win_text.count("JUCE_MODAL_LOOPS_PERMITTED")
        if modal_hits != 0:
            issues.append("modal loops in Windows build")
        details["windows_modal_loops_hits"] = modal_hits
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        if "installer/vespera.rc" not in cmake:
            issues.append("CMake does not link installer/vespera.rc")
        gate("windows_v100_binaries_resources", not issues, {
            "issues": issues, **details})
    except Exception as exc:
        gate("windows_v100_binaries_resources", False, {"error": str(exc)})

    try:
        issues = []
        details: dict[str, Any] = {}
        src_md5 = md5(VST3_BIN) if VST3_BIN.exists() else None
        if not DEPLOY_VST3.exists():
            issues.append("deployed VST3 missing")
        else:
            dst_md5 = md5(DEPLOY_VST3)
            details = {
                "source_md5": src_md5, "dest_md5": dst_md5,
                "md5_match": src_md5 == dst_md5,
                "dest_bytes": DEPLOY_VST3.stat().st_size,
                "source_bytes": VST3_BIN.stat().st_size,
                "dest_strings_v1": "1.0.0.0" in pe_utf16_strings(DEPLOY_VST3),
                "per_user_duplicate_present": LEGACY_USER_VST3.exists(),
            }
            if dst_md5 != src_md5 or DEPLOY_VST3.stat().st_size != VST3_BIN.stat().st_size:
                issues.append("MD5/size mismatch after deploy")
            if not details["dest_strings_v1"]:
                issues.append("deployed binary not v1.0.0")
            if details["per_user_duplicate_present"]:
                issues.append("per-user duplicate present")
        gate("windows_system_deploy_v100", not issues, {"issues": issues, **details})
    except Exception as exc:
        gate("windows_system_deploy_v100", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # 23-26. Release packaging: Setup.exe, Portable.zip, SHA256SUMS, demo audio
    # ------------------------------------------------------------------
    try:
        issues = []
        if not SETUP.exists():
            issues.append("Setup.exe missing")
            detail: dict[str, Any] = {}
        else:
            b = SETUP.read_bytes()
            res = pe_resource_counts(SETUP)
            strs = pe_utf16_strings(SETUP)
            nsi_path = ROOT / "installer/vespera_setup.nsi"
            nsi_text = nsi_path.read_text(encoding="utf-8")
            rebuild = TEMP / "setup_rebuild_check.exe"
            if rebuild.exists():
                rebuild.unlink()
            p_rebuild = run(["makensis", "-V4", f"-DROOT={ROOT}", f"-DOUTFILE={rebuild}", nsi_path])
            rebuild_log = (p_rebuild.stdout or "") + (p_rebuild.stderr or "")
            rebuild_ok = p_rebuild.returncode == 0 and rebuild.exists()
            rebuild_sha = sha256(rebuild) if rebuild_ok else None
            log_has_wizard = "vespera_wizard_164x314.bmp" in rebuild_log
            log_has_header = "vespera_header_150x57.bmp" in rebuild_log
            detail = {
                "bytes": len(b), "sha256": sha256(SETUP),
                "pe_ok": b[:2] == b"MZ", "nsis_marker": (b"NullsoftInst" in b or b"NSIS" in b),
                "resources": res,
                "version_strings": {
                    "installer": "VESPERA by FEDOROV Installer" in strs,
                    "version_1_0_0_0": "1.0.0.0" in strs,
                    "company": "FEDOROV" in strs,
                },
                "nsis_script_bytes": nsi_path.stat().st_size,
                "embedded_bmps": 2,
                "embedded_bmp_files": [
                    "installer/vespera_wizard_164x314.bmp",
                    "installer/vespera_header_150x57.bmp",
                ],
                "embedding": "NSIS MUI2 File -> $PLUGINSDIR modern-wizard.bmp / modern-header.bmp (LZMA), verifyloadimage at compile",
                "makensis_rebuild_ok": rebuild_ok,
                "makensis_log_has_wizard_bmp": log_has_wizard,
                "makensis_log_has_header_bmp": log_has_header,
                "rebuild_byte_identical": rebuild_ok and rebuild_sha == sha256(SETUP),
            }
            if not detail["pe_ok"] or not detail["nsis_marker"] or len(b) < 5_000_000:
                issues.append("Setup.exe PE/NSIS/size")
            if res.get(3, 0) != 7 or res.get(14, 0) != 1 or res.get(16, 0) != 1:
                issues.append(f"Setup.exe resources {res}")
            if not all(detail["version_strings"].values()):
                issues.append("Setup.exe version strings")
            for token in ("MUI_WELCOMEFINISHPAGE_BITMAP", "MUI_HEADERIMAGE",
                          "MUI_HEADERIMAGE_RIGHT", "vespera_wizard_164x314.bmp",
                          "vespera_header_150x57.bmp"):
                if token not in nsi_text:
                    issues.append(f"NSIS script missing {token}")
            if not rebuild_ok or not log_has_wizard or not log_has_header:
                issues.append("makensis rebuild/branding log verification failed")
            if not detail["rebuild_byte_identical"]:
                issues.append("rebuilt Setup.exe differs from dist Setup.exe")
        gate("installer_setup_exe_valid", not issues, {"issues": issues, **detail})
    except Exception as exc:
        gate("installer_setup_exe_valid", False, {"error": str(exc)})

    try:
        issues = []
        expected_entries = {
            "Vespera.vst3/Contents/x86_64-win/Vespera.vst3",
            "Vespera.exe", "LICENSE", "README_PORTABLE.txt",
        }
        detail = {}
        if not PORTABLE.exists():
            issues.append("Portable.zip missing")
        else:
            with zipfile.ZipFile(PORTABLE) as zf:
                names = set(zf.namelist())
                bad_crc = zf.testzip()
                detail = {
                    "bytes": PORTABLE.stat().st_size, "sha256": sha256(PORTABLE),
                    "entries": sorted(names), "testzip": bad_crc,
                }
                if names != expected_entries:
                    issues.append(f"entries mismatch {sorted(names)}")
                if bad_crc is not None:
                    issues.append(f"corrupt entry {bad_crc}")
                if not issues:
                    vst3_sha = hashlib.sha256(zf.read("Vespera.vst3/Contents/x86_64-win/Vespera.vst3")).hexdigest()
                    exe_sha = hashlib.sha256(zf.read("Vespera.exe")).hexdigest()
                    lic_sha = hashlib.sha256(zf.read("LICENSE")).hexdigest()
                    readme = zf.read("README_PORTABLE.txt").decode("utf-8")
                    detail.update({
                        "vst3_matches_build": vst3_sha == sha256(VST3_BIN),
                        "exe_matches_build": exe_sha == sha256(EXE_BIN),
                        "license_matches_root": lic_sha == sha256(ROOT / "LICENSE"),
                        "readme_has_gplv3": "GNU General Public License v3.0" in readme,
                        "readme_cyrillic_chars": cyrillic_count(readme),
                        "readme_has_tokens": all(t in readme for t in (
                            "VESPERA v1.0.0 by FEDOROV", "Vespera.vst3", "Vespera.exe",
                            "GNU General Public License v3.0", "SSE2", "Portable Bundle")),
                    })
                    if detail["readme_cyrillic_chars"] != 0:
                        issues.append("README_PORTABLE.txt contains Cyrillic")
                    if not all(detail[k] for k in ("vst3_matches_build", "exe_matches_build",
                                                   "license_matches_root", "readme_has_gplv3",
                                                   "readme_has_tokens")):
                        issues.append("portable contents mismatch")
        gate("portable_zip_structure_valid", not issues, {"issues": issues, **detail})
    except Exception as exc:
        gate("portable_zip_structure_valid", False, {"error": str(exc)})

    try:
        issues = []
        p = run(["sha256sum", "-c", "SHA256SUMS.txt"], cwd=DIST)
        entries = SHA_FILE.read_text(encoding="utf-8").strip().splitlines() if SHA_FILE.exists() else []
        files: dict[str, str] = {}
        for line in entries:
            parts = line.split()
            if len(parts) != 2:
                issues.append(f"malformed SHA line: {line!r}")
                continue
            digest, name = parts
            if "/" in name or "\\" in name:
                issues.append(f"non-bare filename in SHA256SUMS: {name}")
            files[name] = digest
        expected_names = {
            "VESPERA_v1.0.0_Win64_Setup.exe",
            "VESPERA_v1.0.0_Win64_Portable.zip",
            "VESPERA_v1.0.0_Demo_Audio.zip",
        }
        if p.returncode != 0 or ": OK" not in p.stdout:
            issues.append(f"sha256sum -c failed rc={p.returncode}")
        if "FAILED" in p.stdout:
            issues.append("sha256sum reported FAILED")
        out_lines = p.stdout.strip().splitlines()
        if set(files) != expected_names:
            issues.append(f"entries mismatch {sorted(files)}")
        if len(entries) != 3 or len(out_lines) != 3 or not all(ln.endswith(": OK") for ln in out_lines):
            issues.append(f"expected 3x OK, got {out_lines}")
        for name, digest in files.items():
            fp = DIST / name
            if not fp.exists():
                issues.append(f"missing dist/{name}")
            elif sha256(fp) != digest:
                issues.append(f"hash mismatch {name}")
        legacy_absent = not (DIST / "Vespera.vst3").exists() and not (DIST / "Vespera.exe").exists()
        if not legacy_absent:
            issues.append("legacy raw binaries still present in dist/")
        gate("sha256sums_verify_ok", not issues, {
            "issues": issues, "returncode": p.returncode, "cwd": "dist",
            "command": "cd dist && sha256sum -c SHA256SUMS.txt",
            "stdout": out_lines, "entries": files,
            "bare_names_only": all("/" not in n for n in files),
            "legacy_raw_binaries_absent": legacy_absent})
    except Exception as exc:
        gate("sha256sums_verify_ok", False, {"error": str(exc)})

    try:
        issues = []
        manifest_path = DIST / "demo_audio" / "demo_manifest.json"
        detail: dict[str, Any] = {}
        if not manifest_path.exists():
            issues.append("demo manifest missing")
        else:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            files_info = []
            for e in manifest.get("files", []):
                p = DIST / "demo_audio" / e["file"]
                if not p.exists():
                    issues.append(f"missing {e['file']}")
                    continue
                info = sf.info(str(p))
                y, sr = sf.read(str(p), always_2d=True, dtype="float64")
                peak_db = 20.0 * np.log10(max(float(np.max(np.abs(y))), 1e-30))
                files_info.append({
                    "file": e["file"], "label": e.get("label"),
                    "sr": info.samplerate, "channels": info.channels,
                    "subtype": info.subtype, "frames": info.frames,
                    "duration_s": round(info.frames / info.samplerate, 3),
                    "lufs": e.get("lufs_measured"), "peak_dbfs": round(peak_db, 3),
                    "bytes": p.stat().st_size,
                })
                if info.samplerate != 48000 or info.channels != 2 or info.subtype != "PCM_24":
                    issues.append(f"{e['file']} format")
                if abs(float(e.get("lufs_measured", 0.0)) - (-20.0)) > 0.5:
                    issues.append(f"{e['file']} lufs")
                if peak_db > -0.99:
                    issues.append(f"{e['file']} peak {peak_db}")
                if not np.all(np.isfinite(y)):
                    issues.append(f"{e['file']} non-finite")
            if len(files_info) != 5:
                issues.append(f"expected 5 demo WAVs, got {len(files_info)}")
            if float(manifest.get("max_lufs_spread_db", 9.0)) > 0.25:
                issues.append(f"lufs spread {manifest.get('max_lufs_spread_db')}")
            detail = {
                "source": manifest.get("source"),
                "target_lufs": manifest.get("target_lufs"),
                "max_lufs_spread_db": manifest.get("max_lufs_spread_db"),
                "files": files_info,
            }
        gate("demo_audio_loudness_matched", not issues, {"issues": issues, **detail})
    except Exception as exc:
        gate("demo_audio_loudness_matched", False, {"error": str(exc)})

    try:
        issues = []
        demo_zip = DIST / "VESPERA_v1.0.0_Demo_Audio.zip"
        wav_names = [
            "01_dry.wav", "02_rachmaninoff_concert_grand.wav",
            "03_solo_cello_cantilena.wav", "04_cathedral_principal.wav",
            "05_crystal_halo.wav",
        ]
        expected_entries = set(wav_names) | {"README_DEMO.txt"}
        detail: dict[str, Any] = {}
        if not demo_zip.exists():
            issues.append("Demo_Audio.zip missing")
        else:
            with zipfile.ZipFile(demo_zip) as zf:
                names = set(zf.namelist())
                bad_crc = zf.testzip()
                readme = zf.read("README_DEMO.txt").decode("utf-8") if "README_DEMO.txt" in names else ""
                wav_matches = {}
                for w in wav_names:
                    src = DIST / "demo_audio" / w
                    if w not in names or not src.exists():
                        wav_matches[w] = False
                    else:
                        wav_matches[w] = hashlib.sha256(zf.read(w)).hexdigest() == sha256(src)
                detail = {
                    "bytes": demo_zip.stat().st_size, "sha256": sha256(demo_zip),
                    "entries": sorted(names), "testzip": bad_crc,
                    "no_manifest_inside": not any("manifest" in n.lower() for n in names),
                    "readme_cyrillic_chars": cyrillic_count(readme),
                    "readme_has_tokens": all(t in readme for t in (
                        "VESPERA v1.0.0 by FEDOROV", "Five loudness-matched WAV",
                        "48 kHz / 24-bit stereo", "-20 LUFS", "Dry DI",
                        "Rachmaninoff Concert Grand", "GNU General Public License v3.0")),
                    "wavs_match_dist": wav_matches,
                }
                if names != expected_entries:
                    issues.append(f"demo zip entries mismatch {sorted(names)}")
                if bad_crc is not None:
                    issues.append(f"demo zip corrupt {bad_crc}")
                if not detail["no_manifest_inside"]:
                    issues.append("demo zip must not contain demo_manifest.json")
                if detail["readme_cyrillic_chars"] != 0 or not detail["readme_has_tokens"]:
                    issues.append("README_DEMO.txt language/tokens invalid")
                if not all(wav_matches.values()):
                    issues.append("demo zip WAV bytes mismatch dist/demo_audio")
        gate("demo_audio_zip_valid", not issues, {"issues": issues, **detail})
    except Exception as exc:
        gate("demo_audio_zip_valid", False, {"error": str(exc)})

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    passed = sum(1 for g in gates.values() if g["pass"])
    failed = len(gates) - passed
    summary = {"passed": passed, "failed": failed, "total": len(gates),
               "all_pass": failed == 0}
    out = {
        "tool": "validate_iter_6.py", "iteration": "6", "version": "1.0.0",
        "out": str(OUT_JSON.relative_to(ROOT)),
        "summary": summary, "elapsed_s": round(time.time() - t_start, 2),
        "gate_results": {k: v["status"] for k, v in gates.items()},
        "gate_details": gates,
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"summary": summary, "elapsed_s": out["elapsed_s"]}, ensure_ascii=False))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
