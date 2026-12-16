#!/usr/bin/env python3
"""Local word-level ASR script for FavorCut using faster-whisper."""
import argparse
import json
from pathlib import Path
from faster_whisper import WhisperModel


def fmt_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    parser = argparse.ArgumentParser(description="Transcribe WAV to SRT + word-level JSON.")
    parser.add_argument("audio", type=Path, help="Input audio file (.wav/.m4a/.mp3)")
    parser.add_argument("--out-dir", type=Path, default=None, help="Output directory (defaults to audio parent)")
    parser.add_argument("--model", default="small", help="Whisper model size (tiny/base/small/medium/large-v3)")
    parser.add_argument("--language", default="zh", help="Language code")
    parser.add_argument("--prompt", default="", help="Optional hotwords / context prompt")
    args = parser.parse_args()

    out_dir = args.out_dir or args.audio.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        str(args.audio),
        language=args.language,
        word_timestamps=True,
        vad_filter=True,
        initial_prompt=args.prompt or None,
    )

    srt_lines = []
    json_segments = []
    for idx, seg in enumerate(segments, 1):
        text = seg.text.strip()
        srt_lines.append(f"{idx}\n{fmt_srt_time(seg.start)} --> {fmt_srt_time(seg.end)}\n{text}\n")
        words = [
            {"word": w.word, "start": round(w.start, 3), "end": round(w.end, 3), "prob": round(w.probability, 3)}
            for w in (seg.words or [])
        ]
        json_segments.append({
            "id": idx,
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": text,
            "words": words,
        })

    srt_path = out_dir / "subtitles.srt"
    json_path = out_dir / "words.json"
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    json_path.write_text(
        json.dumps({"language": info.language, "duration": round(info.duration, 3), "segments": json_segments}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved: {srt_path} and {json_path} ({len(json_segments)} segments)")


if __name__ == "__main__":
    main()
