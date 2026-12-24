"""Parameterized incremental IndexTTS2 (Qwen-Emo) + Resemble Enhance runner for Colab T4.

Reads `/content/tts_job.json` (containing only dirty segments + synthesis parameters)
and `/content/ref_30s.wav`, then packs `/content/tts_bundle.tar.gz`.
"""
import importlib.util
import json
import os
import subprocess
import sys
import types
import wave


def log(msg):
    print(msg, flush=True)


def run_cmd(cmd, cwd=None, check=True):
    log(f"$ {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=cwd, check=check)


def main():
    os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    with open("/content/tts_job.json", "r", encoding="utf-8") as f:
        job = json.load(f)

    segments = job.get("segments", [])
    if not segments:
        log("No segments to synthesize. Exiting.")
        return

    params = job.get("params", {})
    emo_prompt_text = params.get("emo_prompt", "真诚自然，条理清晰，吐字清楚，节奏利落")
    emo_alpha = float(params.get("emo_alpha", 0.58))
    interval_silence = int(params.get("interval_silence", 115))
    temperature = float(params.get("temperature", 0.70))
    top_p = float(params.get("top_p", 0.80))
    top_k = int(params.get("top_k", 24))
    enhance_nfe = int(params.get("enhance_nfe", 64))
    enhance_lambd = float(params.get("enhance_lambd", 0.80))
    enhance_tau = float(params.get("enhance_tau", 0.45))

    ref_input = "/content/ref_30s.wav"
    ref_wav = "/content/ref_voice_24k.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", ref_input, "-ac", "1", "-ar", "24000", "-vn", ref_wav],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    ckpt_dir = "/content/indextts2_ckpt"
    os.makedirs(ckpt_dir, exist_ok=True)
    w2v_dir = os.path.join(ckpt_dir, "hf_cache", "w2v-bert-2.0")

    run_cmd([sys.executable, "-m", "pip", "install", "-q", "-U", "huggingface_hub", "hf_transfer"])
    os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
    from huggingface_hub import snapshot_download

    if not all(os.path.isfile(os.path.join(ckpt_dir, f)) for f in ["config.yaml", "gpt.pth", "s2mel.pth"]):
        log("Downloading IndexTeam/IndexTTS-2...")
        snapshot_download(repo_id="IndexTeam/IndexTTS-2", local_dir=ckpt_dir)
    elif not os.path.isdir(os.path.join(ckpt_dir, "qwen0.6bemo4-merge")):
        snapshot_download(
            repo_id="IndexTeam/IndexTTS-2",
            local_dir=ckpt_dir,
            allow_patterns=["qwen0.6bemo4-merge/*"],
        )
    if not os.path.isfile(os.path.join(w2v_dir, "preprocessor_config.json")):
        log("Downloading facebook/w2v-bert-2.0...")
        snapshot_download(repo_id="facebook/w2v-bert-2.0", local_dir=w2v_dir)

    repo_dir = "/content/index-tts"
    if not os.path.exists(repo_dir):
        run_cmd(["git", "clone", "-q", "https://github.com/index-tts/index-tts.git", repo_dir])

    run_cmd([sys.executable, "-m", "pip", "install", "-q", "-U", "uv"])
    venv_python = os.path.join(repo_dir, ".venv", "bin", "python")
    if not os.path.exists(venv_python):
        run_cmd(["uv", "sync"], cwd=repo_dir)

    out_raw_dir = "/content/tts_raw"
    out_enh_dir = "/content/tts_enhanced"
    os.makedirs(out_raw_dir, exist_ok=True)
    os.makedirs(out_enh_dir, exist_ok=True)

    infer_script = "/content/run_batch_indextts2.py"
    infer_code = f"""
import inspect, json, os, sys, wave
sys.path.insert(0, {repo_dir!r})
from indextts.infer_v2 import IndexTTS2

with open("/content/tts_job.json", "r", encoding="utf-8") as f:
    job = json.load(f)

tts = IndexTTS2(
    cfg_path={os.path.join(ckpt_dir, "config.yaml")!r},
    model_dir={ckpt_dir!r},
    use_fp16=True,
    use_cuda_kernel=False,
    use_qwen_emo=True,
)

sig = inspect.signature(tts.infer)
for seg in job["segments"]:
    sid = seg["id"]
    txt = seg["tts_text"].strip()
    out_wav = os.path.join({out_raw_dir!r}, f"{{sid}}.wav")
    kwargs = dict(
        spk_audio_prompt={ref_wav!r},
        text=txt,
        output_path=out_wav,
        emo_audio_prompt=None,
        interval_silence={interval_silence},
        temperature={temperature},
        top_p={top_p},
        top_k={top_k},
        verbose=False,
    )
    if "use_emo_text" in sig.parameters:
        kwargs["use_emo_text"] = True
    if "emo_text" in sig.parameters:
        kwargs["emo_text"] = seg.get("emo_prompt") or {emo_prompt_text!r}
    if "emo_alpha" in sig.parameters:
        kwargs["emo_alpha"] = float(seg.get("emo_alpha", {emo_alpha}))
    print(f"=== Synthesizing {{sid}} ({{len(txt)}} chars) ===", flush=True)
    tts.infer(**kwargs)
    with wave.open(out_wav, "rb") as wf:
        dur = wf.getnframes() / float(wf.getframerate())
    print(f"  -> {{out_wav}}: {{dur:.2f}}s", flush=True)
"""
    with open(infer_script, "w", encoding="utf-8") as f:
        f.write(infer_code)

    os.environ.pop("HF_HUB_ENABLE_HF_TRANSFER", None)
    proc = subprocess.Popen(
        [venv_python, infer_script],
        cwd=repo_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    for line in proc.stdout:
        print(line, end="", flush=True)
    if proc.wait() != 0:
        raise RuntimeError("IndexTTS2 batch failed")

    if importlib.util.find_spec("resemble_enhance") is None:
        run_cmd([
            sys.executable, "-m", "pip", "install", "-q",
            "omegaconf", "librosa", "soundfile", "resampy", "scipy", "rich", "tabulate", "tqdm", "ptflops",
        ])
        run_cmd([
            sys.executable, "-m", "pip", "install", "-q", "--no-deps",
            "git+https://github.com/resemble-ai/resemble-enhance.git",
        ])

    spec = importlib.util.find_spec("resemble_enhance")
    cfm_path = os.path.join(os.path.dirname(spec.origin), "enhancer", "lcfm", "cfm.py")
    with open(cfm_path, "r", encoding="utf-8") as cf:
        cfm_src = cf.read()
    old_line = "a = float(scipy.optimize.fsolve(lambda a: h(1 / n, a) - 0.5, x0=0))"
    new_line = "a = float(np.asarray(scipy.optimize.fsolve(lambda a: h(1 / n, a) - 0.5, x0=0)).item())"
    if old_line in cfm_src:
        with open(cfm_path, "w", encoding="utf-8") as cf:
            cf.write(cfm_src.replace(old_line, new_line))

    if "deepspeed" not in sys.modules:
        ds_stub = types.ModuleType("deepspeed")
        ds_stub.__path__ = []
        ds_stub.DeepSpeedConfig = object
        ds_stub.initialize = lambda *a, **kw: None
        ds_acc = types.ModuleType("deepspeed.accelerator")
        ds_acc.get_accelerator = lambda: types.SimpleNamespace(device_name=lambda: "cuda", set_device=lambda *a: None)
        ds_rt = types.ModuleType("deepspeed.runtime")
        ds_rt.__path__ = []
        ds_rt_eng = types.ModuleType("deepspeed.runtime.engine")
        ds_rt_eng.DeepSpeedEngine = object
        ds_rt_utils = types.ModuleType("deepspeed.runtime.utils")
        ds_rt_utils.clip_grad_norm_ = lambda *a, **kw: None
        sys.modules["deepspeed"] = ds_stub
        sys.modules["deepspeed.accelerator"] = ds_acc
        sys.modules["deepspeed.runtime"] = ds_rt
        sys.modules["deepspeed.runtime.engine"] = ds_rt_eng
        sys.modules["deepspeed.runtime.utils"] = ds_rt_utils

    import numpy as np
    import soundfile as sf
    import torch
    from resemble_enhance.enhancer.inference import enhance

    device = "cuda" if torch.cuda.is_available() else "cpu"
    summary = []
    for seg in segments:
        sid = seg["id"]
        in_wav = os.path.join(out_raw_dir, f"{sid}.wav")
        out_wav = os.path.join(out_enh_dir, f"{sid}.wav")
        data, sr = sf.read(in_wav, dtype="float32")
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        dwav = torch.from_numpy(data)
        hwav, new_sr = enhance(
            dwav, sr, device, nfe=enhance_nfe, solver="midpoint", lambd=enhance_lambd, tau=enhance_tau
        )
        out_np = hwav.cpu().numpy().astype(np.float32)
        peak = float(np.max(np.abs(out_np)))
        if peak > 1e-6:
            # Leave -1 dBFS headroom before PCM16 write to prevent clipping
            out_np = out_np * (0.89125 / peak)
        sf.write(out_wav, out_np, new_sr, subtype="PCM_16")
        dur = len(out_np) / float(new_sr)
        summary.append({"id": sid, "duration": round(dur, 4), "sr": new_sr})
        log(f"Enhanced {sid}: {dur:.2f}s (sr={new_sr}, peak={peak:.3f}->0.891)")

    with open(os.path.join(out_enh_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    run_cmd(["tar", "-czf", "/content/tts_bundle.tar.gz", "-C", "/content", "tts_enhanced", "tts_raw"])
    log("ALL DONE! Bundle at /content/tts_bundle.tar.gz")


if __name__ == "__main__":
    main()
