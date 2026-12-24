"""Parameterized LatentSync 1.6 batch lip-sync runner for Colab L4/G4/A100.

Reads `/content/ls_inputs.tar` (`in_video/avatar_part*.mp4`, `in_audio/avatar_part*.wav`,
optional `ls_config.json`) and writes `/content/ls_outputs.tar` + `/content/ls_summary.json`.
"""
import gc
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time


def log(msg):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def part_sort_key(path):
    base = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r"(\d+)$", base)
    return (int(m.group(1)) if m else 999999, base)


def run_cmd(cmd, cwd=None, env=None, check=True, tail_on_err=80):
    log(f"$ {' '.join(cmd)}")
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    lines = []
    for line in proc.stdout:
        s = line.rstrip("\n")
        lines.append(s)
        if len(lines) > 2000:
            lines = lines[-1000:]
        if not s.startswith("\r") and ("%" not in s or "100%" in s or "it/s" in s):
            print(s, flush=True)
    ret = proc.wait()
    if check and ret != 0:
        log(f"--- FAILED (exit {ret}), last {tail_on_err} lines ---")
        for l in lines[-tail_on_err:]:
            print(l, flush=True)
        raise subprocess.CalledProcessError(ret, cmd)
    return ret


def ensure_system():
    os.environ["MPLBACKEND"] = "Agg"
    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    os.environ.pop("HF_HUB_ENABLE_HF_TRANSFER", None)
    if shutil.which("uv") is None:
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "-U", "uv"])
    run_cmd(["apt-get", "-qq", "update"], check=False)
    run_cmd(
        ["apt-get", "-qq", "install", "-y", "libgl1", "ffmpeg", "build-essential", "g++"],
        check=False,
    )


def setup_latentsync():
    repo_dir = "/content/LatentSync"
    venv_dir = "/content/venv_latentsync"
    py = os.path.join(venv_dir, "bin", "python")

    if not os.path.exists(repo_dir):
        run_cmd(["git", "clone", "-q", "https://github.com/bytedance/LatentSync.git", repo_dir])

    if not os.path.exists(venv_dir):
        run_cmd(["uv", "venv", "--python", "3.10", venv_dir])

    run_cmd([
        "uv", "pip", "install", "--python", py,
        "torch==2.5.1", "torchvision==0.20.1", "torchaudio==2.5.1",
        "--index-url", "https://download.pytorch.org/whl/cu121",
    ])
    run_cmd([
        "uv", "pip", "install", "--python", py,
        "setuptools<70", "wheel", "cython", "numpy==1.26.4",
    ])
    run_cmd([
        "uv", "pip", "install", "--python", py,
        "diffusers==0.32.2", "transformers==4.48.0", "decord==0.6.0",
        "accelerate==0.26.1", "einops==0.7.0", "omegaconf==2.3.0",
        "opencv-python==4.9.0.80", "mediapipe>=0.10.14,<0.10.22", "python_speech_features==0.6",
        "librosa==0.10.1", "scenedetect==0.6.1", "ffmpeg-python==0.2.0",
        "imageio==2.31.1", "imageio-ffmpeg==0.5.1", "lpips==0.1.4",
        "face-alignment==1.4.1", "huggingface-hub==0.30.2", "numpy==1.26.4",
        "kornia==0.8.0", "onnxruntime-gpu==1.21.0", "DeepCache==0.1.1",
        "soundfile", "albumentations", "onnx", "scikit-image", "easydict", "prettytable",
    ])
    run_cmd([
        "uv", "pip", "install", "--python", py, "--no-build-isolation",
        "insightface==0.7.3",
    ])

    dl_code = (
        "from huggingface_hub import hf_hub_download\n"
        "hf_hub_download('ByteDance/LatentSync-1.6', 'whisper/tiny.pt', local_dir='checkpoints')\n"
        "hf_hub_download('ByteDance/LatentSync-1.6', 'latentsync_unet.pt', local_dir='checkpoints')\n"
        "print('LatentSync-1.6 checkpoints ready', flush=True)\n"
    )
    run_cmd([py, "-c", dl_code], cwd=repo_dir)

    inf_path = os.path.join(repo_dir, "scripts", "inference.py")
    with open(inf_path, "r", encoding="utf-8") as f:
        inf_src = f.read()
    if "enable_slicing" not in inf_src and "pipeline = LipsyncPipeline(" in inf_src:
        call_marker = "    pipeline("
        if call_marker in inf_src:
            inject = (
                "    import torch as _t\n"
                "    if hasattr(pipeline, 'vae'):\n"
                "        if hasattr(pipeline.vae, 'enable_slicing'): pipeline.vae.enable_slicing()\n"
                "        if hasattr(pipeline.vae, 'enable_tiling'): pipeline.vae.enable_tiling()\n"
                "    _t.cuda.empty_cache()\n"
            )
            inf_src = inf_src.replace(call_marker, inject + call_marker, 1)
            with open(inf_path, "w", encoding="utf-8") as f:
                f.write(inf_src)

    pipe_path = os.path.join(repo_dir, "latentsync", "pipelines", "lipsync_pipeline.py")
    with open(pipe_path, "r", encoding="utf-8") as f:
        pipe_src = f.read()
    for old_line, var_name in (
        ("masked_image_latents = self.vae.encode(masked_image).latent_dist.sample(generator=generator)", "masked_image"),
        ("ref_image_latents = self.vae.encode(ref_image).latent_dist.sample(generator=generator)", "ref_image"),
    ):
        new_line = (
            f"{var_name}_latents = __import__('torch').cat(["
            f"self.vae.encode({var_name}[i:i+2]).latent_dist.sample(generator=generator) "
            f"for i in range(0, {var_name}.shape[0], 2)], dim=0)"
        )
        if old_line in pipe_src:
            pipe_src = pipe_src.replace(old_line, new_line)
    with open(pipe_path, "w", encoding="utf-8") as f:
        f.write(pipe_src)

    return repo_dir, py


def ffprobe_duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        text=True,
    ).strip()
    return float(out)


def main():
    t_all = time.time()
    if os.path.exists("/content/ls_inputs.tar"):
        log("Extracting /content/ls_inputs.tar -> /content/")
        with tarfile.open("/content/ls_inputs.tar", "r") as tf:
            tf.extractall("/content/")

    cfg = {}
    if os.path.exists("/content/ls_config.json"):
        with open("/content/ls_config.json", "r", encoding="utf-8") as f:
            cfg = json.load(f)
    steps = str(cfg.get("inference_steps", 20))
    guidance = str(cfg.get("guidance_scale", 1.5))

    ensure_system()
    repo_dir, py = setup_latentsync()

    tmp_dir = "/content/tmp_ls"
    out_dir = "/content/out_avatars"
    os.makedirs(tmp_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    in_vids = sorted(glob.glob("/content/in_video/avatar_part*.mp4"), key=part_sort_key)
    if not in_vids:
        raise FileNotFoundError("No /content/in_video/avatar_part*.mp4 found")

    summary = {}
    for idx, in_vid in enumerate(in_vids, 1):
        t0 = time.time()
        base = os.path.splitext(os.path.basename(in_vid))[0]
        in_wav = f"/content/in_audio/{base}.wav"
        in_25 = f"{tmp_dir}/{base}_25fps.mp4"
        raw_out = f"{tmp_dir}/{base}_raw.mp4"
        final_out = f"{out_dir}/{base}.mp4"

        log(f"=== Processing {base} ({idx}/{len(in_vids)}) ===")
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-i", in_vid,
            "-vf", "tpad=stop_mode=clone:stop_duration=0.20",
            "-r", "25", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p",
            "-an", in_25,
        ])
        run_cmd(
            [
                py, "-m", "scripts.inference",
                "--unet_config_path", "configs/unet/stage2_512.yaml",
                "--inference_ckpt_path", "checkpoints/latentsync_unet.pt",
                "--inference_steps", steps,
                "--guidance_scale", guidance,
                "--enable_deepcache",
                "--video_path", in_25,
                "--audio_path", in_wav,
                "--video_out_path", raw_out,
            ],
            cwd=repo_dir,
        )

        wav_dur = ffprobe_duration(in_wav)
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-i", raw_out, "-i", in_wav,
            "-filter_complex", "[0:v]tpad=stop_mode=clone:stop_duration=0.15,fps=30[vout]",
            "-map", "[vout]", "-map", "1:a:0",
            "-t", f"{wav_dur:.4f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            final_out,
        ])
        out_dur = ffprobe_duration(final_out)
        summary[base] = {
            "wav_dur": round(wav_dur, 4),
            "out_dur": round(out_dur, 4),
            "size_mb": round(os.path.getsize(final_out) / (1024 * 1024), 2),
            "elapsed_s": round(time.time() - t0, 1),
        }
        gc.collect()

    tar_path = "/content/ls_outputs.tar"
    with tarfile.open(tar_path, "w") as tf:
        for in_vid in in_vids:
            base = os.path.basename(in_vid)
            tf.add(f"{out_dir}/{base}", arcname=base)

    summary["total_elapsed_s"] = round(time.time() - t_all, 1)
    summary["tar_mb"] = round(os.path.getsize(tar_path) / (1024 * 1024), 2)
    with open("/content/ls_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    log(f"ALL {len(in_vids)} PARTS COMPLETE in {summary['total_elapsed_s']}s -> {tar_path}")


if __name__ == "__main__":
    main()
