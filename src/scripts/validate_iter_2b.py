#!/usr/bin/env python3
"""VESPERA Iteration 2B validator (C++20 / SSE2 WARMTH + CHAMBER, v0.2.0).

Numeric-only (no vision). Runs the production vespera_cli binaries, checks the
1B regression gates, the new 2B engineering/perceptual gates, renders compact
C++ audition WAVs into gitignored data/iter_2b/audition/, and writes
docs/iterations/iter_2b/plots/validation_iter_2b.json.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy import signal
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import vespera_eval as ve  # noqa: E402
import validate_iter_2a2 as v2a2  # noqa: E402  (reference HIIR-alias model only)

BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
CLI = BUILD / "vespera_cli"
SNAPSHOT = BUILD / "vespera_ui_snapshot"
OUT_DIR = ROOT / "docs/iterations/iter_2b/plots"
OUT_JSON = OUT_DIR / "validation_iter_2b.json"
DATA = ROOT / "data/iter_2b"
TMP = DATA / "tmp"
AUD = DATA / "audition"
INPUT_DIR = ROOT / "data/test_inputs"
KASPER_DIR = ROOT / "user/gtr_audio/BaritoneGuitar_DI_Kasper"
MY_DI_DIR = ROOT / "user/gtr_audio/my_di"
SR = 48000
PEAK_TARGET_DBFS = -6.0
AUD_RMS_DBFS = -18.0
AUD_PEAK_CEIL_DBFS = -1.0

PRESETS = {
    "P1_Concert_Grand": dict(CORE_VOICING=0, CORE_WARMTH=55, CORE_CHAMBER=45, ADV_HAMMER_ATTACK=30,
        ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=35, ADV_BODY_SIZE=1.00, ADV_BODY_DAMPING=45,
        ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=10, ADV_SOUNDBOARD_WIDTH=70, ADV_SUB_ANCHOR_HZ=110,
        ADV_OPTO_POSITION=1),
    "P2_Intimate_Felt": dict(CORE_VOICING=0, CORE_WARMTH=65, CORE_CHAMBER=25, ADV_HAMMER_ATTACK=80,
        ADV_TRIODE_BIAS=40, ADV_OPTO_SUSTAIN=25, ADV_BODY_SIZE=0.96, ADV_BODY_DAMPING=55,
        ADV_FHOLE_AIR=40, ADV_FEEDBACK_BLOOM=5, ADV_SOUNDBOARD_WIDTH=50, ADV_SUB_ANCHOR_HZ=110,
        ADV_OPTO_POSITION=1),
    "P3_Solo_Cello": dict(CORE_VOICING=1, CORE_WARMTH=70, CORE_CHAMBER=60, ADV_HAMMER_ATTACK=45,
        ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=45, ADV_BODY_SIZE=1.00, ADV_BODY_DAMPING=42,
        ADV_FHOLE_AIR=65, ADV_FEEDBACK_BLOOM=15, ADV_SOUNDBOARD_WIDTH=65, ADV_SUB_ANCHOR_HZ=110,
        ADV_OPTO_POSITION=1),
    "P4_Opera_Baritone": dict(CORE_VOICING=1, CORE_WARMTH=75, CORE_CHAMBER=55, ADV_HAMMER_ATTACK=40,
        ADV_TRIODE_BIAS=65, ADV_OPTO_SUSTAIN=55, ADV_BODY_SIZE=1.02, ADV_BODY_DAMPING=45,
        ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=15, ADV_SOUNDBOARD_WIDTH=60, ADV_SUB_ANCHOR_HZ=110,
        ADV_OPTO_POSITION=1),
    "P5_Cathedral_Organ": dict(CORE_VOICING=2, CORE_WARMTH=60, CORE_CHAMBER=70, ADV_HAMMER_ATTACK=35,
        ADV_TRIODE_BIAS=45, ADV_OPTO_SUSTAIN=60, ADV_BODY_SIZE=1.00, ADV_BODY_DAMPING=40,
        ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=20, ADV_SOUNDBOARD_WIDTH=80, ADV_SUB_ANCHOR_HZ=110,
        ADV_OPTO_POSITION=1),
    "P6_Monolith_Bloom": dict(CORE_VOICING=1, CORE_WARMTH=65, CORE_CHAMBER=70, ADV_HAMMER_ATTACK=40,
        ADV_TRIODE_BIAS=55, ADV_OPTO_SUSTAIN=45, ADV_BODY_SIZE=1.05, ADV_BODY_DAMPING=40,
        ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=45, ADV_SOUNDBOARD_WIDTH=100, ADV_SUB_ANCHOR_HZ=110,
        ADV_OPTO_POSITION=1),
}
TRACKS = [
    ("G1_20_rach", "G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav"),
    ("G2_18_legnani_fp_bridge", "G2_TT-Custom_Legnani_Kapris-op20-7_akkordy-forte-i-piano_bridzh.wav"),
    ("G2_tsvetok_melody", "G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav"),
]
MY_MAX_S = 12.0


def run(cmd: list[Any]) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True)


def run_json(cmd: list[Any]) -> tuple[dict[str, Any] | None, str | None]:
    p = run(cmd)
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), None
    except Exception as exc:
        return None, f"json parse: {exc}; stdout={p.stdout[:500]}"


def dbv(v: float) -> float:
    return float(20.0 * math.log10(max(abs(float(v)), 1e-30)))


def stereo(x: np.ndarray) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 1:
        return np.stack([a, a], axis=1)
    if a.shape[1] == 1:
        return np.repeat(a, 2, axis=1)
    return a[:, :2]


def load_synth(name: str) -> tuple[np.ndarray, int]:
    d, sr = sf.read(str(INPUT_DIR / name), always_2d=False, dtype="float64")
    return np.asarray(d, dtype=np.float64), int(sr)


def load_my_di(name: str, max_s: float = MY_MAX_S) -> tuple[np.ndarray, int, dict[str, Any]]:
    data, sr = sf.read(str(MY_DI_DIR / name), always_2d=True, dtype="float64")
    amp = np.max(np.abs(data), axis=1)
    idx = np.where(amp > 10.0 ** (-60.0 / 20.0))[0]
    t0 = max(0.0, idx[0] / sr - 0.2) if len(idx) else 0.0
    t1 = min(len(data) / sr, idx[-1] / sr + 0.8) if len(idx) else len(data) / sr
    dur = min(max_s, t1 - t0)
    tc = 0.5 * (t0 + t1)
    a = max(0.0, min(tc - dur / 2.0, t1 - dur))
    b = a + dur
    seg = data[int(round(a * sr)):int(round(b * sr))]
    if seg.shape[1] == 1:
        seg = np.repeat(seg, 2, axis=1)
    seg = seg[:, :2]
    peak = float(np.max(np.abs(seg)))
    if peak > 0.0:
        seg = seg * (10.0 ** (PEAK_TARGET_DBFS / 20.0) / peak)
    return seg, int(sr), {"file": name, "sr": int(sr), "duration_s": round(len(seg) / sr, 3)}


def write_temp_wav(x: np.ndarray, sr: int, tag: str) -> Path:
    TMP.mkdir(parents=True, exist_ok=True)
    p = TMP / f"{tag}.wav"
    sf.write(str(p), np.asarray(x, dtype=np.float32), int(sr), subtype="FLOAT")
    return p


def params_to_args(params: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for k, v in params.items():
        out.extend(["--param", f"{k}={v}"])
    return out


def cli_process(x: np.ndarray, sr: int, params: dict[str, Any], tag: str) -> tuple[np.ndarray, int, dict[str, Any]]:
    x = stereo(x)
    pin = write_temp_wav(x, sr, f"{tag}_in")
    pout = TMP / f"{tag}_out.wav"
    data, err = run_json([CLI, "--in", pin, "--out", pout, *params_to_args(params)])
    if err or data is None:
        raise RuntimeError(f"CLI process failed for {tag}: {err}")
    y, sr_o = sf.read(str(pout), always_2d=True, dtype="float64")
    return np.asarray(y, dtype=np.float64)[:, :2], int(sr_o), data


def side_mid_db(y: np.ndarray) -> float:
    mid = 0.5 * (y[:, 0] + y[:, 1])
    side = 0.5 * (y[:, 0] - y[:, 1])
    return dbv(float(np.sqrt(np.mean(side ** 2)))) - dbv(float(np.sqrt(np.mean(mid ** 2))))


def band_share(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    m = y.mean(axis=1)
    f, p = signal.welch(m, fs=sr, nperseg=8192, noverlap=4096)
    tot = float(np.sum(p[(f >= 40) & (f <= 14000)])) + 1e-30
    band = float(np.sum(p[(f >= lo) & (f <= hi)]))
    return 100.0 * band / tot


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
        out[m.group(1)] = {"display_name": cols[2], "type": cols[3], "range": clean(cols[4]),
                           "default": clean(cols[5]), "skew": clean(cols[6])}
    return out


def gate_registry() -> dict[str, Any]:
    md = parse_registry()
    dumped, err = run_json([CLI, "--dump-params"])
    if err or dumped is None:
        return {"id": "registry_cpp_vs_md_48", "pass": False, "detail": {"error": err}}
    cpp = {p["id"]: p for p in dumped.get("params", [])}
    mismatches = []
    for pid in sorted(set(md) & set(cpp)):
        a, b = md[pid], cpp[pid]
        for field in ("display_name", "type", "range", "default", "skew"):
            if a[field] != str(b.get(field, "")):
                mismatches.append({"id": pid, "field": field})
        if a["type"] == "Float":
            mn_s, mx_s = [x.strip() for x in a["range"].split("..")]
            if abs(float(mn_s) - float(b["min"])) > 1e-6 or abs(float(mx_s) - float(b["max"])) > 1e-6:
                mismatches.append({"id": pid, "field": "bounds"})
            if abs(float(a["default"]) - float(b["default_value"])) > 1e-6:
                mismatches.append({"id": pid, "field": "default_value"})
            if bool(b["log"]) != ("/ log" in a["skew"]):
                mismatches.append({"id": pid, "field": "log"})
        elif a["type"] == "Choice":
            exp = ["Omni"] + [str(i) for i in range(1, 17)] if pid == "SYS_MIDI_CHANNEL" else [x.strip() for x in a["range"].split(",")]
            if list(b.get("choices", [])) != exp:
                mismatches.append({"id": pid, "field": "choices"})
            if abs(float(exp.index(a["default"])) - float(b["default_value"])) > 1e-6:
                mismatches.append({"id": pid, "field": "choice_default"})
        elif a["type"] == "Bool":
            if abs((1.0 if a["default"] == "ON" else 0.0) - float(b["default_value"])) > 1e-6:
                mismatches.append({"id": pid, "field": "bool_default"})
    log_count = sum(1 for p in cpp.values() if p["type"] == "Float" and p["log"])
    ok = len(md) == 48 and len(cpp) == 48 and not mismatches and log_count == 7
    return {"id": "registry_cpp_vs_md_48", "pass": ok,
            "detail": {"md_count": len(md), "cpp_count": len(cpp), "mismatches": mismatches, "log_skew_count": log_count}}


def gate_null() -> dict[str, Any]:
    synths = sorted((ROOT / "data/test_inputs").glob("synth_*.wav"))
    kasper = sorted(KASPER_DIR.glob("*01 Demo.wav"))
    cases = []
    ok = len(synths) == 7 and len(kasper) >= 1
    for p in synths + kasper[:1]:
        d, err = run_json([CLI, "--null-test", "--in", p])
        good = (err is None and d is not None and d.get("pass") is True and d.get("max_abs_diff") == 0.0
                and d.get("non_finite") == 0)
        ok = ok and good
        cases.append({"file": p.name, "max_abs_diff": None if d is None else d.get("max_abs_diff"), "pass": good})
    return {"id": "null_test_bitexact", "pass": bool(ok), "detail": {"cases": cases}}


def gate_snapshot() -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    png = OUT_DIR / "ui_snapshot_2b.png"
    data, err = run_json([SNAPSHOT, "--out", png])
    if err or data is None:
        return {"id": "ui_snapshot_960x720_nonblank", "pass": False, "detail": {"error": err}}
    im = Image.open(png)
    arr = np.asarray(im.convert("L"), dtype=np.float64)
    ok = (bool(data.get("pass")) and im.format == "PNG" and im.size == (960, 720)
          and data.get("width") == 960 and data.get("height") == 720
          and data.get("resizable") is False and float(data.get("pixel_std", 0.0)) > 5.0
          and float(arr.std()) > 5.0 and data.get("splash_screen") is False
          and set(data.get("fonts", [])) == {"EBGaramond12-Bold", "UISans-Regular", "UISans-Bold"})
    return {"id": "ui_snapshot_960x720_nonblank", "pass": ok,
            "detail": {**data, "png": str(png.relative_to(ROOT)), "png_bytes": png.stat().st_size,
                       "png_size": list(im.size), "png_luma_std": float(arr.std())}}


def gate_utf8() -> dict[str, Any]:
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
    return {"id": "utf8_source_audit_zero", "pass": not offenders, "detail": {"offenders": offenders}}


def gate_dsp_isolation() -> dict[str, Any]:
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
        offenders.append({"file": "CMakeLists.txt", "pattern": "vespera_dsp target must not link JUCE/assets"})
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
        missing = [f for f in required if f not in text]
        found = sorted({m.group(0) for pat in forbidden for m in re.finditer(pat, text)})
        details[name] = {"required_missing": missing, "forbidden_found": found}
        ok = ok and not missing and not found
    return {"id": "sse2_flags_no_avx2", "pass": ok, "detail": details}


def gate_modal_loops() -> dict[str, Any]:
    details: dict[str, Any] = {}
    ok = True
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
    ok = not win_hits and not bad and snap > 0 and cmake_ok
    details = {"windows_ninja_hits": len(win_hits), "linux_snapshot_blocks": snap,
               "linux_bad_blocks": bad, "cmake_occurrences": len(occ), "cmake_in_snapshot_only": cmake_ok}
    return {"id": "no_modal_loops_in_vst3", "pass": ok, "detail": details}


def gate_windows() -> tuple[dict[str, Any], dict[str, Any]]:
    vst3 = WIN / "Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
    exe = WIN / "Vespera_artefacts/Release/Standalone/Vespera.exe"
    if not vst3.exists() or not exe.exists():
        gb = {"id": "windows_vst3_build", "pass": False, "detail": {"vst3": vst3.exists(), "standalone": exe.exists()}}
        gd = {"id": "windows_deploy_md5_no_duplicate", "pass": False, "detail": {"error": "no build"}}
        return gb, gd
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
    ok = not bad and not exe_bad and set(exp_table) == {"GetPluginFactory", "InitDll", "ExitDll"} and len(exp_table) == 3 and not debug
    gb = {"id": "windows_vst3_build", "pass": ok, "detail": {
        "vst3_bytes": vst3.stat().st_size, "vst3_md5": hashlib.md5(vst3.read_bytes()).hexdigest(),
        "standalone_bytes": exe.stat().st_size, "dll_count": len(dlls), "bad_mingw_dlls": bad,
        "standalone_bad_mingw_dlls": exe_bad, "exports": exp_table, "debug_sections": debug}}
    dest = Path("/mnt/c/Program Files/Common Files/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3")
    dup = Path("/mnt/c/Users/maxik/AppData/Local/Programs/Common/VST3/Vespera.vst3")
    sm = hashlib.md5(vst3.read_bytes()).hexdigest()
    dm = hashlib.md5(dest.read_bytes()).hexdigest() if dest.exists() else None
    gd = {"id": "windows_deploy_md5_no_duplicate", "pass": dm == sm and not dup.exists(),
          "detail": {"src_md5": sm, "dest_md5": dm, "dest": str(dest), "per_user_duplicate_exists": dup.exists()}}
    return gb, gd


def main() -> int:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    AUD.mkdir(parents=True, exist_ok=True)
    for old in AUD.glob("*.wav"):
        old.unlink()
    gates: dict[str, Any] = {}
    details: dict[str, Any] = {}

    def gate(gid: str, passed: bool, detail: dict[str, Any]) -> None:
        gates[gid] = {"id": gid, "status": "PASS" if passed else "FAIL", "pass": bool(passed), "detail": detail}

    def simple(gid: str, cmd: list[Any], checker) -> None:
        d, err = run_json(cmd)
        if err or d is None:
            gate(gid, False, {"error": err})
        else:
            gate(gid, bool(checker(d)), d)

    # ---------------- 1B regression ----------------
    gate_registry_ = gate_registry(); gates[gate_registry_["id"]] = gate_registry_
    simple("rt_alloc_zero", [CLI, "--rt-alloc-test"],
           lambda d: d.get("pass") is True and d.get("allocations") == 0 and d.get("non_finite") == 0)
    gn = gate_null(); gates[gn["id"]] = gn
    simple("silence_sweep_lt_minus120", [CLI, "--silence-test"],
           lambda d: d.get("pass") is True and float(d.get("worst_peak_db", 0.0)) < -120.0
           and float(d.get("max_abs_dc", 1.0)) == 0.0 and d.get("non_finite") == 0)
    simple("limiter_ceiling_ok", [CLI, "--limiter-test"],
           lambda d: d.get("pass") is True and float(d.get("output_peak_dbfs", 0.0)) <= -0.09 and d.get("non_finite") == 0)
    simple("multi_sr_25_25", [CLI, "--multi-sr-test"],
           lambda d: d.get("pass") is True and d.get("combinations_total") == 25 and d.get("combinations_passed") == 25
           and d.get("all_finite") is True and float(d.get("rtf_48k", 1.0)) < 0.015 and float(d.get("rtf_96k", 1.0)) < 0.030)
    simple("hibernation_ge_3x", [CLI, "--hibernation-test"],
           lambda d: d.get("pass") is True and int(d.get("sleep_transitions", 0)) >= 1 and int(d.get("wake_transitions", 0)) >= 1
           and float(d.get("speedup", 0.0)) >= 3.0 and d.get("zero_sample_wake") is True
           and float(d.get("denormal_tail_cpu_ratio", 99.0)) < 1.05)
    gs = gate_snapshot(); gates[gs["id"]] = gs
    for g in [gate_utf8(), gate_dsp_isolation(), gate_sse2(), gate_modal_loops()]:
        gates[g["id"]] = g
    gb, gd = gate_windows(); gates[gb["id"]] = gb; gates[gd["id"]] = gd

    # ---------------- 2B engineering gates ----------------
    # 1. WARMTH ADAA1 alias SNR.
    sweep_m, sr_sw = load_synth("synth_sine_sweep_100_18k_48k.wav")
    # The alias-SNAR gate isolates the 2x HIIR + ADAA1 triode core (Hammer Felt
    # and band bloom excluded), exactly as the 2A2 reference warmth_adaa_core.
    pin_sw = write_temp_wav(stereo(sweep_m), sr_sw, "adaa_sweep_in")
    pout_sw = TMP / "adaa_sweep_out.wav"
    meta_adaa, err_adaa = run_json([CLI, "--triode-core", "--in", pin_sw, "--out", pout_sw,
        *params_to_args(dict(CORE_WARMTH=35, ADV_TRIODE_BIAS=45))])
    if err_adaa or meta_adaa is None:
        raise RuntimeError(f"CLI triode-core failed: {err_adaa}")
    y_adaa, _ = sf.read(str(pout_sw), always_2d=True, dtype="float64")
    alias_adaa = float(v2a2.sweep_alias_snar_db(np.asarray(y_adaa)[:, 0], sweep_m, SR, use_hiir=True))

    # H2/H3 at 220 Hz, RMS -22 dBFS, CORE_WARMTH=50 (working level).
    n_tone = SR * 2
    tt = np.arange(n_tone, dtype=np.float64) / SR
    rms_t = 10.0 ** (-22.0 / 20.0)
    tone = rms_t * math.sqrt(2.0) * np.sin(2.0 * math.pi * 220.0 * tt)
    y_tone, _, meta_tone = cli_process(tone, SR, dict(CORE_WARMTH=50, CORE_CHAMBER=0,
        ADV_TRIODE_BIAS=45, ADV_HAMMER_ATTACK=40, SYS_MIX=100, SYS_OUTPUT=0), "tone220")
    mono_t = y_tone.mean(axis=1)
    win = np.hanning(len(mono_t))
    spec = np.abs(np.fft.rfft(mono_t * win))
    fr = np.fft.rfftfreq(len(mono_t), 1.0 / SR)
    def hdb(k: int) -> float:
        idx = int(np.argmin(np.abs(fr - 220.0 * k)))
        i1 = int(np.argmin(np.abs(fr - 220.0)))
        a = float(np.max(spec[max(0, idx - 3):idx + 4]) + 1e-30)
        b = float(np.max(spec[max(0, i1 - 3):i1 + 4]) + 1e-30)
        return 20.0 * math.log10(a / b)
    h2, h3 = hdb(2), hdb(3)
    details["warmth_calibration"] = {
        "alias_snar_adaa1_2xhiir_db": round(alias_adaa, 3),
        "h2_db_220hz_rms_minus22_w50": round(h2, 3),
        "h3_db_220hz_rms_minus22_w50": round(h3, 3),
        "opto_gr_mean_db_tone": meta_tone.get("opto_gr_mean_db"),
        "warmth_process_meta": meta_adaa,
    }
    gate("warmth_adaa1_snar_gt_70db", alias_adaa > 70.0,
         {"alias_snar_db": round(alias_adaa, 3), "threshold_db": 70.0,
          "h2_db_220hz_rms_minus22_w50": round(h2, 3), "h3_db_220hz_rms_minus22_w50": round(h3, 3)})

    # 2. Feedback stability / DC.
    fd, ferr = run_json([CLI, "--feedback-stress-test"])
    if ferr or fd is None:
        gate("feedback_stability_and_dc", False, {"error": ferr})
    else:
        gate("feedback_stability_and_dc",
             fd.get("pass") is True and int(fd.get("non_finite", 1)) == 0
             and float(fd.get("pre_limiter_peak_dbfs", 99)) <= 6.0
             and float(fd.get("post_limiter_peak_dbfs", 9)) <= -0.09
             and float(fd.get("dc_offset_dbfs", 9)) < -70.0, fd)

    # 3. Dead control 14/14.
    dd, derr = run_json([CLI, "--dead-control-2b"])
    if derr or dd is None:
        gate("dead_control_14_of_14", False, {"error": derr})
    else:
        diffs = dd.get("diffs", {})
        gate("dead_control_14_of_14",
             dd.get("pass") is True and len(diffs) == 14 and all(float(v) > 1e-3 for v in diffs.values()),
             {"diffs": {k: round(float(v), 6) for k, v in diffs.items()}, "threshold": 1e-3,
              "non_finite": dd.get("non_finite")})

    # ---------------- Real DI corpus cache ----------------
    my_di = {}
    for key, fname in TRACKS:
        my_di[key] = load_my_di(fname)
    render_cache: dict[tuple[str, str], tuple[np.ndarray, int, dict[str, Any]]] = {}
    def render_clip(clip: str, preset: str) -> tuple[np.ndarray, int, dict[str, Any]]:
        k = (clip, preset)
        if k not in render_cache:
            if clip == "Cm9":
                cm, sr_cm = load_synth("synth_chord_rach_cm_add9_48k.wav")
                xin, srin = stereo(cm), sr_cm
            else:
                xin, srin, _ = my_di[clip]
            render_cache[k] = cli_process(xin, srin, PRESETS[preset], f"{clip}_{preset}")
        return render_cache[k]

    def render_dry(clip: str) -> tuple[np.ndarray, int]:
        key = (clip, "DRY")
        if key not in render_cache:
            if clip == "Cm9":
                cm, sr_cm = load_synth("synth_chord_rach_cm_add9_48k.wav")
                xin, srin = stereo(cm), sr_cm
            else:
                xin, srin, _ = my_di[clip]
            render_cache[key] = (xin, srin, {})
        y, sr_o, _ = render_cache[key]
        return y, sr_o

    # 4. Mono compat and sub anchor on Cm9 + 3 real DI x P1..P6.
    mono_cases: dict[str, Any] = {}
    worst_col = 0.0
    worst_side = -999.0
    for clip in ["Cm9"] + [k for k, _ in TRACKS]:
        for pname in PRESETS:
            y, sr_o, _ = render_clip(clip, pname)
            mc = ve.mono_compat_1_3_oct(y[:, 0], y[:, 1], sr_o)
            col = float(mc["spectral_coloration_max_db"])
            s120 = float(mc["side_to_mid_below_120hz_db"])
            mono_cases[f"{clip}:{pname}"] = {"coloration_db": round(col, 4), "side_below_120_db": round(s120, 3)}
            worst_col = max(worst_col, col)
            worst_side = max(worst_side, s120)
    gate("mono_compat_and_sub_anchor", worst_col < 1.5 and worst_side <= -40.0,
         {"worst_spectral_coloration_db": round(worst_col, 4),
          "worst_side_below_120hz_db": round(worst_side, 3), "cases": mono_cases})

    # 5. Zero-percent strict bypass / zero chamber contribution.
    cm_raw, sr_cm = load_synth("synth_chord_rach_cm_add9_48k.wav")
    cm_st = stereo(cm_raw)
    # Ensure a genuinely stereo probe as well (L != R).
    probe = np.stack([cm_st[:, 0], 0.8 * cm_st[:, 1] + 0.2 * np.roll(cm_st[:, 0], 37)], axis=1)
    y_z, _, _ = cli_process(probe, sr_cm, dict(CORE_WARMTH=0, CORE_CHAMBER=0, SYS_MIX=100, SYS_OUTPUT=0), "zero_st")
    zero_diff = float(np.max(np.abs(y_z - probe)))
    base_ch0 = dict(CORE_WARMTH=50, CORE_CHAMBER=0, SYS_MIX=100, SYS_OUTPUT=0)
    y0, _, _ = cli_process(probe, sr_cm, base_ch0, "ch0_base")
    ch0_diffs = {}
    for k, v in [("CORE_VOICING", 2), ("ADV_BODY_SIZE", 1.25), ("ADV_FHOLE_AIR", 100),
                 ("ADV_FEEDBACK_BLOOM", 100), ("ADV_SOUNDBOARD_WIDTH", 0), ("ADV_SUB_ANCHOR_HZ", 60),
                 ("ADV_BODY_DAMPING", 100)]:
        kw = dict(base_ch0); kw[k] = v
        yv, _, _ = cli_process(probe, sr_cm, kw, f"ch0_{k}")
        ch0_diffs[k] = float(np.max(np.abs(yv - y0)))
    gate("zero_percent_clean_bypass", zero_diff < 1e-5 and max(ch0_diffs.values()) == 0.0,
         {"unity_max_abs_diff_stereo_probe": zero_diff, "chamber_zero_control_diffs": ch0_diffs, "threshold": 1e-5})

    # 6. Multi-SR invariance 44.1/48/96 kHz (P1 on sweep, 1/3 oct 40-12500).
    centers = [40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
               1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500]
    def band_db(x: np.ndarray) -> np.ndarray:
        f, pxx = signal.welch(x, fs=48000, nperseg=8192, noverlap=4096)
        vals = []
        for fc in centers:
            m = (f >= fc / 2 ** (1 / 6)) & (f <= fc * 2 ** (1 / 6))
            vals.append(10.0 * math.log10(float(np.mean(pxx[m])) + 1e-30))
        return np.asarray(vals)
    x44 = signal.resample_poly(sweep_m, 147, 160)
    x96 = signal.resample_poly(sweep_m, 2, 1)
    outs_ms: dict[int, np.ndarray] = {}
    for sr_t, xin in [(44100, x44), (48000, sweep_m), (96000, x96)]:
        y, sr_o, _ = cli_process(xin, sr_t, PRESETS["P1_Concert_Grand"], f"ms_{sr_t}")
        ym = y.mean(axis=1)
        if sr_t == 44100:
            ym = signal.resample_poly(ym, 160, 147)
        elif sr_t == 96000:
            ym = signal.resample_poly(ym, 1, 2)
        outs_ms[sr_t] = ym[:min(len(ym), len(sweep_m))]
    b48 = band_db(outs_ms[48000])
    ms_details = {}
    for sr_t in (44100, 96000):
        d = band_db(outs_ms[sr_t]) - b48
        ms_details[str(sr_t)] = {"max_abs_db": round(float(np.max(np.abs(d))), 3),
                                 "worst_band_hz": centers[int(np.argmax(np.abs(d)))],
                                 "rms_db": round(float(np.sqrt(np.mean(d * d))), 3)}
    worst_ms = max(v["max_abs_db"] for v in ms_details.values())
    gate("multi_sr_invariance_lt_1db", worst_ms < 1.0,
         {"worst_max_abs_db": worst_ms, "threshold_db": 1.0, "cases": ms_details})

    # 7. Diagnostics + perceptual on 3 real DI x P1..P6.
    profiles: dict[str, Any] = {}
    dry_profiles: dict[str, Any] = {}
    for key, _ in TRACKS:
        yd, srd = render_dry(key)
        dry_profiles[key] = ve.evaluate_signal(yd.mean(axis=1), srd)
    for key in [k for k, _ in TRACKS]:
        yd, srd = render_dry(key)
        dry_m = yd.mean(axis=1)
        dry_band = band_share(yd, srd, 180.0, 400.0)
        profiles[key] = {"dry": {
            "sharpness_acum": round(float(dry_profiles[key]["sharpness_acum"]), 4),
            "roughness_asper": round(float(dry_profiles[key]["roughness_asper"]), 4),
            "fluctuation_vacil": round(float(dry_profiles[key]["fluctuation_vacil"]), 4),
            "spectral_centroid_hz": round(float(dry_profiles[key]["spectral_centroid_hz"]), 2),
            "band_180_400_share_pct": round(dry_band, 3),
        }, "presets": {}}
        for pname in PRESETS:
            y, sr_o, meta = render_clip(key, pname)
            prof = ve.evaluate_signal(y.mean(axis=1), sr_o)
            mc = ve.mono_compat_1_3_oct(y[:, 0], y[:, 1], sr_o)
            tr = prof["tristimulus"]
            profiles[key]["presets"][pname] = {
                "sharpness_acum": round(float(prof["sharpness_acum"]), 4),
                "roughness_asper": round(float(prof["roughness_asper"]), 4),
                "fluctuation_vacil": round(float(prof["fluctuation_vacil"]), 4),
                "spectral_centroid_hz": round(float(prof["spectral_centroid_hz"]), 2),
                "T1": round(float(tr.get("T1", 0.0)), 4),
                "T2": round(float(tr.get("T2", 0.0)), 4),
                "T3": round(float(tr.get("T3", 0.0)), 4),
                "side_to_mid_db": round(side_mid_db(y), 3),
                "coloration_db": round(float(mc["spectral_coloration_max_db"]), 4),
                "side_below_120_db": round(float(mc["side_to_mid_below_120hz_db"]), 3),
                "band_180_400_share_pct": round(band_share(y, sr_o, 180.0, 400.0), 3),
                "opto_gr_mean_db": round(float(meta.get("opto_gr_mean_db", 0.0)), 3),
                "sharpness_ratio_vs_dry": round(float(prof["sharpness_acum"] / max(dry_profiles[key]["sharpness_acum"], 1e-9)), 4),
                "centroid_ratio_vs_dry": round(float(prof["spectral_centroid_hz"] / max(dry_profiles[key]["spectral_centroid_hz"], 1e-9)), 4),
            }
    details["corpus_profiles"] = profiles

    all_pv = [p for t in profiles.values() for p in t["presets"].values()]
    worst_sharp = max(float(p["sharpness_acum"]) for p in all_pv)
    gate("sharpness_guard_lt_1p80", worst_sharp < 1.80,
         {"worst_sharpness_acum": round(worst_sharp, 4), "threshold": 1.80,
          "dry": {k: round(float(v["sharpness_acum"]), 4) for k, v in dry_profiles.items()},
          "worst_roughness_asper": round(max(float(p["roughness_asper"]) for p in all_pv), 4),
          "worst_fluctuation_vacil": round(max(float(p["fluctuation_vacil"]) for p in all_pv), 4)})

    # 8. Voicing distinctness on G1_20_rach at fixed P1 working settings.
    g1x, g1sr, _ = my_di["G1_20_rach"]
    vouts = {}
    for vi, vname in enumerate(["PIANO", "CELLO", "ORGAN"]):
        kw = dict(PRESETS["P1_Concert_Grand"]); kw["CORE_VOICING"] = vi
        y, sr_o, _ = cli_process(g1x, g1sr, kw, f"voicing_{vname}")
        vouts[vname] = y.mean(axis=1)
    pows = {}
    mask = None
    for vname, ym in vouts.items():
        f, p = signal.welch(ym, fs=g1sr, nperseg=4096, noverlap=2048)
        pows[vname] = p
        mask = (f >= 80) & (f <= 4000)
    v_pairs = {}
    for a, b in [("PIANO", "CELLO"), ("PIANO", "ORGAN"), ("CELLO", "ORGAN")]:
        d = 10.0 * np.log10((pows[a] + 1e-30) / (pows[b] + 1e-30))
        v_pairs[f"{a}_{b}"] = round(float(np.median(np.abs(d[mask]))), 3)
    v_min = min(v_pairs.values())
    gate("voicing_distinct_gt_1p5db", v_min > 1.5,
         {"min_median_abs_db": v_min, "pairs": v_pairs, "threshold_db": 1.5})

    # 9. SYS_MIX linear crossfade no +3 dB bump at 50%.
    mix_x, mix_sr = load_synth("synth_chord_rach_cm_add9_48k.wav")
    mix_x = stereo(mix_x)[:int(2.0 * SR)]
    y_m0, _, _ = cli_process(mix_x, SR, dict(PRESETS["P1_Concert_Grand"], SYS_MIX=0, SYS_OUTPUT=0), "mix0")
    y_m100, _, _ = cli_process(mix_x, SR, dict(PRESETS["P1_Concert_Grand"], SYS_MIX=100, SYS_OUTPUT=0), "mix100")
    y_m50, _, _ = cli_process(mix_x, SR, dict(PRESETS["P1_Concert_Grand"], SYS_MIX=50, SYS_OUTPUT=0), "mix50")
    s0 = int(0.15 * SR)
    lin50 = 0.5 * y_m0[s0:] + 0.5 * y_m100[s0:]
    diff50 = float(np.max(np.abs(y_m50[s0:] - lin50)))
    rms50 = float(np.sqrt(np.mean(y_m50[s0:] ** 2)))
    rmslin = float(np.sqrt(np.mean(lin50 ** 2)))
    bump_db = 20.0 * math.log10((rms50 + 1e-30) / (rmslin + 1e-30))
    gate("sys_mix_50_no_3db_bump", abs(bump_db) < 0.10 and diff50 < 1e-4,
         {"rms_50_dbfs": round(dbv(rms50), 3), "rms_linear_expected_dbfs": round(dbv(rmslin), 3),
          "bump_db": round(bump_db, 4), "max_abs_diff_vs_linear": diff50, "threshold_bump_db": 0.10})

    # 10. Chromatic 180-400 spread telemetry (synth + real DI), diagnostic.
    chrom, sr_ch = load_synth("synth_chromatic_Csharp1_to_E2_48k.wav")
    chrom_spreads: dict[str, float] = {}
    for vname, vi in [("PIANO", 0), ("CELLO", 1), ("ORGAN", 2)]:
        for label, base in [("chamber100", dict(CORE_WARMTH=0, CORE_CHAMBER=100, ADV_FEEDBACK_BLOOM=0)),
                            ("default", {})]:
            kw = dict(base); kw["CORE_VOICING"] = vi
            y, _, _ = cli_process(chrom, sr_ch, kw, f"chrom_{label}_{vname}")
            chrom_spreads[f"synth_{label}_{vname}"] = round(float(ve.chromatic_180_400_spread_db(y.mean(axis=1), sr_ch)["spread_db"]), 3)
    for pname in PRESETS:
        y, _, _ = cli_process(chrom, sr_ch, PRESETS[pname], f"chrom_{pname}")
        chrom_spreads[f"synth_{pname}"] = round(float(ve.chromatic_180_400_spread_db(y.mean(axis=1), sr_ch)["spread_db"]), 3)
    for key, _ in TRACKS:
        for pname in ["P1_Concert_Grand", "P3_Solo_Cello", "P5_Cathedral_Organ"]:
            y, sr_o, _ = render_clip(key, pname)
            chrom_spreads[f"my_di_{key}_{pname}"] = round(float(ve.chromatic_180_400_spread_db(y.mean(axis=1), sr_o)["spread_db"]), 3)
    details["chromatic_180_400_spread_db"] = chrom_spreads
    details["chromatic_spread_worst_synth_db"] = max(v for k, v in chrom_spreads.items() if k.startswith("synth_"))
    details["chromatic_spread_worst_my_di_db"] = max(v for k, v in chrom_spreads.items() if k.startswith("my_di_"))

    # 11. Compact C++ audition WAVs via CLI (8 files, RMS -18 dBFS, peak <= -1 dBFS).
    aud_manifest: dict[str, Any] = {}
    def match_aud(y: np.ndarray, sr_o: int) -> tuple[np.ndarray, dict[str, Any]]:
        target = 10.0 ** (AUD_RMS_DBFS / 20.0)
        ceil = 10.0 ** (AUD_PEAK_CEIL_DBFS / 20.0)
        z = np.asarray(y, dtype=np.float64).copy()
        # Iterative loudness matching with a transparent tanh peak ceiling for
        # high-crest dry takes (keeps the file at -18.0 dBFS RMS and <= -1 dBFS).
        for _ in range(24):
            rms = float(np.sqrt(np.mean(z ** 2)))
            z *= target / max(rms, 1e-12)
            ax = np.abs(z)
            over = ax > ceil
            if not np.any(over):
                break
            z = np.where(over, np.sign(z) * ceil * np.tanh(ax / ceil), z)
        out = z.astype(np.float32)
        return out, {"rms_dbfs": round(dbv(float(np.sqrt(np.mean(out.astype(np.float64) ** 2)))), 3),
                     "peak_dbfs": round(dbv(float(np.max(np.abs(out)))), 3), "sr": int(sr_o),
                     "frames": int(len(out)), "channels": 2}
    aud_specs = [
        ("G1_20_rach", "00_DRY", None),
        ("G1_20_rach", "01_PIANO_55_50", dict(CORE_VOICING=0, CORE_WARMTH=55, CORE_CHAMBER=50)),
        ("G1_20_rach", "02_CELLO_55_55", dict(CORE_VOICING=1, CORE_WARMTH=55, CORE_CHAMBER=55)),
        ("G1_20_rach", "03_ORGAN_60_55", dict(CORE_VOICING=2, CORE_WARMTH=60, CORE_CHAMBER=55)),
        ("G2_tsvetok_melody", "00_DRY", None),
        ("G2_tsvetok_melody", "01_PIANO_55_50", dict(CORE_VOICING=0, CORE_WARMTH=55, CORE_CHAMBER=50)),
        ("G2_tsvetok_melody", "02_CELLO_55_55", dict(CORE_VOICING=1, CORE_WARMTH=55, CORE_CHAMBER=55)),
        ("G2_tsvetok_melody", "03_ORGAN_60_55", dict(CORE_VOICING=2, CORE_WARMTH=60, CORE_CHAMBER=55)),
    ]
    aud_ok = True
    for clip, label, kw in aud_specs:
        xin, srin, _ = my_di[clip]
        if kw is None:
            y = xin
            prog = {"CORE_WARMTH": 0, "CORE_CHAMBER": 0}
            # Route dry through CLI at zero percent to prove direct CLI render.
            y, _, _ = cli_process(y, srin, prog, f"aud_{clip}_{label}")
        else:
            y, _, _ = cli_process(xin, srin, kw, f"aud_{clip}_{label}")
        yn, ym = match_aud(y, srin)
        fn = f"{clip}_{label}.wav"
        sf.write(str(AUD / fn), yn, srin, subtype="FLOAT")
        # Independent numeric verification of the written file.
        chk, scr = sf.read(str(AUD / fn), always_2d=True)
        info = sf.info(str(AUD / fn))
        good = (scr == 48000 and chk.shape[1] == 2 and info.subtype == "FLOAT"
                and np.all(np.isfinite(chk)) and float(np.max(np.abs(chk))) <= 10.0 ** (-1.0 / 20.0) + 1e-4
                and abs(dbv(float(np.sqrt(np.mean(chk.astype(np.float64) ** 2)))) - AUD_RMS_DBFS) <= 0.05)
        aud_ok = aud_ok and good
        aud_manifest[fn] = {**ym, "clip": clip, "params": kw if kw else "dry", "verified": good}
    gate("audition_wavs_8_float32_rms18_peak", aud_ok and 8 <= len(aud_manifest) <= 10,
         {"count": len(aud_manifest), "rms_target_dbfs": AUD_RMS_DBFS,
          "peak_ceiling_dbfs": AUD_PEAK_CEIL_DBFS, "files": aud_manifest})
    details["audition_manifest"] = aud_manifest

    # Telemetry summary.
    for g in gates.values():
        g["status"] = "PASS" if g.get("pass") else "FAIL"
    details["elapsed_s"] = round(time.time() - t0, 2)
    passed = sum(1 for g in gates.values() if g["pass"])
    summary = {"passed": passed, "failed": len(gates) - passed, "total": len(gates),
               "all_pass": passed == len(gates)}
    report = {"iteration": "2B", "generated_by": "src/scripts/validate_iter_2b.py",
              "version": "0.2.0", "gates": gates, "summary": summary, "diagnostics": details}
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT_JSON), "summary": summary,
                      "gates": {k: v["status"] for k, v in gates.items()}}, ensure_ascii=False, indent=2))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
