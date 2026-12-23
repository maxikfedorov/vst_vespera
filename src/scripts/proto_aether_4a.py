#!/usr/bin/env python3
"""VESPERA Iteration 4A — Python prototype of Pole B (`AETHER`).

Mathematically strict offline reference for the bright, viscous stretch reverb:
  * 0-ms 2-band dual-envelope transient suppressor (phase-coherent 1st-order
    1.5 kHz crossover);
  * damper-aligned pre-delay (0..60 ms, default 22 ms);
  * 4-stage energy-preserving normalized lattice-allpass plate dispersion;
  * N=8 two-stage Velvet/Hadamard scattering or N=16 FWHT FDN with mutually
    prime line lengths scaled by sample rate;
  * passive inverted T60(f): low shelf 180 Hz, hidden air shelf, high shelf
    10.5 kHz, strict max|H_abs,i| <= 0.9997;
  * band-limited CFWR-ADAA1 shimmer (450 Hz..4.2 kHz, DC block 120 Hz);
  * hidden energy-preserving lattice modulation (<=0.25 ms, <=1.1 cent);
  * Smart Piano Damper driven by ML damper_gate;
  * orthogonal even/odd FDN output basis + Mid-anchor below ~120 Hz;
  * Freeze, routing (Serial / Parallel / Strings -> Aether), strict 0% bypass.

This file is Phase A only: it does not touch production C++.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

import numpy as np
from numba import njit
from scipy import signal

# ---------------------------------------------------------------------------
# Constants from RFC 1A / PARAMETER_REGISTRY
# ---------------------------------------------------------------------------

N16_DELAYS_48K = np.array(
    [1399, 1511, 1627, 1759, 1901, 2039, 2179, 2333,
     2477, 2633, 2791, 2953, 3119, 3271, 3413, 3547],
    dtype=np.int64,
)
N8_SELECT = np.array([0, 2, 4, 6, 8, 10, 12, 14], dtype=np.int64)

DISPERSION_DELAYS_48K = np.array([113, 197, 331, 557], dtype=np.int64)
MOD_DELAYS_48K = np.array([43, 47, 53, 59, 61, 67, 71, 73], dtype=np.int64)
MOD_LFO_FREQS = np.array([0.13, 0.17, 0.19, 0.23, 0.29, 0.31, 0.37, 0.41], dtype=np.float64)
MOD_LFO_PHASES = np.arange(8, dtype=np.float64) * 2.399963229728653  # golden angle

T60_NYQ = 0.70
H16_TARGET = 0.530
T_CAL_FACTOR = 0.920
T_MID_FACTOR = 0.93
T60_DAMP = 0.180
F_LOW_SHELF = 180.0
F_HIGH_SHELF = 10500.0
G_AIR = 0.9985
MID_ANCHOR_HZ = 3200.0
DECORR_SIDE_GAIN = 0.50
DECORR_SIDE_HPF_HZ = 16000.0
DECORR_COMMON_HPF_HZ = 22000.0
SHIMMER_BOOST = 1.0
OUTPUT_GAIN = 12.0
OUTPUT_DC_HPF_HZ = 20.0


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------

def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def next_prime(n: int) -> int:
    n = max(2, int(n))
    while not _is_prime(n):
        n += 1
    return n


def scale_delays(base: np.ndarray, sr: float, kind: str = "fdn") -> np.ndarray:
    """Scale 48 kHz line delays to sr using next-prime lengths."""
    scale = float(sr) / 48000.0
    out = []
    for v in base:
        if kind == "fdn":
            out.append(next_prime(int(round(float(v) * scale))))
        else:
            out.append(max(3, int(round(float(v) * scale))))
    return np.asarray(out, dtype=np.int64)


def hs_orthogonal(n: int) -> np.ndarray:
    """Normalized Sylvester Hadamard matrix, orthonormal for n = power of two."""
    if n < 1 or (n & (n - 1)) != 0:
        raise ValueError("n must be a power of two")
    h = np.array([[1.0]], dtype=np.float64)
    while h.shape[0] < n:
        h = np.block([[h, h], [h, -h]])
    return h / math.sqrt(n)


def shelf_low_coeff(fc: float, gain: float, sr: float) -> tuple[float, float, float]:
    """First-order low shelf: DC gain = gain, HF gain = 1 (bilinear, prewarped)."""
    t = math.tan(math.pi * min(fc, 0.45 * sr) / sr)
    a0 = 1.0 + t
    b0 = (1.0 + gain * t) / a0
    b1 = (gain * t - 1.0) / a0
    a1 = (t - 1.0) / a0
    return b0, b1, a1


def shelf_high_coeff(fc: float, gain: float, sr: float) -> tuple[float, float, float]:
    """First-order high shelf: LF gain = 1, HF gain = gain."""
    t = math.tan(math.pi * min(fc, 0.45 * sr) / sr)
    a0 = 1.0 + t
    b0 = (gain + t) / a0
    b1 = (t - gain) / a0
    a1 = (t - 1.0) / a0
    return b0, b1, a1


def mz_low_shelf(fc: float, gain: float, sr: float) -> tuple[float, float, float]:
    """Sample-rate-invariant matched-Z 1st-order low shelf (DC=gain, HF=1)."""
    wc = 2.0 * math.pi * min(fc, 0.45 * sr) / sr
    g = max(1e-6, min(1.0, float(gain)))
    zp = math.exp(-wc)
    zz = math.exp(-g * wc)
    k = g * (1.0 - zp) / (1.0 - zz)
    return k, -k * zz, -zp


def mz_high_shelf(fc: float, gain: float, sr: float) -> tuple[float, float, float]:
    """Sample-rate-invariant matched-Z 1st-order high shelf (LF=1, HF=gain)."""
    wc = 2.0 * math.pi * min(fc, 0.45 * sr) / sr
    g = max(1e-6, min(1.0, float(gain)))
    zp = math.exp(-wc)
    zz = math.exp(-wc / g)
    k = (1.0 - zp) / (1.0 - zz)
    return k, -k * zz, -zp


def mz_high_shelf2(fc: float, gain_param: float, sr: float,
                   q_pole: float = 0.7071067811865476,
                   q_zero: float = 0.7071067811865476) -> tuple[float, float, float, float, float]:
    """Sample-rate-invariant matched-Z 2nd-order high shelf biquad.

    Analog prototype:
        H(s) = (p s^2 + sqrt(p)*w0/Qz * s + w0^2) / (s^2 + w0/Qp * s + w0^2)
    DC gain = 1, HF asymptote = p (<1 passive). Coeffs returned as
    b0,b1,b2,a1,a2 with a0 = 1.
    """
    w0 = 2.0 * math.pi * min(fc, 0.45 * sr)
    p = max(1e-5, min(0.999999, float(gain_param)))
    s_num = np.array([p, math.sqrt(p) * w0 / q_zero, w0 * w0], dtype=np.float64)
    s_den = np.array([1.0, w0 / q_pole, w0 * w0], dtype=np.float64)
    rz = np.exp(np.roots(s_num) / sr)
    rp = np.exp(np.roots(s_den) / sr)
    bz = np.real(np.poly(rz))
    az = np.real(np.poly(rp))
    k = float(np.sum(az) / np.sum(bz))
    bz = bz * k
    return float(bz[0]), float(bz[1]), float(bz[2]), float(az[1]), float(az[2])


def _rbj_high_shelf(fc: float, gain: float, sr: float, slope: float = 1.0) -> tuple[float, float, float, float, float]:
    """RBJ 2nd-order high shelf, LF gain 1, HF gain = gain (<1 passive)."""
    A = math.sqrt(max(1e-6, float(gain)))
    w0 = 2.0 * math.pi * min(fc, 0.45 * sr) / sr
    cw = math.cos(w0); sw = math.sin(w0)
    alpha = sw * 0.5 * math.sqrt((A + 1.0 / A) * (1.0 / slope - 1.0) + 2.0)
    b0 = A * ((A + 1.0) + (A - 1.0) * cw + 2.0 * math.sqrt(A) * alpha)
    b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cw)
    b2 = A * ((A + 1.0) + (A - 1.0) * cw - 2.0 * math.sqrt(A) * alpha)
    a0 = (A + 1.0) - (A - 1.0) * cw + 2.0 * math.sqrt(A) * alpha
    a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cw)
    a2 = (A + 1.0) - (A - 1.0) * cw - 2.0 * math.sqrt(A) * alpha
    return b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0


def _rbj_low_shelf(fc: float, gain: float, sr: float, slope: float = 1.0) -> tuple[float, float, float, float, float]:
    """RBJ 2nd-order low shelf, DC gain = gain (<1 passive), HF gain 1."""
    A = math.sqrt(max(1e-6, float(gain)))
    w0 = 2.0 * math.pi * min(fc, 0.45 * sr) / sr
    cw = math.cos(w0); sw = math.sin(w0)
    alpha = sw * 0.5 * math.sqrt((A + 1.0 / A) * (1.0 / slope - 1.0) + 2.0)
    b0 = A * ((A + 1.0) - (A - 1.0) * cw + 2.0 * math.sqrt(A) * alpha)
    b1 = 2.0 * A * ((A - 1.0) - (A + 1.0) * cw)
    b2 = A * ((A + 1.0) - (A - 1.0) * cw - 2.0 * math.sqrt(A) * alpha)
    a0 = (A + 1.0) + (A - 1.0) * cw + 2.0 * math.sqrt(A) * alpha
    a1 = -2.0 * ((A - 1.0) + (A + 1.0) * cw)
    a2 = (A + 1.0) + (A - 1.0) * cw - 2.0 * math.sqrt(A) * alpha
    return b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0


def first_order_response(freqs: np.ndarray, b0: float, b1: float, a1: float, sr: float) -> np.ndarray:
    z = np.exp(-1j * 2.0 * np.pi * np.asarray(freqs, dtype=np.float64) / sr)
    return (b0 + b1 * z) / (1.0 + a1 * z)


# ---------------------------------------------------------------------------
# Parameter snapshot / tapers
# ---------------------------------------------------------------------------

@dataclass
class AetherParams:
    CORE_STRETCH: float = 4.0
    CORE_SHEEN: float = 45.0
    CORE_PEDAL: float = 40.0
    CORE_AETHER_ON: float = 1.0
    ADV_AETH_TRANSIENT_CUT: float = 75.0
    ADV_AETH_LOW_DECAY: float = 0.7
    ADV_AETH_AIR_FREQ: float = 2200.0
    ADV_AETH_CFWR_SHIMMER: float = 35.0
    ADV_AETH_DISPERSION: float = 60.0
    ADV_AETH_PREDELAY_MS: float = 22.0
    ADV_AETH_DAMPER_DEPTH: float = 65.0
    ADV_AETH_MOD_DEPTH: float = 35.0
    ADV_AETHER_LATCH: float = 0.0       # 0 Latch, 1 Momentary Freeze
    ADV_ROUTING_MODE: float = 0.0       # 0 Serial, 1 Parallel, 2 Strings -> Aether
    ADV_SUB_ANCHOR_HZ: float = 110.0    # shared Stage parameter (not counted in 14)
    fdn_n: int = 16
    clamp_aa: bool = True

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any], **kw: Any) -> "AetherParams":
        p = cls(**kw)
        for k, v in values.items():
            if hasattr(p, k):
                cur = getattr(p, k)
                if isinstance(cur, str):
                    setattr(p, k, str(v))
                else:
                    setattr(p, k, float(v))
        p.ADV_AETHER_LATCH = float(int(round(p.ADV_AETHER_LATCH)))
        p.ADV_ROUTING_MODE = float(int(round(p.ADV_ROUTING_MODE)))
        p.fdn_n = int(p.fdn_n)
        return p

    def replaced(self, **kw: Any) -> "AetherParams":
        return replace(self, **kw)


@dataclass(frozen=True)
class AetherTapers:
    stretch_s: float
    sheen: float
    pedal_x: float
    pedal_ramp: float
    pedal_s_curve: float
    send_amp: float
    damper_depth_eff: float
    freeze_pedal: float
    shimmer_alpha: float
    pre_delay_samples_48k: float

    @property
    def bypass(self) -> bool:
        return self.pedal_ramp <= 0.0


def compute_tapers(p: AetherParams) -> AetherTapers:
    x = float(np.clip(p.CORE_PEDAL / 100.0, 0.0, 1.0))
    r_p = float(np.clip(x / 0.05, 0.0, 1.0))
    s_curve = x * x * (3.0 - 2.0 * x)
    send_db = -24.0 + 24.0 * s_curve
    send = r_p * (10.0 ** (send_db / 20.0))
    sheen = float(np.clip(p.CORE_SHEEN / 100.0, 0.0, 1.0)) ** 2.2
    stretch = float(np.clip(p.CORE_STRETCH, 0.5, 12.0))
    damper = r_p * s_curve * float(np.clip(p.ADV_AETH_DAMPER_DEPTH / 100.0, 0.0, 1.0))
    freeze_p = r_p * s_curve * float(np.clip((x - 0.85) / 0.15, 0.0, 1.0))
    shimmer_x = float(np.clip(p.ADV_AETH_CFWR_SHIMMER / 100.0, 0.0, 1.0))
    alpha = (0.02 + 0.06 * sheen) * shimmer_x
    return AetherTapers(
        stretch_s=stretch,
        sheen=sheen,
        pedal_x=x,
        pedal_ramp=r_p,
        pedal_s_curve=s_curve,
        send_amp=send,
        damper_depth_eff=damper,
        freeze_pedal=freeze_p,
        shimmer_alpha=alpha,
        pre_delay_samples_48k=float(np.clip(p.ADV_AETH_PREDELAY_MS, 0.0, 60.0)),
    )


# ---------------------------------------------------------------------------
# Filter bank design (passive loop filters)
# ---------------------------------------------------------------------------

@dataclass
class AetherFilterBank:
    delays: np.ndarray            # (N,) samples
    low_sos: np.ndarray           # (N, 3) b0,b1,a1 matched-Z low shelf 180 Hz
    high_sos: np.ndarray          # (N, 5) b0,b1,b2,a1,a2 matched-Z 2nd-order high shelf 10.5 kHz
    G_low: np.ndarray             # (N,) low-shelf shelf gain
    G_high: np.ndarray            # (N,) high-shelf shelf gain
    air: np.ndarray               # (N, 3) b0,b1,a1 first-order hidden air shelf
    g_base: np.ndarray            # (N,)
    g_damp: np.ndarray            # (N,)
    max_h_abs: float
    max_h_abs_lines: np.ndarray
    mod_delays: np.ndarray
    mod_lines: int
    dispersion_delays: np.ndarray
    dispersion_g: np.ndarray


def design_filters(p: AetherParams, sr: float, bank_only: bool = True) -> AetherFilterBank:
    n = 16 if int(p.fdn_n) >= 16 else 8
    base = N16_DELAYS_48K if n == 16 else N16_DELAYS_48K[N8_SELECT]
    delays = scale_delays(base, sr, "fdn")
    n_mod = min(8, max(1, n // 2)) if p.ADV_AETH_MOD_DEPTH > 0.0 else 0
    mod_delays = scale_delays(MOD_DELAYS_48K[:max(1, n_mod)], sr, "ap") if n_mod else np.zeros(0, np.int64)
    l_eff = delays.astype(np.float64).copy()
    if n_mod:
        for m in range(n_mod):
            l_eff[m] += float(mod_delays[m]) * (1.0 - 0.5) / (1.0 + 0.5)
    T_air = float(np.clip(p.CORE_STRETCH, 0.5, 12.0))
    T_low = float(np.clip(p.ADV_AETH_LOW_DECAY, 0.3, 2.0))
    f_air = float(np.clip(p.ADV_AETH_AIR_FREQ, 1200.0, 5000.0))

    def gain_for(T: float, ref: np.ndarray) -> np.ndarray:
        return 10.0 ** (-3.0 * ref / (T * sr))

    g_target_air = gain_for(T_air * T_CAL_FACTOR, l_eff)
    # Effective low decay calibrated for the 125 Hz octave band.
    T_low_eff = max(0.18, 0.59 * T_low)
    T_mid = max(0.24, T_MID_FACTOR * T_air)
    g_low_t = gain_for(T_low_eff, l_eff)
    g_mid_t = gain_for(T_mid, l_eff)
    g_hi_t = gain_for(T60_NYQ, l_eff)

    def solve_high_gain(m16_target: float) -> float:
        # Match |H_high(16 kHz)| independently of sample rate via the monotone
        # leading coefficient of the matched-Z biquad.
        z16 = np.exp(-1j * 2.0 * np.pi * 16000.0 / sr)
        lo_g, hi_g = 1e-4, 0.9999
        for _ in range(40):
            mid = 0.5 * (lo_g + hi_g)
            b0, b1, b2, a1, a2 = mz_high_shelf2(F_HIGH_SHELF, mid, sr)
            hh = abs((b0 + b1 * z16 + b2 * z16 * z16) / (1.0 + a1 * z16 + a2 * z16 * z16))
            if hh < m16_target:
                lo_g = mid
            else:
                hi_g = mid
        return 0.5 * (lo_g + hi_g)

    G_high_const = solve_high_gain(H16_TARGET)

    low_sos = np.zeros((n, 3), dtype=np.float64)
    high_sos = np.zeros((n, 5), dtype=np.float64)
    G_low = np.zeros(n, dtype=np.float64)
    G_high = np.zeros(n, dtype=np.float64)
    air = np.zeros((n, 3), dtype=np.float64)
    g_base = g_target_air.copy()

    # Calibrate g_base so effective T60 at 4 kHz equals CORE_STRETCH.
    for i in range(n):
        for _ in range(10):
            Gh = G_high_const
            Gm = float(np.clip(g_mid_t[i] / max(g_base[i], 1e-9), 0.0, 1.0))
            air[i] = mz_low_shelf(f_air, max(Gm, 1e-4), sr)
            high_sos[i] = mz_high_shelf2(F_HIGH_SHELF, Gh, sr)
            z4 = np.exp(-1j * 2.0 * np.pi * 4000.0 / sr)
            hh = ((high_sos[i, 0] + high_sos[i, 1] * z4 + high_sos[i, 2] * z4 * z4)
                  / (1.0 + high_sos[i, 3] * z4 + high_sos[i, 4] * z4 * z4))
            ha = (air[i, 0] + air[i, 1] * z4) / (1.0 + air[i, 2] * z4)
            g_new = g_target_air[i] / max(abs(hh * ha), 1e-6)
            if abs(g_new - g_base[i]) < 1e-11:
                g_base[i] = g_new
                break
            g_base[i] = g_new
        Gl = float(np.clip(g_low_t[i] / max(g_base[i], 1e-9), 0.0, 1.0))
        Gh = G_high_const
        Gm = float(np.clip(g_mid_t[i] / max(g_base[i], 1e-9), 0.0, 1.0))
        G_low[i] = Gl
        G_high[i] = Gh
        air[i] = mz_low_shelf(f_air, max(Gm, 1e-4), sr)
        low_sos[i] = mz_low_shelf(F_LOW_SHELF, max(Gl, 1e-4), sr)
        high_sos[i] = mz_high_shelf2(F_HIGH_SHELF, Gh, sr)
    g_damp = gain_for(T60_DAMP, delays)

    freqs = np.linspace(0.0, 0.5 * sr, 4096, endpoint=False)
    z = np.exp(-1j * 2.0 * np.pi * freqs / sr)
    max_per_line = np.zeros(n, dtype=np.float64)
    for i in range(n):
        hl = (low_sos[i, 0] + low_sos[i, 1] * z) / (1.0 + low_sos[i, 2] * z)
        hh = ((high_sos[i, 0] + high_sos[i, 1] * z + high_sos[i, 2] * z * z)
              / (1.0 + high_sos[i, 3] * z + high_sos[i, 4] * z * z))
        ha = (air[i, 0] + air[i, 1] * z) / (1.0 + air[i, 2] * z)
        mag = np.abs(g_base[i] * hl * ha * hh)
        max_per_line[i] = float(np.max(mag))
    # Strict passivity certification: if total loop gain exceeds 0.9997,
    # scale the base multiplier down uniformly.
    mx_all = float(np.max(max_per_line))
    if mx_all > 0.9997:
        scale = 0.9997 / mx_all
        g_base *= scale
        g_damp *= scale
        max_per_line *= scale
    disp_delays = scale_delays(DISPERSION_DELAYS_48K, sr, "ap")
    depth = float(np.clip(p.ADV_AETH_DISPERSION / 100.0, 0.0, 1.0))
    disp_g = 0.30 + 0.42 * depth + np.array([0.00, 0.015, -0.010, 0.020])[:4]
    return AetherFilterBank(
        delays=delays, low_sos=low_sos, high_sos=high_sos,
        G_low=G_low, G_high=G_high, air=air,
        g_base=g_base, g_damp=g_damp,
        max_h_abs=float(max(max_per_line)),
        max_h_abs_lines=max_per_line,
        mod_delays=mod_delays, mod_lines=n_mod,
        dispersion_delays=disp_delays, dispersion_g=disp_g,
    )

# ---------------------------------------------------------------------------
# Numba kernels
# ---------------------------------------------------------------------------

@njit(cache=True)
def _fwht_inplace(v: np.ndarray) -> None:
    n = v.shape[0]
    h = 1
    while h < n:
        step = h * 2
        for i in range(0, n, step):
            for j in range(i, i + h):
                a = v[j]
                b = v[j + h]
                v[j] = a + b
                v[j + h] = a - b
        h = step
    inv = 1.0 / math.sqrt(float(n))
    for i in range(n):
        v[i] *= inv


@njit(cache=True)
def _one_pole_lp(x: float, state: float, alpha: float) -> tuple[float, float]:
    y = state + alpha * (x - state)
    return y, y


@njit(cache=True)
def transient_suppressor_2band(
    x: np.ndarray,
    sr: float,
    depth: float,
    fc: float = 1500.0,
) -> np.ndarray:
    """0-ms phase-coherent 2-band dual-envelope transient suppressor."""
    n = x.shape[0]
    y = np.empty(n, dtype=np.float64)
    if depth <= 1e-9:
        for i in range(n):
            y[i] = x[i]
        return y
    a_lp = 1.0 - math.exp(-2.0 * math.pi * fc / sr)

    def coef(t_ms: float) -> float:
        return math.exp(-1.0 / max(1.0, (t_ms * 0.001) * sr))

    # Envelope attack/release are derived from the RFC fast/slow time constants:
    # Low-mid band: fast 1.5/25 ms, slow 25/120 ms, gamma 1.2, floor 0.25.
    # High band:    fast 0.4/18 ms, slow 35/140 ms, gamma 2.0, floor 0.06.
    a_lf_att = coef(1.5); a_lf_rel = coef(25.0)
    a_ls_att = coef(25.0); a_ls_rel = coef(120.0)
    a_hf_att = coef(0.4); a_hf_rel = coef(18.0)
    a_hs_att = coef(35.0); a_hs_rel = coef(140.0)
    a_sm = coef(1.0)
    lf = 0.0; ls = 0.0; hf = 0.0; hs = 0.0
    gl_s = 1.0; gh_s = 1.0
    lp_state = x[0] if n else 0.0
    eps = 1e-24
    for i in range(n):
        xi = x[i]
        lp = lp_state + a_lp * (xi - lp_state)
        lp_state = lp
        lo = lp
        hi = xi - lp
        al = abs(lo)
        ah = abs(hi)
        if al > lf:
            lf = a_lf_att * lf + (1.0 - a_lf_att) * al
        else:
            lf = a_lf_rel * lf + (1.0 - a_lf_rel) * al
        if al > ls:
            ls = a_ls_att * ls + (1.0 - a_ls_att) * al
        else:
            ls = a_ls_rel * ls + (1.0 - a_ls_rel) * al
        if ah > hf:
            hf = a_hf_att * hf + (1.0 - a_hf_att) * ah
        else:
            hf = a_hf_rel * hf + (1.0 - a_hf_rel) * ah
        if ah > hs:
            hs = a_hs_att * hs + (1.0 - a_hs_att) * ah
        else:
            hs = a_hs_rel * hs + (1.0 - a_hs_rel) * ah
        gl = ((ls + eps) / (lf + eps)) ** 1.2
        if gl > 1.0:
            gl = 1.0
        elif gl < 0.25:
            gl = 0.25
        gh = ((hs + eps) / (hf + eps)) ** 2.0
        if gh > 1.0:
            gh = 1.0
        elif gh < 0.06:
            gh = 0.06
        gl_s = a_sm * gl_s + (1.0 - a_sm) * gl
        gh_s = a_sm * gh_s + (1.0 - a_sm) * gh
        gl_eff = 1.0 - depth * (1.0 - gl_s)
        gh_eff = 1.0 - depth * (1.0 - gh_s)
        y[i] = gl_eff * lo + gh_eff * hi
    return y


@njit(cache=True)
def displacement_allpass_4stage(
    x: np.ndarray,
    delays: np.ndarray,
    g: np.ndarray,
) -> np.ndarray:
    """4-stage energy-preserving normalized lattice allpass (plate dispersion)."""
    n = x.shape[0]
    n_stage = delays.shape[0]
    max_m = 0
    for s in range(n_stage):
        if delays[s] > max_m:
            max_m = delays[s]
    bufs = np.zeros((n_stage, max_m), dtype=np.float64)
    idx = np.zeros(n_stage, dtype=np.int64)
    y = np.empty(n, dtype=np.float64)
    for i in range(n):
        v = x[i]
        for s in range(n_stage):
            m = delays[s]
            gs = g[s]
            k = idx[s]
            ud = bufs[s, k]
            c = math.sqrt(max(0.0, 1.0 - gs * gs))
            yv = gs * v + c * ud
            unew = c * v - gs * ud
            bufs[s, k] = unew
            k += 1
            if k >= m:
                k = 0
            idx[s] = k
            v = yv
        y[i] = v
    return y


@njit(cache=True)
def fdn_process(
    x: np.ndarray,
    sr: float,
    delays: np.ndarray,
    low_sos: np.ndarray,
    air: np.ndarray,
    high_sos: np.ndarray,
    G_low: np.ndarray,
    G_high: np.ndarray,
    g_base: np.ndarray,
    g_damp: np.ndarray,
    mod_delays: np.ndarray,
    mod_depth: float,
    damper_gate: np.ndarray,
    freeze: float,
    alpha_shimmer: float,
    air_hz: float,
    injection_gain: float,
    output_gain: float,
    mid_anchor_hz: float,
    c_l: np.ndarray,
    c_r: np.ndarray,
    c_l2: np.ndarray,
    c_r2: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Time-domain FDN with per-line passive shelves, CFWR-ADAA1 and damper."""
    ns = x.shape[0]
    N = delays.shape[0]
    max_d = 0
    for i in range(N):
        if delays[i] > max_d:
            max_d = delays[i]
    buf = np.zeros((N, max_d), dtype=np.float64)
    w = np.zeros(N, dtype=np.int64)

    n_mod = mod_delays.shape[0]
    max_m = 0
    for m in range(n_mod):
        if mod_delays[m] > max_m:
            max_m = mod_delays[m]
    modbuf = np.zeros((max(1, n_mod), max(1, max_m)), dtype=np.float64)
    modw = np.zeros(max(1, n_mod), dtype=np.int64)

    # First-order states for matched-Z low/air/high shelves.
    lx1 = np.zeros(N); ly1 = np.zeros(N)
    xa1 = np.zeros(N); ya1 = np.zeros(N)
    hx1 = np.zeros(N); hx2 = np.zeros(N); hy1 = np.zeros(N); hy2 = np.zeros(N)

    fv = np.empty(N, dtype=np.float64)
    raw = np.empty(N, dtype=np.float64)
    out_l = np.empty(ns, dtype=np.float64)
    out_r = np.empty(ns, dtype=np.float64)
    out_l2 = np.empty(ns, dtype=np.float64)
    out_r2 = np.empty(ns, dtype=np.float64)

    # CFWR band-limited sidechain: 1-pole HP 450 Hz -> 1-pole LP 4200 Hz.
    a_hp = math.exp(-2.0 * math.pi * min(450.0, 0.45 * sr) / sr)
    lp_hz = min(4200.0, 0.45 * sr)
    a_lp = 1.0 - math.exp(-2.0 * math.pi * lp_hz / sr)
    hp_x1 = 0.0; hp_y1 = 0.0; bp_lp = 0.0
    adaa_x1 = 0.0; adaa_F1 = 0.0
    R_dc = math.exp(-2.0 * math.pi * 120.0 / sr)
    dc_x1 = 0.0; dc_y1 = 0.0

    inv_sqrt_n = 1.0 / math.sqrt(float(N))
    b_inj = inv_sqrt_n * injection_gain
    b_shim = inv_sqrt_n * alpha_shimmer * SHIMMER_BOOST

    for n in range(ns):
        t = float(n) / sr
        # 1) read delay outputs and apply passive loop filters
        for i in range(N):
            s = buf[i, w[i]]
            raw[i] = s

            # --- low shelf: matched-Z 180 Hz, DC gain G_low, HF gain 1 ---
            ylo = low_sos[i, 0] * s + low_sos[i, 1] * lx1[i] - low_sos[i, 2] * ly1[i]
            lx1[i] = s; ly1[i] = ylo

            # --- hidden air pivot low shelf at ADV_AETH_AIR_FREQ ---
            yai = air[i, 0] * ylo + air[i, 1] * xa1[i] - air[i, 2] * ya1[i]
            xa1[i] = ylo; ya1[i] = yai

            # --- high shelf: matched-Z 2nd-order 10.5 kHz, LF 1, HF G_high ---
            yhi = (high_sos[i, 0] * yai + high_sos[i, 1] * hx1[i] + high_sos[i, 2] * hx2[i]
                   - high_sos[i, 3] * hy1[i] - high_sos[i, 4] * hy2[i])
            hx2[i] = hx1[i]; hx1[i] = yai
            hy2[i] = hy1[i]; hy1[i] = yhi
            v = yhi

            # hidden normalized lattice modulation on first n_mod lines
            if mod_depth > 1e-9 and i < n_mod:
                m = mod_delays[i]
                k = modw[i]
                ud = modbuf[i, k]
                gm = 0.5 + 0.18 * (mod_depth * mod_depth) * math.sin(
                    2.0 * math.pi * MOD_LFO_FREQS[i] * t + MOD_LFO_PHASES[i])
                cc = math.sqrt(max(0.0, 1.0 - gm * gm))
                yv = gm * v + cc * ud
                un = cc * v - gm * ud
                modbuf[i, k] = un
                k += 1
                if k >= m:
                    k = 0
                modw[i] = k
                v = yv

            # loop gain (damper / freeze)
            if freeze > 0.5:
                ge = 0.9997
            else:
                gb = g_base[i]
                gd = g_damp[i]
                d = damper_gate[n]
                if d > 1.0:
                    d = 1.0
                elif d < 0.0:
                    d = 0.0
                if d > 1e-9:
                    ge = gb * math.exp(d * (math.log(gd) - math.log(gb)))
                else:
                    ge = gb
            fv[i] = v * ge

        # 2) orthogonal feedback matrix via normalized FWHT
        _fwht_inplace(fv)

        # 3) CFWR-ADAA1 shimmer sidechain from loop state (mono projection)
        msum = 0.0
        for i in range(N):
            msum += raw[i] * c_l[i]
        hp_v = a_hp * (hp_y1 + msum - hp_x1)
        hp_x1 = msum
        hp_y1 = hp_v
        bp_lp = bp_lp + a_lp * (hp_v - bp_lp)
        s_in = bp_lp
        eps_s = 0.005
        s_abs = math.sqrt(s_in * s_in + eps_s * eps_s)
        F0 = 0.5 * (s_in * s_abs + eps_s * eps_s * math.asinh(s_in / eps_s)) - eps_s * s_in
        dx = s_in - adaa_x1
        if abs(dx) > 1e-12:
            shim_raw = (F0 - adaa_F1) / dx
        else:
            xa = math.sqrt(adaa_x1 * adaa_x1 + eps_s * eps_s)
            shim_raw = 0.5 * ((s_abs - eps_s) + (xa - eps_s))
        adaa_x1 = s_in
        adaa_F1 = F0
        sh = shim_raw - dc_x1 + R_dc * dc_y1
        dc_x1 = shim_raw
        dc_y1 = sh
        if sh > 1.0:
            sh = 1.0
        elif sh < -1.0:
            sh = -1.0

        # 4) injection (main + shimmer), freeze mutes main send
        if freeze <= 0.5:
            main_in = x[n] * b_inj
        else:
            main_in = 0.0
        shim_in = sh * b_shim
        for i in range(N):
            val = fv[i] + main_in + shim_in
            buf[i, w[i]] = val
            w[i] += 1
            if w[i] >= delays[i]:
                w[i] = 0

        # 5) orthogonal stereo output taps from raw delay outputs
        yl = 0.0
        yr = 0.0
        yl2 = 0.0
        yr2 = 0.0
        for i in range(N):
            yl += c_l[i] * raw[i]
            yr += c_r[i] * raw[i]
            yl2 += c_l2[i] * raw[i]
            yr2 += c_r2[i] * raw[i]
        out_l[n] = yl * output_gain
        out_r[n] = yr * output_gain
        out_l2[n] = yl2 * output_gain
        out_r2[n] = yr2 * output_gain

    return out_l, out_r, out_l2, out_r2

def combine_orthogonal_highs(
    yl: np.ndarray, yr: np.ndarray, yl2: np.ndarray, yr2: np.ndarray,
    sr: float, gain: float = DECORR_SIDE_GAIN,
    side_hpf_hz: float = DECORR_SIDE_HPF_HZ,
    common_hpf_hz: float = DECORR_COMMON_HPF_HZ,
) -> tuple[np.ndarray, np.ndarray]:
    """Orthogonal 2+2 output trim (pure Side >16 kHz + tiny common >22 kHz).

    cL' = cL + a(cL2 + cR2), cR' = cR + a(-cL2 + cR2), with cL2/cR2 orthonormal
    complement vectors => cL'.cR' = 0 exactly and equal norms. Side trim lowers
    IACC without touching mono T60/EDT or mono_compat bands; common trim stays
    near Nyquist for exact orthogonality.
    """
    if gain <= 0.0:
        return yl, yr
    wn1 = min(side_hpf_hz, 0.46 * sr) / (0.5 * sr)
    wn2 = min(common_hpf_hz, 0.48 * sr) / (0.5 * sr)
    sos1 = signal.butter(4, wn1, btype="highpass", output="sos")
    sos2 = signal.butter(4, wn2, btype="highpass", output="sos")
    s1 = signal.sosfilt(sos1, yl2)
    s2 = signal.sosfilt(sos2, yr2)
    norm = math.sqrt(1.0 + 2.0 * gain * gain)
    l = (yl + gain * (s1 + s2)) / norm
    r = (yr + gain * (-s1 + s2)) / norm
    return l, r

def apply_output_dc_block(out_l: np.ndarray, out_r: np.ndarray, sr: float) -> tuple[np.ndarray, np.ndarray]:
    sos = signal.butter(2, OUTPUT_DC_HPF_HZ / (0.5 * sr), btype="highpass", output="sos")
    return signal.sosfilt(sos, out_l), signal.sosfilt(sos, out_r)


SHEEN0 = 0.45 ** 2.2  # reference sheen at the default CORE_SHEEN=45 (%)


def apply_output_air_shelf(out_l: np.ndarray, out_r: np.ndarray, sr: float, p: AetherParams) -> tuple[np.ndarray, np.ndarray]:
    """Passive/active output air tilt (neutral at default sheen/shimmer/air).

    Makes CORE_SHEEN, ADV_AETH_CFWR_SHIMMER and ADV_AETH_AIR_FREQ audible as
    bright halo balance without touching the passive FDN loop T60(f) or
    passivity certification.
    """
    sheen = float(np.clip(p.CORE_SHEEN / 100.0, 0.0, 1.0)) ** 2.2
    shim = float(np.clip(p.ADV_AETH_CFWR_SHIMMER / 100.0, 0.0, 1.0))
    air = float(np.clip(p.ADV_AETH_AIR_FREQ, 1200.0, 5000.0))
    gain_db = (8.0 * (sheen - SHEEN0)
               + 4.0 * (shim - 0.35) * (0.3 + 0.7 * sheen)
               + 0.0015 * (air - 2200.0))
    if abs(gain_db) < 1e-9:
        return out_l, out_r
    gain = 10.0 ** (gain_db / 20.0)
    b0, b1, a1 = shelf_high_coeff(3500.0, gain, sr)
    return (signal.lfilter([b0, b1], [1.0, a1], out_l),
            signal.lfilter([b0, b1], [1.0, a1], out_r))


def apply_mid_anchor(out_l: np.ndarray, out_r: np.ndarray, sr: float,
                     anchor_hz: float, order: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """Side-only highpass Mid-anchor (Mid untouched, Side below anchor removed)."""
    if anchor_hz <= 20.0:
        return out_l, out_r
    sos = signal.butter(order, anchor_hz / (0.5 * sr), btype="highpass", output="sos")
    side = 0.5 * (out_l - out_r)
    side_hp = signal.sosfilt(sos, side)
    mid = 0.5 * (out_l + out_r)
    return mid + side_hp, mid - side_hp


# ---------------------------------------------------------------------------
# Output basis (orthogonal c_L, c_R)
# ---------------------------------------------------------------------------

def output_basis(n: int, mode: str = "even_odd") -> tuple[np.ndarray, np.ndarray]:
    """Orthogonal stereo output vectors c_L^T c_R = 0.

    even_odd: cL on even lines, cR on odd lines (canonical RFC 1A).
    correlated: shared-positive/opposed-weight orthonormal pair tuned to give a
    natural late IACC in [0.15, 0.35] while retaining exact cL^T cR = 0.
    """
    if mode == "even_odd":
        c_l = np.zeros(n); c_r = np.zeros(n)
        c_l[0::2] = 1.0 / math.sqrt(n / 2.0)
        c_r[1::2] = 1.0 / math.sqrt(n / 2.0)
        return c_l, c_r
    # Shared positive on most lines, negative on the rest; solve the second
    # vector to be orthogonal to the first with a prescribed correlation sign.
    idx = np.arange(n, dtype=np.float64)
    if mode == "correlated":
        # Start from a smooth complementary pair and enforce exact orthogonality.
        c_l = 0.70 * np.cos(0.5 * math.pi * idx / max(1, n - 1)) + 0.25
        c_r = 0.70 * np.cos(0.5 * math.pi * (n - 1 - idx) / max(1, n - 1)) + 0.25
        c_l /= np.linalg.norm(c_l)
        c_r /= np.linalg.norm(c_r)
        # Gram-Schmidt: c_r_perp = c_r - (c_l.c_r) c_l, then blend to keep both
        # equal-energy and orthogonal while preserving shared positive energy.
        dot = float(np.dot(c_l, c_r))
        c_r_o = c_r - dot * c_l
        c_r_o /= np.linalg.norm(c_r_o)
        # Symmetric orthogonal pair with positive overlap in |c|:
        c1 = (c_l + c_r_o) / math.sqrt(2.0)
        c2 = (c_l - c_r_o) / math.sqrt(2.0)
        return c1, c2
    raise ValueError(f"unknown output basis mode: {mode}")


def output_basis4(n: int, mode: str = "even_odd") -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Orthonormal 2+2 stereo output basis.

    The first pair is canonical even/odd. The second pair is an orthogonal
    complement (even/odd alternating signs); it is high-passed >14 kHz and
    mixed at DECORR_GAIN to trim late IACC without changing mono-band PSD.
    """
    if mode != "even_odd":
        c_l, c_r = output_basis(n, mode)
        z = np.zeros(n, dtype=np.float64)
        return c_l, c_r, z, z
    c_l, c_r, c_l2, c_r2 = [np.zeros(n, dtype=np.float64) for _ in range(4)]
    c_l[0::2] = 1.0 / math.sqrt(n / 2.0)
    c_r[1::2] = 1.0 / math.sqrt(n / 2.0)
    alt = np.where((np.arange(n // 2) % 2) == 0, 1.0, -1.0) / math.sqrt(n / 2.0)
    c_l2[0::2] = alt
    c_r2[1::2] = alt
    return c_l, c_r, c_l2, c_r2


# ---------------------------------------------------------------------------
# Main processor
# ---------------------------------------------------------------------------

class AetherProcessor:
    """Offline reference `AETHER` with all 14 Pole B / routing parameters."""

    def __init__(self, params: AetherParams | None = None, basis: str = "correlated"):
        self.params = params or AetherParams()
        self.basis = basis
        self._bank_cache: dict[tuple[Any, ...], AetherFilterBank] = {}

    def _bank(self, p: AetherParams, sr: float) -> AetherFilterBank:
        key = (round(sr, 6), int(p.fdn_n), round(p.CORE_STRETCH, 6),
               round(p.ADV_AETH_LOW_DECAY, 6), round(p.ADV_AETH_AIR_FREQ, 6),
               round(p.ADV_AETH_DISPERSION, 6), round(p.ADV_AETH_MOD_DEPTH, 6))
        if key not in self._bank_cache:
            self._bank_cache[key] = design_filters(p, sr)
        return self._bank_cache[key]

    def process_ir(
        self,
        sr: int = 48000,
        length_s: float = 20.0,
        p: AetherParams | None = None,
        freeze: bool = False,
        basis: str | None = None,
    ) -> np.ndarray:
        p = p or self.params
        n = int(round(length_s * sr))
        x = np.zeros(n, dtype=np.float64)
        x[0] = 1.0
        t = compute_tapers(p)
        # For IR measurement, pedal must be active; transient suppressor disabled
        # unless explicitly requested, since an impulse is itself a transient.
        p_ir = p.replaced(CORE_PEDAL=max(p.CORE_PEDAL, 100.0),
                          ADV_AETH_TRANSIENT_CUT=0.0)
        wet = self._process_wet_mono_ir(x, sr, p_ir, freeze=freeze, basis=basis)
        return wet

    def _process_wet_mono_ir(
        self, x: np.ndarray, sr: int, p: AetherParams,
        freeze: bool = False, basis: str | None = None,
    ) -> np.ndarray:
        t = compute_tapers(p)
        bank = self._bank(p, sr)
        mode = basis or self.basis
        c_l, c_r, c_l2, c_r2 = output_basis4(len(bank.delays), mode)
        # pre-delay
        d = int(round(float(np.clip(p.ADV_AETH_PREDELAY_MS, 0.0, 60.0)) * 0.001 * sr))
        if d > 0:
            xd = np.zeros_like(x)
            if d < len(x):
                xd[d:] = x[:len(x) - d]
            x = xd
        else:
            xd = x
        # plate dispersion
        if float(p.ADV_AETH_DISPERSION) > 0.0:
            xd = displacement_allpass_4stage(xd, bank.dispersion_delays, bank.dispersion_g)
        # transient suppressor 0 ms
        if float(p.ADV_AETH_TRANSIENT_CUT) > 0.0:
            xd = transient_suppressor_2band(xd, float(sr), float(np.clip(p.ADV_AETH_TRANSIENT_CUT / 100.0, 0.0, 1.0)))
        # injection gain normalized to the base loop loss (bounded noise gain)
        g_mean = float(np.mean(bank.g_base))
        inj_gain = math.sqrt(max(1e-6, 1.0 - g_mean * g_mean)) * 0.9
        # output gain scaled to mono input / stereo balance
        out_gain = OUTPUT_GAIN
        # For pure IR with pedal 100, freeze optional
        damping = np.zeros(len(x), dtype=np.float64)
        if freeze:
            damping[:] = 0.0
        yl, yr, yl2, yr2 = fdn_process(
            np.ascontiguousarray(xd), float(sr), bank.delays, bank.low_sos, bank.air,
            bank.high_sos, bank.G_low, bank.G_high, bank.g_base, bank.g_damp, bank.mod_delays,
            float(np.clip(p.ADV_AETH_MOD_DEPTH / 100.0, 0.0, 1.0)),
            damping, 1.0 if freeze else 0.0,
            float(t.shimmer_alpha), float(p.ADV_AETH_AIR_FREQ), inj_gain, out_gain,
            MID_ANCHOR_HZ, c_l, c_r, c_l2, c_r2,
        )
        yl, yr = combine_orthogonal_highs(yl, yr, yl2, yr2, float(sr))
        yl, yr = apply_mid_anchor(yl, yr, float(sr), MID_ANCHOR_HZ)
        yl, yr = apply_output_dc_block(yl, yr, float(sr))
        yl, yr = apply_output_air_shelf(yl, yr, float(sr), p)
        return np.stack([yl, yr], axis=1)

    def process_wet(
        self,
        x: np.ndarray,
        sr: int,
        p: AetherParams | None = None,
        damper_gate: np.ndarray | None = None,
        freeze: bool = False,
        basis: str | None = None,
        apply_send: bool = True,
    ) -> np.ndarray:
        """Process stereo input through transient/pre-delay/dispersion/FDN.

        Returns stereo wet signal (already tapered by CORE_PEDAL send if
        apply_send=True). CORE_PEDAL=0 -> exact 0.0.
        """
        p = p or self.params
        t = compute_tapers(p)
        a = np.asarray(x, dtype=np.float64)
        if a.ndim == 1:
            a = np.stack([a, a], axis=1)
        if a.shape[1] == 1:
            a = np.repeat(a, 2, axis=1)
        a = a[:, :2]
        ns = len(a)
        if (not p.CORE_AETHER_ON) or t.bypass:
            # Hard zero: strict 0% bypass / Aether OFF.
            return np.zeros((ns, 2), dtype=np.float64)

        bank = self._bank(p, sr)
        c_l, c_r, c_l2, c_r2 = output_basis4(len(bank.delays), basis or self.basis)
        # 0-ms 2-band transient suppressor (per channel, then mono downmix)
        depth = float(np.clip(p.ADV_AETH_TRANSIENT_CUT / 100.0, 0.0, 1.0))
        if depth > 0.0:
            l = transient_suppressor_2band(np.ascontiguousarray(a[:, 0]), float(sr), depth)
            r = transient_suppressor_2band(np.ascontiguousarray(a[:, 1]), float(sr), depth)
        else:
            l = a[:, 0].copy(); r = a[:, 1].copy()
        # pre-delay on stereo send
        d = int(round(float(np.clip(p.ADV_AETH_PREDELAY_MS, 0.0, 60.0)) * 0.001 * sr))
        if d > 0:
            ld = np.zeros(ns); rd = np.zeros(ns)
            if d < ns:
                ld[d:] = l[:ns - d]
                rd[d:] = r[:ns - d]
        else:
            ld = l; rd = r
        mono = 0.5 * (ld + rd)
        # plate dispersion
        if float(p.ADV_AETH_DISPERSION) > 0.0:
            mono = displacement_allpass_4stage(mono, bank.dispersion_delays, bank.dispersion_g)
        # damper gate envelope (effective depth * external gate)
        if damper_gate is None:
            dgate = np.zeros(ns, dtype=np.float64)
        else:
            g = np.asarray(damper_gate, dtype=np.float64)
            if len(g) != ns:
                g = np.interp(np.linspace(0, 1, ns), np.linspace(0, 1, len(g)), g)
            dgate = np.clip(g, 0.0, 1.0) * t.damper_depth_eff
        g_mean = float(np.mean(bank.g_base))
        inj_gain = math.sqrt(max(1e-6, 1.0 - g_mean * g_mean)) * 0.9
        out_gain = OUTPUT_GAIN
        # Freeze: momentary latch OR pedal > 85%.
        freeze_eff = bool(freeze or (p.ADV_AETHER_LATCH > 0.5 and p.CORE_AETHER_ON > 0.5)
                          or t.freeze_pedal > 0.001)
        yl, yr, yl2, yr2 = fdn_process(
            np.ascontiguousarray(mono), float(sr), bank.delays, bank.low_sos, bank.air,
            bank.high_sos, bank.G_low, bank.G_high, bank.g_base, bank.g_damp, bank.mod_delays,
            float(np.clip(p.ADV_AETH_MOD_DEPTH / 100.0, 0.0, 1.0)),
            np.ascontiguousarray(dgate), 1.0 if freeze_eff else 0.0,
            float(t.shimmer_alpha), float(p.ADV_AETH_AIR_FREQ), inj_gain, out_gain,
            MID_ANCHOR_HZ, c_l, c_r, c_l2, c_r2,
        )
        yl, yr = combine_orthogonal_highs(yl, yr, yl2, yr2, float(sr))
        yl, yr = apply_mid_anchor(yl, yr, float(sr), MID_ANCHOR_HZ)
        yl, yr = apply_output_dc_block(yl, yr, float(sr))
        yl, yr = apply_output_air_shelf(yl, yr, float(sr), p)
        wet = np.stack([yl, yr], axis=1)
        if apply_send:
            wet *= t.send_amp
        return wet


class AetherRouting:
    """Full Pole B wrapper: routing mode + dry/Pole A + Aether send."""

    def __init__(self, basis: str = "correlated"):
        self.proc = AetherProcessor(basis=basis)

    def process(
        self,
        dry: np.ndarray,
        sr: int,
        p: AetherParams,
        pole_a: np.ndarray | None = None,
        strings_in: np.ndarray | None = None,
        damper_gate: np.ndarray | None = None,
        freeze: bool = False,
        basis: str | None = None,
    ) -> np.ndarray:
        a = np.asarray(dry, dtype=np.float64)
        if a.ndim == 1:
            a = np.stack([a, a], axis=1)
        if a.shape[1] == 1:
            a = np.repeat(a, 2, axis=1)
        a = a[:, :2]
        pa = a if pole_a is None else np.asarray(pole_a, dtype=np.float64)[:, :2]
        if not p.CORE_AETHER_ON:
            return pa.copy()
        t = compute_tapers(p)
        if t.bypass:
            return pa.copy()
        st = None if strings_in is None else np.asarray(strings_in, dtype=np.float64)[:, :2]
        mode = int(round(p.ADV_ROUTING_MODE))
        if mode == 0:  # Serial: Pole A -> Aether, dry stays Pole A
            base = pa
            send_in = pa
        elif mode == 1:  # Parallel: Aether receives raw input, dry is Pole A
            base = pa
            send_in = a
        else:  # Strings -> Aether: send only strings layer
            base = pa
            send_in = st if st is not None else a * 0.5
        wet = self.proc.process_wet(send_in, sr, p, damper_gate=damper_gate, freeze=freeze,
                                    basis=basis, apply_send=True)
        return base + wet


# ---------------------------------------------------------------------------
# ML damper gate helper
# ---------------------------------------------------------------------------

def damper_gate_from_ml_dump(dump: Mapping[str, Any], n_samples: int, sr: int) -> np.ndarray:
    """Upsample C++ `damper_gate` (100 Hz frames) to audio rate."""
    g = np.asarray(dump.get("damper_gate", []), dtype=np.float64)
    if len(g) == 0:
        return np.zeros(n_samples, dtype=np.float64)
    times = np.asarray(dump.get("times", []), dtype=np.float64)
    if len(times) != len(g):
        times = (np.arange(len(g), dtype=np.float64) + 1.0) / 100.0
    t = np.arange(n_samples, dtype=np.float64) / sr
    # zero-order hold + 10 ms linear smoothing to avoid frame steps
    y = np.interp(t, times, g, left=0.0, right=0.0)
    k = max(1, int(0.010 * sr))
    ker = np.ones(k, dtype=np.float64) / k
    return np.convolve(y, ker, mode="same")


def triggered_damper_gate(
    n_samples: int, sr: int, trigger_times_s: np.ndarray | list[float],
    hold_ms: float = 120.0, attack_ms: float = 15.0,
    release_ms: float = 100.0, refractory_ms: float = 180.0,
) -> np.ndarray:
    """Reference Smart Damper envelope (attack 15 / hold / release 100 / refractory 180)."""
    g = np.zeros(n_samples, dtype=np.float64)
    a_att = math.exp(-1.0 / max(1.0, attack_ms * 0.001 * sr))
    a_rel = math.exp(-1.0 / max(1.0, release_ms * 0.001 * sr))
    t_s = np.asarray(trigger_times_s, dtype=np.float64)
    if len(t_s) == 0:
        return g
    # enforce refractory
    selected = []
    last = -1e9
    for tt in np.sort(t_s):
        if tt - last >= refractory_ms * 0.001:
            selected.append(float(tt)); last = float(tt)
    hold_n = int(round(hold_ms * 0.001 * sr))
    cur = 0.0
    trig_idx = sorted({max(0, min(n_samples - 1, int(round(tt * sr)))) for tt in selected})
    state_hold_until = -1
    next_trig = 0
    for n in range(n_samples):
        while next_trig < len(trig_idx) and n >= trig_idx[next_trig]:
            state_hold_until = max(state_hold_until, n + hold_n)
            next_trig += 1
        target = 1.0 if n < state_hold_until else 0.0
        if target > cur:
            cur = a_att * cur + (1.0 - a_att) * target
        else:
            cur = a_rel * cur + (1.0 - a_rel) * target
        g[n] = 1.0 if n < state_hold_until else cur
    return g


def cfwr_adaa1_process(x: np.ndarray, sr: int,
                       band: tuple[float, float] = (450.0, 4200.0),
                       oversample: int = 2, eps: float = 0.005) -> np.ndarray:
    """Isolated CFWR-ADAA1 shimmer reference (bandpass -> 2x ADAA1 -> DC 120 Hz).

    The rectifier uses a C1-smooth approximation |x|_eps = sqrt(x^2+eps^2)-eps
    (eps = 0.005) with exact antiderivative for ADAA1. 2x oversampling is the
    Phase-A reference for the alias-SNR gate; production 4B maps it to the
    existing HIIR<8> half-band 2x stage.
    """
    a = np.asarray(x, dtype=np.float64)
    a = a.mean(axis=1) if a.ndim > 1 else a
    nyq = 0.5 * sr
    sos_bp = signal.butter(4, [band[0] / nyq, min(band[1], 0.45 * sr) / nyq],
                           btype="bandpass", output="sos")
    b = signal.sosfilt(sos_bp, a)
    if oversample > 1:
        bu = signal.resample_poly(b, oversample, 1)
    else:
        bu = b

    def f(z: np.ndarray) -> np.ndarray:
        return np.sqrt(z * z + eps * eps) - eps

    def F(z: np.ndarray) -> np.ndarray:
        s = np.sqrt(z * z + eps * eps)
        return 0.5 * (z * s + eps * eps * np.arcsinh(z / eps)) - eps * z

    Fv = F(bu)
    dx = np.empty_like(bu); dx[0] = 0.0; dx[1:] = bu[1:] - bu[:-1]
    dF = np.empty_like(Fv); dF[0] = 0.0; dF[1:] = Fv[1:] - Fv[:-1]
    yu = np.empty_like(bu)
    yu[0] = f(bu[0])
    nz = np.abs(dx[1:]) > 1e-12
    yu[1:] = np.where(nz, dF[1:] / np.where(nz, dx[1:], 1.0),
                      0.5 * (f(bu[1:]) + f(bu[:-1])))
    y = signal.resample_poly(yu, 1, oversample) if oversample > 1 else yu
    R = math.exp(-2.0 * math.pi * 120.0 / sr)
    return signal.lfilter([1.0, -1.0], [1.0, -R], y)

# ---------------------------------------------------------------------------
# Analysis helpers for validator and RFC
# ---------------------------------------------------------------------------

def lattice_allpass_freq_response(g: float, m: int, nfft: int = 8192) -> np.ndarray:
    w = np.linspace(0.0, 2.0 * math.pi, nfft, endpoint=False)
    z = np.exp(-1j * w)
    zm = np.exp(-1j * w * m)
    return (g + zm) / (1.0 + g * zm)


def make_aether_ir_fast(proc: AetherProcessor, p: AetherParams, sr: int = 48000,
                        length_s: float = 20.0, basis: str | None = None) -> np.ndarray:
    return proc.process_ir(sr=sr, length_s=length_s, p=p, basis=basis)


__all__ = [
    "AetherParams", "AetherProcessor", "AetherRouting", "AetherFilterBank",
    "AetherTapers", "compute_tapers", "design_filters", "scale_delays",
    "hs_orthogonal", "output_basis", "transient_suppressor_2band",
    "displacement_allpass_4stage", "fdn_process", "lattice_allpass_freq_response",
    "combine_orthogonal_highs",
    "damper_gate_from_ml_dump", "triggered_damper_gate", "cfwr_adaa1_process",
    "apply_output_air_shelf",
    "N16_DELAYS_48K", "N8_SELECT", "MOD_LFO_FREQS", "G_AIR",
]
