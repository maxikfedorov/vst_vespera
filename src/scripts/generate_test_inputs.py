#!/usr/bin/env python3
"""Deterministic synthetic baritone test corpus + EDA for VESPERA (Iteration 0).

Generates 48 kHz mono/stereo float32 WAV test signals in ``data/test_inputs/``
(gitignored) and writes numerical EDA + gate statistics to
``docs/iterations/iter_0/plots/audio_eda_iter_0.json``.

Read-only EDA of customer DI captures in ``user/gtr audio/`` / ``user/gtr_audio/``
is included if any files exist (the folder may legitimately be empty).

Run with the isolated environment:
    .venv/bin/python src/scripts/generate_test_inputs.py
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "test_inputs"
EDA_JSON = ROOT / "docs" / "iterations" / "iter_0" / "plots" / "audio_eda_iter_0.json"
OUT.mkdir(parents=True, exist_ok=True)
EDA_JSON.parent.mkdir(parents=True, exist_ok=True)

SR = 48_000
TWO_PI = 2.0 * math.pi
SUBTYPE = "FLOAT"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def midi_hz(m: float) -> float:
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def db(x: float) -> float:
    return float(20.0 * math.log10(max(float(x), 1e-12)))


def fade_edges(y: np.ndarray, attack_s: float, release_s: float) -> np.ndarray:
    out = np.array(y, dtype=np.float64, copy=True)
    n = len(out)
    a = min(int(attack_s * SR), n // 2)
    r = min(int(release_s * SR), n // 2)
    if a > 0:
        ramp = np.linspace(0.0, 1.0, a, endpoint=False)
        if out.ndim == 2:
            out[:a] *= ramp[:, None]
        else:
            out[:a] *= ramp
    if r > 0:
        ramp = np.linspace(1.0, 0.0, r, endpoint=False)
        if out.ndim == 2:
            out[-r:] *= ramp[:, None]
        else:
            out[-r:] *= ramp
    return out


def normalize_peak(y: np.ndarray, peak: float) -> np.ndarray:
    cur = float(np.max(np.abs(y)))
    if cur <= 0:
        raise ValueError("cannot normalise silent signal")
    return np.asarray(y, dtype=np.float64) * (peak / cur)


def det_noise(n: int, seed: int) -> np.ndarray:
    return np.random.Generator(np.random.PCG64(seed)).uniform(-1.0, 1.0, n)


def synth_note_mono(freq: float, duration_s: float, *, harmonics: int = 8,
                    rolloff: float = 1.0, decay_s: float = 3.0,
                    phase0: float = 0.0, detune_cents: float = 0.0,
                    inharmonicity: float = 0.0) -> np.ndarray:
    n = int(round(duration_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f = freq * (2.0 ** (detune_cents / 1200.0))
    y = np.zeros(n, dtype=np.float64)
    for h in range(1, harmonics + 1):
        fh = f * h * math.sqrt(1.0 + inharmonicity * h * h)
        if fh >= 0.45 * SR:
            break
        amp = h ** (-rolloff)
        env = np.exp(-t / max(decay_s / (1.0 + 0.12 * (h - 1)), 1e-3))
        y += amp * env * np.sin(TWO_PI * fh * t + phase0 * h + 0.13 * h * h)
    return y


def synth_chord(freqs: list[float], duration_s: float, *, harmonics: int = 8,
                rolloff: float = 1.1, decay_s: float = 4.0,
                stereo: bool = False, seed: int = 0) -> np.ndarray:
    n = int(round(duration_s * SR))
    out = np.zeros((n, 2) if stereo else (n,), dtype=np.float64)
    for i, f in enumerate(freqs):
        note_l = synth_note_mono(f, duration_s, harmonics=harmonics, rolloff=rolloff,
                                 decay_s=decay_s, phase0=0.31 * i,
                                 detune_cents=(-2.0 if i % 2 == 0 else 2.0))
        if stereo:
            note_r = synth_note_mono(f, duration_s, harmonics=harmonics, rolloff=rolloff,
                                     decay_s=decay_s, phase0=0.31 * i + 0.7,
                                     detune_cents=(2.2 if i % 2 == 0 else -2.2))
            pan = 0.5 + 0.32 * math.sin((i + 1) * 1.9 + seed)
            out[:, 0] += (1.0 - 0.35 * pan) * note_l + 0.12 * note_r
            out[:, 1] += (0.65 + 0.35 * pan) * note_r + 0.12 * note_l
        else:
            out += note_l
    return out


def spectral_power(x: np.ndarray, sr: int = SR) -> tuple[np.ndarray, np.ndarray]:
    mono = x if x.ndim == 1 else x.mean(axis=1)
    f, p = signal.welch(mono, fs=sr, nperseg=min(16384, len(mono)))
    return f, p


def band_fraction(f: np.ndarray, p: np.ndarray, lo: float, hi: float) -> float:
    tot = float(p.sum())
    if tot <= 0:
        return 0.0
    return float(p[(f >= lo) & (f < hi)].sum() / tot)


def spectral_entropy(x: np.ndarray) -> float:
    f, p = signal.welch(x if x.ndim == 1 else x.mean(axis=1), fs=SR, nperseg=4096)
    # restrict to 30 Hz .. 4 kHz
    p = p[(f >= 30.0) & (f <= 4000.0)]
    q = p / max(float(p.sum()), 1e-30)
    q = q[q > 0]
    return float(-(q * np.log(q)).sum() / math.log(max(len(p), 2)))


def fundamental_suppression_db(x: np.ndarray, f0: float, harmonics: int = 8) -> float:
    mono = x if x.ndim == 1 else x.mean(axis=1)
    n = len(mono)
    w = np.hanning(n)
    spec = np.abs(np.fft.rfft(mono * w)) / max(float(w.sum()), 1.0)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)

    def peak_at(fr):
        i0, i1 = np.searchsorted(freqs, fr * 0.96), np.searchsorted(freqs, fr * 1.04) + 1
        return float(spec[max(i0, 0):min(i1, len(spec))].max()) if i1 > i0 else 0.0

    a1 = peak_at(f0)
    ah = max(peak_at(f0 * h) for h in range(2, harmonics + 1))
    return db(a1 / max(ah, 1e-15))


# --------------------------------------------------------------------------- #
# 7 synthetic signals
# --------------------------------------------------------------------------- #
def make_baritone_e1_nofund() -> tuple[np.ndarray, dict]:
    dur = 4.0
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f0 = 41.2034
    # harmonics 1..8, with fundamental deliberately modest before HPF
    amps = {1: 0.22, 2: 0.85, 3: 1.00, 4: 0.75, 5: 0.62, 6: 0.44, 7: 0.32, 8: 0.24}
    y = np.zeros(n)
    for h, a in amps.items():
        env = np.exp(-t / (3.2 / (1.0 + 0.08 * h)))
        y += a * env * np.sin(TWO_PI * f0 * h * t + 0.11 * h * h)
    # 4th-order Butterworth HPF at 70 Hz (zero-phase for deterministic probing)
    sos = signal.butter(4, 70.0, btype="highpass", fs=SR, output="sos")
    y = signal.sosfiltfilt(sos, y)
    y = fade_edges(y, 0.004, 0.02)
    y = normalize_peak(y, 0.5)
    supp = fundamental_suppression_db(y, f0, 8)
    f, p = spectral_power(y)
    meta = {
        "expected_fundamental_hz": f0,
        "hpf_hz": 70.0,
        "fundamental_suppression_db": round(supp, 2),
        "energy_below_65hz_pct": round(band_fraction(f, p, 0.0, 65.0) * 100.0, 3),
        "energy_180_400hz_pct": round(band_fraction(f, p, 180.0, 400.0) * 100.0, 2),
    }
    return y.astype(np.float32), meta


def make_chromatic_csharp1_to_e2() -> tuple[np.ndarray, dict]:
    midi_lo, midi_hi = 25, 40  # C#1 (34.648 Hz) .. E2 (82.407 Hz), 16 notes
    note_s = 0.5
    notes = list(range(midi_lo, midi_hi + 1))
    y = np.zeros(int(round(len(notes) * note_s * SR)), dtype=np.float64)
    for i, m in enumerate(notes):
        f = midi_hz(m)
        note = synth_note_mono(f, note_s, harmonics=10, rolloff=1.15,
                               decay_s=2.2, phase0=0.17 * i,
                               detune_cents=0.0, inharmonicity=5e-5)
        note = fade_edges(note, 0.006, 0.02)
        start = int(round(i * note_s * SR))
        y[start:start + len(note)] += note
    y = normalize_peak(y, 0.5)
    meta = {
        "midi_low": midi_lo, "midi_high": midi_hi,
        "note_count": len(notes),
        "note_duration_s": note_s,
        "first_note_hz": round(midi_hz(midi_lo), 3),
        "last_note_hz": round(midi_hz(midi_hi), 3),
        "notes_hz": [round(midi_hz(m), 3) for m in notes],
    }
    return y.astype(np.float32), meta


def make_chord_rach_cm_add9() -> tuple[np.ndarray, dict]:
    # Wide romantic Cm(add9): C2, G2, C3, Eb3, G3, D4 (add9 colour in top voice)
    freqs = [midi_hz(36), midi_hz(43), midi_hz(48), midi_hz(51), midi_hz(55), midi_hz(62)]
    dur = 6.0
    y = synth_chord(freqs, dur, harmonics=8, rolloff=1.05, decay_s=4.5,
                    stereo=True, seed=3)
    y = fade_edges(y, 0.006, 0.03)
    y = normalize_peak(y, 0.5)
    f, p = spectral_power(y)
    meta = {
        "chord": "Cm(add9)",
        "note_names": ["C2", "G2", "C3", "Eb3", "G3", "D4"],
        "frequencies_hz": [round(f, 3) for f in freqs],
        "channels": 2,
        "energy_180_400hz_pct": round(band_fraction(f, p, 180.0, 400.0) * 100.0, 2),
    }
    return y.astype(np.float32), meta


def make_chord_change_em_to_fsharpmaj7() -> tuple[np.ndarray, dict]:
    em = [midi_hz(40), midi_hz(47), midi_hz(52), midi_hz(55), midi_hz(59)]      # E2 B2 E3 G3 B3
    fs = [midi_hz(42), midi_hz(49), midi_hz(54), midi_hz(58), midi_hz(65)]     # F#2 C#3 F#3 A#3 F4
    seg_s = 2.5
    a = synth_chord(em, seg_s, harmonics=8, rolloff=1.1, decay_s=3.0, stereo=True, seed=1)
    b = synth_chord(fs, seg_s, harmonics=8, rolloff=1.1, decay_s=3.0, stereo=True, seed=2)
    a = fade_edges(a, 0.005, 0.004)
    b = fade_edges(b, 0.004, 0.005)
    y = np.concatenate([a, b], axis=0)
    # short 2 ms dip at the exact change point for clean trigger framing
    cut = int(seg_s * SR)
    nf = int(0.002 * SR)
    y[cut - nf:cut] *= np.linspace(1.0, 0.0, nf)[:, None]
    y[cut:cut + nf] *= np.linspace(0.0, 1.0, nf)[:, None]
    y = normalize_peak(y, 0.5)
    meta = {
        "chords": ["Em", "F#maj7"],
        "change_time_s": seg_s,
        "segment_duration_s": seg_s,
        "em_frequencies_hz": [round(f, 3) for f in em],
        "fsharpmaj7_frequencies_hz": [round(f, 3) for f in fs],
        "channels": 2,
    }
    return y.astype(np.float32), meta


def make_chromatic_cluster() -> tuple[np.ndarray, dict]:
    e_minor = [midi_hz(40), midi_hz(47), midi_hz(52), midi_hz(55), midi_hz(59)]  # E2 B2 E3 G3 B3
    cluster = [midi_hz(m) for m in range(40, 52)]  # 12 consecutive chromatic pitches E2..D#3
    seg_s = 2.0
    a = synth_chord(e_minor, seg_s, harmonics=7, rolloff=1.15, decay_s=2.5, stereo=False, seed=0)
    b = synth_chord(cluster, seg_s, harmonics=7, rolloff=1.15, decay_s=2.5, stereo=False, seed=0)
    a = fade_edges(a, 0.005, 0.005)
    b = fade_edges(b, 0.005, 0.005)
    y = np.concatenate([a, b])
    y = normalize_peak(y, 0.5)
    ent1 = spectral_entropy(y[: int(seg_s * SR)])
    ent2 = spectral_entropy(y[int(seg_s * SR):])
    meta = {
        "chords": ["Em", "chromatic_cluster_12"],
        "change_time_s": seg_s,
        "segment_duration_s": seg_s,
        "cluster_midi_range": [40, 51],
        "spectral_entropy_em": round(ent1, 4),
        "spectral_entropy_cluster": round(ent2, 4),
    }
    return y.astype(np.float32), meta


def make_pluck_impulse() -> tuple[np.ndarray, dict]:
    dur = 12.0
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n)
    # 3 ms broadband transient (deterministic), differentiated noise with exponential decay
    nt = int(round(0.003 * SR))
    noise = det_noise(nt, 0x5EED)
    tt = np.arange(nt, dtype=np.float64) / SR
    trans = (noise - np.mean(noise)) * np.exp(-tt / 0.0009)
    trans += 0.8 * np.sin(TWO_PI * 6500.0 * tt) * np.exp(-tt / 0.0007)
    y[:nt] += 1.4 * trans
    # clean tonal sustain E2 with 6 harmonics and slow decay
    f0 = 82.407
    for h in range(1, 7):
        y += (h ** -1.15) * np.exp(-t / (4.2 / (1.0 + 0.08 * (h - 1)))) * np.sin(TWO_PI * f0 * h * t)
    y = normalize_peak(y, 0.7)
    # metrics
    rmsp = float(np.sqrt(np.mean(y[:nt] ** 2)))
    rmss = float(np.sqrt(np.mean(y[int(0.05 * SR):int(0.5 * SR)] ** 2)))
    tail_10s = db(float(np.sqrt(np.mean(y[int(10.0 * SR):int(10.5 * SR)] ** 2))))
    meta = {
        "transient_duration_ms": 3.0,
        "sustain_fundamental_hz": f0,
        "transient_rms_dbfs": round(db(rmsp), 2),
        "sustain_rms_dbfs": round(db(rmss), 2),
        "tail_10s_rms_dbfs": round(tail_10s, 2),
        "duration_s": dur,
    }
    return y.astype(np.float32), meta


def make_sine_sweep() -> tuple[np.ndarray, dict]:
    dur = 10.0
    f0, f1 = 100.0, 18_000.0
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    amp = 10.0 ** (-3.0 / 20.0)
    k = (f1 / f0) ** (1.0 / dur)
    phase = TWO_PI * f0 * ((k ** t - 1.0) / math.log(k))
    y = amp * np.sin(phase)
    y = fade_edges(y, 0.01, 0.01)
    meta = {
        "sweep_type": "logarithmic",
        "start_hz": f0, "end_hz": f1, "duration_s": dur,
        "target_peak_dbfs": -3.0,
        "measured_peak_dbfs": round(db(float(np.max(np.abs(y)))), 3),
    }
    return y.astype(np.float32), meta


# --------------------------------------------------------------------------- #
# EDA of customer DI
# --------------------------------------------------------------------------- #
def analyze_di_file(path: Path) -> dict:
    info = sf.info(str(path))
    x, sr = sf.read(str(path), always_2d=True, dtype="float64")
    mono = x.mean(axis=1)
    peak = float(np.max(np.abs(x)))
    rms = float(np.sqrt(np.mean(x ** 2)))
    crest = db(peak) - db(rms)
    f, p = signal.welch(mono, fs=sr, nperseg=min(16384, len(mono)))
    frac_lt65 = band_fraction(f, p, 0.0, 65.0)
    frac_180_400 = band_fraction(f, p, 180.0, 400.0)
    # Stereo analysis: L/R correlation, dual-mono detection, side energy.
    lr_corr = None
    lr_max_abs_diff = None
    side_rms_db_rel_mid = None
    dual_mono = None
    if x.shape[1] >= 2:
        lch = x[:, 0]
        rch = x[:, 1]
        lr_max_abs_diff = float(np.max(np.abs(lch - rch)))
        el = float(np.sum(lch ** 2))
        er = float(np.sum(rch ** 2))
        if el > 1e-20 and er > 1e-20:
            lr_corr = float(np.sum(lch * rch) / math.sqrt(el * er))
        else:
            lr_corr = 0.0
        mid = 0.5 * (lch + rch)
        side = 0.5 * (lch - rch)
        mid_rms = math.sqrt(float(np.mean(mid ** 2)))
        side_rms = math.sqrt(float(np.mean(side ** 2)))
        side_rms_db_rel_mid = db(side_rms / max(mid_rms, 1e-12))
        dual_mono = bool(lr_max_abs_diff <= 1e-6 or (lr_corr is not None and lr_corr >= 0.9999))
    # fundamental weakness estimate: strongest low peak vs autocorrelation f0
    weakness_db = None
    try:
        seg = mono[: min(len(mono), int(6 * sr))]
        seg = seg - seg.mean()
        if len(seg) > int(0.25 * sr):
            ac = signal.correlate(seg, seg, mode="full")[len(seg) - 1:]
            ac /= max(float(ac[0]), 1e-12)
            lo, hi = int(sr / 400.0), int(sr / 30.0)
            peaks, _ = signal.find_peaks(ac[lo:hi], height=0.25)
            if len(peaks):
                f0 = sr / float(lo + peaks[0])
                weakness_db = fundamental_suppression_db(seg, f0, 8)
    except Exception:
        weakness_db = None
    return {
        # NOTE: placeholder, filled with file-level metrics below
        "filename": path.name,
        "sha256": sha256(path),
        "sample_rate_hz": int(sr),
        "subtype": info.subtype,
        "bits_per_sample": 16 if info.subtype == "PCM_16" else (24 if info.subtype == "PCM_24" else (32 if "32" in info.subtype else None)),
        "channels": int(x.shape[1]),
        "frames": int(len(x)),
        "duration_s": round(len(x) / sr, 4),
        "peak_dbfs": round(db(peak), 2),
        "rms_dbfs": round(db(rms), 2),
        "crest_db": round(crest, 2),
        "energy_below_65hz_pct": round(frac_lt65 * 100.0, 3),
        "energy_180_400hz_pct": round(frac_180_400 * 100.0, 2),
        "lr_correlation": None if lr_corr is None else round(lr_corr, 6),
        "lr_max_abs_diff": None if lr_max_abs_diff is None else round(lr_max_abs_diff, 8),
        "side_rms_db_rel_mid": None if side_rms_db_rel_mid is None else round(side_rms_db_rel_mid, 3),
        "dual_mono": dual_mono,
        "stereo_layout": None if dual_mono is None else ("dual_mono" if dual_mono else "true_stereo"),
        "fundamental_weakness_db": None if weakness_db is None else round(weakness_db, 2),
        "clipped_samples": int((np.abs(x) >= 0.999).sum()),
    }


def audit_customer_di() -> dict:
    dirs = [ROOT / "user" / "gtr audio", ROOT / "user" / "gtr_audio"]
    found = []
    for d in dirs:
        if d.exists() and d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix.lower() in (".wav", ".flac", ".aiff", ".aif", ".mp3", ".ogg"):
                    found.append(p)
    if not found:
        return {
            "directories_checked": [str(d.relative_to(ROOT)) for d in dirs],
            "file_count": 0,
            "files": [],
            "status": "EMPTY_READ_ONLY",
            "note": "Customer DI folder is present but contains no audio files at Iteration 0; EDA pipeline is ready.",
        }
    files = []
    for p in found:
        try:
            files.append(analyze_di_file(p))
        except Exception as exc:  # pragma: no cover
            files.append({"filename": str(p.relative_to(ROOT)), "error": str(exc)})
    return {
        "directories_checked": [str(d.relative_to(ROOT)) for d in dirs],
        "file_count": len(files),
        "files": files,
        "status": "ANALYSED",
    }


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main() -> None:
    import sys
    di_only = "--di-only" in sys.argv[1:]

    if di_only:
        existing = json.loads(EDA_JSON.read_text(encoding="utf-8")) if EDA_JSON.exists() else None
        di_eda = audit_customer_di()
        if existing is not None:
            existing["customer_di_eda"] = di_eda
            EDA_JSON.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps({
                "mode": "di-only",
                "eda_json": str(EDA_JSON.relative_to(ROOT)),
                "customer_di_eda": {
                    "status": di_eda["status"],
                    "file_count": di_eda["file_count"],
                    "files": [
                        {
                            "filename": f.get("filename"),
                            "duration_s": f.get("duration_s"),
                            "peak_dbfs": f.get("peak_dbfs"),
                            "rms_dbfs": f.get("rms_dbfs"),
                            "crest_db": f.get("crest_db"),
                            "energy_below_65hz_pct": f.get("energy_below_65hz_pct"),
                            "energy_180_400hz_pct": f.get("energy_180_400hz_pct"),
                            "lr_correlation": f.get("lr_correlation"),
                            "dual_mono": f.get("dual_mono"),
                        }
                        for f in di_eda.get("files", [])
                    ],
                },
            }, ensure_ascii=False, indent=2))
        return

    generators = [
        ("synth_baritone_E1_nofund_48k.wav", make_baritone_e1_nofund, "mono"),
        ("synth_chromatic_Csharp1_to_E2_48k.wav", make_chromatic_csharp1_to_e2, "mono"),
        ("synth_chord_rach_cm_add9_48k.wav", make_chord_rach_cm_add9, "stereo"),
        ("synth_chord_change_Em_to_Fsharpmaj7_48k.wav", make_chord_change_em_to_fsharpmaj7, "stereo"),
        ("synth_chromatic_cluster_48k.wav", make_chromatic_cluster, "mono"),
        ("synth_pluck_impulse_48k.wav", make_pluck_impulse, "mono"),
        ("synth_sine_sweep_100_18k_48k.wav", make_sine_sweep, "mono"),
    ]

    outputs = []
    gates = {}
    for fname, fn, expected_layout in generators:
        data, meta = fn()
        path = OUT / fname
        sf.write(str(path), data, SR, subtype=SUBTYPE, format="WAV")
        info = sf.info(str(path))
        x = data.astype(np.float64)
        peak = float(np.max(np.abs(x)))
        rms = float(np.sqrt(np.mean(x ** 2)))
        checks = {
            "sample_rate_48k": info.samplerate == SR,
            "subtype_float32": info.subtype == "FLOAT",
            "channels_expected": (info.channels == 2) if expected_layout == "stereo" else (info.channels == 1),
            "no_clipping": peak <= 1.0,
        }
        if fname.startswith("synth_baritone"):
            checks["fundamental_suppressed_ge_12db"] = meta["fundamental_suppression_db"] <= -12.0
        if fname.startswith("synth_chromatic_Csharp1"):
            checks["note_count_16"] = meta["note_count"] == 16
            checks["duration_8s"] = abs(info.frames / info.samplerate - 8.0) < 1e-3
        if fname.startswith("synth_chord_change"):
            checks["duration_5s"] = abs(info.frames / info.samplerate - 5.0) < 1e-3
        if fname.startswith("synth_chromatic_cluster"):
            checks["cluster_more_entropic"] = meta["spectral_entropy_cluster"] > meta["spectral_entropy_em"]
        if fname.startswith("synth_pluck"):
            checks["transient_3ms_present"] = meta["transient_rms_dbfs"] > meta["sustain_rms_dbfs"]
            checks["decaying_tail"] = meta["tail_10s_rms_dbfs"] < meta["sustain_rms_dbfs"]
        if fname.startswith("synth_sine_sweep"):
            checks["peak_minus3dbfs"] = abs(meta["measured_peak_dbfs"] + 3.0) <= 0.25
        passed = all(bool(v) for v in checks.values())
        for k, v in checks.items():
            gates[f"{fname}.{k}"] = "PASS" if v else "FAIL"
        outputs.append({
            "filename": fname,
            "path": str(path.relative_to(ROOT)),
            "sha256": sha256(path),
            "frames": int(info.frames),
            "duration_s": round(info.frames / info.samplerate, 4),
            "sample_rate_hz": int(info.samplerate),
            "channels": int(info.channels),
            "subtype": info.subtype,
            "layout": expected_layout,
            "peak_dbfs": round(db(peak), 3),
            "rms_dbfs": round(db(rms), 3),
            "crest_db": round(db(peak) - db(rms), 3),
            "dc_offset": round(float(np.mean(x)), 8),
            "synthesis_meta": meta,
            "checks": checks,
            "status": "PASS" if passed else "FAIL",
        })

    di_eda = audit_customer_di()
    n_pass = sum(1 for v in gates.values() if v == "PASS")
    n_fail = sum(1 for v in gates.values() if v == "FAIL")
    result = {
        "iteration": "iter_0",
        "script": "src/scripts/generate_test_inputs.py",
        "deterministic": True,
        "sample_rate_hz": SR,
        "subtype": "32-bit IEEE float",
        "output_dir": "data/test_inputs",
        "generated_files": outputs,
        "customer_di_eda": di_eda,
        "gates_summary": {
            "passed": n_pass,
            "failed": n_fail,
            "total": n_pass + n_fail,
            "all_pass": n_fail == 0,
            "gates": gates,
        },
    }
    EDA_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "eda_json": str(EDA_JSON.relative_to(ROOT)),
        "files": [(o["filename"], o["channels"], o["duration_s"], o["peak_dbfs"], o["status"]) for o in outputs],
        "customer_di_eda": {"status": di_eda["status"], "file_count": di_eda["file_count"]},
        "gates": {"PASS": n_pass, "FAIL": n_fail, "all_pass": n_fail == 0},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
