"""Linux CUDA setup from prebuilt wheels, in Pinokio's linuxenv conda environment.

Upstream's env/setup.sh compiles nvdiffrast, flash-attn, pytorch3d, kaolin, torchsparse and fused-ssim
against its torch, which takes an hour or more. Every one the demo uses has a prebuilt wheel for
torch 2.9.1 + CUDA 12.8 + Python 3.11, so nothing here compiles CUDA code:
- nvdiffrast, pytorch3d: MiroPsota/torch_packages_builder (nvdiffrast at the commit pixi.lock pins)
- flash-attn: mjun0812/flash-attention-prebuild-wheels (no official cp311 wheel for torch 2.9)
- kaolin: FLiTo only needs kaolin.utils.testing.check_tensor; the stand-in in tools/kaolin_shim, as on macOS and Windows
- torchsparse, fused-ssim: skipped; the demo's mesh decoder uses spconv, and fused-ssim is only used by evaluation scripts
- spz: no Linux wheel; built from source best effort (the Studio always saves PLY, so the demo runs without it)
"""
import os, sys, subprocess, shutil
from pathlib import Path

TORCH = ["torch==2.9.1", "torchvision==0.24.1", "torchaudio==2.9.1"]  # PyPI's Linux wheels are CUDA 12.8
NVDIFFRAST = "https://github.com/MiroPsota/torch_packages_builder/releases/download/nvdiffrast-0.4.0%2B253ac4f/nvdiffrast-0.4.0%2B253ac4fpt2.9.1cu128-cp311-cp311-linux_x86_64.whl"
PYTORCH3D = "https://github.com/MiroPsota/torch_packages_builder/releases/download/pytorch3d-0.7.9%2Bd9839a9/pytorch3d-0.7.9%2Bd9839a9pt2.9.1cu128-cp311-cp311-linux_x86_64.whl"
FLASH_ATTN = "https://github.com/mjun0812/flash-attention-prebuild-wheels/releases/download/v0.9.0/flash_attn-2.8.3%2Bcu128torch2.9-cp311-cp311-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl"
SPZ = "git+https://github.com/nianticlabs/spz.git@855173912dee2a48cb539657f46c4ade775f48c9"  # zlib URL fix (#110)
# System libraries upstream's env/setup.sh installs for headless Open3D, unchanged
APT_PACKAGES = ["libosmesa6-dev", "xvfb", "libx11-6", "libxi6", "libxrender1", "libxrandr2", "libxfixes3", "libxkbcommon0",
                "libsm6", "libglu1-mesa", "libxxf86vm1", "libxcb1", "libxcb-xinerama0", "libfontconfig1", "libxshmfence1",
                "libwayland-client0", "libwayland-cursor0", "libwayland-egl1", "libpulse0", "libsndfile1"]

def install(app, root):
    if not sys.platform.startswith("linux"): raise RuntimeError("Linux installer requires Linux")
    if not shutil.which("nvidia-smi"): raise SystemExit("Install the NVIDIA driver (R570 or newer) and retry.")
    env = os.environ.copy()
    # pip runs inside the linuxenv conda env, which is not a venv; Pinokio's shells set PIP_REQUIRE_VIRTUALENV=true.
    env["PIP_REQUIRE_VIRTUALENV"] = "false"
    def run(cmd, check=True):
        print("+", *map(str, cmd), flush=True)
        return subprocess.run([str(c) for c in cmd], cwd=app, env=env, check=check).returncode == 0
    def pip(*args, check=True):
        return run([sys.executable, "-m", "pip", "install", *args], check=check)

    if shutil.which("apt-get"):
        prefix = [] if os.geteuid() == 0 else ["sudo"] if shutil.which("sudo") else None
        if prefix is None:
            print("Note: install these system packages yourself:", " ".join(APT_PACKAGES), flush=True)
        elif not (run(prefix + ["apt-get", "update"], check=False) and run(prefix + ["apt-get", "install", "-y", *APT_PACKAGES], check=False)):
            print("Note: could not install system packages; if Open3D fails to import, install:", " ".join(APT_PACKAGES), flush=True)
    else:
        print("Note: not a Debian/Ubuntu system; install the equivalents of:", " ".join(APT_PACKAGES), flush=True)

    pip("setuptools==80.10.2", "wheel==0.48.0", "packaging", "psutil", "numpy>=2")
    pip(*TORCH)
    pip("-e", app/"libraries"/"plibs", "-e", app/"libraries"/"blender_rendering", "-e", ".[infer,trellis]")
    # onnxruntime-gpu 1.27+ is built for CUDA 13; 1.26 is the last for CUDA 12 (as upstream's pixi.lock pins)
    pip("open3d==0.20.0", "onnxruntime-gpu[cuda,cudnn]==1.26.0", "spconv-cu126==2.3.8")
    pip("--no-deps", "xformers==0.0.33.post2")
    pip("--no-deps", NVDIFFRAST)
    pip("--no-deps", FLASH_ATTN)
    pip(PYTORCH3D)
    pip(root/"tools"/"kaolin_shim")
    if not pip(SPZ, check=False):
        print("Note: spz did not build (it needs a C++ compiler and CMake). FLiTo runs without it; only SPZ export is unavailable.", flush=True)
    print("Linux dependency install finished; import/GPU verification follows.", flush=True)
    return env
