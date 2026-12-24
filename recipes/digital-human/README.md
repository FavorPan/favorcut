# Recipe: Digital Human Pipeline (Colab GPU · Optional)

An opt-in recipe documenting the battle-tested **Wan 2.2 S2V 14B + First-7-Frame Deflicker + LatentSync 1.6** talking-head pipeline, paired with **IndexTTS2 + Resemble Enhance** voice synthesis.

> **Completely optional**: FavorCut core (`scripts/ep.py`) works with any human recording or third-party TTS/avatar video. Use this recipe only if you want an open-weights GPU pipeline on Google Colab (`T4` for TTS, `L4`/`A100` for video & lip-sync).

## Pipeline Stages

1. **Voice synthesis + denoise (`colab_indextts2_enhance.py`)**
   - Upload `/content/tts_job.json` (`{"segments": [{"id": "S01", "tts_text": "..."}], "params": {...}}`) and your own 15–30s clean reference sample `/content/ref_30s.wav`.
   - Leaves `-1 dBFS` peak headroom before writing `PCM_16` to eliminate harsh clipping.
   - Download `/content/tts_bundle.tar.gz`, then run FavorCut's local mastering gate:
     ```bash
     python3.11 scripts/master_voiceover.py audio/tts_enhanced audio/tts_mastered
     ```
2. **Base motion clip (`colab_wan22_s2v.py`)**
   - Runs ComfyUI + `Wan 2.2 S2V 14B (FP8)` + `LightX2V` 8-step LoRA + `SageAttention` + `RIFE` VFI at `768×576` (`32fps → 30fps CFR`).
   - **Pro tip (Motion Base Pool)**: Once you have 5–8 clean, natural 20–30s motion base clips in your own studio lighting, reuse them across routine episodes and jump straight to Step 4 (`LatentSync 1.6`) to save ~30 min & major GPU quota per video.
3. **First-7-frame deflicker (`deflicker.py`, local CPU)**
   - Wan 2.2 S2V's 3D Causal VAE occasionally produces magenta color shift or hand ghosting in `f0..f6`.
   - `deflicker.py` trims `f0..f6` and seamlessly reverse-pads `f14..f8` back onto the front without changing total frame count:
     ```bash
     python3.11 recipes/digital-human/deflicker.py --in avatars_raw --out avatars_clean
     ```
4. **Lip-sync refinement (`colab_latentsync16.py`)**
   - Packs `in_video/avatar_part*.mp4` + `in_audio/avatar_part*.wav` into `/content/ls_inputs.tar` and runs ByteDance **LatentSync 1.6** (`stage2_512.yaml`, 20 steps, `guidance_scale=1.5`, `--enable_deepcache`) with VAE slicing/tiling enabled for low-VRAM safety.
   - Outputs `30fps CFR` MP4 clips ready for FavorCut's `<PipVideoLayer />` (`196×196` circular PiP in both 16:9 and 9:16).

## Hard-Won Colab Pitfalls Already Handled in These Scripts

- `mediapipe==0.10.11` yanked on PyPI → pinned to `mediapipe>=0.10.14,<0.10.22`.
- `insightface==0.7.3` Cython build failure → installs `build-essential g++`, `setuptools<70`, `cython`, `numpy==1.26.4` first, then `--no-build-isolation`.
- Colab Jupyter default `MPLBACKEND=module://matplotlib_inline.backend_inline` crashes headless imports → explicitly forced to `Agg`.
- `HF_HUB_ENABLE_HF_TRANSFER=1` crashes isolated venvs without `hf_transfer` → popped before entering sub-venvs.
- `resemble-enhance` `scipy.optimize.fsolve` NumPy 2 scalar deprecation → patched cleanly in-place before inference.
- Always release your Colab runtime immediately after downloading artifacts (`trap` cleanup) to avoid idle billing.
