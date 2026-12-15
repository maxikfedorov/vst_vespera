#!/usr/bin/env python3
"""VESPERA "Artificial Ear" — оффлайн-модуль перцептивной и DSP-оценки.

Чистый numpy/scipy/soundfile, воспроизводимый, без тяжёлых ML-зависимостей
в обязательном CI-контуре. Строго разделяет два домена:

  * Домен A — ISO 3382-1 метрики импульсных откликов (AETHER / CHAMBER IR):
      schroeder_edc, iso3382_metrics (EDT/T20/T30/C80/BR/TR/IACC),
      mono_compat_1_3_oct.
  * Домен B — перцептивные и DSP-метрики музыкального сигнала:
      sharpness_din (DIN 45692:2009, стационарная модель Zwicker),
      roughness_plomp_levelt (Plomp–Levelt / Sethares),
      fluctuation_strength (1–16 Hz, пик 4 Hz),
      tristimulus (T1/T2/T3 + Odd/Even), spectral_centroid, tail_sfm, hnr_db,
      audio_stats, chromatic_180_400_spread_db, sweep_snar_db.

Психоакустические эталоны реализованы напрямую в numpy/scipy (не требуют
mosqito в CI). Опциональная сверка с mosqito 1.2.1 на numpy 2.0.2 выполнена
в изолированном /tmp-каталоге и зафиксирована в отчёте Итерации 1A.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from scipy import signal

EPS = 1e-30

# ---------------------------------------------------------------------------
# Общие утилиты
# ---------------------------------------------------------------------------


def to_mono(x: np.ndarray) -> np.ndarray:
    """Привести (N, C) или (N,) к моно float64."""
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 1:
        return arr
    if arr.shape[1] == 1:
        return arr[:, 0]
    return arr.mean(axis=1)


def ensure_stereo(x: np.ndarray) -> np.ndarray:
    """Привести к (N, 2) float64."""
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 1:
        return np.stack([arr, arr], axis=1)
    if arr.shape[1] == 1:
        return np.repeat(arr, 2, axis=1)
    return arr[:, :2]


def load_audio(path: str | Path) -> tuple[np.ndarray, int]:
    """Загрузить WAV/FLAC/AIFF через soundfile (float64, (N,) или (N, C))."""
    data, sr = sf.read(str(path), always_2d=False, dtype="float64")
    return np.asarray(data, dtype=np.float64), int(sr)


def db(val: float) -> float:
    return float(20.0 * math.log10(max(abs(float(val)), EPS)))


def pow_db(val: float) -> float:
    return float(10.0 * math.log10(max(float(val), EPS)))


def _next_pow2(n: int) -> int:
    return 1 << max(1, int(n - 1).bit_length())


# ---------------------------------------------------------------------------
# Барковские шкалы и критические полосы
# ---------------------------------------------------------------------------


def hz_to_bark(f: float | np.ndarray) -> np.ndarray:
    """Zwicker–Terhardt: z = 13*atan(0.00076 f) + 3.5*atan((f/7500)^2)."""
    f = np.asarray(f, dtype=np.float64)
    return 13.0 * np.arctan(0.00076 * f) + 3.5 * np.arctan((f / 7500.0) ** 2)


def critical_bandwidth_hz(f: float | np.ndarray) -> np.ndarray:
    """Ширина критической полосы Zwicker (Гц): CB = 25 + 75*(1+1.4*(f/1k)^2)^0.69."""
    f = np.asarray(f, dtype=np.float64)
    return 25.0 + 75.0 * (1.0 + 1.4 * (f / 1000.0) ** 2) ** 0.69


THIRD_OCTAVE_CENTERS = np.array(
    [
        25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500,
        630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300,
        8000, 10000, 12500,
    ],
    dtype=np.float64,
)


def _third_octave_edges(fc: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ratio = 2.0 ** (1.0 / 6.0)
    return fc / ratio, fc * ratio


# ---------------------------------------------------------------------------
# ДОМЕН A — ISO 3382-1 импульсные отклики
# ---------------------------------------------------------------------------

OCTAVE_BANDS = [125, 250, 500, 1000, 2000, 4000, 8000, 16000]


def octave_filter_ir(ir: np.ndarray, sr: int, fc: float, order: int = 4) -> np.ndarray:
    """Полосовой фильтр октавной полосы (каузальный Butterworth, sosfilt)."""
    nyq = sr / 2.0
    lo = max(fc / math.sqrt(2.0), 5.0)
    hi = min(fc * math.sqrt(2.0), nyq * 0.98)
    if lo >= hi:
        return np.zeros_like(ir, dtype=np.float64)
    sos = signal.butter(order, [lo / nyq, hi / nyq], btype="bandpass", output="sos")
    return signal.sosfilt(sos, ir)


def schroeder_edc(ir: np.ndarray, sr: int, bands: list[int] | None = None) -> dict[str, Any]:
    """Кривая Шрёдера (EDC, дБ) по октавным полосам.

    Возвращает: sr, bands, broadband {times, edc_db}, octave {fc: {times, edc_db, t30}}.
    """
    h = np.asarray(ir, dtype=np.float64)
    if h.ndim > 1:
        h = to_mono(h)
    n = len(h)
    times = np.arange(n, dtype=np.float64) / sr

    def _edc(sig: np.ndarray) -> np.ndarray:
        rev = np.cumsum((sig[::-1]) ** 2)[::-1]
        if rev[0] <= EPS:
            return np.full(n, -np.inf)
        return 10.0 * np.log10(np.maximum(rev / rev[0], 1e-30))

    band_list = [int(b) for b in (bands or OCTAVE_BANDS) if int(b) < sr / 2.0 * 0.95]
    out: dict[str, Any] = {
        "sr": int(sr),
        "bands": band_list,
        "broadband": {"times": times, "edc_db": _edc(h)},
        "octave": {},
    }
    for fc in band_list:
        hb = octave_filter_ir(h, sr, fc)
        edc = _edc(hb)
        out["octave"][str(fc)] = {"times": times, "edc_db": edc}
    return out


def _fit_decay_time(times: np.ndarray, edc_db: np.ndarray, lo_db: float, hi_db: float) -> float | None:
    """Линейная регрессия EDC на участке [hi_db .. lo_db] (hi_db > lo_db)."""
    if not np.all(np.isfinite(edc_db)):
        return None
    mask = (edc_db <= hi_db) & (edc_db >= lo_db)
    if mask.sum() < 8:
        return None
    t = times[mask]
    y = edc_db[mask]
    slope, _ = np.polyfit(t, y, 1)
    if slope >= -1e-9:
        return None
    return float(-60.0 / slope)


def _iacc(ir_l: np.ndarray, ir_r: np.ndarray, sr: int, t0: float, t1: float) -> float:
    n0 = max(0, int(round(t0 * sr)))
    n1 = min(len(ir_l), len(ir_r), int(round(t1 * sr)))
    if n1 - n0 < 16:
        return 0.0
    l = ir_l[n0:n1]
    r = ir_r[n0:n1]
    el = float(np.sum(l * l))
    er = float(np.sum(r * r))
    if el <= EPS or er <= EPS:
        return 0.0
    max_lag = max(1, int(round(0.001 * sr)))
    corr = signal.correlate(r, l, mode="full", method="fft")
    center = len(r) - 1
    lo = max(0, center - max_lag)
    hi = min(len(corr), center + max_lag + 1)
    peak = float(np.max(corr[lo:hi]))
    return float(peak / math.sqrt(el * er))


def iso3382_metrics(ir_l: np.ndarray, ir_r: np.ndarray | None, sr: int) -> dict[str, Any]:
    """Полный набор ISO 3382-1 метрик для стерео-/моно-IR."""
    l = np.asarray(ir_l, dtype=np.float64)
    if l.ndim > 1:
        l = l[:, 0]
    r = l if ir_r is None else np.asarray(ir_r, dtype=np.float64)
    if r.ndim > 1:
        r = r[:, 0]
    if r is l:
        r = l.copy()
    n = min(len(l), len(r))
    l, r = l[:n], r[:n]
    mono = 0.5 * (l + r)

    bands = [b for b in OCTAVE_BANDS if b < sr / 2.0 * 0.95]
    edc = schroeder_edc(mono, sr, bands)

    times = np.arange(n, dtype=np.float64) / sr

    def _times_from_edc(e: dict[str, Any], times_arr: np.ndarray) -> dict[str, float | None]:
        ed = np.asarray(e["edc_db"], dtype=np.float64)
        # _fit_decay_time возвращает уже -60/slope, т.е. экстраполированный T60
        # на своём диапазоне: EDT(0..-10), T20(-5..-25), T30(-5..-35).
        return {
            "edt": _fit_decay_time(times_arr, ed, -10.0, 0.0),
            "t20": _fit_decay_time(times_arr, ed, -25.0, -5.0),
            "t30": _fit_decay_time(times_arr, ed, -35.0, -5.0),
        }
    broadband = _times_from_edc(edc["broadband"], times)
    octave: dict[str, dict[str, float | None]] = {}
    for fc in bands:
        e = edc["octave"][str(fc)]
        octave[str(fc)] = _times_from_edc(e, times)

    # C80 по моно-сумме
    n80 = int(round(0.080 * sr))
    e_early = float(np.sum(mono[:n80] ** 2))
    e_late = float(np.sum(mono[n80:] ** 2))
    c80 = float(10.0 * math.log10((e_early + EPS) / (e_late + EPS)))

    # Bass/Treble Ratio по T30 (fallback T20/EDT)
    def _band_t(fc: int) -> float:
        d = octave.get(str(fc), {})
        for key in ("t30", "t20", "edt"):
            if d.get(key) is not None:
                return float(d[key])
        return float("nan")

    br_vals = [_band_t(125), _band_t(250), _band_t(500), _band_t(1000)]
    bass_ratio = None
    if all(math.isfinite(v) for v in br_vals) and (br_vals[2] + br_vals[3]) > EPS:
        bass_ratio = float((br_vals[0] + br_vals[1]) / (br_vals[2] + br_vals[3]))
    tr_vals = [_band_t(2000), _band_t(4000), _band_t(500), _band_t(1000)]
    treble_ratio = None
    if all(math.isfinite(v) for v in tr_vals) and (tr_vals[2] + tr_vals[3]) > EPS:
        treble_ratio = float((tr_vals[0] + tr_vals[1]) / (tr_vals[2] + tr_vals[3]))

    iacc_early = _iacc(l, r, sr, 0.0, 0.080)
    iacc_late = _iacc(l, r, sr, 0.080, min(1.0, n / sr))

    return {
        "sr": int(sr),
        "broadband": broadband,
        "octave": octave,
        "edt": broadband["edt"],
        "t20": broadband["t20"],
        "t30": broadband["t30"],
        "edt_t30_ratio": (
            float(broadband["edt"] / broadband["t30"])
            if broadband["edt"] and broadband["t30"]
            else None
        ),
        "c80_db": c80,
        "bass_ratio": bass_ratio,
        "treble_ratio": treble_ratio,
        "iacc_early": iacc_early,
        "iacc_late": iacc_late,
    }


def mono_compat_1_3_oct(l: np.ndarray, r: np.ndarray, sr: int) -> dict[str, Any]:
    """Моно-совместимость по 1/3-октавным полосам + Side < 120 Hz."""
    l = np.asarray(l, dtype=np.float64)
    r = np.asarray(r, dtype=np.float64)
    if l.ndim > 1:
        l = l[:, 0]
    if r.ndim > 1:
        r = r[:, 0]
    # Спектральная совместимость без ложного -3.01 dB на ортогональном FDN:
    #   * Mid_sum = (L + R) сравнивается с мощностным эталоном 0.5*(P_L + P_R);
    #   * folddown_mean_db — широкополосный средний сдвиг fold-down (для L==R +6.02 dB,
    #     для некоррелированных каналов +3.01 dB);
    #   * spectral_coloration_max_db = max_k |D_k - folddown_mean_db| — остаточная
    #     спектральная окраска после вычитания этого среднего сдвига (порог < 1.5 dB);
    #   * uncorr_norm_max_db = max_k |D_k - 3.0103| — вариант по (L+R)/sqrt(2),
    #     нормированный к теоретическому +3.01 dB некоррелированного fold-down;
    #   * side_to_mid_below_120hz_db — Side/Mid ниже 120 Hz (порог <= -40 dB).
    mid_sum = l + r
    mid_fold = 0.5 * (l + r)
    side_fold = 0.5 * (l - r)

    nperseg = min(8192, max(256, _next_pow2(len(mid_sum)) // 2))
    f, pm = signal.welch(mid_sum, fs=sr, nperseg=nperseg, noverlap=nperseg // 2)
    _, pl = signal.welch(l, fs=sr, nperseg=nperseg, noverlap=nperseg // 2)
    _, pr_ch = signal.welch(r, fs=sr, nperseg=nperseg, noverlap=nperseg // 2)
    pr = 0.5 * (pl + pr_ch)  # power-preserving reference: (|L|^2+|R|^2)/2

    centers = [c for c in THIRD_OCTAVE_CENTERS if c < sr * 0.45]
    deviations_raw = []
    per_band_raw = {}
    for fc in centers:
        lo, hi = fc / (2 ** (1 / 6)), fc * (2 ** (1 / 6))
        mask = (f >= lo) & (f <= hi)
        if mask.sum() == 0:
            continue
        # Сумма бинов PSD (не trapezoid): полосы 25/40 Гц могут содержать 1 бин.
        em = float(np.sum(pm[mask]))
        er = float(np.sum(pr[mask]))
        dev = float(10.0 * math.log10((em + EPS) / (er + EPS)))
        deviations_raw.append(dev)
        per_band_raw[str(fc)] = dev

    # Широкополосный средний fold-down сдвиг по всей полосе анализа
    analysis_mask = (f >= centers[0] / (2 ** (1 / 6))) & (f <= centers[-1] * (2 ** (1 / 6)))
    e_mid_total = float(np.sum(pm[analysis_mask]))
    e_ref_total = float(np.sum(pr[analysis_mask]))
    folddown_mean_db = float(10.0 * math.log10((e_mid_total + EPS) / (e_ref_total + EPS)))
    coloration_band = {k: float(v - folddown_mean_db) for k, v in per_band_raw.items()}
    uncorr_norm_band = {k: float(v - 3.010299956639812) for k, v in per_band_raw.items()}
    spectral_coloration_max_db = (
        float(np.max(np.abs(list(coloration_band.values())))) if coloration_band else 0.0
    )
    uncorr_norm_max_db = (
        float(np.max(np.abs(list(uncorr_norm_band.values())))) if uncorr_norm_band else 0.0
    )

    # Side относительно Mid ниже 120 Hz
    sos_lp = signal.butter(4, 120.0 / (sr / 2.0), btype="lowpass", output="sos")
    mid_lp = signal.sosfilt(sos_lp, mid_fold)
    side_lp = signal.sosfilt(sos_lp, side_fold)
    mid_rms = math.sqrt(float(np.mean(mid_lp ** 2)))
    side_rms = math.sqrt(float(np.mean(side_lp ** 2)))
    side_to_mid_below_120_db = float(20.0 * math.log10((side_rms + EPS) / (mid_rms + EPS)))

    return {
        "spectral_coloration_max_db": spectral_coloration_max_db,
        "max_abs_deviation_db": spectral_coloration_max_db,  # legacy alias
        "folddown_mean_db": folddown_mean_db,
        "uncorr_norm_max_db": uncorr_norm_max_db,
        "per_band_db": per_band_raw,
        "coloration_band_db": coloration_band,
        "uncorr_norm_band_db": uncorr_norm_band,
        "side_to_mid_below_120hz_db": side_to_mid_below_120_db,
        "side_below_120hz_db": side_to_mid_below_120_db,  # legacy alias
    }


# ---------------------------------------------------------------------------
# ДОМЕН B — психоакустика и тембральные дескрипторы
# ---------------------------------------------------------------------------


def _frame_signal(sig: np.ndarray, n_fft: int = 4096, hop: int = 2048) -> list[np.ndarray]:
    x = np.asarray(sig, dtype=np.float64)
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    win = np.hanning(n_fft)
    frames = []
    for start in range(0, len(x) - n_fft + 1, hop):
        frames.append(x[start:start + n_fft] * win)
    if not frames:
        frames = [x[:n_fft] * win]
    return frames


def _terhardt_threshold_db(f: np.ndarray) -> np.ndarray:
    """Порог слышимости в тишине (Terhardt 1979), дБ SPL."""
    fk = np.maximum(f, 20.0) / 1000.0
    l_tq = (
        3.64 * fk ** -0.8
        - 6.5 * np.exp(-0.6 * (fk - 3.3) ** 2)
        + 1e-3 * fk ** 4
    )
    return l_tq


def sharpness_din(sig: np.ndarray, sr: int, spl_offset_db: float = 75.0) -> float:
    """Sharpness (Acum), DIN 45692:2009, стационарная модель Zwicker.

    Спектр кадра раскладывается по 1/3-октавным полосам (25..12500 Гц),
    переводится в удельную громкость по степенному закону Zwicker (0.23)
    с порогом слышимости Terhardt, а затем взвешивается DIN-функцией g(z):
        g(z) = 1                            при z <= z0 = 15.8 Барк
        g(z) = 0.15*exp(0.42*(z-z0)) + 0.85 иначе
        S = 0.11 * sum(N'_k g(z_k) z_k) / sum(N'_k)
    """
    x = to_mono(sig)
    n_fft = 4096 if sr >= 32000 else 2048
    hop = n_fft // 2
    win = np.hanning(n_fft)
    win_power_norm = n_fft * float(np.sum(win ** 2))
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)

    lo_edges, hi_edges = _third_octave_edges(THIRD_OCTAVE_CENTERS)
    band_masks = []
    for lo, hi in zip(lo_edges, hi_edges):
        m = (freqs >= lo) & (freqs < hi)
        # гарантируем хотя бы один ближайший бин для низких полос
        if not m.any():
            idx = int(np.argmin(np.abs(freqs - math.sqrt(lo * hi))))
            m = np.zeros_like(freqs, dtype=bool)
            m[idx] = True
        band_masks.append(m)

    zk = np.asarray(hz_to_bark(THIRD_OCTAVE_CENTERS), dtype=np.float64)
    z0 = 15.8
    g = np.where(zk <= z0, 1.0, 0.15 * np.exp(0.42 * (zk - z0)) + 0.85)
    l_tq = _terhardt_threshold_db(THIRD_OCTAVE_CENTERS)

    sharp_frames: list[float] = []
    for start in range(0, max(1, len(x) - n_fft + 1), hop):
        frame = x[start:start + n_fft]
        if len(frame) < n_fft:
            frame = np.pad(frame, (0, n_fft - len(frame)))
        frame = frame * win
        power = np.abs(np.fft.rfft(frame)) ** 2 / win_power_norm
        n_prime = np.zeros(len(THIRD_OCTAVE_CENTERS), dtype=np.float64)
        for k, m in enumerate(band_masks):
            e_band = float(np.sum(power[m]))
            l_band = 10.0 * math.log10(max(e_band, EPS)) + spl_offset_db
            ratio = 10.0 ** ((l_band - l_tq[k]) / 10.0)
            if ratio <= 1.0:
                continue
            # Zwicker specific loudness (relative; масштаб сокращается в отношении)
            n_prime[k] = 0.08 * (10.0 ** (l_tq[k] / 10.0)) ** 0.23 * (
                (0.5 + 0.5 * ratio) ** 0.23 - 1.0
            )
        denom = float(np.sum(n_prime))
        if denom <= EPS:
            continue
        sharp = 0.11 * float(np.sum(n_prime * g * zk)) / denom
        if math.isfinite(sharp) and sharp > 0:
            sharp_frames.append(sharp)

    if not sharp_frames:
        return 0.0
    return float(np.median(sharp_frames))


def roughness_plomp_levelt(sig: np.ndarray, sr: int, max_partials: int = 24) -> float:
    """Roughness (Asper-масштаб, модель Plomp–Levelt / Sethares).

    Из спектра среднего участка извлекаются доминирующие партиалы; для каждой
    пары с разностью df < 1.5*CB средняя шероховатость:
        d(x) = exp(-3.5 x) - exp(-5.75 x),  x = df / CB(f_mean)
    Нормировка: R = 2 * sum_{i<j} a_i a_j d_ij / sum_k a_k^2.
    """
    x = to_mono(sig)
    # средний участок до 2 с
    seg_len = min(len(x), int(2.0 * sr))
    start = max(0, (len(x) - seg_len) // 2)
    seg = x[start:start + seg_len]
    nfft = _next_pow2(max(seg_len, 8192)) * 2
    win = np.hanning(len(seg))
    spec = np.abs(np.fft.rfft(seg * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    spec = spec / max(float(np.max(spec)), EPS)

    fmin = 20.0
    fmax = min(sr / 2.0 * 0.95, 16000.0)
    band = (freqs >= fmin) & (freqs <= fmax)
    idxs = np.where(band)[0]
    if len(idxs) < 4:
        return 0.0
    local = spec[idxs]
    df_bin = sr / nfft
    distance = max(1, int(round(6.0 / df_bin)))
    peaks, props = signal.find_peaks(local, height=0.01, distance=distance)
    if len(peaks) == 0:
        return 0.0
    order = np.argsort(props["peak_heights"])[::-1][:max_partials]
    peak_freqs = freqs[idxs[peaks[order]]]
    peak_amps = props["peak_heights"][order]
    # оставляем партиалы в пределах -50 дБ от максимума
    keep = peak_amps >= 0.003
    peak_freqs = peak_freqs[keep]
    peak_amps = peak_amps[keep]
    if len(peak_freqs) < 2:
        return 0.0

    total = 0.0
    m = len(peak_freqs)
    for i in range(m):
        for j in range(i + 1, m):
            df = abs(peak_freqs[j] - peak_freqs[i])
            if df <= 0:
                continue
            f_mean = 0.5 * (peak_freqs[i] + peak_freqs[j])
            cb = float(critical_bandwidth_hz(f_mean))
            xr = df / cb
            if xr >= 1.5:
                continue
            d = math.exp(-3.5 * xr) - math.exp(-5.75 * xr)
            total += 2.0 * peak_amps[i] * peak_amps[j] * d
    norm = float(np.sum(peak_amps ** 2)) + EPS
    return float(total / norm)


def fluctuation_strength(sig: np.ndarray, sr: int) -> float:
    """Fluctuation Strength (условные Vacil): огибающая 1–16 Гц, вес с пиком 4 Hz."""
    x = to_mono(sig)
    env = np.abs(signal.hilbert(x))
    # децимация огибающей до ~2000 Гц для быстрого спектра модуляций
    dec = max(1, int(sr // 2000))
    env_dec = signal.decimate(env, dec, ftype="iir", zero_phase=True)
    fs_env = sr / dec
    mean_env = float(np.mean(env_dec))
    if mean_env <= EPS:
        return 0.0
    ac = env_dec - mean_env
    nperseg = min(len(ac), int(4.0 * fs_env))
    nperseg = max(256, _next_pow2(nperseg) // 2)
    f, p = signal.welch(ac, fs=fs_env, nperseg=min(nperseg, len(ac)), noverlap=min(nperseg // 2, len(ac) // 2))
    mask = (f >= 1.0) & (f <= 16.0)
    if not mask.any():
        return 0.0
    fm = f[mask]
    w = np.exp(-0.5 * (np.log2(fm / 4.0) / 1.1) ** 2)  # пик на 4 Гц
    df = float(f[1] - f[0]) if len(f) > 1 else 1.0
    variance = float(np.sum(p[mask] * w) * df)
    return float(math.sqrt(max(variance, 0.0)) / mean_env)


def estimate_f0(sig: np.ndarray, sr: int, fmin: float = 30.0, fmax: float = 1000.0) -> float:
    """Оценка f0 гармоническим суммированием по FFT среднего участка."""
    x = to_mono(sig)
    seg_len = min(len(x), int(1.0 * sr))
    start = max(0, (len(x) - seg_len) // 2)
    seg = x[start:start + seg_len]
    if len(seg) < 64:
        return 0.0
    nfft = _next_pow2(max(len(seg), 8192)) * 2
    win = np.hanning(len(seg))
    mag = np.abs(np.fft.rfft(seg * win, n=nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    max_mag = max(float(np.max(mag)), EPS)
    mag = mag / max_mag

    # кандидаты: полутоновая сетка MIDI 24..84 с шагом 0.25 полутона
    midi = np.arange(24.0, 84.0, 0.25)
    cand = 440.0 * 2.0 ** ((midi - 69.0) / 12.0)
    cand = cand[(cand >= fmin) & (cand <= fmax)]
    best_f, best_score = 0.0, -1.0
    for f0 in cand:
        score = 0.0
        for k in range(1, 9):
            fk = k * f0
            if fk >= sr / 2.0 * 0.95:
                break
            # берём локальный максимум в окрестности k*f0
            lo, hi = fk * 0.985, fk * 1.015
            i0, i1 = np.searchsorted(freqs, lo), np.searchsorted(freqs, hi)
            if i1 > i0:
                score += float(np.max(mag[i0:i1])) / (k ** 0.15)
        if score > best_score:
            best_score, best_f = score, float(f0)
    return best_f


def harmonic_amplitudes(
    sig: np.ndarray, sr: int, f0: float, n_harmonics: int = 16, duration_s: float = 1.0
) -> np.ndarray:
    """Амплитуды первых n_harmonics партиалов методом проекции (Hann)."""
    x = to_mono(sig)
    seg_len = min(len(x), max(256, int(duration_s * sr)))
    start = max(0, (len(x) - seg_len) // 2)
    seg = x[start:start + seg_len]
    w = np.hanning(len(seg))
    t = np.arange(len(seg), dtype=np.float64) / sr
    wsum = max(float(np.sum(w)), EPS)
    amps = np.zeros(n_harmonics, dtype=np.float64)
    if f0 <= 0:
        return amps
    for k in range(1, n_harmonics + 1):
        fk = k * f0
        if fk >= sr / 2.0 * 0.95:
            break
        ang = 2.0 * math.pi * fk * t
        c = float(np.sum(w * seg * np.cos(ang))) * 2.0 / wsum
        s = float(np.sum(w * seg * np.sin(ang))) * 2.0 / wsum
        amps[k - 1] = math.hypot(c, s)
    return amps


def tristimulus(sig: np.ndarray, sr: int, f0: float | None = None) -> dict[str, Any]:
    """Тристимулус (Pollard & Jansson) и Odd-to-Even Harmonic Ratio."""
    x = to_mono(sig)
    f0_used = float(f0) if f0 else estimate_f0(x, sr)
    amps = harmonic_amplitudes(x, sr, f0_used, n_harmonics=16)
    total = float(np.sum(amps))
    if total <= EPS:
        return {
            "f0_hz": f0_used, "T1": 0.0, "T2": 0.0, "T3": 0.0,
            "odd_to_even": 0.0, "harmonic_amplitudes": amps.tolist(),
        }
    t1 = float(amps[0] / total)
    t2 = float(np.sum(amps[1:4]) / total)
    t3 = float(np.sum(amps[4:]) / total)
    odd = float(np.sum(amps[2::2]))   # k = 3,5,7,...
    even = float(np.sum(amps[1::2]))  # k = 2,4,6,...
    odd_even = float(min((odd + 1e-9) / (even + 1e-9), 1e3))
    return {
        "f0_hz": f0_used,
        "T1": t1,
        "T2": t2,
        "T3": t3,
        "odd_to_even": odd_even,
        "harmonic_amplitudes": amps.tolist(),
    }


def spectral_centroid(sig: np.ndarray, sr: int) -> float:
    """Спектральный центроид (Гц) по усреднённому спектру мощности."""
    x = to_mono(sig)
    nperseg = min(4096, max(256, _next_pow2(len(x)) // 2))
    f, p = signal.welch(x, fs=sr, nperseg=nperseg, noverlap=nperseg // 2)
    mask = (f >= 20.0) & (f <= min(sr / 2.0 * 0.95, 20000.0))
    pm = p[mask]
    denom = float(np.sum(pm))
    if denom <= EPS:
        return 0.0
    return float(np.sum(f[mask] * pm) / denom)


def tail_sfm(sig: np.ndarray, sr: int, start_s: float = 0.5, end_s: float = 2.0) -> float:
    """Spectral Flatness (SFM) на окне хвоста [start_s, end_s] (Welch power)."""
    x = to_mono(sig)
    i0 = int(round(start_s * sr))
    i1 = min(len(x), int(round(end_s * sr)))
    if i1 - i0 < 256:
        i0 = 0
        i1 = len(x)
    seg = x[i0:i1]
    nperseg = min(4096, len(seg))
    if nperseg < 64:
        return 0.0
    f, p = signal.welch(seg, fs=sr, nperseg=nperseg, noverlap=nperseg // 2)
    mask = (f >= 50.0) & (f <= min(sr / 2.0 * 0.9, 16000.0))
    pm = p[mask]
    if len(pm) < 2:
        return 0.0
    geom = math.exp(float(np.mean(np.log(np.maximum(pm, EPS)))))
    arith = float(np.mean(pm))
    if arith <= EPS:
        return 0.0
    return float(min(geom / arith, 1.0))


def hnr_db(sig: np.ndarray, sr: int, fmin: float = 30.0, fmax: float = 2000.0) -> float:
    """Harmonic-to-Noise Ratio (дБ) по автокорреляции среднего участка."""
    x = to_mono(sig)
    seg_len = min(len(x), int(1.0 * sr))
    start = max(0, (len(x) - seg_len) // 2)
    seg = x[start:start + seg_len]
    if len(seg) < 64:
        return 0.0
    seg = seg - np.mean(seg)
    e0 = float(np.sum(seg ** 2))
    if e0 <= EPS:
        return 0.0
    ac = signal.correlate(seg, seg, mode="full", method="fft")
    ac = ac[len(seg) - 1:]
    ac = ac / (ac[0] + EPS)
    lag_min = max(1, int(sr / fmax))
    lag_max = min(len(ac) - 1, int(sr / fmin))
    if lag_max <= lag_min:
        return 0.0
    r = float(np.max(ac[lag_min:lag_max]))
    r = max(min(r, 0.999999), 0.0)
    return float(10.0 * math.log10((r * r + 1e-12) / (1.0 - r * r + 1e-12)))


def audio_stats(x: np.ndarray) -> dict[str, Any]:
    """Инженерные метрики: DC, Peak, RMS, Crest, non-finite count."""
    arr = np.asarray(x, dtype=np.float64)
    non_finite = int(np.count_nonzero(~np.isfinite(arr)))
    if non_finite:
        arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return {
            "dc_offset_dbfs": -300.0, "peak_dbfs": -300.0,
            "rms_dbfs": -300.0, "crest_db": 0.0, "non_finite_count": non_finite,
        }
    dc = float(np.mean(arr))
    peak = float(np.max(np.abs(arr)))
    rms = math.sqrt(float(np.mean(arr ** 2)))
    return {
        "dc_offset_dbfs": pow_db(abs(dc)) if dc != 0 else -300.0,
        "peak_dbfs": db(peak) if peak > 0 else -300.0,
        "rms_dbfs": db(rms) if rms > 0 else -300.0,
        "crest_db": float(db(peak) - db(rms)) if peak > 0 and rms > 0 else 0.0,
        "non_finite_count": non_finite,
    }


def chromatic_180_400_spread_db(
    sig: np.ndarray, sr: int, n_notes: int = 16, band: tuple[float, float] = (180.0, 400.0)
) -> dict[str, Any]:
    """Инвариант #8: разброс RMS по нотам в полосе 180–400 Гц (дБ)."""
    x = to_mono(sig)
    sos = signal.butter(4, [band[0] / (sr / 2.0), band[1] / (sr / 2.0)], btype="bandpass", output="sos")
    y = signal.sosfiltfilt(sos, x)
    seg = len(y) // n_notes
    if seg <= 0:
        return {"rms_db": [], "spread_db": 0.0}
    vals = []
    for i in range(n_notes):
        part = y[i * seg:(i + 1) * seg]
        rms = math.sqrt(float(np.mean(part ** 2)))
        vals.append(db(rms) if rms > 0 else -300.0)
    return {"rms_db": [float(v) for v in vals], "spread_db": float(max(vals) - min(vals))}


def sweep_snar_db(sig: np.ndarray, sr: int) -> dict[str, Any]:
    """SNAR свипа: Signal-to-Non-Harmonic/Aliasing Ratio (дБ).

    Алгоритм: аналитический сигнал (Hilbert) даёт мгновенную фазу; её
    производная сглаживается (медианный фильтр), отслеживая основной тон
    свипа и подавляя быстрые искажения. Синтезируется единичный носитель
    u(t)=exp(j*phi(t)); медленно меняющаяся комплексная огибающая A(t)
    выделяется низкочастотным сглаживанием x*conj(u); модель основного тона
    s_fit=Re(A*u). Вся оставшаяся энергия x-s_fit — негармоническая/алиасинговая.
        SNAR = 10 log10(sum(s_fit^2) / sum((x - s_fit)^2))
    """
    x = to_mono(sig)
    if len(x) < 2048:
        return {"snar_db": 0.0, "sample_count": int(len(x))}
    # Мгновенная фаза основного тона свипа по аналитическому сигналу.
    z = signal.hilbert(x)
    phase = np.unwrap(np.angle(z))
    u = np.exp(1j * phase)
    # x = A cos(phi) => x*e^{-j phi} = A/2 + (A/2) e^{-2j phi}.
    # Разделяем медленную огибающую A(t) и высокочастотный образ 2*phi
    # линейным ФНЧ (FIR 2001 tap, fc = 50 Гц).
    base = x * np.conj(u)
    taps = 2001
    lp = signal.firwin(taps, 50.0 / (sr / 2.0))
    a = signal.filtfilt(lp, [1.0], base.real) + 1j * signal.filtfilt(lp, [1.0], base.imag)
    fit = np.real(2.0 * a * u)
    guard = min(taps, max(0, (len(x) - 2048) // 2))
    xg = x[guard:len(x) - guard] if guard > 0 else x
    fg = fit[guard:len(x) - guard] if guard > 0 else fit
    res = xg - fg
    e_sig = float(np.sum(fg ** 2))
    e_res = float(np.sum(res ** 2))
    snar = 10.0 * math.log10((e_sig + EPS) / (e_res + EPS))
    return {"snar_db": float(snar), "sample_count": int(len(xg))}


# ---------------------------------------------------------------------------
# Комплексные профили
# ---------------------------------------------------------------------------


def evaluate_signal(sig: np.ndarray, sr: int, f0: float | None = None) -> dict[str, Any]:
    """Полный перцептивный + инженерный профиль музыкального сигнала/файла."""
    arr = np.asarray(sig, dtype=np.float64)
    mono = to_mono(arr)
    tri = tristimulus(mono, sr, f0=f0)
    stats = audio_stats(arr)
    return {
        "sr": int(sr),
        "channels": 1 if arr.ndim == 1 else int(arr.shape[1]),
        "duration_s": float(len(mono) / sr),
        "stats": stats,
        "sharpness_acum": sharpness_din(mono, sr),
        "roughness_asper": roughness_plomp_levelt(mono, sr),
        "fluctuation_vacil": fluctuation_strength(mono, sr),
        "spectral_centroid_hz": spectral_centroid(mono, sr),
        "tail_sfm": tail_sfm(mono, sr),
        "hnr_db": hnr_db(mono, sr),
        "tristimulus": tri,
    }


def evaluate_file(path: str | Path, f0: float | None = None) -> dict[str, Any]:
    data, sr = load_audio(path)
    prof = evaluate_signal(data, sr, f0=f0)
    prof["path"] = str(path)
    prof["filename"] = Path(path).name
    return prof


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="VESPERA Artificial Ear CLI")
    parser.add_argument("files", nargs="+", help="WAV/FLAC/AIFF файлы")
    parser.add_argument("--json", action="store_true", help="вывести JSON")
    parser.add_argument("--f0", type=float, default=None, help="известная f0, Гц")
    args = parser.parse_args()
    results = [evaluate_file(p, f0=args.f0) for p in args.files]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(
                f"{r['filename']}: sharp={r['sharpness_acum']:.3f} Acum, "
                f"rough={r['roughness_asper']:.3f} Asper, "
                f"T1/T2/T3={r['tristimulus']['T1']:.2f}/{r['tristimulus']['T2']:.2f}/{r['tristimulus']['T3']:.2f}, "
                f"centroid={r['spectral_centroid_hz']:.1f} Hz, SFM={r['tail_sfm']:.3f}"
            )
