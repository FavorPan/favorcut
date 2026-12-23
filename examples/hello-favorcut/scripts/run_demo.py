#!/usr/bin/env python3
"""Zero-API, zero-GPU dual-aspect Hello World runner for FavorCut.

Generates synthetic demo WAV cues with FFmpeg, builds timing.json + subtitles.srt,
renders both 16:9 (1920x1080) and 9:16 (1080x1920) MP4s, and runs qa_episode.py.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

DEMO_DIR = Path(__file__).resolve().parents[1]
ROOT = DEMO_DIR.parents[1]


def ensure_fonts() -> None:
    pub_fonts = DEMO_DIR / "public/fonts"
    pub_fonts.mkdir(parents=True, exist_ok=True)
    src_fonts = ROOT / "library/fonts"
    for f in src_fonts.iterdir():
        if f.suffix.lower() in {".ttf", ".otf", ".woff2"}:
            dst = pub_fonts / f.name
            if not dst.exists():
                shutil.copy2(f, dst)


def synth_demo_audio(script: dict) -> Path:
    audio_dir = DEMO_DIR / "out/demo_audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    freqs = [330, 392, 440, 523]
    for idx, seg in enumerate(script["segments"]):
        sid = seg["id"]
        dur = float(seg.get("durationSeconds", 3.6))
        wav = audio_dir / f"{sid}.wav"
        freq = freqs[idx % len(freqs)]
        # Gentle pleasant tone envelope so the output has real non-silent audio (~ -18 LUFS)
        af = f"volume=+2dB,afade=t=in:st=0:d=0.18,afade=t=out:st={max(0.1, dur - 0.25):.2f}:d=0.25"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=44100:duration={dur}",
                "-af", af, "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(wav),
            ],
            check=True,
        )
    return audio_dir


def find_browser() -> Path | None:
    for p in (ROOT / ".remotion").glob("chrome-headless-shell/**/chrome-headless-shell"):
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


def find_remotion_cmd() -> tuple[list[str], Path | None]:
    local_bin = DEMO_DIR / "node_modules/.bin/remotion"
    if local_bin.is_file():
        return [str(local_bin)], None
    shared_root = ROOT / ".local/remotion-runner"
    shared_bin = shared_root / "node_modules/.bin/remotion"
    if shared_bin.is_file():
        return [str(shared_bin)], shared_root / "node_modules"
    return ["npx", "remotion"], None


def render_comp(comp_id: str, out_mp4: Path, show_safe_guide: bool) -> None:
    cmd_base, shared_nm = find_remotion_cmd()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    props = json.dumps({"showSafeGuide": show_safe_guide})
    cmd = [
        *cmd_base,
        "render",
        "src/index.ts",
        comp_id,
        str(out_mp4),
        "--codec=h264",
        "--pixel-format=yuv420p",
        "--concurrency=4",
        "--props",
        props,
    ]
    browser = find_browser()
    if browser:
        cmd.extend(["--browser-executable", str(browser)])

    # Ensure node_modules resolves smoothly when running via shared runner
    symlinked_nm = False
    nm_link = DEMO_DIR / "node_modules"
    if shared_nm and not nm_link.exists():
        nm_link.symlink_to(shared_nm)
        symlinked_nm = True

    priv_tmp = tempfile.mkdtemp(prefix="favorcut-demo-")
    env = {**os.environ, "TMPDIR": priv_tmp + os.sep}
    try:
        subprocess.run(cmd, cwd=DEMO_DIR, env=env, check=True)
    finally:
        shutil.rmtree(priv_tmp, ignore_errors=True)
        if symlinked_nm and nm_link.is_symlink():
            nm_link.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aspect", choices=["both", "16:9", "9:16"], default="both")
    parser.add_argument("--show-safe-guide", action="store_true", help="Draw live 9:16 safe guide directly into video")
    parser.add_argument("--skip-qa", action="store_true")
    args = parser.parse_args()

    script_path = DEMO_DIR / "script.json"
    script = json.loads(script_path.read_text(encoding="utf-8"))
    ensure_fonts()
    audio_dir = synth_demo_audio(script)

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_timing.py"),
            "--script",
            str(script_path),
            "--audio-dir",
            str(audio_dir),
            "--out",
            str(DEMO_DIR / "src/timing.json"),
            "--srt",
            str(DEMO_DIR / "out/subtitles.srt"),
            "--public-audio-dir",
            str(DEMO_DIR / "public/audio"),
            "--align",
            "silence",
        ],
        check=True,
    )

    targets: list[tuple[str, Path]] = []
    if args.aspect in ("both", "16:9"):
        targets.append(("HelloFavorCut-16x9", DEMO_DIR / "out/hello_16x9_1080p.mp4"))
    if args.aspect in ("both", "9:16"):
        targets.append(("HelloFavorCut-9x16", DEMO_DIR / "out/hello_9x16_1080p.mp4"))

    for comp_id, out_mp4 in targets:
        print(f"=== Rendering {comp_id} -> {out_mp4} ===", flush=True)
        render_comp(comp_id, out_mp4, args.show_safe_guide)
        if not args.skip_qa:
            subprocess.run([sys.executable, str(ROOT / "scripts/qa_episode.py"), str(out_mp4)], check=True)

    print("Hello FavorCut demo complete.")


if __name__ == "__main__":
    main()
