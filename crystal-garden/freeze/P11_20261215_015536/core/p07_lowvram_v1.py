import os
import sys
import gc
import time
import logging
import inspect
from pathlib import Path

start = time.perf_counter()

model = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2]).resolve()
demo = Path(sys.argv[3]).resolve()

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

os.environ["TRITON_CACHE_DIR"] = str(
    demo / "outputs" / ".triton_cache"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)

import torch
import psutil
from PIL import Image
from gemlite.core import GemLiteLinearTriton

from backend_gpu import pipeline_gpu as pg
from backend_gpu import diffusion_klein as dk

assert torch.cuda.is_available()
assert torch.__version__ == "2.10.0+cu130"

prompt = (
    "A miniature bonsai tree in a black ceramic pot, "
    "surrounded by a lush tropical oil palm plantation "
    "at sunrise, cinematic lighting, realistic photography, "
    "intricate details, natural colors."
)

device = "cuda:0"
seed = 42
steps = 4
height = 512
width = 512
max_seq = 512

for name in [
    "_load_text_encoder",
    "_load_tokenizer",
    "_load_gemlite_transformer",
    "_load_vae",
    "_load_scheduler"
]:
    assert callable(getattr(pg, name, None)), name

original_encode = dk._encode_klein_qwen3_prompt

print("Backend:", pg.__file__)
print("Diffusion:", dk.__file__)
print("Forward signature:", inspect.signature(dk.diffusion_forward))

cache = demo / "outputs" / ".gemlite_cache" / "autotune.json"

if cache.is_file():
    GemLiteLinearTriton.load_config(
        str(cache), print_error=False
    )
    print("EXISTING GEMLITE CACHE RESTORED")

peaks = []

def memory(label):
    torch.cuda.synchronize()

    allocated = torch.cuda.memory_allocated() / 1048576
    reserved = torch.cuda.memory_reserved() / 1048576
    peak = torch.cuda.max_memory_allocated() / 1048576

    free, total = torch.cuda.mem_get_info()

    ram = psutil.Process().memory_info().rss / 1048576

    print(f"\n=== MEMORY: {label} ===", flush=True)
    print(f"CUDA allocated MiB: {allocated:.1f}")
    print(f"CUDA reserved MiB: {reserved:.1f}")
    print(f"CUDA peak allocated MiB: {peak:.1f}")
    print(f"CUDA reported free MiB: {free / 1048576:.1f}")
    print(f"Process RAM MiB: {ram:.1f}", flush=True)

    peaks.append(peak)
    return allocated

memory("INITIAL")

torch.cuda.reset_peak_memory_stats()

print("\n[1/5] LOAD TEXT ENCODER ONLY", flush=True)

t = time.perf_counter()

te_path = model / "text_encoder-hqq-4bit"

tokenizer = pg._load_tokenizer(str(te_path / "tokenizer"))

encoder = pg._load_text_encoder(
    te_path, device=device
)

encoder.eval()

torch.cuda.synchronize()

print("Encoder load seconds:", round(time.perf_counter() - t, 2))

memory("ENCODER LOADED")

print("\n[2/5] ENCODE PROMPT", flush=True)

t = time.perf_counter()

with torch.no_grad():
    embeds = original_encode(
        text_encoder=encoder,
        tokenizer=tokenizer,
        prompt=prompt,
        max_sequence_length=max_seq
    ).detach().cpu()

torch.cuda.synchronize()

assert torch.isfinite(embeds).all().item()

print("Embedding shape:", tuple(embeds.shape))
print("Embedding dtype:", embeds.dtype)
print("Encoding seconds:", round(time.perf_counter() - t, 2))

memory("ENCODING COMPLETE")

print("\n[3/5] RELEASE TEXT ENCODER", flush=True)

t = time.perf_counter()

del encoder

gc.collect()
torch.cuda.empty_cache()
torch.cuda.synchronize()

remaining = memory("ENCODER RELEASED")

print("Release seconds:", round(time.perf_counter() - t, 2))

if remaining > 512:
    raise RuntimeError(
        "Text encoder GPU release incomplete. "
        "Stop before loading transformer."
    )

print("TEXT ENCODER RELEASE PASS")

torch.cuda.reset_peak_memory_stats()

print("\n[4/5] LOAD TRANSFORMER AND VAE", flush=True)

t = time.perf_counter()

tr_path = model / "transformer-gemlite-int2"

transformer = pg._load_gemlite_transformer(
    tr_path, device=device
)

memory("TRANSFORMER LOADED")

vae = pg._load_vae(
    model / "vae", device=device
)

scheduler = pg._load_scheduler(tr_path)

torch.cuda.synchronize()

print("Transformer and VAE load seconds:",
      round(time.perf_counter() - t, 2))

memory("DIFFUSION MODELS READY")

print("\n[5/5] GENERATE WITH PRECOMPUTED EMBEDDINGS", flush=True)

def cached_encode(
    text_encoder,
    tokenizer,
    prompt,
    *,
    max_sequence_length
):
    assert max_sequence_length == max_seq

    print("REUSING PRECOMPUTED PROMPT EMBEDDINGS", flush=True)

    return embeds.to(device)

dk._encode_klein_qwen3_prompt = cached_encode

t = time.perf_counter()

try:
    with torch.no_grad():
        image = dk.diffusion_forward(
            transformer=transformer,
            text_encoder=None,
            tokenizer=tokenizer,
            vae=vae,
            prompt=prompt,
            height=height,
            width=width,
            num_steps=steps,
            seed=seed,
            max_sequence_length=max_seq,
            guidance=1.0,
            scheduler=scheduler
        )

    torch.cuda.synchronize()

finally:
    dk._encode_klein_qwen3_prompt = original_encode

print("Diffusion and VAE seconds:",
      round(time.perf_counter() - t, 2))

memory("GENERATION COMPLETE")

assert image.size == (512, 512)
assert image.mode == "RGB"

image.save(output, format="PNG")

with Image.open(output) as check:
    check.verify()

with Image.open(output) as check:
    check.load()
    assert check.size == (512, 512)

print("\n=== FINAL PERFORMANCE REPORT ===")
print("Total wall seconds:", round(time.perf_counter() - start, 2))
print("Maximum CUDA allocated MiB:", round(max(peaks), 2))

process_mem = psutil.Process().memory_info()

print("Process RAM MiB:", round(process_mem.rss / 1048576))

peak_ram = getattr(process_mem, "peak_wset", None)

if peak_ram is not None:
    print("Peak process RAM MiB:", round(peak_ram / 1048576))

print("PNG bytes:", output.stat().st_size)
print("Output:", output)

del transformer, vae, embeds
gc.collect()
torch.cuda.empty_cache()

memory("FINAL RELEASE")

print("\nIMAGE VALIDATION PASS")
print("P07.1 LOW VRAM GENERATION PASS")
