#!/usr/bin/env python3
"""Automated QA gate for FavorCut rendered videos (zero third-party Python deps).

Checks:
  1. Video/audio stream metadata (resolution, aspect ratio, fps, duration).
  2. Frame-0 black-frame / luminance sanity check via FFmpeg signalstats.
  3. Audio loudness (integrated LUFS & true peak dBTP) via FFmpeg ebur128.
  4. Contact sheet (.qa.png) with exact 16:9 or 9:16 safe-zone overlays drawn by FFmpeg.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


def probe_video(video_path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(proc.stdout)
    v_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v_stream:
        raise RuntimeError(f"No video stream found in {video_path}")

    width = int(v_stream["width"])
    height = int(v_stream["height"])
    fr = v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "30/1"
    num, den = (fr.split("/") + ["1"])[:2]
    fps = round(float(num) / max(1.0, float(den)), 3)
    duration = float(v_stream.get("duration") or data.get("format", {}).get("duration") or 0.0)
    aspect = "9:16" if height > width else "16:9"
    return {
        "width": width,
        "height": height,
        "aspect": aspect,
        "fps": fps,
        "duration": round(duration, 3),
        "videoCodec": v_stream.get("codec_name"),
        "hasAudio": a_stream is not None,
        "audioCodec": a_stream.get("codec_name") if a_stream else None,
    }


def check_frame0_luma(video_path: Path) -> dict:
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-i",
        str(video_path),
        "-vf",
        "select=eq(n\\,0),signalstats,metadata=print:file=-",
        "-frames:v",
        "1",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout + "\n" + proc.stderr
    yavg = re.search(r"lavfi\.signalstats\.YAVG=([0-9.]+)", out)
    uavg = re.search(r"lavfi\.signalstats\.UAVG=([0-9.]+)", out)
    vavg = re.search(r"lavfi\.signalstats\.VAVG=([0-9.]+)", out)
    y = round(float(yavg.group(1)), 2) if yavg else None
    u = round(float(uavg.group(1)), 2) if uavg else None
    v = round(float(vavg.group(1)), 2) if vavg else None
    is_black = y is not None and y < 18.0
    return {"yavg": y, "uavg": u, "vavg": v, "isBlack": is_black}


def measure_audio(video_path: Path) -> dict:
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-i",
        str(video_path),
        "-vn",
        "-af",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    lufs_hits = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", proc.stderr)
    tp_hits = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", proc.stderr)
    lufs = float(lufs_hits[-1]) if lufs_hits else None
    tp = float(tp_hits[-1]) if tp_hits else None
    return {"integratedLufs": lufs, "truePeakDbtp": tp}


def build_safe_zone_filter(width: int, height: int, anchor_bar: bool = False, show_pip: bool = False) -> str:
    """Return FFmpeg drawbox chain matching FavorCut 16:9 and 9:16 VERTICAL_SAFE_ZONE."""
    boxes: list[str] = []
    if height > width:
        sx = width / 1080.0
        sy = height / 1920.0
        top_h = round(230 * sy)
        left_w = round(60 * sx)
        right_w = round(170 * sx)
        right_x = width - right_w
        split_y = round(840 * sy)
        bot_h = round((560 if anchor_bar else 460) * sy)
        bot_y = height - bot_h
        lower_h = max(1, bot_y - split_y)
        # Red translucent forbidden regions (Douyin/TikTok/Shorts L-shaped safe zone)
        boxes.extend([
            f"drawbox=x=0:y=0:w={width}:h={top_h}:color=red@0.20:t=fill",
            f"drawbox=x=0:y={top_h}:w={width}:h=3:color=red@0.85:t=fill",
            f"drawbox=x=0:y={top_h}:w={left_w}:h={bot_y - top_h}:color=red@0.12:t=fill",
            f"drawbox=x={left_w}:y={top_h}:w=3:h={bot_y - top_h}:color=red@0.75:t=fill",
            f"drawbox=x={right_x}:y={split_y}:w={right_w}:h={lower_h}:color=red@0.20:t=fill",
            f"drawbox=x={right_x}:y={split_y}:w=3:h={lower_h}:color=red@0.85:t=fill",
            f"drawbox=x={right_x}:y={split_y}:w={right_w}:h=3:color=red@0.85:t=fill",
            f"drawbox=x=0:y={bot_y}:w={width}:h={bot_h}:color=red@0.22:t=fill",
            f"drawbox=x=0:y={bot_y}:w={width}:h=3:color=red@0.85:t=fill",
        ])
        if show_pip:
            px = round((1080 - 60 - 196) * sx)
            py = round(250 * sy)
            pw = round(196 * sx)
            boxes.append(f"drawbox=x={px}:y={py}:w={pw}:h={pw}:color=0x2563EB@0.85:t=4")
    else:
        sx = width / 1920.0
        sy = height / 1080.0
        # 16:9 safe margins + bottom subtitle band + optional bottom-right PiP slot
        mx, my = round(84 * sx), round(116 * sy)
        sub_y = round(924 * sy)
        boxes.extend([
            f"drawbox=x={mx}:y={my}:w={width - 2 * mx}:h={sub_y - my}:color=0x2563EB@0.65:t=3",
            f"drawbox=x={round(140 * sx)}:y={sub_y}:w={width - round(280 * sx)}:h={round(124 * sy)}:color=0x2563EB@0.14:t=fill",
        ])
        if show_pip:
            px, py = round(1664 * sx), round(824 * sy)
            pw, ph = round(196 * sx), round(196 * sy)
            boxes.append(f"drawbox=x={px}:y={py}:w={pw}:h={ph}:color=red@0.22:t=fill")
            boxes.append(f"drawbox=x={px}:y={py}:w={pw}:h={ph}:color=red@0.85:t=4")
    return ",".join(boxes)


def generate_contact_sheet(
    video_path: Path,
    sheet_path: Path,
    meta: dict,
    samples: int = 6,
    anchor_bar: bool = False,
    show_pip: bool = False,
) -> Path:
    duration = max(0.5, float(meta["duration"]))
    is_vertical = meta["aspect"] == "9:16"
    tile = f"{samples}x1" if is_vertical else "3x2"
    scale_w = 270 if is_vertical else 640
    # Sample evenly spaced frames across the full clip
    fps_rate = max(0.05, samples / duration)
    safe_boxes = build_safe_zone_filter(meta["width"], meta["height"], anchor_bar=anchor_bar, show_pip=show_pip)
    vf = f"fps={fps_rate:.6f},{safe_boxes},scale={scale_w}:-2,tile={tile}:padding=12:margin=12:color=#111114"
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(video_path),
            "-vf",
            vf,
            "-frames:v",
            "1",
            str(sheet_path),
        ],
        check=True,
    )
    return sheet_path


def run_qa(
    video_path: Path,
    sheet_path: Path | None = None,
    anchor_bar: bool = False,
    show_pip: bool = False,
    allow_black_first: bool = False,
    skip_sheet: bool = False,
) -> dict:
    meta = probe_video(video_path)
    frame0 = check_frame0_luma(video_path)
    audio = measure_audio(video_path) if meta["hasAudio"] else {"integratedLufs": None, "truePeakDbtp": None}

    errors: list[str] = []
    warnings: list[str] = []
    if meta["duration"] <= 0:
        errors.append("Video duration is 0s")
    if frame0["isBlack"] and not allow_black_first:
        errors.append(f"Frame 0 appears black (YAVG={frame0['yavg']})")
    if not meta["hasAudio"]:
        warnings.append("No audio stream detected")
    else:
        tp = audio["truePeakDbtp"]
        lufs = audio["integratedLufs"]
        if tp is not None and tp > -0.5:
            errors.append(f"Audio true peak clips/exceeds -0.5 dBTP ({tp} dBTP)")
        elif tp is not None and tp > -1.0:
            warnings.append(f"Audio true peak above -1.0 dBTP ({tp} dBTP)")
        if lufs is not None and lufs < -28.0:
            warnings.append(f"Integrated loudness is very quiet ({lufs} LUFS)")

    sheet_out: str | None = None
    if not skip_sheet:
        target = sheet_path or video_path.with_suffix(".qa.png")
        generate_contact_sheet(video_path, target, meta, anchor_bar=anchor_bar, show_pip=show_pip)
        sheet_out = str(target)

    return {
        "video": str(video_path),
        "passed": len(errors) == 0,
        "meta": meta,
        "frame0": frame0,
        "audio": audio,
        "contactSheet": sheet_out,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, help="Rendered MP4 file to check")
    parser.add_argument("--sheet", type=Path, default=None, help="Output path for safe-zone contact sheet PNG")
    parser.add_argument("--anchor-bar", action="store_true", help="Use 560px bottom safe zone for 9:16 shopping/anchor bar")
    parser.add_argument("--pip", action="store_true", help="Highlight PiP overlay zone on contact sheet")
    parser.add_argument("--allow-black-first", action="store_true", help="Do not fail if frame 0 is intentionally black")
    parser.add_argument("--no-sheet", action="store_true", help="Skip generating contact sheet image")
    parser.add_argument("--json", action="store_true", help="Print JSON only")
    args = parser.parse_args()

    report = run_qa(
        video_path=args.video,
        sheet_path=args.sheet,
        anchor_bar=args.anchor_bar,
        show_pip=args.pip,
        allow_black_first=args.allow_black_first,
        skip_sheet=args.no_sheet,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if report["passed"] else "FAIL"
        m = report["meta"]
        a = report["audio"]
        print(
            f"[{status}] {args.video.name} | {m['width']}x{m['height']} ({m['aspect']}) @ {m['fps']}fps "
            f"| dur={m['duration']}s | frame0 YAVG={report['frame0']['yavg']} "
            f"| LUFS={a['integratedLufs']} TP={a['truePeakDbtp']}"
        )
        if report["contactSheet"]:
            print(f"  QA sheet: {report['contactSheet']}")
        for w in report["warnings"]:
            print(f"  WARN: {w}")
        for e in report["errors"]:
            print(f"  ERR:  {e}")
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
