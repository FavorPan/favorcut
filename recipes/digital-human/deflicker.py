#!/usr/bin/env python3
"""Trim Wan 2.2 S2V dirty first 7 frames (f0..f6) and seamlessly reverse-pad f14..f8.

Preserves exact frame count and 30fps CFR timing before LatentSync 1.6 refinement.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess


def deflicker_file(src: Path, dst: Path, fps: int = 30, crf: int = 15) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    fc = (
        "[0:v]split=2[a][b];"
        "[a]trim=start_frame=8:end_frame=15,setpts=PTS-STARTPTS,reverse[head];"
        "[b]trim=start_frame=7,setpts=PTS-STARTPTS[body];"
        f"[head][body]concat=n=2:v=1:a=0,fps={fps}[vout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(src),
            "-filter_complex", fc,
            "-map", "[vout]",
            "-c:v", "libx264", "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-an", str(dst),
        ],
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="src", type=Path, required=True, help="Input MP4 file or directory")
    parser.add_argument("--out", dest="dst", type=Path, required=True, help="Output MP4 file or directory")
    parser.add_argument("--pattern", default="*.mp4", help="Glob pattern when --in is a directory")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--crf", type=int, default=15)
    args = parser.parse_args()

    if args.src.is_file():
        out_file = args.dst / args.src.name if args.dst.is_dir() else args.dst
        deflicker_file(args.src, out_file, fps=args.fps, crf=args.crf)
        print(f"Deflickered {args.src.name} -> {out_file}")
        return

    files = sorted(args.src.glob(args.pattern))
    if not files:
        raise FileNotFoundError(f"No files matching {args.pattern} in {args.src}")
    args.dst.mkdir(parents=True, exist_ok=True)
    for f in files:
        out_file = args.dst / f.name
        deflicker_file(f, out_file, fps=args.fps, crf=args.crf)
        print(f"Deflickered {f.name} -> {out_file}")


if __name__ == "__main__":
    main()
