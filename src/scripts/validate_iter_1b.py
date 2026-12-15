#!/usr/bin/env python3
"""Итерация 1B: автовалидатор C++20/JUCE 7 каркаса VESPERA (строго числа, без vision).

Гейты:
  registry_cpp_vs_md_48, rt_alloc_zero, null_test_bitexact,
  silence_sweep_lt_minus120, limiter_ceiling_ok, multi_sr_25_25,
  hibernation_ge_3x, ui_snapshot_960x720_nonblank, utf8_source_audit_zero,
  dsp_isolation_no_juce, sse2_flags_no_avx2, no_modal_loops_in_vst3,
  windows_vst3_build, windows_deploy_md5_no_duplicate.
Выход: docs/iterations/iter_1b/plots/validation_iter_1b.json
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
PLOTS = ROOT / "docs/iterations/iter_1b/plots"
CLI = BUILD / "vespera_cli"
SNAPSHOT = BUILD / "vespera_ui_snapshot"


def run(cmd: list[Any], **kwargs: Any) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kwargs)


def run_json(cmd: list[Any]) -> tuple[dict[str, Any] | None, str | None]:
    proc = run(cmd)
    if proc.returncode != 0:
        return None, (proc.stderr or proc.stdout).strip()
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1]), None
    except Exception as exc:
        return None, f"json parse: {exc}; stdout={proc.stdout[:500]}"


def parse_registry() -> dict[str, dict[str, str]]:
    text = (ROOT / "docs/PARAMETER_REGISTRY.md").read_text(encoding="utf-8")
    out: dict[str, dict[str, str]] = {}
    for line in text.splitlines():
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) < 7 or not re.fullmatch(r"\d+", cols[0]):
            continue
        m = re.fullmatch(r"`((?:CORE|SYS|ADV)_[A-Z0-9_]+)`", cols[1])
        if not m:
            continue
        clean = lambda s: s.replace("`", "").strip()
        out[m.group(1)] = {
            "num": cols[0],
            "display_name": cols[2],
            "type": cols[3],
            "range": clean(cols[4]),
            "default": clean(cols[5]),
            "skew": clean(cols[6]),
        }
    return out


def gate_registry() -> dict[str, Any]:
    md = parse_registry()
    dumped, err = run_json([CLI, "--dump-params"])
    if err or dumped is None:
        return {"id": "registry_cpp_vs_md_48", "pass": False, "detail": {"error": err}}
    cpp = {p["id"]: p for p in dumped.get("params", [])}
    missing = sorted(set(md) - set(cpp))
    extra = sorted(set(cpp) - set(md))
    mismatches = []
    for pid in sorted(set(md) & set(cpp)):
        a = md[pid]
        b = cpp[pid]
        for field in ("display_name", "type", "range", "default", "skew"):
            if a[field] != str(b.get(field, "")):
                mismatches.append({"id": pid, "field": field, "md": a[field], "cpp": b.get(field)})
        # numeric bounds / defaults / skew flag parity
        if a["type"] == "Float":
            mn_s, mx_s = [x.strip() for x in a["range"].split("..")]
            if abs(float(mn_s) - float(b["min"])) > 1e-6:
                mismatches.append({"id": pid, "field": "min", "md": mn_s, "cpp": b["min"]})
            if abs(float(mx_s) - float(b["max"])) > 1e-6:
                mismatches.append({"id": pid, "field": "max", "md": mx_s, "cpp": b["max"]})
            if abs(float(a["default"]) - float(b["default_value"])) > 1e-6:
                mismatches.append({"id": pid, "field": "default_value", "md": a["default"], "cpp": b["default_value"]})
            if bool(b["log"]) != ("/ log" in a["skew"]):
                mismatches.append({"id": pid, "field": "log", "md": "/ log" in a["skew"], "cpp": b["log"]})
        elif a["type"] == "Choice":
            if pid == "SYS_MIDI_CHANNEL":
                expected_choices = ["Omni"] + [str(i) for i in range(1, 17)]
            else:
                expected_choices = [x.strip() for x in a["range"].split(",")]
            if list(b.get("choices", [])) != expected_choices:
                mismatches.append({"id": pid, "field": "choices", "md": expected_choices, "cpp": b.get("choices")})
            if abs(float(expected_choices.index(a["default"])) - float(b["default_value"])) > 1e-6:
                mismatches.append({"id": pid, "field": "choice_default", "md": a["default"], "cpp": b["default_value"]})
        elif a["type"] == "Bool":
            want = 1.0 if a["default"] == "ON" else 0.0
            if abs(want - float(b["default_value"])) > 1e-6:
                mismatches.append({"id": pid, "field": "bool_default", "md": a["default"], "cpp": b["default_value"]})
    log_count = sum(1 for p in cpp.values() if p["type"] == "Float" and p["log"])
    ok = len(md) == 48 and len(cpp) == 48 and not missing and not extra and not mismatches and log_count == 7
    return {
        "id": "registry_cpp_vs_md_48",
        "pass": ok,
        "detail": {
            "md_count": len(md), "cpp_count": len(cpp), "missing": missing, "extra": extra,
            "mismatches": mismatches, "log_skew_count": log_count,
        },
    }


def gate_rt_alloc() -> dict[str, Any]:
    data, err = run_json([CLI, "--rt-alloc-test"])
    if err or data is None:
        return {"id": "rt_alloc_zero", "pass": False, "detail": {"error": err}}
    ok = data.get("pass") is True and data.get("allocations") == 0 and data.get("non_finite") == 0
    return {"id": "rt_alloc_zero", "pass": ok, "detail": data}


def gate_null() -> dict[str, Any]:
    synth = sorted((ROOT / "data/test_inputs").glob("synth_*.wav"))
    kasper = sorted((ROOT / "user/gtr_audio/BaritoneGuitar_DI_Kasper").glob("*01 Demo.wav"))
    cases = []
    ok = len(synth) == 7 and len(kasper) >= 1
    for path in synth + kasper[:1]:
        data, err = run_json([CLI, "--null-test", "--in", path])
        if err or data is None:
            cases.append({"file": path.name, "pass": False, "error": err})
            ok = False
            continue
        good = (
            data.get("pass") is True
            and data.get("max_abs_diff") == 0.0
            and data.get("non_finite") == 0
            and (path.suffix != ".wav" or data.get("stereo_isolation", True) is True)
        )
        if "01 Demo" in path.name and data.get("sample_rate") != 44100:
            good = False
        ok = ok and good
        cases.append({
            "file": path.name, "sample_rate": data.get("sample_rate"),
            "max_abs_diff": data.get("max_abs_diff"), "stereo_isolation": data.get("stereo_isolation"),
            "pass": good,
        })
    return {"id": "null_test_bitexact", "pass": bool(ok),
            "detail": {"cases": cases, "synthetic": len(synth), "kasper_di": len(kasper[:1])}}


def gate_simple(gate_id: str, cmd: list[Any], checker) -> dict[str, Any]:
    data, err = run_json(cmd)
    if err or data is None:
        return {"id": gate_id, "pass": False, "detail": {"error": err}}
    return {"id": gate_id, "pass": bool(checker(data)), "detail": data}


def gate_snapshot() -> dict[str, Any]:
    PLOTS.mkdir(parents=True, exist_ok=True)
    png = PLOTS / "ui_snapshot_1b.png"
    data, err = run_json([SNAPSHOT, "--out", png])
    if err or data is None:
        return {"id": "ui_snapshot_960x720_nonblank", "pass": False, "detail": {"error": err}}
    exists = png.exists() and png.stat().st_size > 0
    png_w = png_h = None
    png_std = 0.0
    png_format = None
    if exists:
        try:
            from PIL import Image
            import numpy as np
            im = Image.open(png)
            png_format = im.format
            png_w, png_h = im.size
            arr = np.asarray(im.convert("L"), dtype=np.float64)
            png_std = float(arr.std())
        except Exception as exc:
            return {"id": "ui_snapshot_960x720_nonblank", "pass": False,
                    "detail": {"error": f"PIL audit: {exc}"}}
    fonts = data.get("fonts", [])
    ok = (
        bool(data.get("pass"))
        and exists
        and data.get("width") == 960 and data.get("height") == 720
        and data.get("resizable") is False
        and float(data.get("pixel_std", 0.0)) > 5.0
        and data.get("splash_screen") is False
        and len(fonts) == 3
        and set(fonts) == {"EBGaramond12-Bold", "UISans-Regular", "UISans-Bold"}
        and png_w == 960 and png_h == 720
        and png_std > 5.0
    )
    return {
        "id": "ui_snapshot_960x720_nonblank",
        "pass": ok,
        "detail": {
            **data,
            "png": str(png.relative_to(ROOT)),
            "png_bytes": png.stat().st_size if exists else 0,
            "png_format": png_format,
            "png_size": [png_w, png_h],
            "png_luma_std": png_std,
        },
    }


def gate_utf8() -> dict[str, Any]:
    offenders = []
    for path in sorted((ROOT / "src").rglob("*")):
        if path.suffix not in {".h", ".cpp", ".hpp"}:
            continue
        raw = path.read_bytes()
        try:
            raw.decode("ascii")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="replace")
            if "fromUTF8" not in text:
                offenders.append(str(path.relative_to(ROOT)))
    return {"id": "utf8_source_audit_zero", "pass": not offenders, "detail": {"offenders": offenders}}


def gate_dsp_isolation() -> dict[str, Any]:
    offenders = []
    dsp_dir = ROOT / "src/dsp"
    forbidden = [
        r"#include\s*[<\"](?:juce|JUCE)", r"\bjuce::", r"AudioProcessorValueTreeState",
        r"APVTS", r"#include\s*<(?:fstream|iostream)>", r"\bstd::(?:ifstream|ofstream|fstream)\b",
        r"#include\s*[<\"]BinaryData", r"juce_audio",
    ]
    for path in sorted(dsp_dir.rglob("*")):
        if path.suffix not in {".h", ".cpp", ".hpp"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pat in forbidden:
            if re.search(pat, text):
                offenders.append({"file": str(path.relative_to(ROOT)), "pattern": pat})
    cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
    m = re.search(r"add_library\(vespera_dsp STATIC(.*?)\)", cmake, re.S)
    block = m.group(0) if m else ""
    if not block or "juce::" in block or "JUCE" in block or "VesperaAssets" in block:
        offenders.append({"file": "CMakeLists.txt", "pattern": "vespera_dsp target must not link JUCE/assets"})
    # HIIR include-only dependency must be visible.
    if "external/hiir" not in cmake and "${HIIR_DIR}" not in cmake:
        offenders.append({"file": "CMakeLists.txt", "pattern": "HIIR include dir missing"})
    return {"id": "dsp_isolation_no_juce", "pass": not offenders, "detail": {"offenders": offenders}}


def gate_sse2() -> dict[str, Any]:
    required = ["-O3", "-fno-math-errno", "-ffp-contract=fast", "-mfpmath=sse", "-msse2"]
    forbidden = [r"-mavx", r"-march=", r"-mfma", r"-mbmi", r"-mxop", r"-mavx2"]
    details: dict[str, Any] = {}
    ok = True
    for name, ninja in (("linux", BUILD / "build.ninja"), ("windows", WIN / "build.ninja")):
        if not ninja.exists():
            details[name] = {"error": "build.ninja missing"}
            ok = False
            continue
        text = ninja.read_text(encoding="utf-8", errors="replace")
        missing = [flag for flag in required if flag not in text]
        found_forbidden = sorted({m.group(0) for pat in forbidden for m in re.finditer(pat, text)})
        details[name] = {"required_missing": missing, "forbidden_found": found_forbidden}
        ok = ok and not missing and not found_forbidden
    for name, path in (("cmake", ROOT / "CMakeLists.txt"),
                       ("toolchain", ROOT / "cmake/toolchain-mingw-w64-x86_64.cmake")):
        text = "\n".join(line.split("#", 1)[0] for line in path.read_text(encoding="utf-8").splitlines())
        found_forbidden = sorted({m.group(0) for pat in forbidden for m in re.finditer(pat, text)})
        details[name] = {"forbidden_found": found_forbidden}
        ok = ok and not found_forbidden
    return {"id": "sse2_flags_no_avx2", "pass": ok, "detail": details}


def gate_modal_loops() -> dict[str, Any]:
    details: dict[str, Any] = {}
    ok = True
    # Windows VST3 build must contain zero occurrences.
    win_ninja = WIN / "build.ninja"
    win_text = win_ninja.read_text(encoding="utf-8", errors="replace") if win_ninja.exists() else ""
    win_hits = [line for line in win_text.splitlines() if "JUCE_MODAL_LOOPS_PERMITTED" in line]
    details["windows_ninja_hits"] = len(win_hits)
    ok = ok and not win_hits
    # Linux build: occurrences allowed only in vespera_ui_snapshot target objects.
    lin_ninja = BUILD / "build.ninja"
    lin_text = lin_ninja.read_text(encoding="utf-8", errors="replace") if lin_ninja.exists() else ""
    lin_blocks = re.split(r"(?=^build )", lin_text, flags=re.M)
    bad_blocks = []
    snapshot_blocks = 0
    for block in lin_blocks:
        if "JUCE_MODAL_LOOPS_PERMITTED" not in block:
            continue
        first = block.splitlines()[0] if block else ""
        if "vespera_ui_snapshot" in first:
            snapshot_blocks += 1
        else:
            bad_blocks.append(first[:160])
    details["linux_snapshot_blocks"] = snapshot_blocks
    details["linux_bad_blocks"] = bad_blocks
    ok = ok and not bad_blocks and snapshot_blocks > 0
    # CMakeLists: only the snapshot target block may define it.
    cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
    code_lines = [line.split("#", 1)[0] for line in cmake.splitlines()]
    code = "\n".join(code_lines)
    occurrences = [m.start() for m in re.finditer(r"JUCE_MODAL_LOOPS_PERMITTED", code)]
    snap_pos = code.find("add_executable(vespera_ui_snapshot")
    details["cmake_occurrences"] = len(occurrences)
    details["cmake_in_snapshot_only"] = bool(occurrences) and snap_pos >= 0 and all(p > snap_pos for p in occurrences)
    ok = ok and details["cmake_in_snapshot_only"]
    return {"id": "no_modal_loops_in_vst3", "pass": ok, "detail": details}


def gate_windows() -> dict[str, Any]:
    vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
    exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
    if not vst3.exists() or not exe.exists():
        return {"id": "windows_vst3_build", "pass": False,
                "detail": {"vst3": vst3.exists(), "standalone": exe.exists()}}
    obj = run(["x86_64-w64-mingw32-objdump", "-p", vst3])
    text = obj.stdout
    dlls = sorted(set(re.findall(r"DLL Name:\s+([^\s]+)", text)))
    bad_dlls = [d for d in dlls if re.search(r"libstdc\+\+|libgcc_s|libwinpthread", d, re.I)]
    exports = sorted(re.findall(r"^\s*\[\s*\d+\]\s+([A-Za-z_][A-Za-z0-9_]*)\s*$", text, re.M))
    exp_table = []
    m = re.search(r"\[Ordinal/Name Pointer\] Table(.*?)(?:\n\s*\n|The Function Table)", text, re.S)
    if m:
        exp_table = sorted(re.findall(r"\]\s+([A-Za-z_][A-Za-z0-9_]*)\s*$", m.group(1), re.M))
    sections = run(["x86_64-w64-mingw32-objdump", "-h", vst3]).stdout
    debug_sections = [ln.split()[1] for ln in sections.splitlines()
                      if re.match(r"^\s*\d+\s+\.(?:debug|symtab)", ln)]
    exe_obj = run(["x86_64-w64-mingw32-objdump", "-p", exe]).stdout
    exe_dlls = sorted(set(re.findall(r"DLL Name:\s+([^\s]+)", exe_obj)))
    exe_bad = [d for d in exe_dlls if re.search(r"libstdc\+\+|libgcc_s|libwinpthread", d, re.I)]
    ok = (
        not bad_dlls and not exe_bad
        and set(exp_table) == {"GetPluginFactory", "InitDll", "ExitDll"}
        and len(exp_table) == 3
        and not debug_sections
        and exe.stat().st_size > 0
    )
    return {
        "id": "windows_vst3_build",
        "pass": ok,
        "detail": {
            "vst3": str(vst3.relative_to(ROOT)),
            "vst3_bytes": vst3.stat().st_size,
            "vst3_md5": hashlib.md5(vst3.read_bytes()).hexdigest(),
            "standalone_bytes": exe.stat().st_size,
            "dll_count": len(dlls),
            "bad_mingw_dlls": bad_dlls,
            "standalone_bad_mingw_dlls": exe_bad,
            "exports": exp_table,
            "debug_sections": debug_sections,
        },
    }


def gate_deploy() -> dict[str, Any]:
    src = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
    dest = Path("/mnt/c/Program Files/Common Files/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3")
    user_dup = Path("/mnt/c/Users/maxik/AppData/Local/Programs/Common/VST3/Vespera.vst3")
    src_md5 = hashlib.md5(src.read_bytes()).hexdigest() if src.exists() else None
    dest_md5 = hashlib.md5(dest.read_bytes()).hexdigest() if dest.exists() else None
    ok = src_md5 is not None and dest_md5 == src_md5 and not user_dup.exists()
    return {
        "id": "windows_deploy_md5_no_duplicate",
        "pass": ok,
        "detail": {
            "src_md5": src_md5, "dest_md5": dest_md5,
            "dest": str(dest), "per_user_duplicate_exists": user_dup.exists(),
        },
    }


def main() -> int:
    PLOTS.mkdir(parents=True, exist_ok=True)
    gates = [
        {"id": "linux_build_artifacts",
         "pass": CLI.exists() and SNAPSHOT.exists(),
         "detail": {"vespera_cli": CLI.exists(), "vespera_ui_snapshot": SNAPSHOT.exists()}},
        gate_registry(),
        gate_rt_alloc(),
        gate_null(),
        gate_simple("silence_sweep_lt_minus120", [CLI, "--silence-test"],
                    lambda d: d.get("pass") is True and float(d.get("worst_peak_db", 0.0)) < -120.0
                    and float(d.get("max_abs_dc", 1.0)) == 0.0 and d.get("non_finite") == 0),
        gate_simple("limiter_ceiling_ok", [CLI, "--limiter-test"],
                    lambda d: d.get("pass") is True and float(d.get("output_peak_dbfs", 0.0)) <= -0.09
                    and d.get("non_finite") == 0),
        gate_simple("multi_sr_25_25", [CLI, "--multi-sr-test"],
                    lambda d: d.get("pass") is True and d.get("combinations_total") == 25
                    and d.get("combinations_passed") == 25 and d.get("all_finite") is True
                    and float(d.get("rtf_48k", 1.0)) < 0.015 and float(d.get("rtf_96k", 1.0)) < 0.030),
        gate_simple("hibernation_ge_3x", [CLI, "--hibernation-test"],
                    lambda d: d.get("pass") is True and int(d.get("sleep_transitions", 0)) >= 1
                    and int(d.get("wake_transitions", 0)) >= 1 and float(d.get("speedup", 0.0)) >= 3.0
                    and d.get("zero_sample_wake") is True
                    and float(d.get("denormal_tail_cpu_ratio", 99.0)) < 1.05),
        gate_snapshot(),
        gate_utf8(),
        gate_dsp_isolation(),
        gate_sse2(),
        gate_modal_loops(),
        gate_windows(),
        gate_deploy(),
    ]
    passed = sum(1 for g in gates if g["pass"])
    report = {
        "iteration": "1B",
        "generated_by": "src/scripts/validate_iter_1b.py",
        "gates": gates,
        "summary": {
            "passed": passed, "failed": len(gates) - passed,
            "total": len(gates), "all_pass": passed == len(gates),
        },
    }
    out = PLOTS / "validation_iter_1b.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "summary": report["summary"],
        "gates": {g["id"]: ("PASS" if g["pass"] else "FAIL") for g in gates},
    }, ensure_ascii=False, indent=2))
    return 0 if report["summary"]["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
