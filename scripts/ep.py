#!/usr/bin/env python3
"""FavorCut open-source local episode CLI (init / master / timing / render / qa).

100% local, zero proprietary accounts or cloud bindings. Works with any human voiceover,
TTS audio, screen recordings, or optional PiP speaker video.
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

ROOT = Path(__file__).resolve().parents[1]
KIT_SRC = ROOT / "skills/favorcut-video/templates/component-kit/src/kit"
FONTS_SRC = ROOT / "library/fonts"


def find_browser_executable() -> Path | None:
    candidates = list((ROOT / ".remotion").glob("chrome-headless-shell/**/chrome-headless-shell"))
    for p in candidates:
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


def find_remotion_bin(remotion_dir: Path) -> list[str]:
    local_bin = remotion_dir / "node_modules/.bin/remotion"
    if local_bin.is_file():
        return [str(local_bin)]
    shared_bin = ROOT / ".local/remotion-runner/node_modules/.bin/remotion"
    if shared_bin.is_file():
        return [str(shared_bin)]
    return ["npx", "remotion"]


def cmd_init(args: argparse.Namespace) -> None:
    ep_dir = args.dir.resolve()
    remotion_dir = ep_dir / "remotion"
    src_dir = remotion_dir / "src"
    kit_dst = src_dir / "kit"
    pub_fonts = remotion_dir / "public/fonts"
    pub_audio = remotion_dir / "public/audio"

    for d in [ep_dir / "audio/raw", ep_dir / "audio/mastered", ep_dir / "out", src_dir / "scenes", pub_fonts, pub_audio]:
        d.mkdir(parents=True, exist_ok=True)

    shutil.copytree(KIT_SRC, kit_dst, dirs_exist_ok=True)

    if FONTS_SRC.is_dir():
        for font_file in FONTS_SRC.iterdir():
            if font_file.suffix.lower() in {".ttf", ".otf", ".woff2"}:
                dst = pub_fonts / font_file.name
                if not dst.exists():
                    shutil.copy2(font_file, dst)

    aspect = args.aspect
    ep_slug = ep_dir.name
    script_data = {
        "episode": ep_slug,
        "title": args.title or f"FavorCut Episode ({ep_slug})",
        "aspect": "9:16" if aspect == "9:16" else "16:9",
        "fps": 30,
        "gapSeconds": 0.24,
        "tailSeconds": 0.6,
        "segments": [
            {
                "id": "S01",
                "title": "开场主视觉",
                "durationSeconds": 4.0,
                "display_lines": ["在这里填写第一段口播字幕", "画面与字幕会自动避让安全区"],
            },
            {
                "id": "S02",
                "title": "核心要点拆解",
                "durationSeconds": 4.5,
                "display_lines": ["把你的真实 WAV 录音放进 audio/raw/", "运行 ep.py timing 自动生成时间轴"],
            },
        ],
    }
    script_path = ep_dir / "script.json"
    if not script_path.exists():
        script_path.write_text(json.dumps(script_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    (remotion_dir / "package.json").write_text(
        json.dumps(
            {
                "name": f"favorcut-{ep_slug}",
                "private": True,
                "dependencies": {
                    "@remotion/cli": "4.0.519",
                    "react": "19.2.4",
                    "react-dom": "19.2.4",
                    "remotion": "4.0.519",
                },
                "devDependencies": {"@types/react": "^19.0.0", "typescript": "5.9.3"},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (remotion_dir / "tsconfig.json").write_text(
        json.dumps(
            {
                "compilerOptions": {
                    "target": "ES2022",
                    "module": "ESNext",
                    "moduleResolution": "bundler",
                    "jsx": "react-jsx",
                    "strict": True,
                    "esModuleInterop": True,
                    "resolveJsonModule": True,
                    "skipLibCheck": True,
                    "noEmit": True,
                },
                "include": ["src"],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (src_dir / "index.ts").write_text(
        "import { registerRoot } from 'remotion';\nimport { RemotionRoot } from './Root';\n\nregisterRoot(RemotionRoot);\n",
        encoding="utf-8",
    )
    (src_dir / "Root.tsx").write_text(
        """import React from 'react';
import { Composition } from 'remotion';
import { Episode } from './Episode';
import timing from './timing.json';

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="Episode-16x9" component={Episode} durationInFrames={timing.totalFrames} fps={timing.fps} width={1920} height={1080} />
    <Composition id="Episode-9x16" component={Episode} durationInFrames={timing.totalFrames} fps={timing.fps} width={1080} height={1920} />
  </>
);
""",
        encoding="utf-8",
    )
    (src_dir / "Episode.tsx").write_text(
        """import React from 'react';
import { Audio, Sequence, staticFile, useVideoConfig } from 'remotion';
import { Frame } from './kit/ui';
import { AdaptiveSubtitle } from './kit/AdaptiveSubtitle';
import { HeroTitleCard, ThreePointsDeck } from './kit/layouts';
import timing from './timing.json';

export const Episode: React.FC = () => {
  const { fps } = useVideoConfig();
  const rangeFor = (idx: number) => {
    const sc = timing.scenes[idx];
    const from = Math.round(sc.start * fps);
    const next = idx < timing.scenes.length - 1 ? Math.round(timing.scenes[idx + 1].start * fps) : timing.totalFrames;
    return { from, durationInFrames: Math.max(1, next - from) };
  };

  return (
    <Frame>
      {timing.rawSegments.map((seg: { id: string; start: number; duration: number; audioFile: string }) => (
        <Sequence key={seg.id} from={Math.round(seg.start * fps)} durationInFrames={Math.max(1, Math.ceil(seg.duration * fps) + 2)} layout="none">
          <Audio src={staticFile(seg.audioFile)} volume={1} />
        </Sequence>
      ))}
      {timing.scenes.map((sc: { id: string; title: string }, idx: number) => {
        const { from, durationInFrames } = rangeFor(idx);
        return (
          <Sequence key={sc.id} from={from} durationInFrames={durationInFrames}>
            {idx === 0 ? (
              <HeroTitleCard eyebrow="FAVORCUT" headline={sc.title} subline="编辑 src/Episode.tsx 或接入组件库场景。" />
            ) : (
              <ThreePointsDeck
                heading={sc.title}
                points={[
                  { tag: '01', title: '替换文案', detail: '修改 script.json 与场景内容' },
                  { tag: '02', title: '词级对齐', detail: '运行 ep.py timing 生成 timing.json' },
                  { tag: '03', title: '双画幅导出', detail: '同时渲染 16:9 横屏与 9:16 竖屏' },
                ]}
              />
            )}
          </Sequence>
        );
      })}
      <AdaptiveSubtitle cues={timing.subtitles} />
    </Frame>
  );
};
""",
        encoding="utf-8",
    )

    # Generate initial timing.json right away so the scaffold compiles cleanly
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_timing.py"),
            "--script",
            str(script_path),
            "--out",
            str(src_dir / "timing.json"),
            "--srt",
            str(ep_dir / "subtitles.srt"),
        ],
        check=True,
    )
    print(f"Initialized FavorCut episode at {ep_dir}")


def cmd_master(args: argparse.Namespace) -> None:
    ep_dir = args.dir.resolve()
    cmd = [
        sys.executable,
        str(ROOT / "scripts/master_voiceover.py"),
        str(ep_dir / "audio/raw"),
        str(ep_dir / "audio/mastered"),
        "--atempo",
        str(args.atempo),
        "--lufs",
        str(args.lufs),
    ]
    subprocess.run(cmd, check=True)


def cmd_timing(args: argparse.Namespace) -> None:
    ep_dir = args.dir.resolve()
    mastered = ep_dir / "audio/mastered"
    raw = ep_dir / "audio/raw"
    audio_dir = mastered if any(mastered.glob("*.wav")) else (raw if any(raw.glob("*.wav")) else None)
    cmd = [
        sys.executable,
        str(ROOT / "scripts/build_timing.py"),
        "--script",
        str(ep_dir / "script.json"),
        "--out",
        str(ep_dir / "remotion/src/timing.json"),
        "--srt",
        str(ep_dir / "subtitles.srt"),
        "--public-audio-dir",
        str(ep_dir / "remotion/public/audio"),
        "--align",
        args.align,
    ]
    if audio_dir:
        cmd.extend(["--audio-dir", str(audio_dir)])
    subprocess.run(cmd, check=True)


def cmd_render(args: argparse.Namespace) -> None:
    ep_dir = args.dir.resolve()
    remotion_dir = ep_dir / "remotion"
    comp = args.comp or ("Episode-9x16" if args.aspect == "9:16" else "Episode-16x9")
    out_file = args.out.resolve() if args.out else (ep_dir / "out" / f"{ep_dir.name}_{args.aspect.replace(':', 'x')}_1080p.mp4")
    out_file.parent.mkdir(parents=True, exist_ok=True)

    remotion_cmd = find_remotion_bin(remotion_dir)
    entry = "src/index.ts" if (remotion_dir / "src/index.ts").is_file() else "src/index.tsx"
    cmd = [
        *remotion_cmd,
        "render",
        entry,
        comp,
        str(out_file),
        "--codec=h264",
        "--pixel-format=yuv420p",
        "--concurrency=4",
    ]
    browser = find_browser_executable()
    if browser:
        cmd.extend(["--browser-executable", str(browser)])
    if args.props:
        cmd.extend(["--props", args.props])

    # Dedicated TMPDIR prevents leaked remotion-webpack-bundle-* dirs from filling disk
    priv_tmp = tempfile.mkdtemp(prefix="favorcut-render-")
    env = {**os.environ, "TMPDIR": priv_tmp + os.sep}
    shared_nm = ROOT / ".local/remotion-runner/node_modules"
    if not (remotion_dir / "node_modules").exists() and shared_nm.is_dir():
        env["NODE_PATH"] = str(shared_nm)
    try:
        subprocess.run(cmd, cwd=remotion_dir, env=env, check=True)
    finally:
        shutil.rmtree(priv_tmp, ignore_errors=True)
    print(f"Rendered: {out_file}")


def cmd_qa(args: argparse.Namespace) -> None:
    cmd = [sys.executable, str(ROOT / "scripts/qa_episode.py"), str(args.video)]
    if args.anchor_bar:
        cmd.append("--anchor-bar")
    if args.pip:
        cmd.append("--pip")
    subprocess.run(cmd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Scaffold a new FavorCut episode")
    p_init.add_argument("dir", type=Path)
    p_init.add_argument("--aspect", choices=["16:9", "9:16", "both"], default="16:9")
    p_init.add_argument("--title", default="")
    p_init.set_defaults(func=cmd_init)

    p_master = sub.add_parser("master", help="Run studio-clean voiceover mastering")
    p_master.add_argument("dir", type=Path)
    p_master.add_argument("--atempo", type=float, default=1.0)
    p_master.add_argument("--lufs", type=float, default=-14.8)
    p_master.set_defaults(func=cmd_master)

    p_timing = sub.add_parser("timing", help="Build timing.json and subtitles.srt")
    p_timing.add_argument("dir", type=Path)
    p_timing.add_argument("--align", choices=["auto", "whisper", "silence"], default="auto")
    p_timing.set_defaults(func=cmd_timing)

    p_render = sub.add_parser("render", help="Render 16:9 or 9:16 MP4 with isolated TMPDIR")
    p_render.add_argument("dir", type=Path)
    p_render.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    p_render.add_argument("--comp", default="")
    p_render.add_argument("--out", type=Path, default=None)
    p_render.add_argument("--props", default="")
    p_render.set_defaults(func=cmd_render)

    p_qa = sub.add_parser("qa", help="Run automated QA check & generate safe-zone sheet")
    p_qa.add_argument("video", type=Path)
    p_qa.add_argument("--anchor-bar", action="store_true")
    p_qa.add_argument("--pip", action="store_true")
    p_qa.set_defaults(func=cmd_qa)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
