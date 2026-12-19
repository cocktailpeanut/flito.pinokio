"""Fail install rather than claim an unavailable GPU is working."""
import os, sys, runpy
from pathlib import Path
import torch
if sys.platform=="darwin":
    if not torch.backends.mps.is_available(): raise RuntimeError("Apple GPU unavailable")
    import mlx.core
else:
    if not torch.cuda.is_available(): raise RuntimeError("CUDA GPU unavailable; check drivers and PyTorch")
    print("CUDA:",torch.cuda.get_device_name(0), "VRAM GiB:",round(torch.cuda.get_device_properties(0).total_memory/2**30,1))
if sys.platform=="win32":
    os.environ["TORCHDYNAMO_DISABLE"]="1"
    os.environ["XFORMERS_FORCE_DISABLE_TRITON"]="1"  # no Triton on Windows; skip xFormers' warning traceback
    os.environ["ATTN_BACKEND"]="xformers"
    os.environ["SPARSE_ATTN_BACKEND"]="xformers"
    os.environ["SPARSE_BACKEND"]="spconv"
runpy.run_path(str(Path.cwd()/"demos/flito/fastapi_flito_demo.py"),run_name="flito_import_check")
print("FLiTo runtime import and GPU presence verified.")
