# FavorCut Optional Recipes (`recipes/`)

`recipes/` houses **opt-in, self-contained Layer-2 production recipes** that remain strictly decoupled from the zero-GPU, zero-account FavorCut core (`scripts/ep.py`, `scripts/master_voiceover.py`, `scripts/build_timing.py`, `scripts/qa_episode.py`).

Every recipe communicates with the core engine **only through standard files** (`.wav`, `.mp4`, `.png`, `script.json`):

| Recipe | Purpose | Output consumed by Core |
| :--- | :--- | :--- |
| [`digital-human/`](digital-human/README.md) | Optional Colab GPU pipeline for voice cloning (`IndexTTS2` + `Resemble Enhance`), talking-head motion (`Wan 2.2 S2V 14B`), first-7-frame deflicker, and lip-sync refinement (`LatentSync 1.6`). | Clean `audio/*.wav` + lip-synced `avatars/*.mp4` for `PipVideoLayer` |
| [`web-capture/`](web-capture/README.md) | Headless Playwright 2x Retina webpage screenshot + high-res chart/image harvester for tech news & docs B-roll. | High-DPI `.png` / `.jpg` screenshots for Remotion `public/images/` |

You can freely swap any recipe with live camera footage, OBS screen recordings, or external video/TTS tools without touching the FavorCut core.
