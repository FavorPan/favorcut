<div align="center">

<img src="docs/assets/banner-en.jpg" alt="FavorCut — AI Agent-Driven Motion Video Workflow" width="100%" />

# FavorCut

### Turn spoken scripts into polished 16:9 & 9:16 Remotion motion videos with AI Agents.

Black & White Surfaces · Classic Tech Blue (`#2563EB` / `#60A5FA`) · 16:9 Landscape & 9:16 Vertical · 101 Curated Remotion Components · Local ASR

[Live Showcase](https://favorcut.favorhub.top) · [Component Previews](#component-previews) · [Quick Start](#quick-start) · [Agent Skills](#agent-skills) · [中文](README.md)

</div>

**FavorCut** is an open-source AI video production workflow for creators and developers. Hand your spoken script, voiceover, and screen recordings to any coding agent (Claude Code / Codex / Cursor / Antigravity) to run local ASR, rough-cut audio, select Remotion motion components, review keyframes, and render finished videos.

## Component Previews

Built with **101 curated** black/white tactile UI + Classic Tech Blue Remotion components. Below are 9 representative frame previews (visit the **[Live Showcase](https://favorcut.favorhub.top)** or launch the local library viewer to explore all motion previews and source code):

<table>
  <tr>
    <td align="center" width="33%">
      <img src="library/previews/component_curated-v2-103-01-v2.jpg" alt="103-01-v2 Card Scatter & Central Focus" width="100%" />
      <br />
      <sub><b>103-01-v2</b> · Card Scatter & Central Focus</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/assets/previews/103-03-v2.jpg" alt="103-03-v2 Dark Window Workflow Dashboard" width="100%" />
      <br />
      <sub><b>103-03-v2</b> · Dark Window Workflow Dashboard</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/assets/previews/l81-r006-v2.jpg" alt="L81-R006-v2 Multi-Modal Input Hub" width="100%" />
      <br />
      <sub><b>L81-R006-v2</b> · Multi-Modal Input Hub</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="docs/assets/previews/x015-v2.jpg" alt="X015-v2 3-Column Feature Cards" width="100%" />
      <br />
      <sub><b>X015-v2</b> · 3-Column Feature Cards</sub>
    </td>
    <td align="center" width="33%">
      <img src="library/previews/component_curated-v2-n044-v2.jpg" alt="N044-v2 Floating AI Prompt Bar" width="100%" />
      <br />
      <sub><b>N044-v2</b> · Floating AI Prompt Bar</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/assets/previews/l81-t08.jpg" alt="L81-T08 Staggered Mobile UI Cascade" width="100%" />
      <br />
      <sub><b>L81-T08</b> · Staggered Mobile UI Cascade</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="docs/assets/previews/l81-c005.jpg" alt="L81-C005 Tree Category Branching" width="100%" />
      <br />
      <sub><b>L81-C005</b> · Tree Category Branching</sub>
    </td>
    <td align="center" width="33%">
      <img src="library/previews/component_library-new10-x023.jpg" alt="X023 Tilted Depth-of-Field Menu" width="100%" />
      <br />
      <sub><b>X023</b> · Tilted Depth-of-Field Menu</sub>
    </td>
    <td align="center" width="33%">
      <img src="library/previews/component_news-keyword-match-cut.jpg" alt="NMC01 Editorial Keyword Match-Cut" width="100%" />
      <br />
      <sub><b>NMC01</b> · Editorial Keyword Match-Cut</sub>
    </td>
  </tr>
</table>

## Highlights

- **Black/White + Classic Tech Blue Design System**: Pure white canvas (`#FFFFFF`), solid dark surfaces (`#19191C`), dark Mac windows (`#212123`), with `#2563EB` (on light) and `#60A5FA` (on dark). Easily customizable via `theme.ts`.
- **Dual Aspect Ratios (16:9 & 9:16)**:
  - `16:9 (1920×1080 / 4K)` for YouTube / Bilibili tutorials.
  - `9:16 (1080×1920)` with built-in **Douyin / TikTok / Shorts L-shaped safe zone** (`VERTICAL_SAFE_ZONE` in `theme.ts`) and continuous avatar PiP support.
- **101 Curated Local Remotion Components**: Zero paywalls or external account dependencies; 98+ pre-rendered blue/white MP4 & JPG previews ready out of the box.
- **Local Word-Level ASR & Audio Rough-Cut**: Built-in `scripts/asr_transcribe.py` (`faster-whisper`) and interactive review UI (`skills/audio-subtitle-roughcut`).
- **Online Component Showcase**: Browse live at [favorcut.favorhub.top](https://favorcut.favorhub.top), or run `apps/library` locally to explore all previews and source code.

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

### 3-Minute Dual-Aspect Hello World (Zero API / Zero GPU)

```bash
cd examples/hello-favorcut && npm install && cd ../..
python3 examples/hello-favorcut/scripts/run_demo.py
```

Generates both `16:9` and `9:16` demo videos plus automated safe-zone QA contact sheets in `examples/hello-favorcut/out/`.

### Local Episode Pipeline CLI

```bash
python3 scripts/ep.py init my-episode --aspect 16:9
python3 scripts/master_voiceover.py my-episode/audio/raw my-episode/audio/mastered
python3 scripts/build_timing.py --script my-episode/script.json --audio-dir my-episode/audio/mastered --out my-episode/remotion/src/timing.json
python3 scripts/qa_episode.py my-episode/out/final.mp4
```

## Agent Skills

- Main video production skill: [`skills/favorcut-video/SKILL.md`](skills/favorcut-video/SKILL.md)
- Audio & subtitle rough-cut skill: [`skills/audio-subtitle-roughcut/SKILL.md`](skills/audio-subtitle-roughcut/SKILL.md)
- Multi-agent entrypoint: [`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md)

## License & Attribution

Licensed under [MIT License](LICENSE); bundled fonts and third-party notices are documented in [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
