"""Check, before installing anything, that this machine has an NVIDIA GPU FLiTo can run on.

FLiTo runs in bfloat16 and its attention kernels (xFormers, flash-attn) need compute capability 8.0+
(Ampere: RTX 30 series, A-series, A10/L4 and newer); its models need about 12 GB of GPU memory.
The last line printed is a marker install.js reads: FLITO_GPU_OK, FLITO_GPU_NOGPU, FLITO_GPU_DRIVER,
FLITO_GPU_OLD or FLITO_GPU_VRAM. Standard library only: it runs before any environment exists."""
import subprocess

MIN_CAP = 8.0
MIN_MIB = 11000  # 12 GB cards report about 12288 MiB; 10 GB cards (10240 MiB) cannot load the models

def query():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,compute_cap,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None, "nvidia-smi was not found, so no NVIDIA GPU or driver is installed."
    if out.returncode != 0:
        if "compute_cap" in (out.stdout + out.stderr):
            return [], "the NVIDIA driver is too old to report compute capability; update it (R570 or newer)."
        return None, "nvidia-smi did not report a GPU: " + (out.stderr or out.stdout).strip()[:200]
    gpus = []
    for line in out.stdout.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 3:
            try: gpus.append((parts[0], float(parts[1]), int(float(parts[2]))))
            except ValueError: pass
    return gpus, ""

def main():
    gpus, problem = query()
    if gpus is None:
        print("No NVIDIA GPU detected:", problem)
        return "NOGPU"
    if not gpus:
        print("Could not read the GPU:", problem or "nvidia-smi listed no GPUs.")
        return "DRIVER" if problem else "NOGPU"
    for name, cap, mib in gpus:
        print(f"GPU: {name}, compute capability {cap:.1f}, {mib / 1024:.1f} GB")
    new = [g for g in gpus if g[1] >= MIN_CAP]
    if not new:
        print(f"FLiTo needs compute capability {MIN_CAP:.1f} or newer (RTX 30 series / Ampere or newer). "
              "Older cards such as the T4, V100 and RTX 20 series lack the bfloat16 support it uses.")
        return "OLD"
    if not [g for g in new if g[2] >= MIN_MIB]:
        print("FLiTo needs about 12 GB of GPU memory; its models alone take about 8.3 GB plus CUDA's overhead.")
        return "VRAM"
    return "OK"

if __name__ == "__main__":
    try: result = main()
    except Exception as e:  # never leave install.js waiting for a marker
        print("GPU check could not run:", type(e).__name__, e)
        result = "NOGPU"
    print(f"FLITO_GPU_{result}", flush=True)
