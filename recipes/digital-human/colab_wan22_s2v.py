import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

import torch
from PIL import Image


def log(msg):
    print(msg, flush=True)


def run_cmd(cmd, cwd=None, check=True):
    log(f"$ {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=cwd, check=check)


def main():
    selected_image = "/content/avatar_input.png"
    selected_audio = "/content/audio_input.wav"
    final_mp4 = "/content/avatar_out_32fps.mp4"

    if not os.path.isfile(selected_image):
        raise FileNotFoundError(f"Missing {selected_image}")
    if not os.path.isfile(selected_audio):
        raise FileNotFoundError(f"Missing {selected_audio}")
    if not torch.cuda.is_available():
        raise RuntimeError("No CUDA GPU detected.")

    gpu_name = torch.cuda.get_device_name(0)
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
    is_low_vram_gpu = vram_gb < 20.0
    log(f"GPU: {gpu_name} | VRAM: {vram_gb:.1f} GB | Profile: {'T4 (<20GB)' if is_low_vram_gpu else 'L4/A100/G4 (>=20GB)'}")

    prompt = os.environ.get(
        "AVATAR_PROMPT",
        (
            "A relaxed tech creator speaking naturally and conversationally to the camera at his desk studio, "
            "clear accurate lip movements synchronized with speech, warm expressive facial micro-expressions, "
            "natural eyebrows movement and blinking, gentle head nods, relaxed shoulders, "
            "occasional natural moderate hand gestures in front of chest while explaining, "
            "stationary studio microphone untouched, steady locked-off camera, "
            "consistent blue-accented studio lighting, fixed exposure, no flickering, no lighting change, high quality"
        ),
    )
    negative_prompt = (
        "blurry, distorted face, deformed mouth, deformed hands, extra fingers, extra limbs, "
        "warped microphone, moving microphone, flickering, low quality, stiff posture, static image, text, watermark"
    )
    max_short_side = int(os.environ.get("AVATAR_SHORT_SIDE", "576"))
    max_long_side = int(os.environ.get("AVATAR_LONG_SIDE", "832"))
    chunk_len = 61 if is_low_vram_gpu else 77
    use_lightx2v_lora = True
    seed = int(os.environ.get("AVATAR_SEED", "42"))

    # Step A: Download models locally to Colab SSD (cached across chunks on same VM)
    models_dir = "/content/models_local"
    sub_dirs = ["diffusion_models", "text_encoders", "vae", "audio_encoders", "loras"]
    for sd in sub_dirs:
        os.makedirs(os.path.join(models_dir, sd), exist_ok=True)

    if importlib.util.find_spec("hf_transfer") is None:
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "-U", "huggingface_hub", "hf_transfer"])
    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
    from huggingface_hub import hf_hub_download

    def cached_download(repo_id, filename, target_sub, local_name=None):
        target_dir = os.path.join(models_dir, target_sub)
        final_name = local_name or os.path.basename(filename)
        final_path = os.path.join(target_dir, final_name)
        if os.path.exists(final_path) and os.path.getsize(final_path) > 10 * 1024 * 1024:
            size_mb = os.path.getsize(final_path) / (1024 * 1024)
            log(f"Skip cached: {final_name} ({size_mb:.0f} MB)")
            return final_path
        log(f"Downloading: {final_name} -> {target_sub}/ ...")
        downloaded = hf_hub_download(repo_id=repo_id, filename=filename, local_dir=target_dir)
        if downloaded != final_path and os.path.exists(downloaded):
            os.replace(downloaded, final_path)
        log(f"Downloaded: {final_name}")
        return final_path

    cached_download(
        "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
        "split_files/diffusion_models/wan2.2_s2v_14B_fp8_scaled.safetensors",
        "diffusion_models",
        "wan2.2_s2v_14B_fp8_scaled.safetensors",
    )
    cached_download(
        "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
        "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors",
        "text_encoders",
        "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    )
    cached_download(
        "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
        "split_files/vae/wan_2.1_vae.safetensors",
        "vae",
        "wan_2.1_vae.safetensors",
    )
    cached_download(
        "Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
        "split_files/audio_encoders/wav2vec2_large_english_fp16.safetensors",
        "audio_encoders",
        "wav2vec2_large_english_fp16.safetensors",
    )
    if use_lightx2v_lora:
        cached_download(
            "Kijai/WanVideo_comfy",
            "Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
            "loras",
            "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
        )

    # Step B: Deploy ComfyUI + Frame Interpolation + symlinks
    comfy_dir = "/content/ComfyUI"
    first_setup = not os.path.exists(comfy_dir)
    if first_setup:
        run_cmd(["git", "clone", "-q", "https://github.com/comfyanonymous/ComfyUI.git", comfy_dir])
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"], cwd=comfy_dir)
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "librosa", "soundfile", "torchaudio", "av", "pillow"])

    has_sage_attn = importlib.util.find_spec("sageattention") is not None
    if not is_low_vram_gpu and not has_sage_attn:
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "sageattention"], check=False)
        has_sage_attn = importlib.util.find_spec("sageattention") is not None
    log(f"SageAttention available: {has_sage_attn}")

    vfi_dir = os.path.join(comfy_dir, "custom_nodes", "ComfyUI-Frame-Interpolation")
    if not os.path.exists(vfi_dir):
        run_cmd(
            ["git", "clone", "-q", "https://github.com/Fannovel16/ComfyUI-Frame-Interpolation.git", vfi_dir],
            check=False,
        )
        req_nocupy = os.path.join(vfi_dir, "requirements-no-cupy.txt")
        if os.path.exists(req_nocupy):
            run_cmd([sys.executable, "-m", "pip", "install", "-q", "-r", req_nocupy], check=False)

    for sd in sub_dirs:
        src = os.path.join(models_dir, sd)
        dst = os.path.join(comfy_dir, "models", sd)
        os.makedirs(src, exist_ok=True)
        if os.path.islink(dst):
            os.unlink(dst)
        elif os.path.exists(dst):
            shutil.rmtree(dst)
        os.symlink(src, dst)

    comfy_input_dir = os.path.join(comfy_dir, "input")
    comfy_output_dir = os.path.join(comfy_dir, "output")
    os.makedirs(comfy_input_dir, exist_ok=True)
    os.makedirs(comfy_output_dir, exist_ok=True)

    import soundfile as sf

    full_audio_wav = os.path.join(comfy_input_dir, "full_audio.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", selected_audio, "-ac", "1", "-ar", "16000", "-vn", full_audio_wav],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    audio_dur = sf.info(full_audio_wav).duration
    total_frames = max(17, int(math.ceil(audio_dur * 16.0)))
    num_chunks = max(1, math.ceil((total_frames - 1) / (chunk_len - 1)))
    log(f"Full audio duration: {audio_dur:.2f}s (~{total_frames} frames @ 16fps) -> {num_chunks} continuous latent chunks (chunk_len={chunk_len})")

    comfy_url = "http://127.0.0.1:8188"
    comfy_log = "/content/comfyui.log"

    def api_request(path, payload=None, timeout=30):
        url = f"{comfy_url}{path}"
        if payload is None:
            req = urllib.request.Request(url, method="GET")
        else:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url, data=data, headers={"Content-Type": "application/json"}, method="POST"
            )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def tail_log(n=50):
        if not os.path.exists(comfy_log):
            return "(no log)"
        with open(comfy_log, "r", encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:])

    sys_ram_gb = 0.0
    if os.path.exists("/proc/meminfo"):
        with open("/proc/meminfo", "r", encoding="utf-8") as mf:
            for line in mf:
                if line.startswith("MemTotal:"):
                    sys_ram_gb = int(line.split()[1]) / (1024 * 1024)
                    break

    cmd = [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188", "--lowvram"]
    if is_low_vram_gpu:
        cmd.extend(["--reserve-vram", "1.5"])
    if 0 < sys_ram_gb < 24.0:
        cmd.append("--cache-none")
        log(f"Low system RAM detected ({sys_ram_gb:.1f} GB < 24 GB): adding --cache-none")
    if has_sage_attn:
        cmd.append("--use-sage-attention")

    log_fp = open(comfy_log, "w", encoding="utf-8")
    comfy_proc = subprocess.Popen(cmd, cwd=comfy_dir, stdout=log_fp, stderr=subprocess.STDOUT)

    try:
        log(f"Starting ComfyUI headless server ({' '.join(cmd[2:])})...")
        ready = False
        for _ in range(60):
            if comfy_proc.poll() is not None:
                log_fp.flush()
                raise RuntimeError(f"ComfyUI exited early:\n{tail_log()}")
            try:
                api_request("/system_stats", timeout=2)
                ready = True
                break
            except Exception:
                time.sleep(2)

        if not ready:
            log_fp.flush()
            raise TimeoutError(f"ComfyUI startup timeout:\n{tail_log()}")
        log("ComfyUI server ready!")

        rife_schema = None
        try:
            rife_info = api_request("/object_info/" + urllib.parse.quote("RIFE VFI"), timeout=10)
            if "RIFE VFI" in rife_info:
                rife_schema = rife_info["RIFE VFI"]
        except Exception:
            rife_schema = None
        use_rife_vfi = rife_schema is not None
        log(f"Frame interpolation mode: {'ComfyUI RIFE VFI (GPU 32fps)' if use_rife_vfi else 'ffmpeg minterpolate (32fps fallback)'}")

        with Image.open(selected_image) as im:
            rgb_im = im.convert("RGB")
            orig_w, orig_h = rgb_im.size
            rgb_im.save(os.path.join(comfy_input_dir, "avatar_ref.png"), format="PNG")

        short_side = min(orig_w, orig_h)
        scale = max_short_side / short_side
        target_w = int(orig_w * scale)
        target_h = int(orig_h * scale)
        long_side = max(target_w, target_h)
        if long_side > max_long_side:
            cap_scale = max_long_side / long_side
            target_w = int(target_w * cap_scale)
            target_h = int(target_h * cap_scale)

        width = max(256, (target_w // 16) * 16)
        height = max(256, (target_h // 16) * 16)
        log(f"Image size: {orig_w}x{orig_h} -> Render size: {width}x{height} (seed={seed})")

        steps = 8 if use_lightx2v_lora else 20
        cfg = 1.0 if use_lightx2v_lora else 4.5
        model_source = ["2", 0] if use_lightx2v_lora else ["1", 0]

        wf = {
            "1": {
                "class_type": "UNETLoader",
                "inputs": {
                    "unet_name": "wan2.2_s2v_14B_fp8_scaled.safetensors",
                    "weight_dtype": "default",
                },
            },
            "3": {
                "class_type": "ModelSamplingSD3",
                "inputs": {"model": model_source, "shift": 8.0},
            },
            "4": {
                "class_type": "CLIPLoader",
                "inputs": {
                    "clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
                    "type": "wan",
                    "device": "cpu" if is_low_vram_gpu else "default",
                },
            },
            "5": {
                "class_type": "VAELoader",
                "inputs": {"vae_name": "wan_2.1_vae.safetensors"},
            },
            "6": {
                "class_type": "AudioEncoderLoader",
                "inputs": {"audio_encoder_name": "wav2vec2_large_english_fp16.safetensors"},
            },
            "7": {
                "class_type": "LoadImage",
                "inputs": {"image": "avatar_ref.png"},
            },
            "8": {
                "class_type": "LoadAudio",
                "inputs": {"audio": "full_audio.wav"},
            },
            "9": {
                "class_type": "AudioEncoderEncode",
                "inputs": {"audio_encoder": ["6", 0], "audio": ["8", 0]},
            },
            "10": {
                "class_type": "CLIPTextEncode",
                "inputs": {"clip": ["4", 0], "text": prompt},
            },
            "11": {
                "class_type": "CLIPTextEncode",
                "inputs": {"clip": ["4", 0], "text": negative_prompt},
            },
            "12": {
                "class_type": "WanSoundImageToVideo",
                "inputs": {
                    "positive": ["10", 0],
                    "negative": ["11", 0],
                    "vae": ["5", 0],
                    "width": width,
                    "height": height,
                    "length": chunk_len,
                    "batch_size": 1,
                    "audio_encoder_output": ["9", 0],
                    "ref_image": ["7", 0],
                },
            },
            "13": {
                "class_type": "KSampler",
                "inputs": {
                    "model": ["3", 0],
                    "positive": ["12", 0],
                    "negative": ["12", 1],
                    "latent_image": ["12", 2],
                    "seed": int(seed),
                    "steps": steps,
                    "cfg": cfg,
                    "sampler_name": "euler",
                    "scheduler": "simple",
                    "denoise": 1.0,
                },
            },
        }
        if use_lightx2v_lora:
            wf["2"] = {
                "class_type": "LoraLoaderModelOnly",
                "inputs": {
                    "model": ["1", 0],
                    "lora_name": "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
                    "strength_model": 1.0,
                },
            }

        next_id = 20
        acc_latent_ref = ["13", 0]

        for k in range(1, num_chunks):
            ext_id = str(next_id)
            samp_id = str(next_id + 1)
            cat_id = str(next_id + 2)
            next_id += 3

            wf[ext_id] = {
                "class_type": "WanSoundImageToVideoExtend",
                "inputs": {
                    "positive": ["10", 0],
                    "negative": ["11", 0],
                    "vae": ["5", 0],
                    "length": chunk_len,
                    "video_latent": acc_latent_ref,
                    "audio_encoder_output": ["9", 0],
                    "ref_image": ["7", 0],
                },
            }
            wf[samp_id] = {
                "class_type": "KSampler",
                "inputs": {
                    "model": ["3", 0],
                    "positive": [ext_id, 0],
                    "negative": [ext_id, 1],
                    "latent_image": [ext_id, 2],
                    "seed": int(seed),
                    "steps": steps,
                    "cfg": cfg,
                    "sampler_name": "euler",
                    "scheduler": "simple",
                    "denoise": 1.0,
                },
            }
            wf[cat_id] = {
                "class_type": "LatentConcat",
                "inputs": {
                    "samples1": acc_latent_ref,
                    "samples2": [samp_id, 0],
                    "dim": "t",
                },
            }
            acc_latent_ref = [cat_id, 0]

        vae_dec_id = str(next_id)
        next_id += 1
        wf[vae_dec_id] = {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": acc_latent_ref,
                "vae": ["5", 0],
            },
        }
        frames_ref = [vae_dec_id, 0]

        if use_rife_vfi:
            rife_id = str(next_id)
            next_id += 1
            req_inputs = rife_schema.get("input", {}).get("required", {})
            rife_inputs = {
                "ckpt_name": "rife47.pth",
                "frames": frames_ref,
                "clear_cache_after_n_frames": 16,
                "multiplier": 2,
                "fast_mode": True,
                "ensemble": True,
                "scale_factor": 1.0,
            }
            if "dtype" in req_inputs:
                rife_inputs["dtype"] = "float32"
            if "torch_compile" in req_inputs:
                rife_inputs["torch_compile"] = False
            if "batch_size" in req_inputs:
                rife_inputs["batch_size"] = 1
            wf[rife_id] = {"class_type": "RIFE VFI", "inputs": rife_inputs}
            frames_ref = [rife_id, 0]

        save_id = str(next_id)
        wf[save_id] = {
            "class_type": "SaveImage",
            "inputs": {"images": frames_ref, "filename_prefix": "s2v_avatar"},
        }

        log(f"Submitting continuous Extend graph ({num_chunks} chunks, steps={steps}, cfg={cfg})...")
        t0 = time.time()
        resp = api_request("/prompt", {"prompt": wf}, timeout=30)
        prompt_id = resp["prompt_id"]

        history_entry = None
        while True:
            if comfy_proc.poll() is not None:
                log_fp.flush()
                raise RuntimeError(f"ComfyUI exited during render:\n{tail_log()}")
            hist = api_request(f"/history/{prompt_id}", timeout=30)
            if prompt_id in hist:
                history_entry = hist[prompt_id]
                break
            time.sleep(5)

        status_info = history_entry.get("status", {})
        if status_info.get("status_str") == "error":
            log_fp.flush()
            raise RuntimeError(
                f"ComfyUI execution error ({prompt_id}):\n"
                f"{json.dumps(status_info, ensure_ascii=False, indent=2)}\n"
                f"Log tail:\n{tail_log()}"
            )

        out_images = history_entry.get("outputs", {}).get(save_id, {}).get("images", [])
        if not out_images:
            raise RuntimeError(f"No output images returned: {history_entry}")
        log(f"ComfyUI graph finished in {time.time() - t0:.1f}s ({len(out_images)} frames)")

        tmp_seq_dir = "/content/tmp_seq_avatar"
        shutil.rmtree(tmp_seq_dir, ignore_errors=True)
        os.makedirs(tmp_seq_dir, exist_ok=True)
        created_frames = []
        for f_idx, img_meta in enumerate(out_images):
            sub = img_meta.get("subfolder", "")
            src_png = (
                os.path.join(comfy_output_dir, sub, img_meta["filename"])
                if sub
                else os.path.join(comfy_output_dir, img_meta["filename"])
            )
            created_frames.append(src_png)
            os.symlink(src_png, os.path.join(tmp_seq_dir, f"frame_{f_idx:05d}.png"))

        if use_rife_vfi:
            # Compensate Wan 2.1 VAE 4N-3 temporal offset (-3 frames @ 16fps = -6 frames @ 32fps = -187.5ms)
            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-framerate", "32",
                "-i", os.path.join(tmp_seq_dir, "frame_%05d.png"),
                "-i", selected_audio,
                "-vf", "tpad=start=6:start_mode=clone",
                "-shortest",
                "-r", "32", "-vsync", "cfr",
                "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                final_mp4,
            ]
        else:
            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-framerate", "16",
                "-i", os.path.join(tmp_seq_dir, "frame_%05d.png"),
                "-i", selected_audio,
                "-shortest",
                "-vf", "tpad=start=3:start_mode=clone,minterpolate=fps=32:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
                "-r", "32", "-vsync", "cfr",
                "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                final_mp4,
            ]

        subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        shutil.rmtree(tmp_seq_dir, ignore_errors=True)
        for png in created_frames:
            if os.path.exists(png):
                os.remove(png)

        final_mb = os.path.getsize(final_mp4) / (1024 * 1024)
        log(f"DONE! Final {width}x{height} 32fps video: {final_mp4} ({final_mb:.2f} MB)")
    finally:
        if comfy_proc.poll() is None:
            comfy_proc.terminate()
            try:
                comfy_proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                comfy_proc.kill()
        log_fp.close()


if __name__ == "__main__":
    main()
