# AGENTS.md — FavorCut Agent Entrypoint

This repository contains **FavorCut**, an open-source AI video production workflow powered by Remotion, supporting both **16:9 landscape (1920×1080 / 4K)** and **9:16 vertical (1080×1920 with Douyin/TikTok/Shorts L-shaped safe zone)**.

## Skills to Load

- **Main video production (selection, keyframes, Remotion assembly, rendering)**:
  Read `skills/favorcut-video/SKILL.md` and `skills/favorcut-video/DESIGN.md`.
- **Audio rough-cut, filler/retake removal, and subtitle sync**:
  Read `skills/audio-subtitle-roughcut/SKILL.md`.
- **Remotion technical patterns**:
  Read `skills/remotion-best-practices/SKILL.md`.

## Design Tokens (Classic Tech Blue)

- Canvas light: `#FFFFFF`, Dark surface: `#19191C`, Dark window: `#212123` / `#161618`
- Primary accent (on light): `#2563EB`
- Bright accent (on dark / black pill): `#60A5FA`
- Brand corner badge displays FavorCut by default (`brand={true}` in `Frame`, pass `brand={false}` to hide or `brandSrc` to customize).

## Useful Commands

- Search components: `python3.11 scripts/catalog.py --query "<visual action>" --limit 5` (supports `--aspect 16:9|9:16|both` and `--pip-safe`)
- Start local visual library: `python3.11 scripts/library_server.py --port 3061`
- Local word-level ASR: `python3.11 scripts/asr_transcribe.py <audio.wav> --model small --language zh`
- Local episode pipeline: `python3.11 scripts/ep.py init|master|timing|render|qa`
