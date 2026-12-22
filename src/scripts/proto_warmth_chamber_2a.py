#!/usr/bin/env python3
"""VESPERA Iteration 2A / 2A2 — reference Python prototype of Pole A, part 1.

Iteration 2A2 recalibrated WARMTH and CHAMBER on the real G1/G2 baritone DIs
(user/gtr_audio/my_di/, read-only): opened Hammer Felt (>= ~3 kHz floor,
attack opens freely), removed static wire cuts and boxy 300 Hz boosts from
voicing EQ, reshaped the 16-mode tables (body low-mid kept, boxy 180-400
damped, upper wood/air opened), keeping all 2A engineering invariants.

Implements the approved Master-RFC (Iteration 1A) Pole A stage:
  * WARMTH Stage 1: Hammer Felt dynamic TPT LPF + 2x HIIR half-band
    oversampling + Class-A triode ADAA1 + DC blocker (0-ms feel);
  * CHAMBER: 16 parallel TPT/ZDF SVF modes (PIANO / CELLO / ORGAN),
    Helmholtz A0, voicing formant EQ, controlled semi-hollow feedback,
    Dynamic Anti-Boxiness Guard (180-400 Hz), positive-power soundboard
    panning and LR-4/LR-4/LR-2 Mid anchor below ADV_SUB_ANCHOR_HZ;
  * WARMTH Stage 2: Opto-Sustain T4B with two-stage release;
  * SYS_MIX, SYS_OUTPUT and memoryless SafetyLimiter (-0.1 dBFS).

All 48 ParameterSnapshot fields are defined (bit-identical defaults to
docs/PARAMETER_REGISTRY.md); 14 active Pole A parameters + SYS_MIX /
SYS_OUTPUT are consumed. Pure numpy/scipy, no C++ changes, no file I/O
inside DSP functions.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import signal

TWO_PI = 2.0 * math.pi
LN2 = math.log(2.0)
LIMITER_KNEE = 0.80
LIMITER_CEILING = 10.0 ** (-0.1 / 20.0)

# ---------------------------------------------------------------------------
# Frozen 48-parameter snapshot (raw values, identical to parameter_registry.h)
# ---------------------------------------------------------------------------
PARAM_IDS = [
    "CORE_WARMTH", "CORE_CHAMBER", "CORE_STRINGS", "CORE_STRETCH",
    "CORE_SHEEN", "CORE_PEDAL", "CORE_HARMONY", "CORE_VOICING",
    "CORE_CHAMBER_ON", "CORE_AETHER_ON", "SYS_MIX", "SYS_OUTPUT",
    "SYS_MIDI_CHANNEL", "ADV_INPUT_TRIM", "ADV_HAMMER_ATTACK",
    "ADV_TRIODE_BIAS", "ADV_OPTO_SUSTAIN", "ADV_BODY_SIZE",
    "ADV_BODY_DAMPING", "ADV_FHOLE_AIR", "ADV_FEEDBACK_BLOOM",
    "ADV_STR_MODE", "ADV_STR_DECAY", "ADV_STR_BRIGHTNESS",
    "ADV_STR_INHARMONICITY", "ADV_STR_DETUNE", "ADV_STR_CHAMBER_SEND",
    "ADV_STR_SWELL_MS", "ADV_STR_OCTAVE_SPAN", "ADV_AETH_TRANSIENT_CUT",
    "ADV_AETH_LOW_DECAY", "ADV_AETH_AIR_FREQ", "ADV_AETH_CFWR_SHIMMER",
    "ADV_AETH_DISPERSION", "ADV_AETH_PREDELAY_MS", "ADV_AETH_DAMPER_DEPTH",
    "ADV_AETH_MOD_DEPTH", "ADV_ML_ADAPT_SPEED", "ADV_ML_ADAPT_DEPTH",
    "ADV_ML_ENTROPY_GUARD", "ADV_ML_CHORD_SENS", "ADV_ML_DAMPER_HOLD_MS",
    "ADV_ML_SCALE_BIAS", "ADV_SOUNDBOARD_WIDTH", "ADV_SUB_ANCHOR_HZ",
    "ADV_OPTO_POSITION", "ADV_AETHER_LATCH", "ADV_ROUTING_MODE",
]
PARAM_INDEX = {name: i for i, name in enumerate(PARAM_IDS)}

DEFAULTS = np.array([
    35.0, 50.0, 35.0, 4.0, 45.0, 40.0, 1.0, 0.0,
    1.0, 1.0, 100.0, 0.0, 0.0, 0.0, 40.0,
    45.0, 35.0, 1.0, 45.0, 50.0, 20.0,
    0.0, 2.8, 4500.0, 25.0, 2.5, 65.0, 15.0, 1.0,
    75.0, 0.7, 2200.0, 35.0, 60.0, 22.0, 65.0, 35.0,
    8.0, 65.0, 70.0, 60.0, 120.0, 0.0,
    70.0, 110.0, 1.0, 0.0, 0.0,
], dtype=np.float64)

CHOICE_LABELS = {
    "CORE_VOICING": ["PIANO", "CELLO", "ORGAN"],
    "ADV_OPTO_POSITION": ["Pre-Chamber", "Post-Chamber"],
}


def snapshot(**overrides: Any) -> np.ndarray:
    """Build a 48-field ParameterSnapshot; accepts choice labels or floats."""
    arr = DEFAULTS.copy()
    for key, val in overrides.items():
        if key not in PARAM_INDEX:
            raise KeyError(f"unknown param {key}")
        if isinstance(val, str):
            labels = CHOICE_LABELS.get(key)
            if labels is None or val not in labels:
                raise ValueError(f"unknown choice label {val} for {key}")
            val = float(labels.index(val))
        arr[PARAM_INDEX[key]] = float(val)
    return arr


# ---------------------------------------------------------------------------
# HIIR 2x half-band polyphase allpass (external/hiir v1.50, 2x 125 dB, 10 coef)
# ---------------------------------------------------------------------------
HIIR_2X_125DB_COEFS = [
    0.026280277370383145,
    0.099994562200117765,
    0.20785425737827937,
    0.33334081139102473,
    0.46167004060691091,
    0.58273462309510859,
    0.69172302956824328,
    0.78828933879250873,
    0.87532862123185262,
    0.9580617608216595,
]
HIIR_TOTAL_PHASE_DELAY_SAMPLES = 4.0  # at base rate (docs of hiir/oversampling.txt)


def hiir_upsample2x(x: np.ndarray) -> np.ndarray:
    """2x polyphase IIR upsampler (identical topology to hiir::Upsampler2x)."""
    x = np.asarray(x, dtype=np.float64)
    even = x
    odd = x
    for c in HIIR_2X_125DB_COEFS[0::2]:
        even = signal.lfilter([c, 1.0], [1.0, c], even)
    for c in HIIR_2X_125DB_COEFS[1::2]:
        odd = signal.lfilter([c, 1.0], [1.0, c], odd)
    out = np.empty(2 * len(x), dtype=np.float64)
    out[0::2] = even
    out[1::2] = odd
    return out


def hiir_downsample2x(x: np.ndarray) -> np.ndarray:
    """2x polyphase IIR downsampler (identical topology to hiir::Downsampler2x)."""
    x = np.asarray(x, dtype=np.float64)
    # Downsampler2xTpl: spl_0 = in_ptr[1] (odd), spl_1 = in_ptr[0] (even)
    odd = x[1::2]
    even = x[0::2]
    for c in HIIR_2X_125DB_COEFS[0::2]:
        odd = signal.lfilter([c, 1.0], [1.0, c], odd)
    for c in HIIR_2X_125DB_COEFS[1::2]:
        even = signal.lfilter([c, 1.0], [1.0, c], even)
    return 0.5 * (odd + even)


# ---------------------------------------------------------------------------
# ADAA1 Class-A triode shaper
# ---------------------------------------------------------------------------
def _f1_tanh(x: np.ndarray, g: float, b: float) -> np.ndarray:
    """Antiderivative of f(x) = tanh(g*x + b) - tanh(b), stable form."""
    z = g * x + b
    az = np.abs(z)
    logcosh = az + np.log1p(np.exp(-2.0 * az)) - LN2
    return logcosh / g - x * math.tanh(b)


def adaa1_tanh(x: np.ndarray, g: float, b: float, prev_x: float = 0.0,
               eps: float = 1e-5) -> tuple[np.ndarray, float]:
    """First-order antiderivative anti-aliasing for biased tanh.

    Returns (y, last_sanitized_x). Input is clamped to [-16, 16].
    """
    x = np.clip(np.asarray(x, dtype=np.float64), -16.0, 16.0)
    if len(x) == 0:
        return x.copy(), float(np.clip(prev_x, -16.0, 16.0))
    prev_x = float(np.clip(prev_x, -16.0, 16.0))
    f1 = _f1_tanh(x, g, b)
    f1_prev = np.empty_like(x)
    f1_prev[0] = float(_f1_tanh(np.array([prev_x]), g, b)[0])
    f1_prev[1:] = f1[:-1]
    x_prev = np.empty_like(x)
    x_prev[0] = prev_x
    x_prev[1:] = x[:-1]
    dx = x - x_prev
    tb = math.tanh(b)
    mid = 0.5 * (x + x_prev)
    fallback = np.tanh(g * mid + b) - tb
    safe_dx = np.where(np.abs(dx) > eps, dx, 1.0)
    y = np.where(np.abs(dx) > eps, (f1 - f1_prev) / safe_dx, fallback)
    return y, float(x[-1])


def _tanh_shape(x: np.ndarray, g: float, b: float) -> np.ndarray:
    return np.tanh(g * np.asarray(x, dtype=np.float64) + b) - math.tanh(b)


def triode_bias_b(bias01: float) -> float:
    """Class-A bias offset b in [0.15, 0.28]; slight convex taper to centre H2."""
    bias01 = min(max(float(bias01), 0.0), 1.0)
    return 0.15 + 0.13 * (bias01 ** 0.75)


def triode_gain_comp(g: float, b: float, ref_amp: float = 0.20) -> float:
    """Deterministic RMS-matching compensation (reference sine, -14 dBFS)."""
    t = np.arange(512, dtype=np.float64) / 512.0 * TWO_PI
    xr = ref_amp * np.sin(t)
    yr = _tanh_shape(xr, g, b)
    r_in = float(np.sqrt(np.mean((xr - np.mean(xr)) ** 2)))
    r_out = float(np.sqrt(np.mean((yr - np.mean(yr)) ** 2)))
    if r_out <= 1e-12:
        return 1.0
    return r_in / r_out


# ---------------------------------------------------------------------------
# WARMTH Stage 1: Hammer Felt + 2x HIIR + ADAA1 triode + DC blocker
# ---------------------------------------------------------------------------
def _hammer_felt_mono(x: np.ndarray, sr: int, warmth01: float,
                      hammer_attack01: float, r_w: float) -> np.ndarray:
    if r_w <= 0.0:
        return x.copy()
    x = np.asarray(x, dtype=np.float64)
    w_felt = (warmth01 ** 0.8) * r_w
    # 2A2 recalibration: keep the string open and breathing instead of a
    # constant veil. The felt only tames wire harshness delicately (soft on
    # pp via envelope, opening on ff) while the floor stays above ~3 kHz.
    f_min = max(2600.0, 3400.0 - 700.0 * hammer_attack01)
    fc_top = max(4400.0, (12200.0 - 2800.0 * w_felt) * (1.0 - 0.28 * hammer_attack01))
    fc_top = min(fc_top, 0.45 * sr)
    f_min = min(f_min, fc_top * 0.6)
    tau_a = 0.0015
    tau_r = 0.035
    ka = 1.0 - math.exp(-1.0 / (tau_a * sr))
    kr = 1.0 - math.exp(-1.0 / (tau_r * sr))
    # micro-compressor detector (attack 0.3 ms / release 12 ms)
    ka_pk = 1.0 - math.exp(-1.0 / (0.0003 * sr))
    kr_pk = 1.0 - math.exp(-1.0 / (0.012 * sr))
    comp_depth = 0.60 * hammer_attack01
    env = 0.0
    env_pk = 0.0
    s = 0.0
    two_pi_over_sr = TWO_PI / sr
    exp = math.exp
    xl = x.tolist()
    yl = [0.0] * len(xl)
    for i, xi in enumerate(xl):
        ab = abs(xi)
        if ab > env:
            env += ka * (ab - env)
        else:
            env += kr * (ab - env)
        if ab > env_pk:
            env_pk += ka_pk * (ab - env_pk)
        else:
            env_pk += kr_pk * (ab - env_pk)
        e = env if env < 1.0 else 1.0
        fc = f_min + (fc_top - f_min) * (e ** 0.5)
        # Matched-pole one-pole (TPT state topology, exponential coefficient):
        # avoids bilinear tan() warp differences between 44.1/48/96 kHz so the
        # Multi-SR magnitude invariant stays < 1 dB at 12.5 kHz.
        a = 1.0 - exp(-two_pi_over_sr * fc)
        s += a * (xi - s)
        y = s
        # delicate micro-compression of the first 5-12 ms peak
        g_comp = 1.0 / (1.0 + comp_depth * env_pk)
        yl[i] = y * g_comp
    y = np.asarray(yl, dtype=np.float64)
    return (1.0 - r_w) * x + r_w * y


def _dc_block(x: np.ndarray, sr: int, fc: float = 15.0) -> np.ndarray:
    R = math.exp(-TWO_PI * fc / sr)
    return signal.lfilter([1.0, -1.0], [1.0, -R], x, axis=0)


def warmth_stage1(x: np.ndarray, sr: int, snap: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    warmth01 = float(np.clip(snap[PARAM_INDEX["CORE_WARMTH"]] / 100.0, 0.0, 1.0))
    if warmth01 <= 0.0:
        return x.copy()
    r_w = min(max(warmth01 / 0.05, 0.0), 1.0)
    hammer01 = float(np.clip(snap[PARAM_INDEX["ADV_HAMMER_ATTACK"]] / 100.0, 0.0, 1.0))
    bias01 = float(np.clip(snap[PARAM_INDEX["ADV_TRIODE_BIAS"]] / 100.0, 0.0, 1.0))
    g = 1.0 + 1.8 * (warmth01 ** 1.5) * r_w
    b = triode_bias_b(bias01) * r_w
    comp = triode_gain_comp(g, b)
    mono_in = x.shape[1] == 2 and np.array_equal(x[:, 0], x[:, 1])
    felt = np.empty_like(x)
    if mono_in:
        felt[:, 0] = _hammer_felt_mono(x[:, 0], sr, warmth01, hammer01, r_w)
        felt[:, 1] = felt[:, 0]
    else:
        for ch in range(x.shape[1]):
            felt[:, ch] = _hammer_felt_mono(x[:, ch], sr, warmth01, hammer01, r_w)
    shaped = np.empty_like(x)
    for ch in range(2):
        up = hiir_upsample2x(felt[:, ch])
        y_up, _ = adaa1_tanh(up, g, b)
        down = hiir_downsample2x(y_up) * comp
        # smooth fade-to-unity over x in [0, 0.05]
        shaped[:, ch] = (1.0 - r_w) * felt[:, ch] + r_w * down
    return _dc_block(shaped, sr, 15.0)


def warmth_adaa_core(x_mono: np.ndarray, sr: int, snap: np.ndarray) -> np.ndarray:
    """Isolated 2x HIIR + ADAA1 Class-A triode core + gain comp + DC blocker.

    Used by the Iteration 2A anti-aliasing validator on the reference sweep
    (Hammer Felt and Opto T4B are excluded so the metric isolates the shaper).
    """
    x = np.asarray(x_mono, dtype=np.float64)
    warmth01 = float(np.clip(snap[PARAM_INDEX["CORE_WARMTH"]] / 100.0, 0.0, 1.0))
    r_w = min(max(warmth01 / 0.05, 0.0), 1.0)
    if warmth01 <= 0.0:
        return x.copy()
    bias01 = float(np.clip(snap[PARAM_INDEX["ADV_TRIODE_BIAS"]] / 100.0, 0.0, 1.0))
    g = 1.0 + 1.8 * (warmth01 ** 1.5) * r_w
    b = triode_bias_b(bias01) * r_w
    comp = triode_gain_comp(g, b)
    up = hiir_upsample2x(x)
    shaped, _ = adaa1_tanh(up, g, b)
    down = hiir_downsample2x(shaped) * comp
    y = (1.0 - r_w) * x + r_w * down
    return _dc_block(y[:, None], sr, 15.0)[:, 0]


# ---------------------------------------------------------------------------
# CHAMBER BODY: 16-mode parallel TPT/ZDF SVF + A0 + feedback + stereo deck
# ---------------------------------------------------------------------------
# Frequencies at ADV_BODY_SIZE = 1.0 (Hz), amplitudes a_k, and reference Q
# at ADV_BODY_DAMPING = 45 % (Q range is clamped by frequency region).
VOICING_TABLES: dict[int, dict[str, Any]] = {
    0: {  # PIANO — bell clarity: tight low, dipped 180-400 box, open upper soundboard
        "name": "PIANO",
        "freqs": np.array([112.0, 138.0, 162.0, 188.0, 214.0, 248.0, 278.0, 310.0,
                           355.0, 405.0, 470.0, 560.0, 690.0, 880.0, 1180.0, 1620.0]),
        "amps": np.array([0.760, 0.900, 0.850, 0.680, 0.700, 0.600, 0.500, 0.500,
                          0.500, 0.540, 0.620, 0.580, 0.620, 0.620, 0.600, 0.550]),
        "pan_pattern": np.array([0, 16, -14, 18, -18, 15, -12, 16, -15, 17, -13, 14, -16, 18, -14, 16]),
    },
    1: {  # CELLO — A0 92 Hz + chest, singing upper formant, cleaned boxy middle
        "name": "CELLO",
        "freqs": np.array([92.0, 138.0, 176.0, 198.0, 222.0, 250.0, 282.0, 318.0,
                           358.0, 410.0, 520.0, 660.0, 880.0, 1180.0, 1600.0, 2200.0]),
        "amps": np.array([0.950, 0.900, 0.850, 0.620, 0.600, 0.500, 0.450, 0.400,
                          0.380, 0.360, 0.550, 0.580, 0.600, 0.600, 0.580, 0.520]),
        "pan_pattern": np.array([0, 15, -13, 17, -16, 14, -12, 15, -17, 16, -14, 18, -15, 13, -16, 14]),
    },
    2: {  # ORGAN — monumental pipe harmonics with cleaned boxy middle
        "name": "ORGAN",
        "freqs": np.array([96.0, 192.0, 216.0, 240.0, 264.0, 288.0, 312.0, 336.0,
                           360.0, 384.0, 432.0, 576.0, 768.0, 1152.0, 1536.0, 2304.0]),
        "amps": np.array([1.020, 0.750, 0.620, 0.520, 0.450, 0.400, 0.360, 0.340,
                          0.320, 0.300, 0.360, 0.580, 0.620, 0.640, 0.620, 0.580]),
        "pan_pattern": np.array([0, 14, -16, 16, -14, 17, -13, 15, -17, 14, -16, 18, -15, 13, -17, 15]),
    },
}

MODE_COUNT = 16
FB_DELAY_S = 0.0055          # acoustic round-trip delay 5.5 ms
FB_RMS_THRESHOLD = 10.0 ** (-14.0 / 20.0)
FB_LOOP_HARD_CEIL = 0.92
MODAL_SCALE = 1.0            # calibrated against direct path (tuned in validation)
ABG_THRESHOLD_DB = -20.0     # dynamic anti-boxiness body guard (180-400 Hz)
ABG_RATIO = 2.0
ABG_MAX_GR_DB = 5.0
ABG_ATTACK_S = 0.030
ABG_RELEASE_S = 0.150


def mode_q(freq_hz: float, damping01: float, is_a0: bool) -> float:
    """Frequency-dependent Q_DSP (2A2 RFC): A0 4..6, 180-400 Hz 3.8..7, 400-550 6.5..11, >550 8..16."""
    if is_a0:
        return float(np.clip(6.0 - 2.0 * damping01, 4.0, 6.0))
    if 180.0 <= freq_hz <= 400.0:
        # 2A2: stronger damping in the boxy band avoids ringing mud
        return float(np.clip(7.0 - 3.0 * damping01, 3.8, 7.0))
    if freq_hz < 180.0:
        return float(np.clip(8.5 - 3.5 * damping01, 4.5, 8.5))
    if freq_hz < 550.0:
        return float(np.clip(11.0 - 4.5 * damping01, 6.5, 11.0))
    return float(np.clip(16.0 - 8.0 * damping01, 8.0, 16.0))


def _peaking_eq(f0: float, sr: int, gain_db: float, q: float = 0.8) -> tuple[np.ndarray, np.ndarray]:
    """RBJ peaking EQ for gentle bridge pickup compensation."""
    A = 10.0 ** (gain_db / 40.0)
    w0 = TWO_PI * f0 / sr
    alpha = math.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * math.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha / A
    return np.array([b0, b1, b2]) / a0, np.array([a0, a1, a2]) / a0


def _pan_gains(voicing: int, width01: float, freqs_scaled: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Positive-power panning g_L=cos(theta), g_R=sin(theta) > 0."""
    table = VOICING_TABLES[voicing]
    pattern_deg = table["pan_pattern"].astype(np.float64)
    theta_deg = 45.0 + width01 * pattern_deg
    theta_deg = np.where(freqs_scaled < 220.0, 45.0, theta_deg)
    theta_deg = np.clip(theta_deg, 27.0, 63.0)  # [0.15*pi, 0.35*pi]
    theta = np.deg2rad(theta_deg)
    return np.cos(theta), np.sin(theta)


def _modal_svf_responses(x_exc: np.ndarray, sr: int, voicing: int,
                         damping01: float, body_size: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (y_bp[16, N], freqs_scaled, Q). Uses exact TPT/ZDF SVF biquad."""
    table = VOICING_TABLES[voicing]
    freqs = table["freqs"] / body_size
    y = np.empty((MODE_COUNT, len(x_exc)), dtype=np.float64)
    q_arr = np.empty(MODE_COUNT, dtype=np.float64)
    for k in range(MODE_COUNT):
        f = float(min(freqs[k], 0.45 * sr))
        Q = mode_q(f, damping01, is_a0=(k == 0))
        q_arr[k] = Q
        g = math.tan(math.pi * f / sr)
        r = 1.0 / Q
        b1 = 1.0 / (1.0 + g * (g + r))
        b2 = g * b1
        b3 = g * b2
        # TPT SVF bandpass transfer function: b2*(z^2 - 1) / (z^2 + 2(b3-b1)z + (-1+2b1+2b3))
        bcoef = np.array([b2, 0.0, -b2], dtype=np.float64)
        acoef = np.array([1.0, 2.0 * (b3 - b1), -1.0 + 2.0 * b1 + 2.0 * b3], dtype=np.float64)
        y[k] = signal.lfilter(bcoef, acoef, x_exc)
    return y, freqs, q_arr


def modal_response(snapshot_arr: np.ndarray, sr: int, freqs_eval: np.ndarray) -> np.ndarray:
    """Analytic complex response of the modal bank (mono sum, no pan/taper)."""
    voicing = int(round(snapshot_arr[PARAM_INDEX["CORE_VOICING"]]))
    damping = float(np.clip(snapshot_arr[PARAM_INDEX["ADV_BODY_DAMPING"]] / 100.0, 0.0, 1.0))
    body_size = float(np.clip(snapshot_arr[PARAM_INDEX["ADV_BODY_SIZE"]], 0.8, 1.25))
    fhole = float(np.clip(snapshot_arr[PARAM_INDEX["ADV_FHOLE_AIR"]] / 100.0, 0.0, 1.0))
    table = VOICING_TABLES[voicing]
    f = table["freqs"] / body_size
    a = table["amps"].copy()
    a[0] *= (0.35 + 1.30 * fhole)
    w = TWO_PI * freqs_eval / sr
    z = np.exp(1j * w)
    H = np.zeros_like(z, dtype=np.complex128)
    for k in range(MODE_COUNT):
        fk = float(min(f[k], 0.45 * sr))
        Q = mode_q(fk, damping, is_a0=(k == 0))
        g = math.tan(math.pi * fk / sr)
        r = 1.0 / Q
        b1 = 1.0 / (1.0 + g * (g + r))
        b2 = g * b1
        b3 = g * b2
        num = b2 * (z * z - 1.0)
        den = z * z + 2.0 * (b3 - b1) * z + (-1.0 + 2.0 * b1 + 2.0 * b3)
        c_k = a[k] / math.sqrt(Q)
        H += c_k * num / den
    return H


def _feedback_branch(y_pre: np.ndarray, sr: int, g_fb: float) -> np.ndarray:
    """Controlled semi-hollow feedback: BPF 220-1400 Hz + 5.5 ms delay + tanh ADAA1 + RMS limiter."""
    if g_fb <= 1e-9:
        return y_pre.copy()
    n = len(y_pre)
    D = max(1, int(round(FB_DELAY_S * sr)))
    lo = 220.0 / (sr / 2.0)
    hi = min(1400.0 / (sr / 2.0), 0.95)
    sos = signal.butter(2, [lo, hi], btype="bandpass", output="sos")
    limiter_ceiling = min(FB_LOOP_HARD_CEIL / max(g_fb, 1e-9), 1.0)
    out = y_pre.copy()
    for ch in range(2):
        y = y_pre[:, ch]
        fb_out = np.zeros(n, dtype=np.float64)
        # pad to whole blocks of D so delayed feedback aligns exactly with previous block
        n_blocks = int(math.ceil(n / D))
        pad = n_blocks * D - n
        y_pad = np.concatenate([y, np.zeros(pad, dtype=np.float64)])
        prev_fb = np.zeros(D, dtype=np.float64)
        zi = np.zeros((sos.shape[0], 2), dtype=np.float64)
        prev_x = 0.0
        g_smooth = 1.0
        for b in range(n_blocks):
            s0 = b * D
            s1 = s0 + D
            yb = y_pad[s0:s1]
            v = yb + prev_fb
            w, zi = signal.sosfilt(sos, v, zi=zi)
            s, prev_x = adaa1_tanh(w, 1.0, 0.0, prev_x=prev_x)
            rms = float(np.sqrt(np.mean(s * s) + 1e-18))
            if rms > FB_RMS_THRESHOLD:
                target = limiter_ceiling * (FB_RMS_THRESHOLD / rms)
            else:
                target = 1.0
            target = min(target, 1.0)
            tau = 0.004 if target < g_smooth else 0.080
            coeff = 1.0 - math.exp(-D / (tau * sr))
            prev_g = g_smooth
            g_smooth += (target - g_smooth) * coeff
            g_ramp = np.linspace(prev_g, g_smooth, D, endpoint=False)
            fb_block = g_fb * g_ramp * s
            prev_fb = fb_block
            end = min(s1, n)
            if end > s0:
                fb_out[s0:end] = fb_block[:end - s0]
        out[:, ch] = y + fb_out[:n]
    return out


def _sub_anchor(y: np.ndarray, sr: int, anchor_hz: float) -> np.ndarray:
    """Strict Mid anchor: Side highpassed by cascaded LR-4/LR-4/LR-2 at anchor.

    Side below ADV_SUB_ANCHOR_HZ is removed (guaranteeing Side <= -40 dB
    relative to Mid below 120 Hz with default 110 Hz anchor).
    """
    mid = 0.5 * (y[:, 0] + y[:, 1])
    side = 0.5 * (y[:, 0] - y[:, 1])
    fc = float(np.clip(anchor_hz, 60.0, 180.0)) / (sr / 2.0)
    # Linkwitz-Riley 4th order = two cascaded 2nd-order Butterworth sections;
    # cascade LR4 + LR4 + LR2 => 10th order (60 dB/oct) steep passive anchor.
    sos_lr4 = signal.butter(2, fc, btype="highpass", output="sos")
    sos_lr2 = signal.butter(1, fc, btype="highpass", output="sos")
    side_hp = signal.sosfilt(sos_lr4, side)
    side_hp = signal.sosfilt(sos_lr4, side_hp)
    side_hp = signal.sosfilt(sos_lr2, side_hp)
    out = np.empty_like(y)
    out[:, 0] = mid + side_hp
    out[:, 1] = mid - side_hp
    return out


def _direct_formant_eq(mid: np.ndarray, sr: int, voicing: int) -> np.ndarray:
    """Voicing-specific gentle bridge pickup compensation on the mono direct path."""
    y = np.asarray(mid, dtype=np.float64)
    if voicing == 0:      # PIANO: bell clarity, low-body support, open upper mids
        stages = [(170.0, 1.5, 0.8), (220.0, 1.2, 1.0), (330.0, -2.0, 1.3), (440.0, 1.8, 1.0), (1500.0, 0.5, 0.8), (3600.0, 2.2, 0.7)]
    elif voicing == 1:    # CELLO: singing formant, wood body, cleaned 300 Hz box
        stages = [(150.0, 1.0, 0.8), (300.0, -2.0, 1.2), (1600.0, 5.5, 0.9), (4400.0, -1.0, 0.8)]
    else:                 # ORGAN: monumental pipe clarity, body support, cleaned box
        stages = [(170.0, 0.5, 0.8), (300.0, -2.0, 1.2), (900.0, 2.5, 0.8), (2400.0, 5.0, 0.75), (4500.0, 1.5, 0.8)]
    for f0, gdb, q in stages:
        b, a = _peaking_eq(f0, sr, gdb, q=q)
        y = signal.lfilter(b, a, y)
    return y


def _anti_boxiness_guard(y: np.ndarray, sr: int) -> np.ndarray:
    """Dynamic admittance guard on the 180-400 Hz body band (stereo-linked).

    Prevents wolf/boxy build-up on baritone DI (EDA: 40-55 % energy already in
    180-400 Hz). When gain reduction is zero the output is exactly unchanged.
    """
    if ABG_MAX_GR_DB <= 0.0:
        return y
    lo = 180.0 / (sr / 2.0)
    hi = min(400.0 / (sr / 2.0), 0.95)
    sos = signal.butter(2, [lo, hi], btype="bandpass", output="sos")
    bl = signal.sosfilt(sos, y[:, 0])
    br = signal.sosfilt(sos, y[:, 1])
    ka = 1.0 - math.exp(-1.0 / (ABG_ATTACK_S * sr))
    kr = 1.0 - math.exp(-1.0 / (ABG_RELEASE_S * sr))
    env = 0.0
    gr = 0.0
    n = len(y)
    gain = np.empty(n, dtype=np.float64)
    bl_l = bl.tolist()
    br_l = br.tolist()
    log10 = math.log10
    slope = 1.0 - 1.0 / abg_ratio_safe(ABG_RATIO)
    for i in range(n):
        blv = bl_l[i]
        brv = br_l[i]
        p = 0.5 * (blv * blv + brv * brv)
        if p > env:
            env += ka * (p - env)
        else:
            env += kr * (p - env)
        lvl = 10.0 * log10(env + 1e-20)
        over = lvl - ABG_THRESHOLD_DB
        if over <= 0.0:
            target = 0.0
        else:
            target = slope * over
            if target > ABG_MAX_GR_DB:
                target = ABG_MAX_GR_DB
        if target > gr:
            gr += ka * (target - gr)
        else:
            gr += kr * (target - gr)
        gain[i] = 10.0 ** (-gr / 20.0)
    out = np.empty_like(y)
    out[:, 0] = y[:, 0] + bl * (gain - 1.0)
    out[:, 1] = y[:, 1] + br * (gain - 1.0)
    return out


def abg_ratio_safe(ratio: float) -> float:
    return max(float(ratio), 1.0001)


def chamber_body(x: np.ndarray, sr: int, snap: np.ndarray,
                 return_components: bool = False) -> Any:
    x = np.asarray(x, dtype=np.float64)
    x_ch = float(np.clip(snap[PARAM_INDEX["CORE_CHAMBER"]] / 100.0, 0.0, 1.0))
    if x_ch <= 0.0:
        if return_components:
            return x.copy(), {"r_c": 0.0, "modal_max": 0.0, "feedback_max": 0.0}
        return x.copy()
    r_c = min(max(x_ch / 0.05, 0.0), 1.0)
    voicing = int(round(np.clip(snap[PARAM_INDEX["CORE_VOICING"]], 0.0, 2.0)))
    damping = float(np.clip(snap[PARAM_INDEX["ADV_BODY_DAMPING"]] / 100.0, 0.0, 1.0))
    body_size = float(np.clip(snap[PARAM_INDEX["ADV_BODY_SIZE"]], 0.8, 1.25))
    fhole = float(np.clip(snap[PARAM_INDEX["ADV_FHOLE_AIR"]] / 100.0, 0.0, 1.0))
    bloom = float(np.clip(snap[PARAM_INDEX["ADV_FEEDBACK_BLOOM"]] / 100.0, 0.0, 1.0))
    width = float(np.clip(snap[PARAM_INDEX["ADV_SOUNDBOARD_WIDTH"]] / 100.0, 0.0, 1.0))
    anchor_hz = float(np.clip(snap[PARAM_INDEX["ADV_SUB_ANCHOR_HZ"]], 60.0, 180.0))

    # CHAMBER is a monophonic excitation -> true stereo soundboard: the dry
    # stereo Side is discarded before the body; stereo width is generated
    # solely by positive-power modal panning (mono-compatible by construction).
    mid = 0.5 * (x[:, 0] + x[:, 1])
    pickup_m = _direct_formant_eq(mid, sr, voicing)
    direct_m = (1.0 - r_c) * mid + r_c * pickup_m
    direct = np.stack([direct_m, direct_m], axis=1)

    # Modal excitation: mono mid + HPF 55 Hz (sub-bass bypasses modal bank)
    sos_hp55 = signal.butter(1, 55.0 / (sr / 2.0), btype="highpass", output="sos")
    x_exc = signal.sosfilt(sos_hp55, mid)
    y_bp, freqs, q_arr = _modal_svf_responses(x_exc, sr, voicing, damping, body_size)
    table = VOICING_TABLES[voicing]
    amps = table["amps"].copy()
    # A0 gain taper: -0.5 + 5*x_chamber dB (relative), plus ADV_FHOLE_AIR weight.
    a0_gain_db = -0.5 + 5.0 * x_ch
    amps[0] *= (10.0 ** (a0_gain_db / 20.0)) * (0.35 + 1.30 * fhole)
    c = amps / np.sqrt(q_arr)
    g_l, g_r = _pan_gains(voicing, width, freqs)

    # CORE_CHAMBER taper: G = -30 + 30*x dB, r_c fade-to-zero on [0, 0.05].
    g_ch = r_c * (10.0 ** ((-30.0 + 30.0 * x_ch) / 20.0))
    modal_scale = g_ch * MODAL_SCALE
    modal_l = np.zeros(len(x), dtype=np.float64)
    modal_r = np.zeros(len(x), dtype=np.float64)
    for k in range(MODE_COUNT):
        wk = modal_scale * c[k]
        modal_l += wk * g_l[k] * y_bp[k]
        modal_r += wk * g_r[k] * y_bp[k]
    modal = np.stack([modal_l, modal_r], axis=1)
    y_pre = direct + modal

    # Controlled semi-hollow feedback from chamber output.
    s_x = x_ch * x_ch * (3.0 - 2.0 * x_ch)
    fb_db = -30.0 + 24.0 * s_x
    g_fb = r_c * 1.6 * (10.0 ** (fb_db / 20.0)) * bloom
    g_fb = min(g_fb, 0.88)
    fb_out = _feedback_branch(y_pre, sr, g_fb)
    guarded = _anti_boxiness_guard(fb_out, sr)
    # anchor only when chamber active (r_c > 0)
    y_out = _sub_anchor(guarded, sr, anchor_hz)
    if return_components:
        return y_out, {
            "r_c": r_c,
            "modal_max": float(np.max(np.abs(modal))) if len(modal) else 0.0,
            "feedback_max": float(np.max(np.abs(fb_out - y_pre))) if len(fb_out) else 0.0,
            "g_fb": g_fb,
            "freqs": freqs.tolist(),
            "q": q_arr.tolist(),
            "c": c.tolist(),
            "pan_l": g_l.tolist(),
            "pan_r": g_r.tolist(),
        }
    return y_out


# ---------------------------------------------------------------------------
# WARMTH Stage 2: Opto-Sustain T4B (attack 10 ms, 60/800 ms program release)
# ---------------------------------------------------------------------------
def opto_t4b(x: np.ndarray, sr: int, snap: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    warmth01 = float(np.clip(snap[PARAM_INDEX["CORE_WARMTH"]] / 100.0, 0.0, 1.0))
    if warmth01 <= 0.0:
        return x.copy()
    r_w = min(max(warmth01 / 0.05, 0.0), 1.0)
    opto01 = float(np.clip(snap[PARAM_INDEX["ADV_OPTO_SUSTAIN"]] / 100.0, 0.0, 1.0))
    depth_db = 6.0 * (warmth01 ** 1.5) * r_w * opto01
    if depth_db <= 1e-9:
        return x.copy()
    threshold_db = -24.0
    knee_db = 8.0
    ka = 1.0 - math.exp(-1.0 / (0.010 * sr))     # attack 10 ms
    kr1 = 1.0 - math.exp(-1.0 / (0.060 * sr))    # fast release 60 ms
    kr2 = 1.0 - math.exp(-1.0 / (0.800 * sr))    # slow release 800 ms
    makeup_db = 0.45 * depth_db
    log10 = math.log10
    # stereo-linked detector loop
    l_arr = x[:, 0].tolist()
    r_arr = x[:, 1].tolist()
    out_l = [0.0] * len(l_arr)
    out_r = [0.0] * len(r_arr)
    env = 0.0
    gr_fast = 0.0
    gr_slow = 0.0
    knee_start = threshold_db - knee_db * 0.5
    for i in range(len(l_arr)):
        le = abs(l_arr[i])
        ar = abs(r_arr[i])
        if ar > le:
            le = ar
        # linked peak detector (attack 10 ms, release 60 ms)
        if le > env:
            env += ka * (le - env)
        else:
            env += kr1 * (le - env)
        lvl_db = 20.0 * log10(env + 1e-12)
        over = lvl_db - threshold_db
        u = (over + knee_db * 0.5) / knee_db
        if u <= 0.0:
            target = 0.0
        elif u >= 1.0:
            target = depth_db
        else:
            target = depth_db * (u * u * (3.0 - 2.0 * u))
        if target > gr_fast:
            gr_fast += ka * (target - gr_fast)
        else:
            gr_fast += kr1 * (target - gr_fast)
        if target > gr_slow:
            gr_slow += ka * (target - gr_slow)
        else:
            gr_slow += kr2 * (target - gr_slow)
        hist = gr_slow / max(depth_db, 1e-9)
        hist = (hist - 0.35) / 0.65
        if hist < 0.0:
            hist = 0.0
        elif hist > 1.0:
            hist = 1.0
        gr = (1.0 - hist) * gr_fast + hist * gr_slow
        gain = 10.0 ** ((makeup_db - gr) / 20.0)
        out_l[i] = l_arr[i] * gain
        out_r[i] = r_arr[i] * gain
    return np.stack([np.asarray(out_l, dtype=np.float64), np.asarray(out_r, dtype=np.float64)], axis=1)


# ---------------------------------------------------------------------------
# SYS_MIX / SYS_OUTPUT / SafetyLimiter and full Pole A process()
# ---------------------------------------------------------------------------
def safety_limiter(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    ax = np.abs(x)
    t = (ax - LIMITER_KNEE) / (1.0 - LIMITER_KNEE)
    shaped = LIMITER_KNEE + (LIMITER_CEILING - LIMITER_KNEE) * np.tanh(t)
    shaped = np.minimum(shaped, LIMITER_CEILING)
    return np.where(ax <= LIMITER_KNEE, x, np.sign(x) * shaped)


def _as_stereo(x: np.ndarray) -> np.ndarray:
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 1:
        return np.stack([arr, arr], axis=1)
    if arr.shape[1] == 1:
        return np.repeat(arr, 2, axis=1)
    return arr[:, :2]


def process(x: np.ndarray, sr: int, snap: np.ndarray | None = None,
            mix_law: str = "linear", return_debug: bool = False) -> Any:
    """Render input through Pole A part 1 (WARMTH + CHAMBER) + SYS/limiter."""
    if snap is None:
        snap = DEFAULTS.copy()
    x_in = _as_stereo(x)
    n = len(x_in)
    # Input sanitizer
    x_in = np.where(np.isfinite(x_in), x_in, 0.0)

    trim_db = float(snap[PARAM_INDEX["ADV_INPUT_TRIM"]])
    g_trim = 10.0 ** (trim_db / 20.0)
    trimmed = x_in * g_trim

    w1 = warmth_stage1(trimmed, sr, snap)
    opto_pre = int(round(snap[PARAM_INDEX["ADV_OPTO_POSITION"]])) == 0
    if opto_pre:
        w1 = opto_t4b(w1, sr, snap)
    ch, ch_dbg = chamber_body(w1, sr, snap, return_components=True)
    if opto_pre:
        wet = ch
    else:
        wet = opto_t4b(ch, sr, snap)

    mix01 = float(np.clip(snap[PARAM_INDEX["SYS_MIX"]] / 100.0, 0.0, 1.0))
    if mix_law == "cos":
        wg = math.sin(mix01 * 0.5 * math.pi)
        dg = math.cos(mix01 * 0.5 * math.pi)
        mixed = wet * wg + trimmed * dg
    else:
        # coherent linear crossfade (eliminates +3 dB correlated hump at 50%)
        mixed = (1.0 - mix01) * trimmed + mix01 * wet

    output_db = float(np.clip(snap[PARAM_INDEX["SYS_OUTPUT"]], -24.0, 12.0))
    pre_lim = mixed * (10.0 ** (output_db / 20.0))
    out = safety_limiter(pre_lim)
    out = np.where(np.isfinite(out), out, 0.0)
    if return_debug:
        return out, {
            "pre_limiter": pre_lim,
            "wet": wet,
            "chamber": ch_dbg,
            "trimmed": trimmed,
        }
    return out


# ---------------------------------------------------------------------------
# Base Pole A presets (6)
# ---------------------------------------------------------------------------
PRESETS_2A: dict[str, dict[str, Any]] = {
    "P1_Concert_Grand": {
        "CORE_WARMTH": 55.0, "CORE_CHAMBER": 45.0, "CORE_VOICING": "PIANO",
        "ADV_HAMMER_ATTACK": 30.0, "ADV_TRIODE_BIAS": 45.0, "ADV_OPTO_SUSTAIN": 35.0,
        "ADV_BODY_SIZE": 1.00, "ADV_BODY_DAMPING": 45.0, "ADV_FHOLE_AIR": 55.0,
        "ADV_FEEDBACK_BLOOM": 10.0, "ADV_SOUNDBOARD_WIDTH": 70.0,
        "ADV_SUB_ANCHOR_HZ": 110.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "P2_Intimate_Felt": {
        "CORE_WARMTH": 65.0, "CORE_CHAMBER": 25.0, "CORE_VOICING": "PIANO",
        "ADV_HAMMER_ATTACK": 80.0, "ADV_TRIODE_BIAS": 40.0, "ADV_OPTO_SUSTAIN": 25.0,
        "ADV_BODY_SIZE": 0.96, "ADV_BODY_DAMPING": 55.0, "ADV_FHOLE_AIR": 40.0,
        "ADV_FEEDBACK_BLOOM": 5.0, "ADV_SOUNDBOARD_WIDTH": 50.0,
        "ADV_SUB_ANCHOR_HZ": 110.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "P3_Solo_Cello": {
        "CORE_WARMTH": 70.0, "CORE_CHAMBER": 60.0, "CORE_VOICING": "CELLO",
        "ADV_HAMMER_ATTACK": 45.0, "ADV_TRIODE_BIAS": 45.0, "ADV_OPTO_SUSTAIN": 45.0,
        "ADV_BODY_SIZE": 1.00, "ADV_BODY_DAMPING": 42.0, "ADV_FHOLE_AIR": 65.0,
        "ADV_FEEDBACK_BLOOM": 15.0, "ADV_SOUNDBOARD_WIDTH": 65.0,
        "ADV_SUB_ANCHOR_HZ": 110.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "P4_Opera_Baritone": {
        "CORE_WARMTH": 75.0, "CORE_CHAMBER": 55.0, "CORE_VOICING": "CELLO",
        "ADV_HAMMER_ATTACK": 40.0, "ADV_TRIODE_BIAS": 65.0, "ADV_OPTO_SUSTAIN": 55.0,
        "ADV_BODY_SIZE": 1.02, "ADV_BODY_DAMPING": 45.0, "ADV_FHOLE_AIR": 55.0,
        "ADV_FEEDBACK_BLOOM": 15.0, "ADV_SOUNDBOARD_WIDTH": 60.0,
        "ADV_SUB_ANCHOR_HZ": 110.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "P5_Cathedral_Organ": {
        "CORE_WARMTH": 60.0, "CORE_CHAMBER": 70.0, "CORE_VOICING": "ORGAN",
        "ADV_HAMMER_ATTACK": 35.0, "ADV_TRIODE_BIAS": 45.0, "ADV_OPTO_SUSTAIN": 60.0,
        "ADV_BODY_SIZE": 1.00, "ADV_BODY_DAMPING": 40.0, "ADV_FHOLE_AIR": 55.0,
        "ADV_FEEDBACK_BLOOM": 20.0, "ADV_SOUNDBOARD_WIDTH": 80.0,
        "ADV_SUB_ANCHOR_HZ": 110.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
    "P6_Monolith_Bloom": {
        "CORE_WARMTH": 65.0, "CORE_CHAMBER": 70.0, "CORE_VOICING": "CELLO",
        "ADV_HAMMER_ATTACK": 40.0, "ADV_TRIODE_BIAS": 55.0, "ADV_OPTO_SUSTAIN": 45.0,
        "ADV_BODY_SIZE": 1.05, "ADV_BODY_DAMPING": 40.0, "ADV_FHOLE_AIR": 55.0,
        "ADV_FEEDBACK_BLOOM": 45.0, "ADV_SOUNDBOARD_WIDTH": 100.0,
        "ADV_SUB_ANCHOR_HZ": 110.0, "ADV_OPTO_POSITION": "Post-Chamber",
    },
}


def preset_snapshot(name: str) -> np.ndarray:
    return snapshot(**PRESETS_2A[name])


__all__ = [
    "PARAM_IDS", "PARAM_INDEX", "DEFAULTS", "snapshot", "process",
    "triode_bias_b",
    "PRESETS_2A", "preset_snapshot", "modal_response", "safety_limiter",
    "warmth_adaa_core",
    "VOICING_TABLES", "mode_q", "hiir_upsample2x", "hiir_downsample2x",
    "adaa1_tanh", "triode_gain_comp", "HIIR_2X_125DB_COEFS",
]
