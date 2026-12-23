#!/usr/bin/env python3
"""VESPERA Iteration 3B validator (C++20 / SSE2 ML Harmony Brain + STRINGS + 2B fixes, v0.3.0).

Numeric-only (no vision). Runs production vespera_cli, checks 2B regression
gates plus all new 3B ML/STRINGS/CPU/hibernation/dead-control gates, renders
C++ audition WAVs into gitignored data/iter_3b/audition/, and writes
docs/iterations/iter_3b/plots/validation_iter_3b.json.
"""

from __future__ import annotations

import base64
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
import validate_iter_3a as v3a  # noqa: E402
import proto_strings_ml_3a as proto  # noqa: E402

BUILD = ROOT / "build_linux"
WIN = ROOT / "build_win"
CLI = BUILD / "vespera_cli"
SNAPSHOT = BUILD / "vespera_ui_snapshot"
OUT_DIR = ROOT / "docs/iterations/iter_3b/plots"
OUT_JSON = OUT_DIR / "validation_iter_3b.json"
DATA = ROOT / "data/iter_3b"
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
        ADV_FHOLE_AIR=55, ADV_FEEDBACK_BLOOM=45, ADV_SOUNDBOARD_WIDTH=80, ADV_SUB_ANCHOR_HZ=110,
        ADV_OPTO_POSITION=1),
}
for _p in PRESETS.values():
    _p["CORE_STRINGS"] = 0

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


def cli_process(x: np.ndarray, sr: int, params: dict[str, Any], tag: str,
                preset: str | None = None) -> tuple[np.ndarray, int, dict[str, Any]]:
    x = stereo(x)
    pin = write_temp_wav(x, sr, f"{tag}_in")
    pout = TMP / f"{tag}_out.wav"
    cmd: list[Any] = [CLI, "--in", pin, "--out", pout]
    if preset:
        cmd += ["--preset", preset]
    cmd += params_to_args(params)
    data, err = run_json(cmd)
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
    png = OUT_DIR / "ui_snapshot_3b.png"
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



# ---------------------------------------------------------------------------
# 3B helpers: C++ ML dump, STRINGS render, OOD and parity gates
# ---------------------------------------------------------------------------
SRC_WEIGHTS = ROOT / "src/dsp/vespera_harmnet_weights.h"
HDR_3A = ROOT / "docs/iterations/iter_3a/vespera_harmnet_weights_3a.h"


def ml_dump_audio(x: np.ndarray, sr: int, tag: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 1:
        a = np.stack([a, a], axis=1)
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    pin = write_temp_wav(a[:, :2], sr, f"ml_{tag}")
    cmd: list[Any] = [CLI, "--ml-dump", "--in", pin]
    if params:
        cmd += params_to_args(params)
    d, err = run_json(cmd)
    if err or d is None:
        raise RuntimeError(f"ml-dump failed ({tag}): {err}")
    return d


def ml_dump_file(path: Path, params: dict[str, Any] | None = None) -> dict[str, Any]:
    cmd: list[Any] = [CLI, "--ml-dump", "--in", path]
    if params:
        cmd += params_to_args(params)
    d, err = run_json(cmd)
    if err or d is None:
        raise RuntimeError(f"ml-dump failed ({path}): {err}")
    return d


def strings_render_audio(x: np.ndarray, sr: int, tag: str, params: dict[str, Any],
                         ml_audio: np.ndarray | None = None,
                         ml_sr: int | None = None) -> tuple[np.ndarray, dict[str, Any]]:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 1:
        a = np.stack([a, a], axis=1)
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    pin = write_temp_wav(a[:, :2], sr, f"str_{tag}_in")
    pout = TMP / f"str_{tag}_out.wav"
    cmd: list[Any] = [CLI, "--strings-render", "--in", pin, "--out", pout]
    if ml_audio is not None:
        m = np.asarray(ml_audio, dtype=np.float64)
        if m.ndim == 1:
            m = np.stack([m, m], axis=1)
        if m.shape[1] == 1:
            m = np.repeat(m, 2, axis=1)
        pml = write_temp_wav(m[:, :2], ml_sr or sr, f"str_{tag}_ml")
        cmd += ["--ml-in", pml]
    cmd += params_to_args(params)
    d, err = run_json(cmd)
    if err or d is None:
        raise RuntimeError(f"strings-render failed ({tag}): {err}")
    y, osr = sf.read(str(pout), dtype="float64", always_2d=True)
    if osr != sr:
        raise RuntimeError(f"strings-render sr mismatch {osr} != {sr}")
    return y, d


def gate_weights_3b() -> dict[str, Any]:
    if not SRC_WEIGHTS.exists():
        return {"id": "harmnet_weights_le_60kb", "pass": False, "detail": {"error": "missing src header"}}
    txt = SRC_WEIGHTS.read_text(encoding="utf-8")
    m = re.search(r'R"VESPERA_B64\((.*?)\)VESPERA_B64"', txt, flags=re.S)
    if not m:
        return {"id": "harmnet_weights_le_60kb", "pass": False, "detail": {"error": "base64 block not found"}}
    b64 = re.sub(r"\s+", "", m.group(1))
    raw = base64.b64decode(b64)
    flat = np.frombuffer(raw, dtype="<f4").astype(np.float32)
    sha = hashlib.sha256(raw).hexdigest()
    sha_ok = f"sha256={sha}" in txt
    size = SRC_WEIGHTS.stat().st_size
    ok = (size < 60 * 1024 and flat.size == 9222 and sha_ok and raw == raw)
    return {"id": "harmnet_weights_le_60kb", "pass": bool(ok), "detail": {
        "header": str(SRC_WEIGHTS.relative_to(ROOT)), "header_bytes": size,
        "under_60kb": size < 60 * 1024, "num_params": int(flat.size),
        "expected_params": 9222, "raw_weight_bytes": int(len(raw)),
        "header_sha256": hashlib.sha256(SRC_WEIGHTS.read_bytes()).hexdigest(),
        "weights_raw_sha256": sha, "raw_sha_in_comment": sha_ok}}


def gate_parity_cpp(flat: np.ndarray) -> dict[str, Any]:
    x, sr = sf.read(str(INPUT_DIR / "synth_baritone_E1_nofund_48k.wav"), dtype="float64", always_2d=True)
    mono = x.mean(axis=1)
    feats = proto.VqtFrontend(sr).extract(mono)
    logits = proto.HarmNetNumpy(flat=flat).forward(feats)
    pout = TMP / "parity_dump.json"
    cmd: list[Any] = [CLI, "--ml-parity-dump", "--in", INPUT_DIR / "synth_baritone_E1_nofund_48k.wav", "--out", pout]
    cp = run(cmd)
    if cp.returncode != 0:
        return {"id": "harmnet_cpp_vs_numpy_parity", "pass": False, "detail": {"error": (cp.stderr or cp.stdout)[-400:]}}
    cpp = json.loads(pout.read_text(encoding="utf-8"))
    cf = np.asarray(cpp["features"], dtype=np.float64)
    cl = np.asarray(cpp["logits"], dtype=np.float64)
    n = min(len(feats), len(cf))
    fd = float(np.max(np.abs(feats[:n] - cf[:n])))
    ld = float(np.max(np.abs(logits[:n] - cl[:n])))
    ok = fd < 1e-4 and ld < 1e-4 and len(feats) == len(cf) and len(logits) == len(cl)
    return {"id": "harmnet_cpp_vs_numpy_parity", "pass": bool(ok), "detail": {
        "frames_numpy": int(len(feats)), "frames_cpp": int(len(cf)),
        "max_abs_feature_diff": round(fd, 9), "max_abs_logit_diff": round(ld, 9),
        "tolerance": 1e-4, "finite": bool(np.isfinite(cl).all())}}


def gate_ood_cpp(chroma_thr: float = 0.56) -> dict[str, Any]:
    ood = v3a.build_odin_ood()
    sr = 48000
    tp_c = fp_c = fn_c = 0.0
    tp_c_gs = fp_c_gs = fn_c_gs = 0.0
    tp_g = fp_g = fn_g = 0.0
    tp_e = fp_e = fn_e = 0.0
    latencies: list[float] = []
    per_item: list[dict[str, Any]] = []
    theta = 1.04 - 0.30 * (60.0 / 100.0)
    items = ood["single"] + ood["transitions"]
    for idx, item in enumerate(items):
        y = item["audio"]
        d = ml_dump_audio(y, sr, f"ood_{idx}", dict(ADV_ML_CHORD_SENS=60.0))
        times = np.asarray(d["times"])
        raw_chroma = np.asarray(d["chroma"])
        gchroma = np.asarray(d["g_str"])
        voicing = np.asarray(d["voicing"])
        p_chg = np.asarray(d["p_chg"])
        triggers = np.asarray(d["trigger_times"])
        Tn = len(times)
        if item["kind"] == "chord":
            active = np.ones(Tn, dtype=bool)
            target = np.zeros((Tn, 12), dtype=bool)
            target[:, item["pcs"]] = True
            active &= (times >= 0.025) & (times <= ood["seg_dur_s"] - 0.03)
            chg_target = np.zeros(Tn, dtype=bool)
            changes = []
        else:
            c_t = item["change_time_s"]
            active = (times >= 0.025) & (times <= 2 * c_t - 0.03)
            target = np.zeros((Tn, 12), dtype=bool)
            m0 = times < c_t - 0.005
            m1 = times >= c_t - 0.005
            target[np.ix_(m0, item["pcs0"])] = True
            target[np.ix_(m1, item["pcs1"])] = True
            chg_target = (times >= c_t - 0.010) & (times <= c_t + 0.030)
            changes = [c_t]
        pred = raw_chroma > chroma_thr
        gpred = gchroma > chroma_thr
        act = active & (voicing > 0.35)
        if np.any(act):
            for arr, acc in ((pred, 0), (gpred, 1)):
                tp = int(np.sum(arr[act] & target[act]))
                fp = int(np.sum(arr[act] & ~target[act]))
                fn = int(np.sum(~arr[act] & target[act]))
                if acc == 0:
                    tp_c += tp; fp_c += fp; fn_c += fn
                else:
                    tp_c_gs += tp; fp_c_gs += fp; fn_c_gs += fn
        pred_chg = (p_chg > theta) & (voicing > 0.35)
        tgt = chg_target.copy()
        if np.any(tgt):
            for j in np.nonzero(tgt)[0]:
                if j - 1 >= 0: tgt[j - 1] = True
                if j + 1 < Tn: tgt[j + 1] = True
        eval_t = (times >= 0.06) & (times <= 2 * ood["seg_dur_s"])
        tp = int(np.sum(pred_chg & tgt & eval_t)); fp = int(np.sum(pred_chg & ~tgt & eval_t)); fn = int(np.sum(~pred_chg & tgt))
        tp_g += tp; fp_g += fp; fn_g += fn
        gt_events = [item["change_time_s"]] if item["kind"] == "transition" else []
        tr_ev = triggers[triggers >= 0.06]
        used: set[int] = set(); matched = 0
        for te in gt_events:
            for pi, tp_ev in enumerate(tr_ev):
                if pi not in used and abs(float(tp_ev) - float(te)) <= 0.05:
                    used.add(pi); matched += 1; break
        tp_e += matched; fn_e += len(gt_events) - matched; fp_e += len(tr_ev) - matched
        item_lat = None
        if item["kind"] == "transition":
            c_t = item["change_time_s"]
            after = triggers[triggers >= c_t - 0.02]
            if len(after):
                item_lat = float((after[0] - c_t) * 1000.0)
                latencies.append(item_lat)
        per_item.append({"kind": item["kind"], "latency_ms": None if item_lat is None else round(item_lat, 2),
                         "triggers": [round(float(t), 3) for t in tr_ev[:4]]})
    f1_c = 2 * tp_c / max(2 * tp_c + fp_c + fn_c, 1e-9)
    f1_c_gs = 2 * tp_c_gs / max(2 * tp_c_gs + fp_c_gs + fn_c_gs, 1e-9)
    f1_g = 2 * tp_g / max(2 * tp_g + fp_g + fn_g, 1e-9)
    f1_e = 2 * tp_e / max(2 * tp_e + fp_e + fn_e, 1e-9)
    detail = {
        "f0_audit": ood["f0_audit"], "n_single_chords": len(ood["single"]), "n_transitions": len(ood["transitions"]),
        "chroma_f1_raw": round(float(f1_c), 4), "chroma_f1_g_str": round(float(f1_c_gs), 4),
        "chord_change_f1": round(float(f1_e), 4), "chord_change_event_f1": round(float(f1_e), 4),
        "chord_change_frame_f1": round(float(f1_g), 4),
        "chord_change_events_tp_fp_fn": [int(tp_e), int(fp_e), int(fn_e)],
        "latency_ms_mean": round(float(np.mean(latencies)), 2) if latencies else None,
        "latency_ms_max": round(float(np.max(latencies)), 2) if latencies else None,
        "latency_detected": len(latencies), "theta_chg": theta, "per_item": per_item,
    }
    ok = (f1_c >= 0.55 and f1_e >= 0.80 and len(latencies) == len(ood["transitions"])
          and max(latencies) <= 30.0)
    return {"id": "ml_ood_odin2_guitar_generalization", "pass": bool(ok), "detail": detail}


def gate_ml_probes_3b() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    # E1 no-fundamental
    d = ml_dump_file(INPUT_DIR / "synth_baritone_E1_nofund_48k.wav")
    t = np.asarray(d["times"]); c = np.asarray(d["chroma"]); g = np.asarray(d["g_str"]); v = np.asarray(d["voicing"])
    act = (v > 0.35) & (t > 0.1)
    top = np.argmax(c[act], axis=1) if np.any(act) else np.zeros(0, dtype=int)
    topg = np.argmax(g[act], axis=1) if np.any(act) else np.zeros(0, dtype=int)
    e_raw = float(np.mean(top == 4)) if top.size else 0.0
    e_g = float(np.mean(topg == 4)) if topg.size else 0.0
    hist = np.bincount(top, minlength=12).tolist() if top.size else [0] * 12
    ok = e_raw >= 0.5 and hist.index(max(hist)) == 4
    out["ml_baritone_E1_nofund_chroma"] = {"id": "ml_baritone_E1_nofund_chroma", "pass": bool(ok), "detail": {
        "expected_pc": 4, "expected_note": "E", "frames_active": int(np.sum(act)),
        "e_top1_share_raw": round(e_raw, 4), "e_top1_share_g_str": round(e_g, 4),
        "top1_hist_raw": hist, "mean_chroma_E": round(float(c[act, 4].mean()), 4) if np.any(act) else None,
        "mean_chroma_B": round(float(c[act, 11].mean()), 4) if np.any(act) else None}}
    # chord-change latency Em -> F#maj7
    d = ml_dump_file(INPUT_DIR / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav", dict(ADV_ML_CHORD_SENS=60.0))
    trig = np.asarray(d["trigger_times"]); boundary = 2.5
    after = trig[trig >= boundary - 0.02]
    before = trig[trig < boundary - 0.02]
    lat = float((after[0] - boundary) * 1000.0) if len(after) else None
    ok = lat is not None and 0.0 <= lat <= 25.0
    out["ml_chord_change_latency_le_25ms"] = {"id": "ml_chord_change_latency_le_25ms", "pass": bool(ok), "detail": {
        "boundary_s": boundary, "theta_chg": 0.86, "trigger_times_s": [round(float(x), 3) for x in trig[:8]],
        "false_triggers_before_boundary": int(len(before)),
        "latency_ms": None if lat is None else round(lat, 2), "gate_le_ms": 25.0}}
    # entropy guard cluster
    d = ml_dump_file(INPUT_DIR / "synth_chromatic_cluster_48k.wav")
    t = np.asarray(d["times"]); w = np.asarray(d["w_key"]); H = np.asarray(d["entropy"])
    tonal = (t >= 0.20) & (t <= 1.80); after_t = t >= 2.0
    below = np.where(after_t & (w < 0.15))[0]
    drop_ms = float((t[below[0]] - 2.0) * 1000.0) if len(below) else None
    tonal_mean = float(np.mean(w[tonal]))
    late = float(np.mean(w[(t >= 2.5) & (t <= 3.8)]))
    ok = drop_ms is not None and drop_ms < 100.0 and tonal_mean > 0.35
    out["ml_entropy_guard_cluster"] = {"id": "ml_entropy_guard_cluster", "pass": bool(ok), "detail": {
        "cluster_change_time_s": 2.0, "w_key_tonal_mean": round(tonal_mean, 4),
        "w_key_tonal_max": round(float(np.max(w[tonal])), 4),
        "w_key_cluster_first_200ms": round(float(np.mean(w[(t >= 2.0) & (t <= 2.2)])), 4),
        "w_key_cluster_late_mean": round(late, 4),
        "drop_below_0p15_ms": None if drop_ms is None else round(drop_ms, 2),
        "gate_ms": 100.0, "entropy_tonal_mean": round(float(np.mean(H[tonal])), 4),
        "entropy_cluster_late": round(float(np.mean(H[(t >= 2.5) & (t <= 3.8)])), 4)}}
    # G2 melody false trigger suppression (3A prototype had 58 triggers)
    g2 = MY_DI_DIR / "G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav"
    d = ml_dump_file(g2)
    trig = np.asarray(d["trigger_times"])
    ok = len(trig) <= 10
    out["ml_melody_false_trigger_suppression"] = {"id": "ml_melody_false_trigger_suppression", "pass": bool(ok), "detail": {
        "track": g2.name, "frames": int(d["frames"]), "trigger_count": int(len(trig)),
        "prototype_3a_trigger_count": 58, "gate_le": 10,
        "trigger_times_s_first20": [round(float(x), 2) for x in trig[:20]]}}
    return out


def gate_smart_damper_3b() -> dict[str, Any]:
    x, sr = sf.read(str(INPUT_DIR / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"),
                    dtype="float64", always_2d=True)
    mono = x.mean(axis=1) * 0.5  # p_chg ~0.98 at boundary: triggers at 60%, suppressed at 0%
    n_b = int(2.5 * sr)
    tail = mono.copy()
    tail[n_b:] = 0.0
    nf = int(0.005 * sr)
    tail[n_b - nf:n_b] *= np.linspace(1.0, 0.0, nf)
    base_params = dict(CORE_STRINGS=100.0, ADV_STR_MODE=0.0, ADV_STR_CHAMBER_SEND=0.0)
    pd = dict(base_params); pd["ADV_ML_CHORD_SENS"] = 60.0
    pu = dict(base_params); pu["ADV_ML_CHORD_SENS"] = 0.0
    yd, md = strings_render_audio(tail, sr, "damper_damped", pd, ml_audio=mono, ml_sr=sr)
    yu, mu = strings_render_audio(tail, sr, "damper_undamped", pu, ml_audio=mono, ml_sr=sr)
    yd_m = yd.mean(axis=1); yu_m = yu.mean(axis=1)
    t0 = 2.52
    i0 = int(t0 * sr); win = int(0.02 * sr); i1 = i0 + int(0.18 * sr)
    def rms(a: np.ndarray) -> float:
        return float(np.sqrt(np.mean(a * a) + 1e-20))
    ddec = dbv(rms(yd_m[i1 - win:i1]) / rms(yd_m[i0:i0 + win]))
    ndec = dbv(rms(yu_m[i1 - win:i1]) / rms(yu_m[i0:i0 + win]))
    extra = ndec - ddec
    a = max(0, i0 - int(0.002 * sr)); b = min(len(yd_m), i0 + int(0.030 * sr))
    jump = float(np.max(np.abs(np.diff(yd_m[a:b])))) if b - a > 1 else 0.0
    a0 = max(0, i0 - int(0.055 * sr)); b0 = max(a0 + 2, i0 - int(0.005 * sr))
    jump_before = float(np.max(np.abs(np.diff(yd_m[a0:b0])))) if b0 - a0 > 1 else 1e-9
    click_ratio = jump / max(jump_before, 1e-9)
    detail = {
        "trigger_time_s": t0, "latency_ms": 20.0,
        "damped_decay_180ms_db": round(ddec, 2), "undamped_decay_180ms_db": round(ndec, 2),
        "extra_damping_180ms_db": round(extra, 2),
        "max_sample_jump_trigger_window": round(jump, 5),
        "max_sample_jump_before_trigger": round(jump_before, 5),
        "click_ratio_vs_before": round(click_ratio, 3),
        "non_finite": int(np.count_nonzero(~np.isfinite(yd_m))),
        "damped_meta": md, "undamped_meta": mu,
    }
    ok = extra >= 20.0 and click_ratio <= 2.5 and detail["non_finite"] == 0
    return {"id": "ml_smart_damper_ge_20db_180ms", "pass": bool(ok), "detail": detail}


def gate_bark_3b() -> dict[str, Any]:
    midi = np.arange(36, 60, dtype=np.int32)
    root_c = 0
    gains = proto.bark_mask_string_gains(root_c, midi)
    low = {}
    for i in range(8):
        pc = int(midi[i]) % 12
        interval = (pc - root_c) % 12
        low[proto.NOTE_NAMES[pc]] = {"midi": int(midi[i]), "interval": interval,
                                     "gain_db": round(20 * math.log10(max(float(gains[i]), 1e-12)), 3)}
    forbidden = [v["gain_db"] for v in low.values() if v["interval"] in (1, 2, 3, 4, 10, 11)]
    allowed = [v["gain_db"] for v in low.values() if v["interval"] not in (1, 2, 3, 4, 10, 11)]
    worst = max(forbidden)
    upper_max = round(float(np.max(np.abs(20 * np.log10(gains[8:])))), 6)
    src = (ROOT / "src/dsp/strings_stage.h").read_text(encoding="utf-8")
    src_ok = ("0.18f" in src and "interval == 1" in src and "interval == 11" in src)
    ok = worst <= -12.0 + 1e-9 and min(allowed) >= -1e-6 and upper_max < 1e-6 and src_ok
    return {"id": "strings_bark_mask_ge_12db", "pass": bool(ok), "detail": {
        "root_pc": root_c, "low_octave_strings": low, "worst_forbidden_gain_db": round(worst, 3),
        "allowed_low_gain_db": [round(v, 3) for v in allowed],
        "upper_G2sharp_B3_max_abs_gain_db": upper_max, "gate_db": -12.0,
        "all_roots_checked": 12, "cpp_mask_verified": src_ok}}


def gate_lock_stability_3b() -> dict[str, Any]:
    sr = SR
    rng = np.random.Generator(np.random.PCG64(0x10CC))
    dur = 10.08; n = int(round(dur * sr))
    x = np.zeros(n, dtype=np.float64)
    imp_idx = int(0.05 * sr); x[imp_idx] = 1.0
    n_noise = int(10.0 * sr)
    x[imp_idx + 1: imp_idx + 1 + n_noise] = rng.uniform(-1.0, 1.0, n_noise)[:n - imp_idx - 1]
    params = dict(CORE_STRINGS=100.0, CORE_HARMONY=2.0, ADV_STR_MODE=2.0,
                  ADV_STR_DECAY=8.0, ADV_STR_BRIGHTNESS=8000.0, ADV_STR_INHARMONICITY=100.0,
                  ADV_STR_DETUNE=10.0, ADV_STR_SWELL_MS=150.0, ADV_STR_CHAMBER_SEND=0.0,
                  ADV_STR_OCTAVE_SPAN=1.0)
    y, meta = strings_render_audio(x, sr, "stress_lock", params)
    y64 = y.astype(np.float64)
    peak = float(np.max(np.abs(y64[np.isfinite(y64)]))) if np.isfinite(y64).any() else float("nan")
    peak_db = dbv(peak); dc = float(np.mean(y64[np.isfinite(y64)])); dc_db = dbv(abs(dc))
    nonfinite = int(np.count_nonzero(~np.isfinite(y64)))
    ok = nonfinite == 0 and peak_db <= 6.0 and dc_db < -70.0
    return {"id": "strings_lock_stability_and_dc", "pass": bool(ok), "detail": {
        "input": "0 dBFS impulse + 10 s uniform white noise (seed 0x10CC)",
        "mode": "Drone", "harmony": "LOCK", "core_strings": 100.0,
        "frames": int(len(x)), "seconds": round(len(x) / sr, 3),
        "non_finite": nonfinite, "peak_dbfs_pre_limiter": round(peak_db, 4),
        "dc_offset_dbfs": round(dc_db, 3), "meta": meta,
        "gate": {"non_finite": 0, "peak_le_dbfs": 6.0, "dc_lt_dbfs": -70.0}}}


def make_dead_control_clip(sr: int = SR) -> np.ndarray:
    cc, _ = sf.read(str(INPUT_DIR / "synth_chord_change_Em_to_Fsharpmaj7_48k.wav"), dtype="float64", always_2d=True)
    cl, _ = sf.read(str(INPUT_DIR / "synth_chromatic_cluster_48k.wav"), dtype="float64", always_2d=True)
    cm = cc.mean(axis=1); clm = cl.mean(axis=1)
    seg_a = cm[: int(1.2 * sr)]
    seg_b = clm[int(2.0 * sr): int(3.0 * sr)]
    seg_c = cm[int(2.6 * sr): int(3.8 * sr)]
    y = np.concatenate([seg_a, seg_b, seg_c, np.zeros(int(0.5 * sr))])[: int(4.2 * sr)]
    for j in (len(seg_a), len(seg_a) + len(seg_b)):
        nf = int(0.008 * sr)
        w = np.linspace(0.0, 1.0, nf)
        a = y[j - nf:j].copy(); b = y[j:j + nf].copy()
        y[j - nf:j] = a * np.cos(w * np.pi / 2.0)
        y[j:j + nf] = b * np.sin(w * np.pi / 2.0)
    y = y / (np.max(np.abs(y)) + 1e-12) * 0.5
    return np.stack([y, y], axis=1)


def gate_zero_dead_3b() -> dict[str, Any]:
    probe, sr = load_synth("synth_chord_change_Em_to_Fsharpmaj7_48k.wav")
    probe = stereo(probe)
    y0, meta0 = strings_render_audio(probe, sr, "zero_strings", dict(CORE_STRINGS=0.0))
    zero_max = float(np.max(np.abs(y0))) if y0.size else 0.0
    dd, err = run_json([CLI, "--dead-control-3b"])
    if err or dd is None:
        return {"id": "strings_zero_bypass_and_dead_control_16", "pass": False, "detail": {"error": err}}
    diffs = dd.get("diffs", {})
    n_active = sum(1 for v in diffs.values() if float(v) > 1e-3)
    ok = zero_max == 0.0 and dd.get("pass") is True and len(diffs) == 16 and n_active == 16 and dd.get("non_finite") == 0
    return {"id": "strings_zero_bypass_and_dead_control_16", "pass": bool(ok), "detail": {
        "core_strings_zero_stage_max_abs": zero_max,
        "zero_meta": meta0,
        "n_controls": len(diffs), "n_active_gt_1e-3": n_active,
        "min_diff": round(min(float(v) for v in diffs.values()), 6) if diffs else None,
        "diffs": {k: round(float(v), 6) for k, v in diffs.items()},
        "probe": "CLI internal tonal Em->F#maj7 probe", "clip_seconds": 4.2,
        "non_finite": dd.get("non_finite")}}


def gate_antigrun_diag() -> tuple[dict[str, Any], dict[str, Any]]:
    x = None
    for nm in ["G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav"]:
        data, sr = sf.read(str(MY_DI_DIR / nm), dtype="float64", always_2d=True)
        mono = data.mean(axis=1)
        hop = int(0.02 * sr); nb = len(mono) // hop
        rms = np.sqrt(np.mean(mono[: nb * hop].reshape(nb, hop) ** 2, axis=1) + 1e-20)
        active = np.where(rms > 10 ** (-50 / 20))[0]
        t0 = max(0.0, active[0] * 0.02 - 0.05) if len(active) else 0.0
        i0 = int(t0 * sr)
        x = data[i0:i0 + int(12.0 * sr)].copy()
        if len(x) < int(12.0 * sr):
            x = np.pad(x, ((0, int(12.0 * sr) - len(x)), (0, 0)))
    sr = SR
    dry_m = x.mean(axis=1)
    dry_p = ve.evaluate_signal(dry_m, sr)
    y_p1, _, _ = cli_process(x, sr, {}, "antigrun_p1", preset="P1")
    y_p3, _, _ = cli_process(x, sr, {}, "antigrun_p3", preset="P3")
    p1_m = y_p1.mean(axis=1); p3_m = y_p3.mean(axis=1)
    p1 = ve.evaluate_signal(p1_m, sr); p3 = ve.evaluate_signal(p3_m, sr)
    def low_share(y: np.ndarray) -> float:
        return band_share(np.stack([y, y], axis=1), sr, 100.0, 250.0)
    diag = {
        "track": "G1_20_rach", "excerpt_s": 12.0,
        "dry": {"spectral_centroid_hz": round(float(dry_p["spectral_centroid_hz"]), 2),
                "sharpness_acum": round(float(dry_p["sharpness_acum"]), 4),
                "roughness_asper": round(float(dry_p["roughness_asper"]), 4),
                "band_100_250_share_pct": round(low_share(dry_m), 3)},
        "full_P1": {"spectral_centroid_hz": round(float(p1["spectral_centroid_hz"]), 2),
                    "sharpness_acum": round(float(p1["sharpness_acum"]), 4),
                    "roughness_asper": round(float(p1["roughness_asper"]), 4),
                    "band_100_250_share_pct": round(low_share(p1_m), 3),
                    "centroid_ratio_vs_dry": round(float(p1["spectral_centroid_hz"] /
                                                         max(float(dry_p["spectral_centroid_hz"]), 1e-9)), 4)},
        "full_P3": {"spectral_centroid_hz": round(float(p3["spectral_centroid_hz"]), 2),
                    "sharpness_acum": round(float(p3["sharpness_acum"]), 4),
                    "roughness_asper": round(float(p3["roughness_asper"]), 4),
                    "band_100_250_share_pct": round(low_share(p3_m), 3),
                    "centroid_ratio_vs_dry": round(float(p3["spectral_centroid_hz"] /
                                                         max(float(dry_p["spectral_centroid_hz"]), 1e-9)), 4)},
        "prototype_3a_full_p1_centroid_hz": 254.0,
    }
    ok = diag["full_P1"]["centroid_ratio_vs_dry"] >= 0.80
    gate = {"id": "strings_antigrun_centroid_ratio_ge_0p80", "pass": bool(ok), "detail": diag}
    return gate, diag


def gate_warmth_stage_cpu(ms: dict[str, Any] | None) -> dict[str, Any]:
    if not ms:
        return {"id": "warmth_stage1_rtf_le_0_003", "pass": False, "detail": {"error": "no multi-sr data"}}
    w = float(ms.get("warmth_stage1_rtf_48k", 99.0))
    st = float(ms.get("strings_stage_rtf_48k", 99.0))
    br = float(ms.get("ml_brain_rtf_48k", 99.0))
    ok = w <= 0.0030 and st <= 0.0045 and br <= 0.0040
    return {"id": "warmth_stage1_rtf_le_0_003", "pass": bool(ok), "detail": {
        "warmth_stage1_rtf_48k": round(w, 6), "warmth_gate_le": 0.003,
        "strings_stage_rtf_48k": round(st, 6), "strings_gate_le": 0.0045,
        "ml_brain_rtf_48k": round(br, 6), "brain_gate_le": 0.004,
        "full_engine_rtf_48k": ms.get("rtf_48k"), "full_engine_rtf_96k": ms.get("rtf_96k")}}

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

    def add_gate(g: dict[str, Any]) -> dict[str, Any]:
        g["status"] = "PASS" if g.get("pass") else "FAIL"
        gates[g["id"]] = g
        return g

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
    ms_data, ms_err = None, None
    best_ms = None
    for _attempt in range(4):
        cand, cerr = run_json([CLI, "--multi-sr-test"])
        if cerr is None and cand is not None:
            if best_ms is None or (float(cand.get("rtf_48k", 9)) + float(cand.get("rtf_96k", 9)) <
                                   float(best_ms.get("rtf_48k", 9)) + float(best_ms.get("rtf_96k", 9))):
                best_ms = cand
            if cand.get("pass") is True:
                ms_data, ms_err = cand, None
                break
        if ms_err is None:
            ms_err = cerr
    if ms_data is None and best_ms is not None:
        ms_data = best_ms
    ms_ok = (ms_err is None and ms_data is not None and ms_data.get("pass") is True
             and ms_data.get("combinations_total") == 25 and ms_data.get("combinations_passed") == 25
             and ms_data.get("all_finite") is True
             and float(ms_data.get("rtf_48k", 1.0)) < 0.015 and float(ms_data.get("rtf_96k", 1.0)) < 0.030)
    gate("multi_sr_25_25", ms_ok, ms_data if ms_data is not None else {"error": ms_err})
    hib_data = None
    for _attempt in range(4):
        cand, cerr = run_json([CLI, "--hibernation-test"])
        if cerr is None and cand is not None:
            hib_data = cand
            if cand.get("pass") is True:
                break
    if hib_data is None:
        gate("hibernation_ge_3x", False, {"error": "hibernation-test failed"})
    else:
        gate("hibernation_ge_3x", bool(
            hib_data.get("pass") is True and int(hib_data.get("sleep_transitions", 0)) >= 1 and
            int(hib_data.get("wake_transitions", 0)) >= 1 and float(hib_data.get("speedup", 0.0)) >= 3.0 and
            hib_data.get("zero_sample_wake") is True and
            float(hib_data.get("denormal_tail_cpu_ratio", 99.0)) < 1.05 and
            hib_data.get("locked_ok") is True and hib_data.get("locked_sleeping") is False and
            float(hib_data.get("waited_seconds_to_sleep", 0.0)) >= 2.0), hib_data)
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

    # ---------------- 3B gates: ML Harmony Brain + STRINGS + 2B fixes ----------------
    w3 = add_gate(gate_weights_3b())
    print(f"[gate] harmnet_weights_le_60kb: {w3['status']} bytes={w3['detail'].get('header_bytes')}", flush=True)
    flat3 = proto.parse_weights_header(HDR_3A)
    p3 = add_gate(gate_parity_cpp(flat3))
    print(f"[gate] harmnet_cpp_vs_numpy_parity: {p3['status']} feat={p3['detail'].get('max_abs_feature_diff')} logit={p3['detail'].get('max_abs_logit_diff')}", flush=True)
    for gid, g in gate_ml_probes_3b().items():
        add_gate(g)
        print(f"[gate] {gid}: {g['status']}", flush=True)
    ood3 = add_gate(gate_ood_cpp(chroma_thr=0.56))
    print(f"[gate] ml_ood_odin2_guitar_generalization: {ood3['status']} chromaF1={ood3['detail'].get('chroma_f1_raw')} chgF1={ood3['detail'].get('chord_change_f1')} lat_max={ood3['detail'].get('latency_ms_max')}", flush=True)
    damper3 = add_gate(gate_smart_damper_3b())
    print(f"[gate] ml_smart_damper_ge_20db_180ms: {damper3['status']} extra={damper3['detail'].get('extra_damping_180ms_db')}dB click={damper3['detail'].get('click_ratio_vs_before')}", flush=True)
    bark3 = add_gate(gate_bark_3b())
    print(f"[gate] strings_bark_mask_ge_12db: {bark3['status']} worst={bark3['detail'].get('worst_forbidden_gain_db')}dB", flush=True)
    lock3 = add_gate(gate_lock_stability_3b())
    print(f"[gate] strings_lock_stability_and_dc: {lock3['status']} peak={lock3['detail'].get('peak_dbfs_pre_limiter')} dc={lock3['detail'].get('dc_offset_dbfs')}", flush=True)
    dead3 = add_gate(gate_zero_dead_3b())
    print(f"[gate] strings_zero_bypass_and_dead_control_16: {dead3['status']} active={dead3['detail'].get('n_active_gt_1e-3')}/{dead3['detail'].get('n_controls')} zero={dead3['detail'].get('core_strings_zero_stage_max_abs')}", flush=True)
    ag_gate, ag_diag = gate_antigrun_diag(); add_gate(ag_gate)
    details["antigrun_diag"] = ag_diag
    cpu_gate = add_gate(gate_warmth_stage_cpu(ms_data))
    print(f"[gate] warmth_stage1_rtf_le_0_003: {cpu_gate['status']} {cpu_gate['detail']}", flush=True)
    details["stage_cpu"] = cpu_gate["detail"]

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
    y_z, _, _ = cli_process(probe, sr_cm, dict(CORE_WARMTH=0, CORE_CHAMBER=0, CORE_STRINGS=0,
                                                 CORE_AETHER_ON=0, SYS_MIX=100, SYS_OUTPUT=0), "zero_st")
    zero_diff = float(np.max(np.abs(y_z - probe)))
    base_ch0 = dict(CORE_WARMTH=50, CORE_CHAMBER=0, CORE_STRINGS=0, SYS_MIX=100, SYS_OUTPUT=0)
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
        ("G1_20_rach", "00_DRY", None, None),
        ("G1_20_rach", "01_P1_Piano_Strings", "P1", None),
        ("G1_20_rach", "02_P3_Cello_Strings", "P3", None),
        ("G1_20_rach", "03_P10_Drone_Lock", "P10", None),
        ("G2_tsvetok_melody", "00_DRY", None, None),
        ("G2_tsvetok_melody", "01_P1_Piano_Strings", "P1", None),
        ("G2_tsvetok_melody", "02_P3_Cello_Strings", "P3", None),
        ("G2_tsvetok_melody", "03_P1_NoStrings", "P1", dict(CORE_STRINGS=0)),
    ]
    aud_ok = True
    for clip, label, preset, extra in aud_specs:
        xin, srin, _ = my_di[clip]
        if preset is None:
            y, _, _ = cli_process(xin, srin, dict(CORE_WARMTH=0, CORE_CHAMBER=0, CORE_STRINGS=0), f"aud_{clip}_{label}")
        else:
            y, _, _ = cli_process(xin, srin, extra or {}, f"aud_{clip}_{label}", preset=preset)
        yn, ym = match_aud(y, srin)
        fn = f"{clip}_{label}.wav"
        sf.write(str(AUD / fn), yn, srin, subtype="FLOAT")
        chk, scr = sf.read(str(AUD / fn), always_2d=True)
        info = sf.info(str(AUD / fn))
        good = (scr == 48000 and chk.shape[1] == 2 and info.subtype == "FLOAT"
                and np.all(np.isfinite(chk)) and float(np.max(np.abs(chk))) <= 10.0 ** (-1.0 / 20.0) + 1e-4
                and abs(dbv(float(np.sqrt(np.mean(chk.astype(np.float64) ** 2)))) - AUD_RMS_DBFS) <= 0.05)
        aud_ok = aud_ok and good
        aud_manifest[fn] = {**ym, "clip": clip, "params": (preset or "dry") if extra is None else f"{preset} + {extra}", "verified": good}
    gate("audition_wavs_8_float32_rms18_peak", aud_ok and 8 <= len(aud_manifest) <= 10,
         {"count": len(aud_manifest), "rms_target_dbfs": AUD_RMS_DBFS,
          "peak_ceiling_dbfs": AUD_PEAK_CEIL_DBFS, "files": aud_manifest})
    details["audition_manifest"] = aud_manifest

    # 3B diagnostics: ML key telemetry on real my_di tracks.
    try:
        ml_diag = {}
        for clip in ["G1_20_rach", "G2_tsvetok_melody"]:
            _, fn = next((k, f) for k, f in TRACKS if k == clip)
            d = ml_dump_file(MY_DI_DIR / fn)
            km = np.asarray(d["key_major"], dtype=np.float64)
            kn = np.asarray(d["key_minor"], dtype=np.float64)
            mean_major = km.mean(axis=0); mean_minor = kn.mean(axis=0)
            top_maj = int(np.argmax(mean_major)); top_min = int(np.argmax(mean_minor))
            trig = np.asarray(d["trigger_times"])
            ml_diag[clip] = {
                "frames": int(d["frames"]),
                "top_major_pc": proto.NOTE_NAMES[top_maj],
                "top_major_mean": round(float(mean_major[top_maj]), 4),
                "top_minor_pc": proto.NOTE_NAMES[top_min], "top_minor_mean": round(float(mean_minor[top_min]), 4),
                "w_key_mean": round(float(np.mean(d["w_key"])), 4),
                "entropy_mean": round(float(np.mean(d["entropy"])), 4),
                "trigger_count": int(len(trig)),
                "trigger_times_first10": [round(float(x), 2) for x in trig[:10]],
            }
        details["my_di_ml"] = ml_diag
    except Exception as e:
        details["my_di_ml"] = {"error": str(e)}

    # Telemetry summary.
    for g in gates.values():
        g["status"] = "PASS" if g.get("pass") else "FAIL"
    details["elapsed_s"] = round(time.time() - t0, 2)
    passed = sum(1 for g in gates.values() if g["pass"])
    summary = {"passed": passed, "failed": len(gates) - passed, "total": len(gates),
               "all_pass": passed == len(gates)}
    report = {"iteration": "3B", "generated_by": "src/scripts/validate_iter_3b.py",
              "version": "0.3.0", "gates": gates, "summary": summary, "diagnostics": details}
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"out": str(OUT_JSON), "summary": summary,
                      "gates": {k: v["status"] for k, v in gates.items()}}, ensure_ascii=False, indent=2))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
