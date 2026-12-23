#!/usr/bin/env python3
"""VESPERA Iteration 3A prototype: ML Harmony Brain + 24-string sympathetic harp.

Phase A prototype (pure Python/NumPy/Numba, no C++ changes).
Contains:
  * VqtFrontend: decimator + 48 complex VQT resonators + 50 features @ 100 Hz.
  * HarmNetNumpy: NumPy inference of VesperaHarmNet from the exported C++20
    weight header (base64-packed float32, < 60 KB) and parity helpers.
  * TemperleyTracker / HarmonyBrain: 24-state online Bayesian key tracker,
    entropy gate, scale bias modes, RAW/ADAPT/LOCK and chord-change/damper.
  * StringsStage: 24 digital waveguides C2..B3 (Numba JIT core), Thiran
    fractional delay, loss LPF, DC-block 18 Hz, dispersion allpass, loop
    soft-clip, micro-detune, asymmetric pickup point, L2-normalised weights
    with the Bark register mask, Piano/Cello/Drone modes.

Run directly for a quick self-test:
    .venv/bin/python src/scripts/proto_strings_ml_3a.py
"""
from __future__ import annotations

import base64
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal

try:
    from numba import njit
except Exception:  # pragma: no cover - numba is optional at import time
    def njit(*args, **kwargs):
        if args and callable(args[0]):
            return args[0]
        def deco(fn):
            return fn
        return deco

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HEADER = ROOT / "docs" / "iterations" / "iter_3a" / "vespera_harmnet_weights_3a.h"
WEIGHTS_NPZ = ROOT / "data" / "iter_3a" / "vespera_harmnet_weights_3a.npz"

SR = 48_000
VQT_FMIN_MIDI = 36          # C2 = 65.406 Hz
VQT_N_BINS = 48             # C2..B5 (4 octaves)
VQT_Q_DIV = 16.82
VQT_B_ADD = 14.0
FEATURE_RATE = 100.0
HARPNET_NUM_PARAMS = 9222

# Parameter layout in the flat float32 vector (order is frozen for 3A / 3B):
#   conv1_w (12,1,13) 156, conv1_b 12,
#   oct_w (16,12,4) 768, oct_b 16,
#   cir_w (8,16,5) 640, cir_b 8,
#   dense_w (32,98) 3136, dense_b 32,
#   gru_wih (3,24,32) 2304, gru_whh (3,24,24) 1728, gru_b (3,24) 72,
#   head_w (14,24) 336, head_b 14.
PARAM_LAYOUT = [
    ("conv_w", (12, 1, 13), 156),
    ("conv_b", (12,), 12),
    ("oct_w", (16, 12, 4), 768),
    ("oct_b", (16,), 16),
    ("cir_w", (8, 16, 5), 640),
    ("cir_b", (8,), 8),
    ("dense_w", (32, 98), 3136),
    ("dense_b", (32,), 32),
    ("gru_wih", (3, 24, 32), 2304),
    ("gru_whh", (3, 24, 24), 1728),
    ("gru_b", (3, 24), 72),
    ("head_w", (14, 24), 336),
    ("head_b", (14,), 14),
]
assert sum(n for _, _, n in PARAM_LAYOUT) == HARPNET_NUM_PARAMS

# Chord type definitions (root-relative semitone offsets)
CHORD_TYPES: dict[str, list[int]] = {
    "min": [0, 3, 7],
    "maj": [0, 4, 7],
    "add9": [0, 4, 7, 14],
    "m9": [0, 3, 7, 10, 14],
    "sus2": [0, 2, 7],
    "maj7": [0, 4, 7, 11],
    "power5": [0, 7],
    "octave": [0, 12],
    "cluster": [0, 1, 2, 3],
}

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def midi_hz(m: float | np.ndarray) -> float | np.ndarray:
    return 440.0 * (2.0 ** ((np.asarray(m, dtype=np.float64) - 69.0) / 12.0))


def db(x: float) -> float:
    return 20.0 * math.log10(max(float(x), 1e-15))


# --------------------------------------------------------------------------- #
# VQT front-end (shared by training and inference; bit-identical formula)
# --------------------------------------------------------------------------- #
class VqtFrontend:
    """Decimator (4th-order Butterworth @2.2 kHz) + 48 complex VQT @ ~6 kHz.

    Frame output is strictly causal: frame m is emitted at the end of decimated
    block [(m)*hop, (m+1)*hop) with timestamp t_m = (m+1)*hop/fs_dec.
    """

    def __init__(self, sr: int = SR, fs_target: float = 6000.0):
        self.sr = int(sr)
        self.D = max(1, int(round(self.sr / fs_target)))
        self.fs_dec = self.sr / self.D
        self.hop = max(1, int(round(self.fs_dec / FEATURE_RATE)))
        self.frame_rate = self.fs_dec / self.hop
        # 4th-order Butterworth anti-alias LPF, causal IIR then decimate.
        self.sos = signal.butter(4, min(2200.0, 0.45 * self.fs_dec), btype="lowpass",
                                fs=self.sr, output="sos")
        # Complex VQT resonators C2..B5
        midi = np.arange(VQT_FMIN_MIDI, VQT_FMIN_MIDI + VQT_N_BINS, dtype=np.float64)
        self.freqs = 440.0 * 2.0 ** ((midi - 69.0) / 12.0)
        self.B = self.freqs / VQT_Q_DIV + VQT_B_ADD
        self.r = np.exp(-np.pi * self.B / self.fs_dec)
        self.a = self.r * np.exp(1j * 2.0 * np.pi * self.freqs / self.fs_dec)
        self._den = np.array([1.0, 0.0], dtype=np.complex128)

    def decimate(self, x: np.ndarray) -> np.ndarray:
        y = signal.sosfilt(self.sos, np.asarray(x, dtype=np.float64))
        return y[:: self.D]

    def vqt_mag(self, x_dec: np.ndarray) -> np.ndarray:
        """Complex resonator magnitudes at every decimated sample (N, 48)."""
        n = len(x_dec)
        mags = np.empty((n, VQT_N_BINS), dtype=np.float32)
        for k in range(VQT_N_BINS):
            b = np.array([1.0 - self.r[k]], dtype=np.complex128)
            a = np.array([1.0, -self.a[k]], dtype=np.complex128)
            z = signal.lfilter(b, a, x_dec)
            mags[:, k] = np.abs(z).astype(np.float32)
        return mags

    def features_from_mag(self, x_dec: np.ndarray, mags: np.ndarray) -> np.ndarray:
        n_frames = len(x_dec) // self.hop
        if n_frames <= 0:
            return np.zeros((0, 50), dtype=np.float32)
        feats = np.zeros((n_frames, 50), dtype=np.float32)
        prev = np.zeros(VQT_N_BINS, dtype=np.float32)
        for m in range(n_frames):
            end = (m + 1) * self.hop
            block = x_dec[end - self.hop:end]
            mag = mags[end - 1]
            u = np.log1p(10.0 * mag)
            flux = float(np.mean(np.maximum(0.0, mag - prev)) * 10.0)
            rms = float(np.sqrt(np.mean(block * block) + 1e-20) * 5.0)
            feats[m, :48] = u
            feats[m, 48] = min(flux, 20.0)
            feats[m, 49] = min(rms, 20.0)
            prev = mag
        return feats

    def extract(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=np.float64)
        if x.ndim > 1:
            x = x.mean(axis=1)
        if len(x) == 0:
            return np.zeros((0, 50), dtype=np.float32)
        x_dec = self.decimate(x)
        mags = self.vqt_mag(x_dec)
        return self.features_from_mag(x_dec, mags)


# --------------------------------------------------------------------------- #
# Exported weight header parser / serializer
# --------------------------------------------------------------------------- #
def unpack_params(flat: np.ndarray) -> dict[str, np.ndarray]:
    flat = np.asarray(flat, dtype=np.float32).reshape(-1)
    if flat.size != HARPNET_NUM_PARAMS:
        raise ValueError(f"expected {HARPNET_NUM_PARAMS} params, got {flat.size}")
    out: dict[str, np.ndarray] = {}
    off = 0
    for name, shape, count in PARAM_LAYOUT:
        out[name] = flat[off:off + count].reshape(shape).copy()
        off += count
    return out


def pack_params(params: dict[str, np.ndarray]) -> np.ndarray:
    chunks = []
    for name, shape, count in PARAM_LAYOUT:
        arr = np.asarray(params[name], dtype=np.float32).reshape(shape)
        chunks.append(arr.reshape(-1))
    flat = np.concatenate(chunks).astype("<f4", copy=False)
    assert flat.size == HARPNET_NUM_PARAMS
    return flat


def encode_weights_header(flat: np.ndarray, meta: dict[str, Any] | None = None) -> str:
    import hashlib
    raw = np.asarray(flat, dtype="<f4").tobytes()
    digest = hashlib.sha256(raw).hexdigest()
    b64 = base64.b64encode(raw).decode("ascii")
    lines = [b64[i:i + 120] for i in range(0, len(b64), 120)]
    meta = meta or {}
    head = [
        "// Auto-generated by src/scripts/train_harmnet_3a.py (Iteration 3A draft).",
        "// VESPERA VesperaHarmNet static weights: 9222 float32 parameters = 36888 bytes.",
        "// Encoding: base64 of little-endian float32 flat vector; decode in prepare() (never RT).",
        "// Layout: conv_w(12,1,13) conv_b(12) oct_w(16,12,4) oct_b(16) cir_w(8,16,5) cir_b(8)",
        "//         dense_w(32,98) dense_b(32) gru_wih(3,24,32) gru_whh(3,24,24) gru_b(3,24)",
        "//         head_w(14,24) head_b(14).",
        f"// num_params={HARPNET_NUM_PARAMS}; raw_bytes={len(raw)}; sha256={digest}",
    ]
    for k, v in meta.items():
        head.append(f"// {k}: {v}")
    head += [
        "#pragma once",
        "#include <cstdint>",
        "namespace vespera::harmnet {",
        f"inline constexpr int kNumParams = {HARPNET_NUM_PARAMS};",
        f"inline constexpr int kRawBytes = {len(raw)};",
        'inline constexpr const char* kWeightsBase64 = R"VESPERA_HARNET_B64_BEGIN(',
    ]
    tail = [
        ')VESPERA_HARNET_B64_END";',
        "} // namespace vespera::harmnet",
    ]
    return "\n".join(head + lines + tail) + "\n"


def parse_weights_header(path: str | Path | None = None) -> np.ndarray:
    p = Path(path) if path is not None else DEFAULT_HEADER
    text = p.read_text(encoding="utf-8")
    m = re.search(r"VESPERA_HARNET_B64_BEGIN\((.*?)\)VESPERA_HARNET_B64_END",
                  text, flags=re.S)
    if not m:
        raise ValueError(f"weights block not found in {p}")
    b64 = re.sub(r"\s+", "", m.group(1))
    raw = base64.b64decode(b64)
    flat = np.frombuffer(raw, dtype="<f4").astype(np.float32)
    if flat.size != HARPNET_NUM_PARAMS:
        raise ValueError(f"header has {flat.size} params, expected {HARPNET_NUM_PARAMS}")
    return flat


# --------------------------------------------------------------------------- #
# NumPy inference (exact mirror of the PyTorch training module)
# --------------------------------------------------------------------------- #
def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(x, 0.0)


def _lrelu(x: np.ndarray, alpha: float = 0.1) -> np.ndarray:
    return np.where(x > 0.0, x, alpha * x)


class HarmNetNumpy:
    """NumPy mirror of VesperaHarmNet (9222 float32 params, causal)."""

    def __init__(self, flat: np.ndarray | None = None, header_path: str | Path | None = None):
        if flat is None:
            if header_path is not None or DEFAULT_HEADER.exists():
                flat = parse_weights_header(header_path)
            elif WEIGHTS_NPZ.exists():
                flat = np.load(WEIGHTS_NPZ)["params"]
            else:
                raise FileNotFoundError("VesperaHarmNet weights not found; run train_harmnet_3a.py")
        self.flat = np.asarray(flat, dtype=np.float32).reshape(-1)
        self.p = unpack_params(self.flat)

    def forward(self, feats: np.ndarray) -> np.ndarray:
        """feats: (T, 50) or (B, T, 50) -> logits (..., 14)."""
        feats = np.asarray(feats, dtype=np.float32)
        one = feats.ndim == 2
        if one:
            feats = feats[None, ...]
        B, T, _ = feats.shape
        p = self.p
        # Fixed feature scale (frozen model contract; mirrored in PyTorch):
        # u = ln(1+10|z|) is small (~0.16) at normal DI levels, so pitch bins
        # are scaled by 8.0 before the first conv to keep gradients healthy.
        x = feats[:, :, :48] * 8.0  # (B,T,48)
        xp = np.pad(x, ((0, 0), (0, 0), (6, 6)), mode="constant")
        # conv shape (B,T,48 bins,12 channels); out[b,t,i,o]=sum_k x[b,t,i+k-6] w[o,k]
        conv = np.zeros((B, T, 48, 12), dtype=np.float32)
        w = p["conv_w"][:, 0, :]  # (12,13)
        for k in range(13):
            conv += xp[:, :, k:k + 48, None] * w[None, None, None, :, k]
        conv += p["conv_b"][None, None, None, :]
        conv = _lrelu(conv, 0.1)
        # pool channels -> 48 pitch bins, reshape 4 octaves x 12 semitones
        pooled = conv.mean(axis=-1)  # (B,T,48)
        pooled = pooled.reshape(B, T, 4, 12)
        # (2) Octave-Folded Projection per pitch class (4 -> 16 channels) = 784 params
        # pooled[b,t,o,pc], oct_w[c,pc,o] -> out[b,t,c,pc]
        oct_out = np.einsum("btop,cpo->btcp", pooled, p["oct_w"]) + p["oct_b"][None, None, :, None]
        oct_out = _lrelu(oct_out, 0.1)
        # (3) Pitch-Circular Conv1D (16,12)->(8,12), k=5 cyclic
        c_in = np.concatenate([oct_out[:, :, :, -2:], oct_out, oct_out[:, :, :, :2]], axis=-1)
        cir = np.zeros((B, T, 8, 12), dtype=np.float32)
        cw = p["cir_w"]  # (8,16,5)
        for k in range(5):
            # c_in[b,t,c,p+k] * cw[o,c,k] -> sum over c
            cir += np.einsum("btcp,oc->btop", c_in[:, :, :, k:k + 12], cw[:, :, k])
        cir += p["cir_b"][None, None, :, None]
        cir = _lrelu(cir, 0.1)
        # (4) Bottleneck Dense 98 -> 32
        flat = cir.reshape(B, T, 96)
        glob = feats[:, :, 48:50]
        d_in = np.concatenate([flat, glob], axis=-1)
        h = _relu(d_in @ p["dense_w"].T + p["dense_b"])  # (B,T,32)
        # (5) Causal Tiny GRU 32 -> 24 (single shared bias, 4104 params)
        WihF = p["gru_wih"].reshape(72, 32)
        WhhF_T = p["gru_whh"].reshape(72, 24).T
        gbF = p["gru_b"].reshape(72)
        xproj = h @ WihF.T + gbF  # (B,T,72)
        H = 24
        hstate = np.zeros((B, H), dtype=np.float32)
        out = np.zeros((B, T, 14), dtype=np.float32)
        hw = p["head_w"]
        hb = p["head_b"]
        for t in range(T):
            # Gate order matches PyTorch GRU: [r, z, n] x 24 (single shared bias).
            hp = hstate @ WhhF_T
            gi = xproj[:, t, :]
            r = _sigmoid(gi[:, 0:24] + hp[:, 0:24])
            z = _sigmoid(gi[:, 24:48] + hp[:, 24:48])
            n = np.tanh(gi[:, 48:72] + r * hp[:, 48:72])
            hstate = (1.0 - z) * n + z * hstate
            out[:, t, :] = hstate @ hw.T + hb
        return out[0] if one else out

    def infer_features(self, feats: np.ndarray) -> dict[str, np.ndarray]:
        logits = self.forward(feats)
        sig = _sigmoid(logits)
        return {
            "logits": logits,
            "chroma": sig[:, :12],
            "p_chg": sig[:, 12],
            "voicing": sig[:, 13],
        }


# --------------------------------------------------------------------------- #
# Temperley key profiles / scale-bias modes
# --------------------------------------------------------------------------- #
LIKELIHOOD_GAIN = 0.35  # per-frame HMM likelihood temperature (key-memory balance)
FIT_SCALE_CORR = 0.45  # tonal-fit blending denominator ()
FLAT_FRAC_THR = 0.25   # chroma probability threshold for "active" pitch class
FLAT_FRAC_HI = 0.58    # active-pc fraction above which chroma is considered flat/chromatic
FLAT_FRAC_WIDTH = 0.10 # transition width of polyphony/flatness gate
FLAT_EMA_ALPHA = 0.35  # ~25 ms smoothing of active-pc fraction (anti-transient reset)

# Temperley (2007) key profiles: major/minor (C-rooted).
_TEMPERLEY_MAJOR = np.array([5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0], dtype=np.float64)
_TEMPERLEY_MINOR = np.array([5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0], dtype=np.float64)
_MAJOR_SCALE = np.array([1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 0, 1], dtype=np.float64)
_MINOR_SCALE = np.array([1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0], dtype=np.float64)
# Dark modal: Phrygian (b2) and Aeolian (natural minor) diatonic masks.
_PHRYGIAN_SCALE = np.array([1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0], dtype=np.float64)
_DARK_MODAL_PROFILE = np.array([5.0, 3.0, 2.0, 4.0, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.8, 3.5], dtype=np.float64)


def _rot_profile(profile: np.ndarray, root: int) -> np.ndarray:
    return np.roll(profile, root)


class TemperleyTracker:
    """24-state online Bayesian key tracker + entropy gate."""

    def __init__(self, fs_frame: float = 100.0):
        self.fs_frame = float(fs_frame)
        self.dt = 1.0 / self.fs_frame
        # Build 24 profiles: states 0..11 = major/Phrygian(dark), 12..23 = minor/Aeolian
        self.major_profiles = np.stack([_rot_profile(_TEMPERLEY_MAJOR, r) for r in range(12)])
        self.minor_profiles = np.stack([_rot_profile(_TEMPERLEY_MINOR, r) for r in range(12)])
        self.major_masks = np.stack([_rot_profile(_MAJOR_SCALE, r) for r in range(12)])
        self.minor_masks = np.stack([_rot_profile(_MINOR_SCALE, r) for r in range(12)])
        self.dark_profiles = np.stack(
            [np.concatenate([_rot_profile(_DARK_MODAL_PROFILE, r),
                             _rot_profile(_DARK_MODAL_PROFILE, r)]) for r in range(12)]
        )
        self.dark_masks = np.stack([_rot_profile(_PHRYGIAN_SCALE, r) for r in range(12)])
        # Normalized l2 profiles for likelihood
        self._profiles_auto = self._build_profiles("Auto (ML)")
        self._profiles_mm = self._build_profiles("Major/Minor")
        self._profiles_dark = self._build_profiles("Dark Modal")
        self._profiles_chrom = np.full((24, 12), 1.0 / 12.0)

    @staticmethod
    def _build_profiles(mode: str) -> np.ndarray:
        if mode == "Major/Minor":
            prof = np.stack([
                np.stack([_rot_profile(_MAJOR_SCALE, r) * 1.0 + 0.05 for r in range(12)]),
                np.stack([_rot_profile(_MINOR_SCALE, r) * 1.0 + 0.05 for r in range(12)]),
            ])
            prof = np.concatenate([prof[0], prof[1]], axis=0)
        elif mode == "Dark Modal":
            prof = np.stack([
                np.stack([_rot_profile(_DARK_MODAL_PROFILE, r) for r in range(12)]),
                np.stack([_rot_profile(_TEMPERLEY_MINOR, r) for r in range(12)]),
            ])
            prof = np.concatenate([prof[0], prof[1]], axis=0)
        else:
            prof = np.concatenate([
                np.stack([_rot_profile(_TEMPERLEY_MAJOR, r) for r in range(12)]),
                np.stack([_rot_profile(_TEMPERLEY_MINOR, r) for r in range(12)]),
            ], axis=0)
        prof = prof - prof.mean(axis=1, keepdims=True)
        prof = prof / (np.linalg.norm(prof, axis=1, keepdims=True) + 1e-12)
        return prof

    @staticmethod
    def _transition_matrix() -> np.ndarray:
        # 24x24 key transition: diag 1-p_mod, circle-of-fifths / relative / parallel get mass.
        p_mod = 0.002
        A = np.zeros((24, 24), dtype=np.float64)
        for k in range(24):
            A[k, k] += 1.0 - p_mod
            # map state k -> tonic/fifth/relative/parallel
            if k < 12:  # major
                root = k
                cand = [(root + 7) % 12, (root + 5) % 12, 12 + root]
                # relative minor root = (root+9)%12
                cand.append(12 + ((root + 9) % 12))
            else:       # minor
                root = k - 12
                cand = [(root + 7) % 12, (root + 5) % 12, root]
                cand.append((root + 9) % 12)
            share = 0.5 * p_mod / len(cand)
            for c in cand:
                A[k, c] += share
            rem = p_mod - share * len(cand)
            if rem > 0:
                A[k, :] += rem / 24.0
        A /= A.sum(axis=1, keepdims=True)
        return A

    def run(self, chroma: np.ndarray, voicing: np.ndarray, p_chg: np.ndarray,
            *, adapt_speed: float = 8.0, adapt_depth: float = 0.65,
            entropy_guard: float = 0.70, scale_bias: str = "Auto (ML)",
            harmony_mode: str = "ADAPT", locked_chroma: np.ndarray | None = None,
            chord_sens: float = 60.0, damper_hold_ms: float = 120.0,
            damper_refractory_ms: float = 180.0) -> dict[str, np.ndarray]:
        T = len(chroma)
        A = self._transition_matrix()
        # profiles for likelihood (centered/l2)
        if scale_bias == "Chromatic":
            profiles = self._profiles_chrom
        elif scale_bias == "Major/Minor":
            profiles = self._profiles_mm
        elif scale_bias == "Dark Modal":
            profiles = self._profiles_dark
        else:
            profiles = self._profiles_auto
        # binary/weighted target masks for key prior
        if scale_bias == "Major/Minor":
            key_masks = np.concatenate([self.major_masks, self.minor_masks], axis=0)
        elif scale_bias == "Dark Modal":
            key_masks = np.concatenate([self.dark_masks, self.minor_masks], axis=0)
        elif scale_bias == "Chromatic":
            key_masks = np.full((24, 12), 0.5)
        else:
            key_masks = np.concatenate([self.major_masks, self.minor_masks], axis=0)
        gamma = math.exp(-self.dt / max(adapt_speed, 0.1))
        guard = float(np.clip(entropy_guard, 0.0, 1.0))
        P = np.full(24, 1.0 / 24.0, dtype=np.float64)
        post = np.zeros((T, 24), dtype=np.float64)
        entropy = np.zeros(T, dtype=np.float64)
        w_key = np.zeros(T, dtype=np.float64)
        g_str = np.zeros((T, 12), dtype=np.float64)
        key_idx = np.zeros(T, dtype=np.int32)
        target = np.zeros((T, 12), dtype=np.float64)
        locked = None if locked_chroma is None else np.asarray(locked_chroma, dtype=np.float64).copy()
        lock_acc = np.zeros(12, dtype=np.float64)
        lock_count = 0
        flat_state = 0.0

        for t in range(T):
            c = np.asarray(chroma[t], dtype=np.float64)
            v = float(voicing[t])
            # predicted posterior with transition + forgetting
            P_pred = A @ P
            P_pred = np.power(np.maximum(P_pred, 1e-12), gamma)
            P_pred /= max(P_pred.sum(), 1e-12)
            # Pearson correlation of chroma with key profiles -> max_corr & likelihood
            cc = c - c.mean()
            cnorm = np.linalg.norm(cc)
            # Polyphony/flatness gate: fraction of the 12 pitch classes
            # simultaneously active above FLAT_FRAC_THR.  A dense chromatic
            # cluster activates >= 6/12 pcs (frac >= 0.5); tonal chords and
            # real DI arpeggios stay around 2-4/12 pcs (frac <= 0.42).
            frac_active = float(np.mean(c > FLAT_FRAC_THR))
            flat_state += FLAT_EMA_ALPHA * (frac_active - flat_state)
            flat_fit = float(np.clip((FLAT_FRAC_HI - flat_state) / FLAT_FRAC_WIDTH, 0.0, 1.0))
            if cnorm > 1e-9 and scale_bias != "Chromatic":
                corr = (profiles @ cc) / (cnorm * (np.linalg.norm(profiles, axis=1) + 1e-12))
                # profiles are centered/L2-normalised -> Pearson correlation
                max_corr = float(np.max(corr))
                # likelihood from weight of diatonic tones (softmax-friendly)
                mask_score = key_masks @ c
                mask_score = mask_score / (np.mean(mask_score) + 1e-9)
                ell = 1.6 * (corr - 0.35) + 0.35 * (mask_score - 1.0)
            else:
                max_corr = 0.0
                ell = np.zeros(24, dtype=np.float64)
            logits = np.log(np.maximum(P_pred, 1e-12)) + v * LIKELIHOOD_GAIN * ell
            logits -= logits.max()
            Pt = np.exp(logits)
            Pt /= max(Pt.sum(), 1e-12)
            # Tonal-fit blending: when no key profile correlates with chroma
            # (chromatic clusters / noise / atonal material), release the key
            # posterior toward uniform so entropy rises immediately and the
            # entropy gate can open within <100 ms without permanent lock.
            if scale_bias != "Chromatic":
                fit = float(np.clip(max_corr / FIT_SCALE_CORR, 0.0, 1.0)) * flat_fit
            else:
                fit = 0.0
            Pt = fit * Pt + (1.0 - fit) / 24.0
            Pt /= max(Pt.sum(), 1e-12)
            P = Pt
            post[t] = Pt
            H = float(-(Pt * np.log(np.maximum(Pt, 1e-15))).sum() / math.log(24.0))
            entropy[t] = H
            w_ent_raw = float(np.clip((0.65 - H) / 0.40, 0.0, 1.0))
            w_ent = 1.0 - guard * (1.0 - w_ent_raw)
            w_inst = 1.0 / (1.0 + math.exp(-6.0 * (max_corr - 0.25))) * flat_fit
            if scale_bias == "Chromatic":
                w_ent = 1.0 - guard
                w_inst = 0.25 * flat_fit
            w_key[t] = float(np.clip(w_ent * w_inst, 0.0, 1.0))
            key_idx[t] = int(np.argmax(Pt))
            # key prior target over 12 pitch classes
            key_prior = Pt @ key_masks
            key_prior = np.clip(key_prior, 0.0, 1.0)
            eta = float(np.clip(adapt_depth, 0.0, 1.0))
            if harmony_mode == "RAW":
                g = c
            elif harmony_mode == "LOCK":
                if locked is not None:
                    g = locked
                else:
                    if lock_count < 4:
                        lock_acc += c
                        lock_count += 1
                    g = lock_acc / max(lock_count, 1)
                    if lock_count >= 4:
                        locked = g.copy()
            else:
                g = (1.0 - eta * w_key[t]) * c + eta * w_key[t] * key_prior
            g_str[t] = g
            target[t] = g
        # chord change detector with refractory and damper envelope
        # Calibrated mapping (3A val best threshold 0.86 @ chord_sens=60%):
        # higher Damper Trigger sensitivity lowers theta.
        theta_chg = float(np.clip(1.04 - 0.30 * np.clip(chord_sens / 100.0, 0.0, 1.0), 0.50, 0.99))
        triggers = np.zeros(T, dtype=bool)
        damper_gate = np.zeros(T, dtype=np.float64)
        last_trig = -1e9
        hold_frames = max(1, int(round(damper_hold_ms * 1e-3 * self.fs_frame)))
        refr_frames = int(round(damper_refractory_ms * 1e-3 * self.fs_frame))
        attack = max(1.0, 0.015 * self.fs_frame)
        release = max(1.0, 0.100 * self.fs_frame)
        d_state = 0.0
        hold_left = 0
        trig_times: list[float] = []
        for t in range(T):
            if p_chg[t] > theta_chg and voicing[t] > 0.35 and (t - last_trig) >= refr_frames:
                triggers[t] = True
                last_trig = t
                hold_left = hold_frames
                trig_times.append((t + 1) / self.fs_frame)
            # damper envelope (0..1): attack 15 ms, hold, release 100 ms
            if hold_left > 0:
                d_state = min(1.0, d_state + 1.0 / attack)
                hold_left -= 1
            else:
                d_state = max(0.0, d_state - 1.0 / release)
            damper_gate[t] = d_state
        return {
            "posterior": post,
            "entropy": entropy,
            "w_key": w_key,
            "g_str": g_str,
            "key_index": key_idx,
            "chroma": np.asarray(chroma, dtype=np.float64),
            "p_chg": np.asarray(p_chg, dtype=np.float64),
            "voicing": np.asarray(voicing, dtype=np.float64),
            "triggers": triggers,
            "trigger_times": np.asarray(trig_times, dtype=np.float64),
            "damper_gate": damper_gate,
            "theta_chg": theta_chg,
        }


class HarmonyBrain:
    """VQT -> VesperaHarmNet -> Temperley/entropy -> target weights telemetry."""

    def __init__(self, sr: int = SR, net: HarmNetNumpy | None = None, header_path: str | Path | None = None):
        self.sr = int(sr)
        self.frontend = VqtFrontend(self.sr)
        self.net = net if net is not None else HarmNetNumpy(header_path=header_path)

    def process(self, x: np.ndarray, *, harmony_mode: str = "ADAPT",
                adapt_speed: float = 8.0, adapt_depth: float = 0.65,
                entropy_guard: float = 0.70, scale_bias: str = "Auto (ML)",
                chord_sens: float = 60.0, damper_hold_ms: float = 120.0,
                locked_chroma: np.ndarray | None = None,
                features: np.ndarray | None = None) -> dict[str, Any]:
        feats = self.frontend.extract(x) if features is None else features
        infer = self.net.infer_features(feats) if len(feats) else {
            "chroma": np.zeros((0, 12), np.float32),
            "p_chg": np.zeros((0,), np.float32),
            "voicing": np.zeros((0,), np.float32),
        }
        n_frames = len(feats)
        times = (np.arange(n_frames) + 1) / self.frontend.frame_rate
        tracker = TemperleyTracker(self.frontend.frame_rate)
        res = tracker.run(
            infer["chroma"], infer["voicing"], infer["p_chg"],
            adapt_speed=adapt_speed, adapt_depth=adapt_depth,
            entropy_guard=entropy_guard, scale_bias=scale_bias,
            harmony_mode=harmony_mode, locked_chroma=locked_chroma,
            chord_sens=chord_sens, damper_hold_ms=damper_hold_ms,
        )
        res["features"] = feats
        res["times"] = times
        res["frame_rate"] = self.frontend.frame_rate
        res["raw_chroma"] = infer["chroma"]
        return res


# --------------------------------------------------------------------------- #
# STRINGS: 24 digital waveguides C2..B3
# --------------------------------------------------------------------------- #
BARK_MASK_FORBIDDEN_INTERVALS = (1, 2, 3, 4, 10, 11)


def bark_mask_string_gains(root_pc: int, midi: np.ndarray | None = None) -> np.ndarray:
    """Per-string linear gains (24) of the Bark register mask.

    Low octave C2..G2 (MIDI 36..43, strings 0..7): seconds, thirds and sevenths
    relative to the chord root are attenuated by 0.18 (-14.89 dB <= -12 dB).
    Strings above G2 (indices >= 8, including A2..B3) are untouched (gain 1.0).
    """
    if midi is None:
        midi = np.arange(36, 60, dtype=np.int32)
    gains = np.ones(len(midi), dtype=np.float64)
    root = int(root_pc) % 12
    for i in range(min(8, len(midi))):
        pc = int(midi[i]) % 12
        interval = (pc - root) % 12
        if interval in BARK_MASK_FORBIDDEN_INTERVALS:
            gains[i] = 0.18
    return gains


def bark_mask_weights(weights_pc: np.ndarray, root_pc: int) -> np.ndarray:
    """Apply the Bark mask to a 12-pitch-class vector (low-octave model).

    Note: per-string rendering uses ``bark_mask_string_gains`` so that upper
    octave strings sharing a pc are not masked.  This helper is kept for the
    pitch-class weight diagnostic / 3A gate.
    """
    w = np.asarray(weights_pc, dtype=np.float64).copy()
    root = int(root_pc) % 12
    for pc in range(12):
        if ((pc - root) % 12) in BARK_MASK_FORBIDDEN_INTERVALS:
            w[pc] *= 0.18
    return w


def _allpass_delay(freq: np.ndarray, sr: float, a: float) -> np.ndarray:
    """Phase delay (samples) of H(z)=(a+z^-1)/(1+a z^-1) at frequency freq."""
    w = 2.0 * np.pi * np.asarray(freq) / sr
    z = np.exp(-1j * w)
    H = (a + z) / (1.0 + a * z)
    return -np.angle(H) / np.maximum(w, 1e-12)


def _lpf_delay(freq: np.ndarray, sr: float, alpha: float) -> np.ndarray:
    w = 2.0 * np.pi * np.asarray(freq) / sr
    z = np.exp(-1j * w)
    H = alpha / (1.0 - (1.0 - alpha) * z)
    return -np.angle(H) / np.maximum(w, 1e-12)


def _dcblock_delay(freq: np.ndarray, sr: float, R: float) -> np.ndarray:
    w = 2.0 * np.pi * np.asarray(freq) / sr
    z = np.exp(-1j * w)
    H = (1.0 - z) / (1.0 - R * z)
    return -np.angle(H) / np.maximum(w, 1e-12)


@njit(cache=True)
def _strings_core(sr: float, x_pre: np.ndarray, weights: np.ndarray, frames_per_hop: int,
                  n_int: np.ndarray, delta: np.ndarray, disp_a: np.ndarray,
                  alpha_lpf: np.ndarray, g_decay: np.ndarray, kappa: float,
                  dc_R: float, tap_frac: np.ndarray, mode: int,
                  amp_env: np.ndarray, vib_cents: np.ndarray,
                  damper: np.ndarray, damper_strength: float,
                  drone_target_rms: float, drone_gain_floor: float,
                  drone_gain_ceil: float, out_scale: float,
                  drone_agc: bool, rms_alpha: float) -> np.ndarray:
    n = x_pre.shape[0]
    n_str = 24
    # allocate per-string delay lines; maximum integer delay + margin
    max_len = 0
    for i in range(n_str):
        if n_int[i] > max_len:
            max_len = n_int[i]
    max_len += 8
    bufs = np.zeros((n_str, max_len), dtype=np.float64)
    wptrs = np.zeros(n_str, dtype=np.int64)
    ap_x1 = np.zeros(n_str, dtype=np.float64)
    ap_y1 = np.zeros(n_str, dtype=np.float64)
    disp_x1 = np.zeros(n_str, dtype=np.float64)
    disp_y1 = np.zeros(n_str, dtype=np.float64)
    lp_state = np.zeros(n_str, dtype=np.float64)
    dc_x1 = np.zeros(n_str, dtype=np.float64)
    dc_y1 = np.zeros(n_str, dtype=np.float64)
    # variable fractional delay line for Cello vibrato (4-sample history)
    vh = np.zeros((n_str, 4), dtype=np.float64)
    vh_pos = np.zeros(n_str, dtype=np.int64)
    # small feedback history ring (ring buffer last 8 feedback values)
    fb_hist = np.zeros((n_str, 8), dtype=np.float64)
    fb_w = np.zeros(n_str, dtype=np.int64)
    g_loop = g_decay.copy()
    rms_state = np.zeros(n_str, dtype=np.float64)
    # control-rate weight state (24)
    wcur = np.zeros(n_str, dtype=np.float64)
    for i in range(n_str):
        wcur[i] = weights[0, i]
    out = np.zeros(n, dtype=np.float64)
    out_l = np.zeros(n, dtype=np.float64)
    out_r = np.zeros(n, dtype=np.float64)
    ctrl_hop = max(1, frames_per_hop)
    ctrl_counter = 0
    w_target = np.zeros(n_str, dtype=np.float64)
    for i in range(n_str):
        w_target[i] = weights[0, i]

    for idx in range(n):
        if ctrl_counter == 0:
            # schedule next control-rate weight target (linear interpolation over grid)
            fidx = idx // max(1, ctrl_hop)
            if fidx >= weights.shape[0]:
                fidx = weights.shape[0] - 1
            # frames_per_hop here is samples per model frame (hop_dec * D)
            for i in range(n_str):
                w_target[i] = weights[fidx, i]
        ctrl_counter += 1
        if ctrl_counter >= ctrl_hop:
            ctrl_counter = 0
        # linear ramp of weights over a small time constant (smoothing)
        for i in range(n_str):
            wcur[i] += 0.002 * (w_target[i] - wcur[i])

        # excitation
        exc = x_pre[idx] * amp_env[idx]
        damp = 1.0 - damper_strength * (damper[idx] if idx < damper.shape[0] else 0.0)
        sum_l = 0.0
        sum_r = 0.0
        # update loop gains for Drone AGC at control rate (every 32 samples)
        if drone_agc and (idx & 31) == 0:
            for i in range(n_str):
                # rms_state holds smoothed mean-square of feedback
                target_e = drone_target_rms * drone_target_rms
                if rms_state[i] < 1e-12:
                    ratio = 1.0
                else:
                    ratio = (target_e / rms_state[i]) ** 0.05
                g = g_decay[i] * ratio
                if g < drone_gain_floor:
                    g = drone_gain_floor
                if g > drone_gain_ceil:
                    g = drone_gain_ceil
                g_loop[i] = g
        for i in range(n_str):
            # 1. write excitation + feedback path to delay line from previous sample
            w = wptrs[i]
            # sample to write is computed after reading? Use feedback from prior iteration.
            # Read loop output at integer delay n_int[i] samples ago
            r = (w - n_int[i]) % max_len
            if r < 0:
                r += max_len
            loop_out = bufs[i, r]
            # 2. Thiran allpass fractional delay (delta modulation for vibrato)
            d_i = delta[i]
            if vib_cents[idx] != 0.0:
                # convert cents detune to fractional delay shift (approx at f_i)
                # stored vib_cents already in samples-equivalent? No: cents here;
                # convert using loop period approx: delta_samples ~ D*ln2/1200*cents
                # We precompute vib_cents as samples delta in Python caller instead.
                d_i = d_i + vib_cents[idx]
                if d_i < 0.05:
                    d_i = 0.05
                if d_i > 2.4:
                    d_i = 2.4
            a_t = (1.0 - d_i) / (1.0 + d_i)
            y_ap = a_t * (loop_out - ap_y1[i]) + ap_x1[i]
            ap_x1[i] = loop_out
            ap_y1[i] = y_ap
            # 3. dispersion allpass
            a_d = disp_a[i]
            y_d = a_d * (y_ap - disp_y1[i]) + disp_x1[i]
            disp_x1[i] = y_ap
            disp_y1[i] = y_d
            # 4. loss LPF (1-pole)
            lp_state[i] += alpha_lpf[i] * (y_d - lp_state[i])
            y_lp = lp_state[i]
            # 5. DC block 18 Hz
            y_dc = y_lp - dc_x1[i] + dc_R * dc_y1[i]
            dc_x1[i] = y_lp
            dc_y1[i] = y_dc
            # 6. loop soft clip tanh(kappa x)/kappa
            arg = kappa * y_dc
            if arg > 20.0:
                th = 1.0
            elif arg < -20.0:
                th = -1.0
            else:
                e2 = math.exp(2.0 * arg)
                th = (e2 - 1.0) / (e2 + 1.0)
            y_sc = th / kappa
            # 7. feedback gain + damper (chord-change) + excitation into delay line
            fb = g_loop[i] * damp * y_sc
            # AGC rms tracker
            rms_state[i] += rms_alpha * (fb * fb - rms_state[i])
            # Write into circular buffer at w (current sample)
            bufs[i, w] = exc * wcur[i] * out_scale + fb
            wptrs[i] = (w + 1) % max_len
            # 8. asymmetric pickup tap read at p fraction of the loop
            # tap reads older sample relative to write; use integer part of p*n_int
            td = int(tap_frac[i] * (n_int[i] + 1))
            if td < 1:
                td = 1
            rt = (w - td) % max_len
            if rt < 0:
                rt += max_len
            tap = bufs[i, rt]
            # gentle per-string stereo spreading (deterministic, mono compatible)
            if (i & 1) == 0:
                pan = 0.30
            else:
                pan = -0.30
            # pan value in [-0.3,0.3]; cos/sin-like equal power
            gl = math.sqrt(0.5 * (1.0 - pan))
            gr = math.sqrt(0.5 * (1.0 + pan))
            sum_l += tap * gl
            sum_r += tap * gr
        out_l[idx] = sum_l
        out_r[idx] = sum_r
    out = np.stack((out_l, out_r), axis=1)
    return out.astype(np.float32)


class StringsStage:
    """24 digital waveguides C2..B3 sympathetic harp (0 ms parallel layer)."""

    def __init__(self, sr: int = SR):
        self.sr = int(sr)
        self.midi = np.arange(36, 60, dtype=np.int32)  # C2..B3
        self.freqs = 440.0 * 2.0 ** ((self.midi - 69.0) / 12.0)
        self.pcs = (self.midi % 12).astype(np.int32)
        # pre-filter: HPF 85 Hz (12 dB/oct) + LPF 4.2 kHz (6 dB/oct) + transient tame
        self.hpf_sos = signal.butter(2, 85.0, btype="highpass", fs=self.sr, output="sos")
        self.lpf_b, self.lpf_a = signal.butter(1, 4200.0, btype="lowpass", fs=self.sr)
        # deterministic asymmetric pickup tap positions p_i in [0.18, 0.37]
        rng = np.random.Generator(np.random.PCG64(0x535452))
        self.tap_frac = 0.18 + 0.19 * rng.random(24)
        # deterministic micro-detune pattern: octave pairs (C2/C3 .. B2/B3)
        # are detuned in opposite directions to break octave comb alignment.
        rng2 = np.random.Generator(np.random.PCG64(0x444554))
        pair_pat = rng2.random(12) * 2.0 - 1.0
        self.detune_pattern = np.concatenate([-pair_pat, pair_pat])
        # per-string LFO rates for Cello vibrato 0.22..0.48 Hz
        self.lfo_rate = 0.22 + 0.26 * rng2.random(24)
        self._prepare_loop(decay=2.8, brightness=4500.0, inharm=0.25, detune_ct=2.5,
                           mode=0, swell_ms=15.0, passage_delay_extra=0.0)

    def prefilter(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=np.float64)
        if x.ndim > 1:
            x = 0.5 * (x[:, 0] + x[:, 1])
        y = signal.sosfilt(self.hpf_sos, x)
        y = signal.lfilter(self.lpf_b, self.lpf_a, y)
        # transient tame: gentle soft clip of pick clicks (tanh at 0.5)
        y = np.tanh(1.6 * y) / 1.6
        return y

    def _resolve_delay(self, f_i: float, alpha: float, disp_a: float,
                       dc_R: float, target_delta: float | None = None) -> tuple[int, float]:
        """Solve N_int + D_filters(delta) = sr/f_i with delta in [0.25,1.25]."""
        D = self.sr / f_i
        # Estimate the DC-block phase-lead (negative delay) so the scan window
        # is centred on the correct integer delay even at low frequencies.
        def _filt_total(dlt: float) -> float:
            a1 = (1.0 - dlt) / (1.0 + dlt)
            return (float(_allpass_delay(np.array([f_i]), self.sr, a1)[0])
                    + float(_lpf_delay(np.array([f_i]), self.sr, alpha)[0])
                    + float(_dcblock_delay(np.array([f_i]), self.sr, dc_R)[0])
                    + float(_allpass_delay(np.array([f_i]), self.sr, disp_a)[0]))
        center = int(round(D - _filt_total(0.75)))
        best = None
        for n_cand in range(max(1, center - 5), center + 6):
            # find delta by bisection for this integer
            lo, hi = 0.25, 1.25
            def dtotal(dlt: float) -> float:
                a1 = (1.0 - dlt) / (1.0 + dlt)
                d_ap = float(_allpass_delay(np.array([f_i]), self.sr, a1)[0])
                d_lp = float(_lpf_delay(np.array([f_i]), self.sr, alpha)[0])
                d_dc = float(_dcblock_delay(np.array([f_i]), self.sr, dc_R)[0])
                d_disp = float(_allpass_delay(np.array([f_i]), self.sr, disp_a)[0])
                return n_cand + d_ap + d_lp + d_dc + d_disp
            f_lo = dtotal(lo) - D
            f_hi = dtotal(hi) - D
            if f_lo * f_hi <= 0:
                for _ in range(40):
                    mid = 0.5 * (lo + hi)
                    if dtotal(mid) - D > 0:
                        hi = mid
                    else:
                        lo = mid
                dlt = 0.5 * (lo + hi)
                err = abs(dtotal(dlt) - D)
                if best is None or err < best[2]:
                    best = (n_cand, dlt, err)
        if best is None:
            dlt = 0.75
            n_cand = max(1, int(round(D - dlt)))
            best = (n_cand, dlt, 1.0)
        return int(best[0]), float(np.clip(best[1], 0.25, 1.25))

    def _prepare_loop(self, decay: float, brightness: float, inharm: float,
                      detune_ct: float, mode: int, swell_ms: float,
                      passage_delay_extra: float = 0.0):
        sr = float(self.sr)
        self.decay = float(decay)
        self.brightness = float(brightness)
        self.inharm = float(inharm)
        self.detune_ct = float(detune_ct)
        self.mode = int(mode)
        self.swell_ms = float(swell_ms)
        alpha = 1.0 - math.exp(-2.0 * math.pi * brightness / sr)
        self.alpha = alpha
        dc_R = math.exp(-2.0 * math.pi * 18.0 / sr)
        self.dc_R = dc_R
        # dispersion coefficient from inharmonicity 0..100% -> a_disp 0..0.35
        disp_a = 0.35 * np.clip(inharm, 0.0, 1.0)
        self.disp_a = np.full(24, disp_a, dtype=np.float64)
        # detune per string in cents; octave pairs opposite signs
        cents = self.detune_pattern * detune_ct
        # Piano: upper strings slightly shorter T60 (3.5 -> 1.2 s by frequency)
        if mode == 0:
            # T60 base from ADV_STR_DECAY, upper register shorter
            base_t60 = decay * (3.5 / 2.8)
            t60 = base_t60 * np.clip(1.0 - 0.35 * (self.freqs - self.freqs[0]) /
                                     (self.freqs[-1] - self.freqs[0] + 1e-9), 0.45, 1.0)
        elif mode == 1:
            t60 = np.full(24, decay)
        else:
            t60 = np.full(24, max(decay, 4.0))
        freqs_eff = self.freqs * 2.0 ** (cents / 1200.0)
        self.centers = freqs_eff
        g_decay = np.empty(24, dtype=np.float64)
        n_int = np.empty(24, dtype=np.int32)
        delta = np.empty(24, dtype=np.float64)
        for i in range(24):
            # loop gain for T60 at string fundamental
            g = 10.0 ** (-3.0 / (max(t60[i], 0.15) * freqs_eff[i]))
            g_decay[i] = min(g, 0.9998)
            ni, dl = self._resolve_delay(freqs_eff[i], alpha, disp_a, dc_R)
            n_int[i] = ni
            delta[i] = dl
        self.g_decay = g_decay
        self.n_int = n_int
        self.delta = delta
        self.base_delta = delta.copy()

    def render(self, x: np.ndarray, weights: np.ndarray, *, mode: str = "Piano",
               decay: float = 2.8, brightness: float = 4500.0, inharm: float = 0.25,
               detune_ct: float = 2.5, swell_ms: float = 15.0,
               chamber_send: float = 65.0, octave_span: str = "Balanced",
               core_strings: float = 35.0, damper: np.ndarray | None = None,
               drone_lock: bool = False, apply_bark_mask: bool = True) -> dict[str, Any]:
        """Render the 24-string harp.

        weights: (T,12) pitch-class weights from HarmonyBrain g_str @100 Hz.
        Returns dict with stereo direct array, chamber-send array, metadata.
        """
        x = np.asarray(x, dtype=np.float64)
        n = len(x)
        if n == 0:
            return {"direct": np.zeros((0, 2), np.float32),
                    "to_chamber": np.zeros((0, 2), np.float32),
                    "stage": np.zeros((0, 2), np.float32)}
        x_pre = self.prefilter(x)
        mode_idx = {"Piano": 0, "Cello": 1, "Drone": 2}.get(mode, 0)
        self._prepare_loop(decay, brightness, inharm, detune_ct, mode_idx, swell_ms)
        # amplitude taper CORE_STRINGS x^1.8 (x=core/100), strict zero at 0
        x_core = float(np.clip(core_strings / 100.0, 0.0, 1.0))
        a_str = x_core ** 1.8
        if a_str <= 0.0:
            z = np.zeros((n, 2), dtype=np.float32)
            return {"direct": z, "to_chamber": z.copy(), "stage": z.copy(),
                    "a_str": 0.0, "weights_per_frame": np.zeros((len(weights), 24))}
        # expand pitch-class weights (T,12) -> string weights (T,24)
        weights = np.asarray(weights, dtype=np.float64)
        if weights.ndim == 1:
            weights = weights[None, :]
        if weights.shape[1] == 12:
            w_str = np.stack([weights[:, self.pcs[i]] for i in range(24)], axis=1)
        elif weights.shape[1] == 24:
            w_str = weights.copy()
        else:
            raise ValueError("weights must have 12 or 24 columns")
        # register span balance Low/Balanced/Upper (C2..B2 vs C3..B3)
        span_lo = {"Low": 1.25, "Balanced": 1.0, "Upper": 0.75}.get(octave_span, 1.0)
        span_hi = {"Low": 0.75, "Balanced": 1.0, "Upper": 1.25}.get(octave_span, 1.0)
        mask = np.where(self.midi[:, None] < 48, span_lo, span_hi)[:, 0]
        w_str = w_str * mask[None, :]
        # L2 normalisation per frame (with small floor for silence frames)
        norm = np.sqrt(np.sum(w_str * w_str, axis=1, keepdims=True) + 1e-12)
        w_str = w_str / norm
        # pitch-class root estimate per frame for Bark mask: use argmax of g_str
        roots = np.argmax(weights, axis=1) if weights.shape[1] == 12 else np.zeros(len(weights), dtype=np.int64)
        w_str_masked = w_str.copy()
        if apply_bark_mask:
            for t in range(w_str_masked.shape[0]):
                gains = bark_mask_string_gains(int(roots[t]), self.midi)
                w_str_masked[t] *= gains
        # re-normalise after mask (L2 renorm keeps overall loudness stable across
        # chord changes), then apply CORE_STRINGS x^1.8 taper (strict 0 at 0%).
        norm2 = np.sqrt(np.sum(w_str_masked * w_str_masked, axis=1, keepdims=True) + 1e-12)
        w_str_masked = w_str_masked / norm2
        w_str_masked = w_str_masked * a_str
        w_str = w_str * a_str
        # need weights at least 1 row; handle zero-length models
        if len(w_str_masked) == 0:
            w_str_masked = np.full((1, 24), 1.0 / math.sqrt(24.0))
        # map model frames (100 Hz) to decimated hop -> control hop in samples
        # caller must pass a weights array sampled at 100 Hz; we upsample by nearest
        # to a control grid of ~10 ms (hop_samples = sr/100 = 480 at 48k)
        ctrl_hop = max(1, int(round(self.sr / 100.0)))
        n_ctrl = max(1, (n + ctrl_hop - 1) // ctrl_hop)
        idx = np.minimum((np.arange(n_ctrl) * len(w_str_masked)) // n_ctrl, len(w_str_masked) - 1)
        w_ctrl = w_str_masked[idx].astype(np.float64)
        # amp envelope for Cello swell (attack 45..110 ms)
        amp_env = np.ones(n, dtype=np.float64)
        if mode == "Cello":
            att_ms = float(np.clip(45.0 + 0.433 * swell_ms, 45.0, 110.0))
            # smooth envelope follower applied to input burst envelope
            env = np.zeros(n, dtype=np.float64)
            atk = 1.0 - math.exp(-1.0 / (att_ms * 1e-3 * self.sr))
            rel = 1.0 - math.exp(-1.0 / (0.080 * self.sr))
            # follow rectified input with attack/release; normalise to steady max
            e = 0.0
            for j in range(n):
                ax = abs(x_pre[j])
                if ax > e:
                    e += atk * (ax - e)
                else:
                    e += rel * (ax - e)
                env[j] = e
            # scale input by shaped envelope relative to input magnitude
            shape = np.clip(env / (np.max(env) + 1e-9), 0.0, 1.0) ** 0.7
            amp_env = 0.15 + 0.85 * shape
        # vibrato for Cello: delta in samples (approx +-1.7 samples at C2 for 4 cents)
        vib = np.zeros(n, dtype=np.float64)
        if mode == "Cello":
            for i in range(24):
                # per-string vibrato encoded separately would need 24 arrays;
                # use a shared gentle LFO rate (0.22 Hz) scaled by frequency
                pass
            t_arr = np.arange(n, dtype=np.float64) / self.sr
            # amplitude in samples: D_i * ln2/1200 * cents; use mean frequency weight
            # max 4 cents at C2 ~1.7 samples, at B3 ~0.1 samples; scale by loop period
            period_mean = np.mean(self.sr / self.freqs)
            vib_samples = 4.0 * (period_mean * math.log(2.0) / 1200.0)
            vib = vib_samples * np.sin(2.0 * math.pi * 0.22 * t_arr)
        # damper gate from ML (chord-change) — gentle damping (factor up to 0.45)
        if damper is None:
            damper_arr = np.zeros(n, dtype=np.float64)
        else:
            damper_arr = np.asarray(damper, dtype=np.float64)
            if len(damper_arr) != n:
                # damper is at 100 Hz; upsample to sample rate
                ti = np.minimum((np.arange(n) * len(damper_arr)) // max(n, 1), len(damper_arr) - 1)
                damper_arr = damper_arr[ti]
        damper_strength = 0.0 if mode == "Drone" else 0.45
        out_scale = 0.52
        drone_agc = bool(drone_lock and mode == "Drone")
        out = _strings_core(
            float(self.sr), x_pre, w_ctrl, ctrl_hop, self.n_int, self.delta,
            self.disp_a, np.full(24, self.alpha, dtype=np.float64), self.g_decay,
            0.25, self.dc_R, self.tap_frac, mode_idx, amp_env, vib, damper_arr,
            damper_strength, 0.03, 0.990, 0.9998, out_scale, drone_agc, 0.001,
        )
        # split to chamber send and direct
        send = float(np.clip(chamber_send / 100.0, 0.0, 1.0))
        direct = out * (1.0 - send)
        to_ch = out * send
        return {
            "direct": direct.astype(np.float32),
            "to_chamber": to_ch.astype(np.float32),
            "stage": out.astype(np.float32),
            "a_str": a_str,
            "weights_per_frame": w_str_masked,
            "weights_unmasked": w_str,
            "masked_frames": roots,
        }


def apply_strings_pipeline(x: np.ndarray, brain_res: dict[str, Any], *,
                           sr: int = SR, **str_kwargs) -> dict[str, Any]:
    stage = StringsStage(sr)
    out = stage.render(x, brain_res["g_str"], damper=brain_res.get("damper_gate"),
                       drone_lock=(brain_res.get("harmony_mode") == "LOCK"), **str_kwargs)
    return out


if __name__ == "__main__":
    # minimal self-test (weights may not exist yet)
    print("proto_strings_ml_3a: module OK; header exists:", DEFAULT_HEADER.exists())
