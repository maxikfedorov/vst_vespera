#!/usr/bin/env python3
"""Iteration 3A: clean-room training of VesperaHarmNet (9222 params, <60 KB header).

Training corpus is 100% legally clean:
  * royalty-free BassVI_Pastabass_Karoryfer real one-shots (spaghetti, linguine,
    fetuccine; notes parsed from .sfz);
  * physical-model synthetic baritone/electric guitar notes (C#1..E6) with weak
    fundamental (HPF 70-120 Hz), bridge-pickup comb, micro-detune and soft
    saturation.
Odin2_DP_notes_036-100 is NEVER used here (held-out OOD benchmark only).
my_di is never used for training (diagnostic only).

Usage:
  .venv/bin/python src/scripts/train_harmnet_3a.py            # full 50k
  .venv/bin/python src/scripts/train_harmnet_3a.py --quick    # smoke test
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy import signal

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import proto_strings_ml_3a as P

ROOT = Path(__file__).resolve().parents[2]
DATA39 = ROOT / "data" / "iter_3a"
DATA39.mkdir(parents=True, exist_ok=True)
BASSVI_DIR = ROOT / "user" / "gtr_audio" / "BassVI_Pastabass_Karoryfer"
OUT_HEADER = ROOT / "docs" / "iterations" / "iter_3a" / "vespera_harmnet_weights_3a.h"
OUT_NPZ = DATA39 / "vespera_harmnet_weights_3a.npz"
DATASET_NPZ = DATA39 / "harmnet_dataset.npz"
TRAIN_SUMMARY = DATA39 / "train_summary.json"
SR = 48000
BANKS: dict[str, Any] = {}
FRONTEND: P.VqtFrontend | None = None


# --------------------------------------------------------------------------- #
# Note banks (real BassVI + synthetic physical model)
# --------------------------------------------------------------------------- #
def parse_sfz_notes(sfz_path: Path) -> dict[int, str]:
    """Parse an .sfz -> {pitch_keycenter: sample path}; prefer middle velocity layer."""
    text = sfz_path.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"(?=<group>|<region>)", text)
    cur: dict[str, str] = {}
    chosen: dict[int, tuple[float, str]] = {}
    for b in blocks:
        if b.startswith("<group>"):
            cur = {}
            for k, v in re.findall(r"(\w+)=([^\s]+)", b):
                cur[k] = v
        elif "<region>" in b:
            reg = dict(re.findall(r"(\w+)=([^\s]+)", b))
            merged = {**cur, **reg}
            if "sample" not in merged or "pitch_keycenter" not in merged:
                continue
            kc = int(merged["pitch_keycenter"])
            sfile = merged["sample"].replace("\\", "/")
            path = sfz_path.parent / sfile
            if not path.exists():
                continue
            # score: prefer velocity layer 2 (middle), rr1
            score = 0.0
            if "vl2" in sfile:
                score += 10.0
            elif "vl1" in sfile:
                score += 5.0
            if "rr1" in sfile:
                score += 3.0
            if kc not in chosen or score > chosen[kc][0]:
                chosen[kc] = (score, str(path))
    return {kc: v[1] for kc, v in chosen.items()}


def _load_note_48k(path: str, frames: int) -> np.ndarray:
    x, sr = sf.read(path, frames=frames + 1024, dtype="float64", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        g = math.gcd(SR, int(sr))
        x = signal.resample_poly(x, SR // g, int(sr) // g)
    return x.astype(np.float64)


def _shift_note(x: np.ndarray, ratio: float, out_len: int) -> np.ndarray:
    """Pitch shift by resampling ratio (ratio > 1 = higher pitch / shorter)."""
    n_src = len(x)
    pos = np.arange(out_len, dtype=np.float64) * ratio
    valid = pos < n_src - 1
    y = np.zeros(out_len, dtype=np.float64)
    if np.any(valid):
        y[valid] = np.interp(pos[valid], np.arange(n_src), x)
        # short fade at end
        nf = min(240, out_len)
        y[-nf:] *= np.linspace(1.0, 0.0, nf)
    return y


def build_real_bank() -> dict[str, dict[int, np.ndarray]]:
    """Precompute BassVI notes for target MIDI 24..88 per timbre (spaghetti/linguine/fetuccine)."""
    bank: dict[str, dict[int, np.ndarray]] = {}
    n_out = int(1.05 * SR)
    for name in ("spaghetti", "linguine", "fetuccine"):
        sfz = BASSVI_DIR / f"{name}.sfz"
        notes = parse_sfz_notes(sfz)
        if not notes:
            continue
        # load selected note sources once
        srcs: dict[int, np.ndarray] = {}
        for kc, path in notes.items():
            x = _load_note_48k(path, int(1.35 * SR))
            # trim silence start, normalise peak to 0.8
            x = x - x.mean()
            pk = np.max(np.abs(x[: int(0.8 * SR)])) + 1e-9
            x = x / pk * 0.8
            # short attack fade (1.5 ms) to avoid clicks
            na = int(0.0015 * SR)
            x[:na] *= np.linspace(0.0, 1.0, na)
            srcs[kc] = x
        kcs = np.array(sorted(srcs.keys()))
        tbank: dict[int, np.ndarray] = {}
        for midi in range(24, 89):
            kc = int(kcs[np.argmin(np.abs(kcs - midi))])
            ratio = 2.0 ** ((midi - kc) / 12.0)
            tbank[midi] = _shift_note(srcs[kc], ratio, n_out)
        bank[name] = tbank
    return bank


def build_synthetic_bank(n_timbres: int = 4) -> dict[int, dict[int, np.ndarray]]:
    """Synthetic baritone/electric guitar notes C#1..F#6 with weak fundamental."""
    rng = np.random.Generator(np.random.PCG64(0x3A5EED))
    n_out = int(1.05 * SR)
    t = np.arange(n_out, dtype=np.float64) / SR
    out: dict[int, dict[int, np.ndarray]] = {}
    for tv in range(n_timbres):
        rolloff = 0.85 + 0.55 * rng.random()
        beta = 0.075 + 0.14 * rng.random()  # pickup comb position
        hpf_hz = 70.0 + 50.0 * rng.random()
        sos_hp = signal.butter(4, hpf_hz, btype="highpass", fs=SR, output="sos")
        drive = 1.0 + 0.9 * rng.random()
        tbank: dict[int, np.ndarray] = {}
        for midi in range(25, 91):
            f0 = 440.0 * 2.0 ** ((midi - 69.0) / 12.0)
            y = np.zeros(n_out, dtype=np.float64)
            hmax = max(1, min(18, int(0.42 * SR / f0)))
            phases = rng.random(hmax + 1) * 2.0 * np.pi
            for h in range(1, hmax + 1):
                fh = h * f0 * math.sqrt(1.0 + 4e-5 * h * h)
                if fh >= 0.45 * SR:
                    break
                amp = h ** (-rolloff) * (0.25 + 0.75 * abs(math.sin(math.pi * h * beta)))
                decay = 1.4 / (1.0 + 0.06 * (h - 1))
                y += amp * np.exp(-t / decay) * np.sin(2 * np.pi * fh * t + phases[h])
            y = signal.sosfilt(sos_hp, y)
            y = np.tanh(drive * y / (np.max(np.abs(y)) + 1e-9)) * 0.8
            # gentle attack fade
            na = int(0.0015 * SR)
            y[:na] *= np.linspace(0.0, 1.0, na)
            y[-1200:] *= np.linspace(1.0, 0.0, 1200)
            tbank[midi] = y
        out[tv] = tbank
    return out


def _init_worker(real_bank, synth_bank):
    global BANKS, FRONTEND
    BANKS = {"real": real_bank, "synth": synth_bank}
    FRONTEND = P.VqtFrontend(SR)


def synthesise_progression(seed: int) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Generate one progression and exact per-frame labels @100 Hz."""
    rng = np.random.Generator(np.random.PCG64(seed))
    use_real = rng.random() < 0.50
    n_chords = 2 if rng.random() < 0.60 else (3 if rng.random() < 0.85 else 1)
    if rng.random() < 0.05:
        n_chords = 4
    chord_names = list(P.CHORD_TYPES.keys())
    # chord progression with occasionally repeated chord type
    chords: list[dict[str, Any]] = []
    gaps: list[float] = []
    t_cursor = 0.0
    for ci in range(n_chords):
        if ci == 0:
            dur = 0.36 + 0.30 * rng.random()
        else:
            dur = 0.30 + 0.34 * rng.random()
        ctype = chord_names[int(rng.integers(0, len(chord_names)))]
        if ctype == "cluster":
            root = int(rng.integers(36, 55))
            offs = [0, 1, 2, 3]
        else:
            root = int(rng.integers(25, 68))
            offs = list(P.CHORD_TYPES[ctype])
            # occasional extra octave doubling in upper voice
            if rng.random() < 0.22 and root + 12 <= 84:
                offs.append(12)
        notes = [root + o for o in offs if 24 <= root + o <= 88]
        if not notes:
            notes = [root]
        gap = 0.0
        if ci > 0 and rng.random() < 0.10:
            gap = 0.08 + 0.12 * rng.random()
        gaps.append(gap)
        t_cursor += gap
        chords.append({
            "start": t_cursor, "dur": dur, "notes": notes, "ctype": ctype,
            "root": root, "gap": gap,
        })
        t_cursor += dur
    total_s = t_cursor + 0.06
    n = int(math.ceil(total_s * SR))
    audio = np.zeros(n, dtype=np.float64)
    # choose timbre pool for this progression
    if use_real:
        timbres = ["spaghetti", "linguine", "fetuccine"]
    else:
        timbres = [str(i) for i in range(len(BANKS["synth"]))]
    for ch in chords:
        notes = ch["notes"]
        # each note gets a timbre + micro-detune + gain
        for m in notes:
            tv = timbres[int(rng.integers(0, len(timbres)))]
            if use_real:
                src = BANKS["real"][tv][int(m)]
            else:
                src = BANKS["synth"][int(tv)][int(m)]
            cents = (rng.random() * 2.0 - 1.0) * 6.0
            ratio = 2.0 ** (cents / 1200.0)
            ndur = min(ch["dur"] + 0.035, 1.0)
            n_out = int(ndur * SR)
            pos = np.arange(n_out, dtype=np.float64) * ratio
            clip = np.zeros(n_out, dtype=np.float64)
            valid = pos < len(src) - 1
            clip[valid] = np.interp(pos[valid], np.arange(len(src)), src)
            # attack / release
            na = min(int(0.003 * SR), n_out)
            nr = min(int(0.012 * SR), n_out)
            clip[:na] *= np.linspace(0.0, 1.0, na)
            clip[-nr:] *= np.linspace(1.0, 0.0, nr)
            gain = (0.30 + 0.25 * rng.random()) * (1.0 if m != ch["root"] else 1.15)
            start = int(round(ch["start"] * SR))
            end = min(n, start + n_out)
            audio[start:end] += gain * clip[:end - start]
    # global coloration / augmentation
    gain = 0.25 + 0.55 * rng.random()
    audio *= gain
    noise = rng.normal(0.0, 1.0, n) * (0.0003 + 0.0022 * rng.random())
    audio += noise
    drive = 0.8 + 1.1 * rng.random()
    audio = np.tanh(drive * audio) / max(drive, 1.0) * 0.85
    # random gentle LPF tilt 5.5..14 kHz
    fc = 5500.0 + 8500.0 * rng.random()
    b, a = signal.butter(1, fc, btype="lowpass", fs=SR)
    audio = signal.lfilter(b, a, audio)
    # final peak normalisation like test probes (~0.5)
    pk = np.max(np.abs(audio)) + 1e-12
    audio *= 0.5 / pk
    # labels per 100 Hz frame: t_m = (m+1)*0.01
    feats = FRONTEND.extract(audio)  # type: ignore[union-attr]
    T = len(feats)
    labels = np.zeros((T, 15), dtype=np.float32)
    times = (np.arange(T) + 1) / 100.0
    for m in range(T):
        tm = times[m]
        active = None
        in_gap = False
        for ci, ch in enumerate(chords):
            c_start = ch["start"]
            c_end = c_start + ch["dur"]
            prev_end = chords[ci - 1]["start"] + chords[ci - 1]["dur"] if ci > 0 else 0.0
            if ci > 0 and prev_end <= tm < c_start:
                in_gap = True
            if c_start - 0.015 <= tm < c_end:
                active = ch
                break
        if active is not None:
            pcs = sorted(set((int(m) % 12) for m in active["notes"]))
            for pc in pcs:
                labels[m, pc] = 1.0
            labels[m, 14] = 1.0  # voicing active
            # chord change label on first 30 ms after chord start (not first chord)
            if active["start"] > 0.05:
                for ci, ch in enumerate(chords):
                    if ch is active:
                        dt = tm - ch["start"]
                        if 0.0 <= dt <= 0.030:
                            labels[m, 13] = 1.0
                        break
        else:
            labels[m, 14] = 0.0
    meta = {"use_real": use_real, "n_chords": n_chords, "T": T, "source": "real" if use_real else "synth"}
    return feats, labels, meta


def _gen_chunk(seeds: list[int]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    feats_list = []
    labels_list = []
    lengths = []
    for sd in seeds:
        f, l, _ = synthesise_progression(int(sd))
        feats_list.append(f)
        labels_list.append(l)
        lengths.append(len(f))
    return (np.concatenate(feats_list, axis=0),
            np.concatenate(labels_list, axis=0),
            np.asarray(lengths, dtype=np.int32))


def generate_dataset(n_train: int, n_val: int, workers: int, force: bool = False) -> None:
    global FRONTEND
    t0 = time.time()
    print(f"[data] building real BassVI bank from {BASSVI_DIR} ...", flush=True)
    real_bank = build_real_bank()
    print(f"[data] real bank: {len(real_bank)} timbres, notes {min(next(iter(v)) for v in real_bank.values())}..{max(next(iter(v)) for v in real_bank.values())} ({time.time()-t0:.1f}s)", flush=True)
    print("[data] building synthetic physical-model bank ...", flush=True)
    synth_bank = build_synthetic_bank(4)
    print(f"[data] synth bank ready ({time.time()-t0:.1f}s)", flush=True)
    n_total = n_train + n_val
    seeds = list(range(1000, 1000 + n_total))
    feats_all = []
    labels_all = []
    lengths_all = []
    chunk = 200
    chunks = [seeds[i:i + chunk] for i in range(0, len(seeds), chunk)]
    print(f"[data] generating {n_total} progressions ({n_train} train + {n_val} val), {workers} workers ...", flush=True)
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(real_bank, synth_bank)) as ex:
        done = 0
        for f, l, ln in ex.map(_gen_chunk, chunks):
            feats_all.append(f)
            labels_all.append(l)
            lengths_all.append(ln)
            done += len(ln)
            if done % 2000 < chunk:
                print(f"[data]   {done}/{n_total} ({time.time()-t0:.1f}s)", flush=True)
    feats = np.concatenate(feats_all, axis=0)
    labels = np.concatenate(labels_all, axis=0)
    lengths = np.concatenate(lengths_all, axis=0)
    offsets = np.zeros(len(lengths) + 1, dtype=np.int64)
    offsets[1:] = np.cumsum(lengths)
    print(f"[data] features {feats.shape} ({feats.nbytes/1e6:.1f} MB), labels {labels.shape}, avg frames {lengths.mean():.1f} ({time.time()-t0:.1f}s)", flush=True)
    np.savez(DATASET_NPZ, features=feats, labels=labels, lengths=lengths,
             offsets=offsets, n_train=n_train, n_val=n_val)
    print(f"[data] saved {DATASET_NPZ} ({time.time()-t0:.1f}s)", flush=True)


# --------------------------------------------------------------------------- #
# PyTorch VesperaHarmNet (exact 9222 params)
# --------------------------------------------------------------------------- #
class HarmNetTorch(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv_w = nn.Parameter(torch.empty(12, 1, 13))
        self.conv_b = nn.Parameter(torch.empty(12))
        self.oct_w = nn.Parameter(torch.empty(16, 12, 4))
        self.oct_b = nn.Parameter(torch.empty(16))
        self.cir_w = nn.Parameter(torch.empty(8, 16, 5))
        self.cir_b = nn.Parameter(torch.empty(8))
        self.dense_w = nn.Parameter(torch.empty(32, 98))
        self.dense_b = nn.Parameter(torch.empty(32))
        # nn.GRU(bias=False) with a 33rd constant input channel carrying the
        # single shared 72-parameter bias: 72*33 + 72*24 = 4104 params exactly.
        self.gru = nn.GRU(input_size=33, hidden_size=24, num_layers=1,
                          batch_first=True, bias=False)
        self.head_w = nn.Parameter(torch.empty(14, 24))
        self.head_b = nn.Parameter(torch.empty(14))
        self.reset_parameters()

    def reset_parameters(self):
        # Effective-fan-in initialisation (oct_w sums over 4 octaves per pc,
        # cir_w sums over 16 channels x 5 taps, dense over 98 features).
        def norm_(t, fan):
            std = math.sqrt(2.0 / max(fan, 1)) * 0.9
            nn.init.normal_(t, 0.0, std)
        norm_(self.conv_w, 13.0)
        nn.init.zeros_(self.conv_b)
        norm_(self.oct_w, 4.0)
        nn.init.zeros_(self.oct_b)
        norm_(self.cir_w, 16.0 * 5.0)
        nn.init.zeros_(self.cir_b)
        norm_(self.dense_w, 98.0)
        nn.init.constant_(self.dense_b, 0.05)
        nn.init.uniform_(self.gru.weight_ih_l0, -1.0 / math.sqrt(32), 1.0 / math.sqrt(32))
        with torch.no_grad():
            self.gru.weight_ih_l0[:, 32].zero_()
        nn.init.uniform_(self.gru.weight_hh_l0, -1.0 / math.sqrt(24), 1.0 / math.sqrt(24))
        nn.init.uniform_(self.head_w, -1.0 / math.sqrt(24), 1.0 / math.sqrt(24))
        nn.init.zeros_(self.head_b)

    def param_dict(self) -> dict[str, torch.Tensor]:
        return {
            "conv_w": self.conv_w, "conv_b": self.conv_b,
            "oct_w": self.oct_w, "oct_b": self.oct_b,
            "cir_w": self.cir_w, "cir_b": self.cir_b,
            "dense_w": self.dense_w, "dense_b": self.dense_b,
            "gru_wih": self.gru.weight_ih_l0[:, :32].reshape(3, 24, 32),
            "gru_whh": self.gru.weight_hh_l0.reshape(3, 24, 24),
            "gru_b": self.gru.weight_ih_l0[:, 32].reshape(3, 24),
            "head_w": self.head_w, "head_b": self.head_b,
        }

    def flat_params(self) -> np.ndarray:
        chunks = []
        for name, shape, count in P.PARAM_LAYOUT:
            arr = self.param_dict()[name].detach().cpu().numpy().astype("<f4").reshape(-1)
            assert arr.size == count, (name, arr.size, count)
            chunks.append(arr)
        return np.concatenate(chunks)

    def load_flat_params(self, flat: np.ndarray) -> None:
        params = P.unpack_params(flat)
        with torch.no_grad():
            for name, _, _ in P.PARAM_LAYOUT:
                if name == "gru_wih":
                    self.gru.weight_ih_l0[:, :32].copy_(torch.from_numpy(params[name]).reshape(72, 32))
                elif name == "gru_whh":
                    self.gru.weight_hh_l0.copy_(torch.from_numpy(params[name]).reshape(72, 24))
                elif name == "gru_b":
                    self.gru.weight_ih_l0[:, 32].copy_(torch.from_numpy(params[name]).reshape(72))
                else:
                    getattr(self, name).copy_(torch.from_numpy(params[name]))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (B,T,50); fixed u-scale 8.0 (model contract, mirror in NumPy/C++)
        B, T, _ = x.shape
        x = torch.cat([x[:, :, :48] * 8.0, x[:, :, 48:50]], dim=-1)
        inp2 = x[:, :, :48].reshape(B * T, 1, 48)
        c = F.conv1d(inp2, self.conv_w, self.conv_b, padding=6)  # (B*T,12,48)
        c = F.leaky_relu(c, 0.1).reshape(B, T, 12, 48)
        pooled = c.mean(dim=2).reshape(B, T, 4, 12)  # octaves x pcs
        # octave projection: out[b,t,c_out,pc] = sum_o pooled[b,t,o,pc]*oct_w[c_out,pc,o]
        oct_out = torch.einsum("btop,cpo->btcp", pooled, self.oct_w) + self.oct_b[None, None, :, None]
        oct_out = F.leaky_relu(oct_out, 0.1)
        # circular conv k=5
        c_in = torch.cat([oct_out[:, :, :, -2:], oct_out, oct_out[:, :, :, :2]], dim=-1)
        cir = torch.zeros(B, T, 8, 12, dtype=x.dtype, device=x.device)
        for k in range(5):
            # einsum over input channel c: c_in[b,t,c,p+k] * cir_w[o,c,k]
            cir = cir + torch.einsum("btcp,oc->btop", c_in[:, :, :, k:k + 12], self.cir_w[:, :, k])
        cir = F.leaky_relu(cir + self.cir_b[None, None, :, None], 0.1)
        flat = cir.reshape(B, T, 96)
        d_in = torch.cat([flat, x[:, :, 48:50]], dim=-1)
        h = F.relu(d_in @ self.dense_w.T + self.dense_b)
        # Native causal GRU (bias=False + constant 33rd channel = shared bias).
        ones = h.new_ones(B, T, 1)
        h_aug = torch.cat([h, ones], dim=-1)
        Hseq, _ = self.gru(h_aug)  # (B,T,24), gate order [r,z,n]
        return Hseq @ self.head_w.T + self.head_b


def collate_batch(features: np.ndarray, labels: np.ndarray, offsets: np.ndarray,
                  idx: np.ndarray) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    seqs = [features[offsets[i]:offsets[i + 1]] for i in idx]
    labs = [labels[offsets[i]:offsets[i + 1]] for i in idx]
    maxlen = max(len(s) for s in seqs)
    B = len(seqs)
    x = np.zeros((B, maxlen, 50), dtype=np.float32)
    y = np.zeros((B, maxlen, 15), dtype=np.float32)
    mask = np.zeros((B, maxlen), dtype=np.float32)
    for b, (s, l) in enumerate(zip(seqs, labs)):
        L = len(s)
        x[b, :L] = s
        y[b, :L] = l
        mask[b, :L] = 1.0
    return torch.from_numpy(x), torch.from_numpy(y), torch.from_numpy(mask)


def collate_crops(features: np.ndarray, labels: np.ndarray, offsets: np.ndarray,
                  idx: np.ndarray, rng: np.random.Generator, crop_len: int = 64,
                  boundary_bias: float = 0.5) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Random fixed-length crops (causal) with 50% bias toward chord-change frames."""
    B = len(idx)
    x = np.zeros((B, crop_len, 50), dtype=np.float32)
    y = np.zeros((B, crop_len, 15), dtype=np.float32)
    mask = np.zeros((B, crop_len), dtype=np.float32)
    for b, i in enumerate(idx):
        s = offsets[i]
        e = offsets[i + 1]
        L = e - s
        if L <= crop_len:
            start = 0
            clen = L
        else:
            clen = crop_len
            if rng.random() < boundary_bias:
                pos_idx = np.nonzero(labels[s:e, 13] > 0.5)[0]
                if len(pos_idx) > 0:
                    c = int(pos_idx[int(rng.integers(0, len(pos_idx)))])
                    start = int(np.clip(c - crop_len // 2, 0, L - crop_len))
                else:
                    start = int(rng.integers(0, L - crop_len + 1))
            else:
                start = int(rng.integers(0, L - crop_len + 1))
        x[b, :clen] = features[s + start:s + start + clen]
        y[b, :clen] = labels[s + start:s + start + clen]
        mask[b, :clen] = 1.0
    return torch.from_numpy(x), torch.from_numpy(y), torch.from_numpy(mask)


def compute_loss(logits: torch.Tensor, y: torch.Tensor, mask: torch.Tensor,
                 phase: int = 2, w_chg: float = 0.5, w_vox: float = 0.1,
                 pos_w_chg: float = 12.0, pos_w_vox: float = 1.0) -> tuple[torch.Tensor, dict[str, float]]:
    """Staged multi-task loss (anti-interference curriculum).

    phase 1: chroma + tiny voicing (no chord-change yet; prevents chord-change
    gradient from dominating the shared trunk before pitch filters form).
    phase 2: chroma + w_chg * chord-change + w_vox * voicing.
    """
    B, T, _ = logits.shape
    chroma_logits = logits[:, :, :12]
    chg_logits = logits[:, :, 12]
    vox_logits = logits[:, :, 13]
    chroma_t = y[:, :, :12]
    chg_t = y[:, :, 13]
    vox_t = y[:, :, 14]
    w_chroma = mask * (0.15 + 0.85 * vox_t)
    pos_w_c = torch.tensor(2.0, dtype=logits.dtype, device=logits.device)
    loss_c = F.binary_cross_entropy_with_logits(chroma_logits, chroma_t, reduction="none", pos_weight=pos_w_c)
    loss_c = (loss_c * w_chroma[..., None]).sum() / (w_chroma.sum() * 12.0 + 1e-6)
    w_vox_t = mask * (1.0 + pos_w_vox * vox_t)
    loss_vox = F.binary_cross_entropy_with_logits(vox_logits, vox_t, reduction="none")
    loss_vox = (loss_vox * w_vox_t).sum() / (w_vox_t.sum() + 1e-6)
    if phase == 1:
        loss = loss_c + 0.03 * loss_vox
        return loss, {"chroma_bce": float(loss_c.detach()), "chg_bce": 0.0,
                      "vox_bce": float(loss_vox.detach())}
    w_chg_w = mask * (1.0 + pos_w_chg * chg_t)
    loss_chg = F.binary_cross_entropy_with_logits(chg_logits, chg_t, reduction="none")
    loss_chg = (loss_chg * w_chg_w).sum() / (w_chg_w.sum() + 1e-6)
    loss = loss_c + w_chg * loss_chg + w_vox * loss_vox
    return loss, {"chroma_bce": float(loss_c.detach()), "chg_bce": float(loss_chg.detach()),
                  "vox_bce": float(loss_vox.detach())}


@torch.no_grad()
def evaluate_model(model: HarmNetTorch, features: np.ndarray, labels: np.ndarray,
                   offsets: np.ndarray, idxs: np.ndarray, batch: int = 256,
                   chg_thr: float = 0.5, chroma_thr: float = 0.5) -> dict[str, float]:
    model.eval()
    tp_c = fp_c = fn_c = 0.0
    tp_chg = fp_chg = fn_chg = 0.0
    tp_v = fp_v = fn_v = 0.0
    all_active = 0
    for start in range(0, len(idxs), batch):
        bidx = idxs[start:start + batch]
        x, y, mask = collate_batch(features, labels, offsets, bidx)
        logits = model(x)
        sig = torch.sigmoid(logits)
        c_pred = (sig[:, :, :12] > chroma_thr).float()
        c_t = y[:, :, :12]
        vm = mask * (y[:, :, 14] > 0.5).float()
        tp_c += float(((c_pred > 0.5) & (c_t > 0.5) & (vm[..., None] > 0.5)).sum())
        fp_c += float(((c_pred > 0.5) & (c_t <= 0.5) & (vm[..., None] > 0.5)).sum())
        fn_c += float(((c_pred <= 0.5) & (c_t > 0.5) & (vm[..., None] > 0.5)).sum())
        chg_pred = (sig[:, :, 12] > chg_thr).float()
        chg_t = y[:, :, 13]
        tp_chg += float(((chg_pred > 0.5) & (chg_t > 0.5) & (mask > 0.5)).sum())
        fp_chg += float(((chg_pred > 0.5) & (chg_t <= 0.5) & (mask > 0.5)).sum())
        fn_chg += float(((chg_pred <= 0.5) & (chg_t > 0.5) & (mask > 0.5)).sum())
        v_pred = (sig[:, :, 13] > 0.5).float()
        v_t = y[:, :, 14]
        tp_v += float(((v_pred > 0.5) & (v_t > 0.5) & (mask > 0.5)).sum())
        fp_v += float(((v_pred > 0.5) & (v_t <= 0.5) & (mask > 0.5)).sum())
        fn_v += float(((v_pred <= 0.5) & (v_t > 0.5) & (mask > 0.5)).sum())
        all_active += int((mask > 0.5).sum())
    f1_c = 2 * tp_c / max(2 * tp_c + fp_c + fn_c, 1e-9)
    f1_chg = 2 * tp_chg / max(2 * tp_chg + fp_chg + fn_chg, 1e-9)
    f1_v = 2 * tp_v / max(2 * tp_v + fp_v + fn_v, 1e-9)
    return {"chroma_f1": f1_c, "chg_f1": f1_chg, "voicing_f1": f1_v,
            "chg_precision": tp_chg / max(tp_chg + fp_chg, 1e-9),
            "chg_recall": tp_chg / max(tp_chg + fn_chg, 1e-9)}


def calibrate_threshold(model: HarmNetTorch, features: np.ndarray, labels: np.ndarray,
                        offsets: np.ndarray, idxs: np.ndarray) -> tuple[float, float, dict[str, float]]:
    # gather p_chg and chroma probabilities on validation and pick best frame F1
    probs, targets, cprobs, ctargets = [], [], [], []
    with torch.no_grad():
        for start in range(0, len(idxs), 256):
            bidx = idxs[start:start + 256]
            x, y, mask = collate_batch(features, labels, offsets, bidx)
            logits = model(x)
            sig = torch.sigmoid(logits).numpy()
            m_np = mask.numpy() > 0.5
            probs.append(sig[:, :, 12][m_np])
            targets.append(y[:, :, 13].numpy()[m_np])
            vm = m_np & (y[:, :, 14].numpy() > 0.5)
            cprobs.append(sig[:, :, :12][vm].reshape(-1))
            ctargets.append(y[:, :, :12].numpy()[vm].reshape(-1))
    p = np.concatenate(probs)
    t = np.concatenate(targets) > 0.5
    best_thr = 0.5
    best_f1 = -1.0
    for thr in np.linspace(0.15, 0.9, 76):
        pred = p > thr
        tp = np.sum(pred & t); fp = np.sum(pred & ~t); fn = np.sum(~pred & t)
        f1 = 2 * tp / max(2 * tp + fp + fn, 1e-9)
        if f1 > best_f1:
            best_f1 = float(f1); best_thr = float(thr)
    cp = np.concatenate(cprobs)
    ct = np.concatenate(ctargets) > 0.5
    best_c_thr = 0.5
    best_c_f1 = -1.0
    for thr in np.linspace(0.15, 0.85, 71):
        pred = cp > thr
        tp = np.sum(pred & ct); fp = np.sum(pred & ~ct); fn = np.sum(~pred & ct)
        f1 = 2 * tp / max(2 * tp + fp + fn, 1e-9)
        if f1 > best_c_f1:
            best_c_f1 = float(f1); best_c_thr = float(thr)
    metrics = evaluate_model(model, features, labels, offsets, idxs,
                             chg_thr=best_thr, chroma_thr=best_c_thr)
    metrics["best_chg_threshold"] = best_thr
    metrics["best_chroma_threshold"] = best_c_thr
    metrics["chroma_f1_at_0p5"] = evaluate_model(model, features, labels, offsets, idxs,
                                                  chg_thr=best_thr, chroma_thr=0.5)["chroma_f1"]
    return best_thr, best_c_thr, metrics


def train(n_train: int, n_val: int, epochs: int, batch_size: int = 256,
          lr: float = 2e-3, seed: int = 3, max_steps: int | None = None) -> dict[str, Any]:
    t0 = time.time()
    data = np.load(DATASET_NPZ)
    features = data["features"]
    labels = data["labels"]
    offsets = data["offsets"]
    n_total = int(data["n_train"]) + int(data["n_val"])
    n_tr = int(data["n_train"])
    n_va = int(data["n_val"])
    train_idx = np.arange(0, n_tr)
    val_idx = np.arange(n_tr, n_tr + n_va)
    print(f"[train] dataset: {n_total} progressions ({n_tr} train / {n_va} val), "
          f"frames train={int(offsets[n_tr])}, val={int(offsets[n_total]-offsets[n_tr])}", flush=True)
    torch.manual_seed(seed)
    np.random.seed(seed)
    model = HarmNetTorch()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"[train] HarmNetTorch params = {n_params}", flush=True)
    assert n_params == P.HARPNET_NUM_PARAMS
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-5)
    total_steps = epochs * math.ceil(n_tr / batch_size)
    if max_steps:
        total_steps = min(total_steps, max_steps)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(total_steps, 1), eta_min=lr * 0.05)
    rng = np.random.Generator(np.random.PCG64(seed))
    best_score = -1.0
    best_flat = None
    best_metrics: dict[str, float] = {}
    history = []
    step = 0
    phase1_steps = int(round(total_steps * 0.35))
    for ep in range(epochs):
        model.train()
        perm = rng.permutation(train_idx)
        run_loss = 0.0
        run_parts = {"chroma_bce": 0.0, "chg_bce": 0.0, "vox_bce": 0.0}
        nb = 0
        for start in range(0, len(perm), batch_size):
            if max_steps and step >= max_steps:
                break
            bidx = perm[start:start + batch_size]
            x, y, mask = collate_crops(features, labels, offsets, bidx, rng, crop_len=64)
            opt.zero_grad(set_to_none=True)
            logits = model(x)
            phase = 1 if step < phase1_steps else 2
            loss, parts = compute_loss(logits, y, mask, phase=phase)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
            sched.step()
            step += 1
            run_loss += float(loss)
            for k in parts:
                run_parts[k] += parts[k]
            nb += 1
        val_metrics = evaluate_model(model, features, labels, offsets, val_idx)
        score = 0.55 * val_metrics["chroma_f1"] + 0.30 * val_metrics["chg_f1"] + 0.15 * val_metrics["voicing_f1"]
        history.append({"epoch": ep + 1, "loss": run_loss / max(nb, 1),
                        **{k: v / max(nb, 1) for k, v in run_parts.items()},
                        **val_metrics, "score": score})
        print(f"[train] ep {ep+1:02d}/{epochs} loss {run_loss/max(nb,1):.4f} "
              f"val chromaF1 {val_metrics['chroma_f1']:.3f} chgF1 {val_metrics['chg_f1']:.3f} "
              f"voxF1 {val_metrics['voicing_f1']:.3f} score {score:.4f} ({time.time()-t0:.1f}s)",
              flush=True)
        if score > best_score:
            best_score = score
            best_flat = model.flat_params().copy()
            best_metrics = dict(val_metrics)
        if max_steps and step >= max_steps:
            break
    assert best_flat is not None
    model.load_flat_params(best_flat)
    best_thr, best_c_thr, cal_metrics = calibrate_threshold(model, features, labels, offsets, val_idx)
    print(f"[train] best val: chromaF1 {cal_metrics['chroma_f1']:.4f} (thr {best_c_thr:.2f}, @0.5 {cal_metrics['chroma_f1_at_0p5']:.4f}) "
          f"chgF1 {cal_metrics['chg_f1']:.4f} (thr {best_thr:.2f}) voxF1 {cal_metrics['voicing_f1']:.4f}", flush=True)
    # Export weights .npz and C++ header
    np.savez(OUT_NPZ, params=best_flat.astype("<f4"), layout=np.array([n for n, _, _ in P.PARAM_LAYOUT]))
    meta = {
        "iteration": "3A",
        "n_progressions": n_total,
        "train_progressions": n_tr,
        "val_progressions": n_va,
        "clean_corpus": "BassVI_Pastabass_Karoryfer + synthetic physical model; Odin II held-out OOD only",
        "val_chroma_f1": round(cal_metrics["chroma_f1"], 4),
        "val_chord_change_f1": round(cal_metrics["chg_f1"], 4),
        "val_voicing_f1": round(cal_metrics["voicing_f1"], 4),
        "chord_change_threshold": round(best_thr, 3),
        "chroma_eval_threshold": round(best_c_thr, 3),
    }
    header = P.encode_weights_header(best_flat, meta)
    OUT_HEADER.parent.mkdir(parents=True, exist_ok=True)
    OUT_HEADER.write_text(header, encoding="utf-8")
    size = OUT_HEADER.stat().st_size
    summary = {
        "num_params": n_params,
        "header_path": str(OUT_HEADER.relative_to(ROOT)),
        "header_bytes": size,
        "header_under_60kb": size < 60 * 1024,
        "npz_path": str(OUT_NPZ.relative_to(ROOT)),
        "n_train": n_tr, "n_val": n_va, "epochs": epochs,
        "elapsed_s": round(time.time() - t0, 2),
        "val_metrics": cal_metrics,
        "val_chord_change_threshold": best_thr,
        "val_chroma_eval_threshold": best_c_thr,
        "history": history,
        "clean_corpus": meta["clean_corpus"],
    }
    TRAIN_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[train] exported {OUT_HEADER} ({size} bytes < 60KB={size < 60*1024}), npz {OUT_NPZ}", flush=True)
    # quick NumPy vs Torch parity check on validation batch
    net = P.HarmNetNumpy(flat=best_flat)
    x, _, _ = collate_batch(features, labels, offsets, val_idx[:16])
    with torch.no_grad():
        torch_logits = model(x).numpy()
    np_logits = net.forward(x.numpy())
    max_diff = float(np.max(np.abs(torch_logits - np_logits)))
    print(f"[train] numpy vs torch parity max_abs_diff = {max_diff:.3e}", flush=True)
    summary["numpy_torch_parity_max_abs_diff"] = max_diff
    TRAIN_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    global DATASET_NPZ, OUT_HEADER, OUT_NPZ, TRAIN_SUMMARY
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--generate-only", action="store_true")
    ap.add_argument("--train-only", action="store_true")
    ap.add_argument("--n-train", type=int, default=45000)
    ap.add_argument("--n-val", type=int, default=5000)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--batch-size", type=int, default=256)
    ap.add_argument("--max-steps", type=int, default=0)
    ap.add_argument("--force-regen", action="store_true")
    args = ap.parse_args()
    if args.quick:
        args.n_train, args.n_val, args.epochs, args.workers = 1500, 300, 120, 5
        args.batch_size = 128
        args.force_regen = True
        DATASET_NPZ = DATA39 / "harmnet_dataset_quick.npz"
        OUT_HEADER = DATA39 / "vespera_harmnet_weights_3a_quick.h"
        OUT_NPZ = DATA39 / "vespera_harmnet_weights_3a_quick.npz"
        TRAIN_SUMMARY = DATA39 / "train_summary_quick.json"
    print(f"torch {torch.__version__}, threads {torch.get_num_threads()}", flush=True)
    if not args.train_only:
        if args.force_regen or not DATASET_NPZ.exists():
            generate_dataset(args.n_train, args.n_val, args.workers, force=True)
        else:
            print(f"[data] reusing existing {DATASET_NPZ}", flush=True)
    if args.generate_only:
        return 0
    summary = train(args.n_train, args.n_val, args.epochs, batch_size=args.batch_size,
                    max_steps=(args.max_steps or None))
    print(json.dumps({k: v for k, v in summary.items() if k != "history"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
