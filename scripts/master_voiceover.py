#!/usr/bin/env python3
"""Studio-clean voiceover mastering chain for TTS + Resemble Enhance outputs.

Applies a balanced, fatigue-free mastering chain (headroom, declick, gentle FFT
denoise, band-limiting, optional tempo adjustment, dynamic de-esser, restrained
EQ, soft compression, 2-pass linear loudnorm) plus automatic removal of isolated
pure-hiss TTS tail artifacts (short ch/sh bursts surrounded by silence).

Usage:
    python3 scripts/master_voiceover.py input.wav output.wav
    python3 scripts/master_voiceover.py in_dir/ out_dir/ --atempo 1.04 --lufs -14.8
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import wave

try:
    import numpy as np
except ImportError:  # Optional: mastering still works without isolated hiss-tail FFT pass
    np = None


def build_filter_chain(atempo: float) -> str:
    """Balanced studio-clean vocal chain (no harsh 3k/9k boost, natural dynamics)."""
    parts = [
        "volume=-1.5dB",
        "adeclick=w=25:o=75:t=2",
        "afftdn=nr=7:nf=-44:tn=1",
        "highpass=f=80:p=2",
        "lowpass=f=13500:p=2",
    ]
    if abs(atempo - 1.0) > 1e-4:
        parts.append(f"atempo={atempo:.3f}")
    parts.extend([
        "deesser=i=0.38:m=0.45:f=0.55:s=o",
        "equalizer=f=150:t=q:w=1.1:g=0.9",
        "equalizer=f=340:t=q:w=1.5:g=-1.8",
        "equalizer=f=2600:t=q:w=1.5:g=0.5",
        "equalizer=f=5700:t=q:w=1.5:g=-1.8",
        "acompressor=threshold=-16dB:ratio=1.5:attack=20:release=160:knee=6:makeup=1",
    ])
    return ",".join(parts)


def remove_isolated_hiss_artifacts(wav_path: str, fade_ms: float = 15.0) -> list:
    """Detect and cosine-mute isolated pure-high-freq TTS tail artifacts (ch/sh bursts).

    Only mutes short bursts (>=40ms) where high-band (2.5-12kHz) dominates low-band
    (0.1-1.5kHz) by >20 dB, peak RMS > -30 dB, preceded by a dip (<-38 dB) and
    followed by silence (<-45 dB), avoiding false positives on normal Chinese sibilants.
    """
    if np is None:
        print("Note: numpy not installed; skipping FFT isolated hiss-tail cleanup.", file=sys.stderr)
        return []
    with wave.open(wav_path, "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        if ch != 1 or sw != 2:
            return []
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)

    x = raw.astype(np.float64) / 32768.0
    step = max(1, int(0.01 * sr))  # 10ms frames
    n_f = len(x) // step
    if n_f < 20:
        return []

    win = np.hanning(step)
    freqs = np.fft.rfftfreq(step, 1.0 / sr)
    m_lo = (freqs >= 100) & (freqs <= 1500)
    m_hi = (freqs >= 2500) & (freqs <= 12000)

    rms_arr = np.empty(n_f, dtype=np.float64)
    hilo_arr = np.empty(n_f, dtype=np.float64)
    for i in range(n_f):
        c = x[i * step : (i + 1) * step]
        rms_arr[i] = 20.0 * np.log10(np.sqrt(np.mean(c * c)) + 1e-12)
        sp = np.abs(np.fft.rfft(c * win)) ** 2
        lo = 10.0 * np.log10(np.sum(sp[m_lo]) + 1e-18)
        hi = 10.0 * np.log10(np.sum(sp[m_hi]) + 1e-18)
        hilo_arr[i] = hi - lo

    in_b = False
    bs = 0
    removed = []
    y = raw.astype(np.float64)
    fade_n = int((fade_ms / 1000.0) * sr)

    for i in range(n_f):
        is_hi = (rms_arr[i] > -42.0) and (hilo_arr[i] > 10.0)
        if is_hi and not in_b:
            in_b = True
            bs = i
        elif not is_hi and in_b:
            in_b = False
            be = i
            dur = (be - bs) * 0.01
            if (
                dur >= 0.04
                and np.max(hilo_arr[bs:be]) > 20.0
                and np.max(rms_arr[bs:be]) > -30.0
            ):
                after_sil = (
                    float(np.mean(rms_arr[be + 1 : min(n_f, be + 7)])) < -45.0
                    if be + 1 < n_f
                    else True
                )
                before_dip = (
                    float(np.min(rms_arr[max(0, bs - 5) : bs])) < -38.0
                    if bs > 0
                    else True
                )
                if after_sil and before_dip:
                    t0 = max(0.0, bs * 0.01 - 0.03)
                    t1 = min(len(y) / sr, be * 0.01 + 0.025)
                    i0, i1 = int(t0 * sr), int(t1 * sr)
                    if i1 > i0 + 4:
                        env = np.zeros(i1 - i0, dtype=np.float64)
                        fn = min(fade_n, (i1 - i0) // 2)
                        env[:fn] = 0.5 * (1.0 + np.cos(np.linspace(0, np.pi, fn)))
                        env[-fn:] = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, fn)))
                        y[i0:i1] *= env
                        removed.append((round(t0, 2), round(t1, 2)))

    if removed:
        out_i16 = np.clip(np.round(y), -32768, 32767).astype(np.int16)
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(ch)
            wf.setsampwidth(sw)
            wf.setframerate(sr)
            wf.writeframes(out_i16.tobytes())
    return removed


def measure_loudnorm(wav_path: str, prefix_filter: str = "", target_i: float = -14.8, target_tp: float = -1.5) -> dict:
    ln = f"loudnorm=I={target_i}:TP={target_tp}:LRA=7:print_format=json"
    af = f"{prefix_filter},{ln}" if prefix_filter else ln
    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", wav_path, "-af", af, "-f", "null", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    m = re.search(r"(\{[\s\S]*?\"input_i\"[\s\S]*?\})", proc.stderr)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm JSON for {wav_path}")
    return json.loads(m.group(1))


def master_one(
    src: str,
    dst: str,
    atempo: float = 1.0,
    target_i: float = -14.8,
    target_tp: float = -1.5,
    sr: int = 44100,
    deartifact: bool = True,
) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    flt = build_filter_chain(atempo)
    stats = measure_loudnorm(src, prefix_filter=flt, target_i=target_i, target_tp=target_tp)
    ln2 = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA=7:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}"
    )
    with tempfile.NamedTemporaryFile(suffix=".wav", dir=os.path.dirname(os.path.abspath(dst)), delete=False) as tf:
        tmp_path = tf.name
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", src,
                "-af", f"{flt},{ln2}",
                "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le",
                tmp_path,
            ],
            check=True,
        )
        removed = remove_isolated_hiss_artifacts(tmp_path) if deartifact else []
        os.replace(tmp_path, dst)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    st_out = measure_loudnorm(dst, target_i=target_i, target_tp=target_tp)
    with wave.open(dst, "rb") as wf:
        dur = wf.getnframes() / float(wf.getframerate())
    note = f"  cleaned_hiss={removed}" if removed else ""
    print(
        f"Mastered {os.path.basename(dst)}: dur={dur:.2f}s  "
        f"LUFS={st_out['input_i']}  TP={st_out['input_tp']}  LRA={st_out['input_lra']}{note}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Studio-clean voiceover mastering for FavorCut.")
    parser.add_argument("input", help="Input WAV file or directory containing WAV files")
    parser.add_argument("output", help="Output WAV file or directory")
    parser.add_argument("--atempo", type=float, default=1.0, help="Tempo factor (e.g. 1.04; default: 1.0)")
    parser.add_argument("--lufs", type=float, default=-14.8, help="Target integrated loudness (default: -14.8)")
    parser.add_argument("--tp", type=float, default=-1.5, help="Target true peak dBTP (default: -1.5)")
    parser.add_argument("--sr", type=int, default=44100, help="Output sample rate (default: 44100)")
    parser.add_argument("--no-deartifact", action="store_true", help="Disable automatic isolated hiss-tail muting")
    args = parser.parse_args()

    if os.path.isdir(args.input):
        wavs = sorted(glob.glob(os.path.join(args.input, "*.wav")))
        if not wavs:
            print(f"No .wav files found in {args.input}", file=sys.stderr)
            sys.exit(1)
        os.makedirs(args.output, exist_ok=True)
        for src in wavs:
            dst = os.path.join(args.output, os.path.basename(src))
            master_one(src, dst, args.atempo, args.lufs, args.tp, args.sr, not args.no_deartifact)
    else:
        master_one(args.input, args.output, args.atempo, args.lufs, args.tp, args.sr, not args.no_deartifact)


if __name__ == "__main__":
    main()
