#!/usr/bin/env python3
"""Build timing.json and subtitles.srt from script.json + segment WAV audio.

Alignment strategy (automatic fallback):
  1. Precomputed word-level timestamps (<Sxx>.words.json) or local faster-whisper ASR
     aligned to script display_lines via sequence matching (frame-accurate cues).
  2. FFmpeg silencedetect speech-span extraction + character-weight distribution when
     faster-whisper is not installed or --align silence is requested.
  3. Script-declared durationSeconds when audio files are not yet generated.
"""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import wave


PUNCT_RE = re.compile(r"[\s，。！？、；：“”「」『』（）()《》【】\[\]·—\-_,.!?#@:;'\"]+")


def normalize_for_align(text: str) -> str:
    return PUNCT_RE.sub("", text).lower()


def get_wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def detect_speech_spans(wav_path: Path, duration: float, noise_db: float = -35.0, min_silence: float = 0.14):
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-i",
        str(wav_path),
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    silences: list[tuple[float, float]] = []
    cur_start: float | None = None
    for line in proc.stderr.splitlines():
        m1 = re.search(r"silence_start:\s*([0-9.]+)", line)
        m2 = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m1:
            cur_start = float(m1.group(1))
        elif m2:
            silences.append((cur_start if cur_start is not None else 0.0, float(m2.group(1))))
            cur_start = None
    if cur_start is not None:
        silences.append((cur_start, duration))

    spans: list[tuple[float, float]] = []
    pos = 0.0
    for s_start, s_end in silences:
        if s_start - pos > 0.05:
            spans.append((pos, s_start))
        pos = max(pos, s_end)
    if duration - pos > 0.05:
        spans.append((pos, duration))
    return spans or [(0.0, duration)], silences


def char_weight(line: str) -> float:
    return max(1.0, float(len(normalize_for_align(line))))


def align_lines_by_spans(lines: list[str], spans: list[tuple[float, float]], seg_dur: float) -> list[dict]:
    if not lines:
        return []
    speech_start = spans[0][0]
    speech_end = spans[-1][1]
    total_speech = sum(b - a for a, b in spans)
    if total_speech <= 0.1:
        speech_start, speech_end = 0.0, seg_dur
        spans = [(0.0, seg_dur)]
        total_speech = seg_dur

    def offset_to_time(offset: float) -> float:
        acc = 0.0
        for a, b in spans:
            span_len = b - a
            if acc + span_len >= offset - 1e-6:
                return a + max(0.0, offset - acc)
            acc += span_len
        return speech_end

    weights = [char_weight(ln) for ln in lines]
    total_w = sum(weights)
    cues: list[dict] = []
    acc_w = 0.0
    for idx, (ln, w) in enumerate(zip(lines, weights)):
        t0 = offset_to_time(total_speech * (acc_w / total_w))
        acc_w += w
        t1 = offset_to_time(total_speech * (acc_w / total_w))
        if idx == 0:
            t0 = max(0.0, min(t0, speech_start))
        if idx == len(lines) - 1:
            t1 = min(seg_dur, max(t1, speech_end))
        cues.append({
            "index": idx,
            "start": round(t0, 3),
            "end": round(max(t0 + 0.25, t1), 3),
            "text": ln,
        })
    return _normalize_monotonic(cues, seg_dur)


def align_lines_to_words(lines: list[str], words: list[dict], seg_dur: float) -> list[dict] | None:
    """Align display_lines onto ASR word timestamps via character-level sequence matching."""
    if not lines or not words:
        return None

    asr_chars: list[tuple[str, float, float]] = []
    for w in words:
        token = normalize_for_align(str(w.get("word", "")))
        if not token:
            continue
        w0 = max(0.0, float(w["start"]))
        w1 = min(seg_dur, max(w0 + 0.02, float(w["end"])))
        step = (w1 - w0) / len(token)
        for ci, ch in enumerate(token):
            asr_chars.append((ch, w0 + ci * step, w0 + (ci + 1) * step))

    if len(asr_chars) < 2:
        return None

    line_spans: list[tuple[int, int]] = []
    ref_chars: list[str] = []
    for ln in lines:
        norm = normalize_for_align(ln)
        start_idx = len(ref_chars)
        ref_chars.extend(norm)
        end_idx = len(ref_chars)
        line_spans.append((start_idx, end_idx))

    if not ref_chars:
        return None

    asr_str = "".join(c for c, _, _ in asr_chars)
    ref_str = "".join(ref_chars)
    matcher = SequenceMatcher(None, ref_str, asr_str, autojunk=False)
    mapped: list[tuple[float, float] | None] = [None] * len(ref_chars)
    matched_count = 0
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            _, t0, t1 = asr_chars[block.b + k]
            mapped[block.a + k] = (t0, t1)
            matched_count += 1

    # Require reasonable overlap so wildly mismatched ASR doesn't scramble subtitles
    if matched_count / max(1, len(ref_chars)) < 0.35:
        return None

    # Interpolate timestamps for unmatched ref chars from nearest matched anchors
    anchors = [(i, mapped[i][0], mapped[i][1]) for i in range(len(ref_chars)) if mapped[i] is not None]
    char_times: list[tuple[float, float]] = []
    a_ptr = 0
    for i in range(len(ref_chars)):
        if mapped[i] is not None:
            char_times.append(mapped[i])
            while a_ptr + 1 < len(anchors) and anchors[a_ptr + 1][0] <= i:
                a_ptr += 1
            continue
        prev_a = anchors[a_ptr] if anchors[a_ptr][0] < i else None
        next_a = next((a for a in anchors[a_ptr:] if a[0] > i), None)
        if prev_a and next_a:
            frac = (i - prev_a[0]) / max(1, next_a[0] - prev_a[0])
            t = prev_a[2] + (next_a[1] - prev_a[2]) * frac
            char_times.append((t, t))
        elif prev_a:
            rem = max(1, len(ref_chars) - prev_a[0])
            frac = (i - prev_a[0]) / rem
            t = prev_a[2] + (seg_dur - prev_a[2]) * frac
            char_times.append((t, t))
        elif next_a:
            frac = i / max(1, next_a[0])
            t = next_a[1] * frac
            char_times.append((t, t))
        else:
            t = seg_dur * (i / max(1, len(ref_chars)))
            char_times.append((t, t))

    cues: list[dict] = []
    for idx, (ln, (s_idx, e_idx)) in enumerate(zip(lines, line_spans)):
        if e_idx > s_idx:
            t0 = char_times[s_idx][0]
            t1 = char_times[e_idx - 1][1]
        else:
            t0 = cues[-1]["end"] if cues else 0.0
            t1 = min(seg_dur, t0 + 0.4)
        cues.append({
            "index": idx,
            "start": round(max(0.0, t0), 3),
            "end": round(min(seg_dur, max(t0 + 0.25, t1)), 3),
            "text": ln,
        })
    return _normalize_monotonic(cues, seg_dur)


def _normalize_monotonic(cues: list[dict], seg_dur: float) -> list[dict]:
    for i in range(1, len(cues)):
        if cues[i]["start"] < cues[i - 1]["end"]:
            mid = round((cues[i]["start"] + cues[i - 1]["end"]) / 2.0, 3)
            cues[i - 1]["end"] = max(cues[i - 1]["start"] + 0.1, mid)
            cues[i]["start"] = cues[i - 1]["end"]
            if cues[i]["end"] <= cues[i]["start"]:
                cues[i]["end"] = round(min(seg_dur, cues[i]["start"] + 0.25), 3)
    if cues:
        cues[-1]["end"] = round(min(seg_dur, max(cues[-1]["end"], cues[-1]["start"] + 0.1)), 3)
    return cues


def load_words_json(wav_path: Path) -> list[dict] | None:
    candidates = [wav_path.with_suffix(".words.json"), wav_path.parent / f"{wav_path.stem}.words.json"]
    for p in candidates:
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
            words: list[dict] = []
            for seg in data.get("segments", []):
                words.extend(seg.get("words", []))
            return words
    return None


def transcribe_words(wav_path: Path, model_size: str, language: str, prompt: str, cache: dict) -> list[dict] | None:
    if "model" not in cache:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            cache["model"] = None
            return None
        cache["model"] = WhisperModel(model_size, device="cpu", compute_type="int8")
    model = cache["model"]
    if model is None:
        return None
    segments, _ = model.transcribe(
        str(wav_path),
        language=language,
        word_timestamps=True,
        vad_filter=True,
        initial_prompt=prompt or None,
    )
    words: list[dict] = []
    for seg in segments:
        for w in seg.words or []:
            words.append({"word": w.word, "start": round(w.start, 3), "end": round(w.end, 3)})
    return words


def fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    hh, ms = divmod(ms, 3600000)
    mm, ms = divmod(ms, 60000)
    ss, ms = divmod(ms, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def build_timing(
    script_path: Path,
    audio_dir: Path | None,
    out_timing: Path,
    out_srt: Path | None = None,
    public_audio_dir: Path | None = None,
    align_mode: str = "auto",
    model_size: str = "small",
    language: str = "zh",
) -> dict:
    script = json.loads(script_path.read_text(encoding="utf-8"))
    fps = int(script.get("fps", 30))
    gap = float(script.get("gapSeconds", 0.24))
    tail_pad = float(script.get("tailSeconds", 0.6))
    aspect = str(script.get("aspect", "16:9"))
    width = int(script.get("width", 1080 if aspect == "9:16" else 1920))
    height = int(script.get("height", 1920 if aspect == "9:16" else 1080))

    if public_audio_dir:
        public_audio_dir.mkdir(parents=True, exist_ok=True)

    whisper_cache: dict = {}
    raw_segments: list[dict] = []
    scenes: list[dict] = []
    subtitles: list[dict] = []
    srt_lines: list[str] = []
    srt_idx = 1
    cursor = 0.0

    segments = script.get("segments", [])
    for idx, seg in enumerate(segments):
        sid = seg["id"]
        lines = list(seg.get("display_lines", []))
        wav_path = audio_dir / f"{sid}.wav" if audio_dir else None
        has_audio = bool(wav_path and wav_path.is_file())
        used_mode = "declared"

        if has_audio and wav_path is not None:
            if public_audio_dir:
                dst_wav = public_audio_dir / f"{sid}.wav"
                if wav_path.resolve() != dst_wav.resolve():
                    shutil.copy2(wav_path, dst_wav)
            dur = get_wav_duration(wav_path)
            local_cues: list[dict] | None = None

            if align_mode in ("auto", "whisper"):
                words = load_words_json(wav_path)
                if words:
                    local_cues = align_lines_to_words(lines, words, dur)
                    if local_cues is not None:
                        used_mode = "words-json"
                if local_cues is None:
                    prompt = "".join(lines)[:200]
                    words = transcribe_words(wav_path, model_size, language, prompt, whisper_cache)
                    if words:
                        local_cues = align_lines_to_words(lines, words, dur)
                        if local_cues is not None:
                            used_mode = "whisper"
                    elif align_mode == "whisper":
                        raise RuntimeError("faster-whisper is not installed; install it or use --align auto/silence")

            if local_cues is None:
                spans, _ = detect_speech_spans(wav_path, dur)
                local_cues = align_lines_by_spans(lines, spans, dur)
                used_mode = "silence"

            audio_rel = f"audio/{sid}.wav"
        else:
            dur = float(seg.get("durationSeconds", max(2.0, len(lines) * 1.8)))
            local_cues = align_lines_by_spans(lines, [(0.0, dur)], dur)
            audio_rel = ""

        seg_start = round(cursor, 3)
        pad = tail_pad if idx == len(segments) - 1 else gap

        if audio_rel:
            raw_segments.append({
                "id": sid,
                "start": seg_start,
                "duration": round(dur, 4),
                "audioFile": audio_rel,
            })

        scenes.append({
            "id": sid,
            "title": seg.get("title", sid),
            "pipMode": seg.get("pip_mode", seg.get("avatar_mode", "none")),
            "alignMode": used_mode,
            "start": seg_start,
            "duration": round(dur + pad, 4),
            "speechDuration": round(dur, 4),
            "cues": [c["start"] for c in local_cues],
            "lines": local_cues,
        })

        for c in local_cues:
            g0 = round(seg_start + c["start"], 3)
            g1 = round(seg_start + c["end"], 3)
            subtitles.append({"startSeconds": g0, "endSeconds": g1, "text": c["text"]})
            srt_lines.append(f"{srt_idx}\n{fmt_srt_time(g0)} --> {fmt_srt_time(g1)}\n{c['text']}\n")
            srt_idx += 1

        cursor += dur + pad

    total_sec = round(cursor, 3)
    total_frames = max(1, int(round(total_sec * fps)))
    payload = {
        "episode": script.get("episode", script_path.parent.name),
        "fps": fps,
        "width": width,
        "height": height,
        "totalSeconds": total_sec,
        "totalFrames": total_frames,
        "rawSegments": raw_segments,
        "scenes": scenes,
        "subtitles": subtitles,
    }

    out_timing.parent.mkdir(parents=True, exist_ok=True)
    out_timing.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if out_srt:
        out_srt.parent.mkdir(parents=True, exist_ok=True)
        out_srt.write_text("\n".join(srt_lines), encoding="utf-8")

    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", type=Path, required=True, help="Path to script.json")
    parser.add_argument("--audio-dir", type=Path, default=None, help="Directory with <Sxx>.wav files")
    parser.add_argument("--out", type=Path, required=True, help="Output timing.json path")
    parser.add_argument("--srt", type=Path, default=None, help="Optional output subtitles.srt path")
    parser.add_argument("--public-audio-dir", type=Path, default=None, help="Optional remotion public/audio dir to copy WAVs")
    parser.add_argument("--align", choices=["auto", "whisper", "silence"], default="auto", help="Alignment engine")
    parser.add_argument("--model", default="small", help="faster-whisper model size")
    parser.add_argument("--language", default="zh", help="ASR language code")
    args = parser.parse_args()

    payload = build_timing(
        script_path=args.script,
        audio_dir=args.audio_dir,
        out_timing=args.out,
        out_srt=args.srt,
        public_audio_dir=args.public_audio_dir,
        align_mode=args.align,
        model_size=args.model,
        language=args.language,
    )
    modes = sorted({s["alignMode"] for s in payload["scenes"]})
    print(
        f"Built {args.out}: {payload['totalSeconds']:.2f}s / {payload['totalFrames']} frames, "
        f"{len(payload['subtitles'])} cues, align={','.join(modes)}"
    )


if __name__ == "__main__":
    main()
