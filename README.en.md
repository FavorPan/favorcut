<div align="center">

# FavorCut

### Turn spoken scripts into polished 16:9 & 9:16 Remotion motion videos with AI Agents.

Black & White Surfaces · Classic Tech Blue (`#2563EB` / `#60A5FA`) · 16:9 Landscape & 9:16 Vertical · 101 Curated Remotion Components · Local ASR

[Quick Start](#quick-start) · [Agent Skills](#agent-skills) · [中文](README.md)

</div>

**FavorCut** is an open-source AI video production workflow for creators and developers. Hand your spoken script, voiceover, and screen recordings to any coding agent (Claude Code / Codex / Cursor / Antigravity) to run local ASR, rough-cut audio, select Remotion motion components, review keyframes, and render finished videos.

## Highlights

- **Black/White + Classic Tech Blue Design System**: Pure white canvas (`#FFFFFF`), solid dark surfaces (`#19191C`), dark Mac windows (`#212123`), with `#2563EB` (on light) and `#60A5FA` (on dark). Easily customizable via `theme.ts`.
- **Dual Aspect Ratios (16:9 & 9:16)**:
  - `16:9 (1920×1080 / 4K)` for YouTube / Bilibili tutorials.
  - `9:16 (1080×1920)` with built-in **Douyin / TikTok / Shorts L-shaped safe zone** (`VERTICAL_SAFE_ZONE` in `theme.ts`) and continuous avatar PiP support.
- **101 Curated Local Remotion Components**: Zero paywalls or external account dependencies; 98+ pre-rendered blue/white MP4 & JPG previews ready out of the box.
- **Local Word-Level ASR & Audio Rough-Cut**: Built-in `scripts/asr_transcribe.py` (`faster-whisper`) and interactive review UI (`skills/audio-subtitle-roughcut`).
- **Zero-Backend Static Showcase**: Export `apps/library/dist/` with `python3 scripts/export_static_site.py` and deploy directly to Cloudflare Pages or GitHub Pages.

## Quick Start

Requires Python 3.8+ (3.11+ recommended), Node.js 22+, npm, Git, and `ffmpeg`:

```bash
git clone https://github.com/FavorPan/favorcut.git
cd favorcut

cd apps/library
npm ci
npm run build
cd ../..

python3 scripts/library_server.py --port 3061
```

Open [http://127.0.0.1:3061/design/](http://127.0.0.1:3061/design/) to browse previews and source code.

## Agent Skills

- Main video production skill: [`skills/favorcut-video/SKILL.md`](skills/favorcut-video/SKILL.md)
- Audio & subtitle rough-cut skill: [`skills/audio-subtitle-roughcut/SKILL.md`](skills/audio-subtitle-roughcut/SKILL.md)
- Multi-agent entrypoint: [`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md)

## License & Attribution

Licensed under [MIT License](LICENSE); bundled fonts and third-party notices are documented in [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
