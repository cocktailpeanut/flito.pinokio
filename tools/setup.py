"""Prepare FLiTo and install its runtime. No models are bundled."""
from pathlib import Path
import os, platform, sys, subprocess, shutil, re, argparse

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
STAMP = ROOT / ".installed"
COMMIT = "cbdd9908585873f54b64ce175fd70406ee18fa3c"
URL = "https://github.com/apple-aiml-research/ml-flito.git"

def run(*args, cwd=ROOT, env=None):
    print("+", *map(str,args), flush=True)
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True)

def prepare():
    STAMP.unlink(missing_ok=True)
    if platform.system() == "Darwin" and platform.machine() != "arm64":
        raise SystemExit("Apple Silicon and macOS 14+ required; Intel Mac is unsupported.")
    if platform.system() not in {"Windows", "Darwin", "Linux"}:
        raise SystemExit("Unsupported OS")
    if not (APP / ".git").exists():
        if APP.exists():
            raise SystemExit("app exists but is not a Git checkout. Reset runtime or move the folder first.")
        run("git", "clone", "--no-checkout", URL, APP)
    current = subprocess.check_output(["git","rev-parse","HEAD"], cwd=APP, text=True).strip()
    if current != COMMIT or not (APP/"pyproject.toml").exists():
        run("git", "fetch", "origin", COMMIT, cwd=APP)
        run("git", "checkout", "--detach", COMMIT, cwd=APP)
    run("git", "submodule", "update", "--init", "--recursive", cwd=APP)
    print("Review the model license before pressing Start:", APP / "LICENSE_MODEL", flush=True)

def pixi():
    home = Path.home() / ".pixi" / "bin" / "pixi"
    return str(home) if home.exists() else shutil.which("pixi") or "pixi"

def set_arch():
    if platform.system() != "Linux": return
    try:
        caps = subprocess.check_output(["nvidia-smi","--query-gpu=compute_cap","--format=csv,noheader"],text=True).splitlines()
    except (OSError,subprocess.CalledProcessError):
        raise SystemExit("NVIDIA driver not detected. Install a CUDA 12.8-compatible driver and retry.")
    if not caps or any(not re.fullmatch(r"\d+\.\d+",c.strip()) for c in caps):
        raise SystemExit("Could not determine NVIDIA compute capability.")
    p = APP/"pyproject.toml"
    s = p.read_text(encoding="utf-8")
    arch = ";".join(sorted({"8.0","9.0","10.0",*(c.strip() for c in caps)}))
    p.write_text(re.sub(r'TORCH_CUDA_ARCH_LIST = "[^"]+"',f'TORCH_CUDA_ARCH_LIST = "{arch}"',s),encoding="utf-8")

def mtlgemm(env):
    """Optional upstream Metal FlexGEMM: faster SDF mesh decoding on Apple silicon. Best effort;
    without it upstream runs the mesh decoder's sparse convolutions with PyTorch."""
    if subprocess.run(["xcrun","-sdk","macosx","metal","-v"],capture_output=True).returncode != 0:
        print("Note: Xcode's Metal Toolchain is missing, so SDF meshes use the slower PyTorch path.",
              "Install it with `xcodebuild -downloadComponent MetalToolchain`, then Reinstall.",flush=True)
        return
    try: run(pixi(),"run","-e","infer","setup_mtlgemm",cwd=APP,env=env)
    except subprocess.CalledProcessError:
        print("Note: Metal FlexGEMM build failed; SDF meshes use the slower PyTorch path.",flush=True)

def unix():
    # Upstream's post-install runs pip inside its pixi (conda) env, which is not a venv; Pinokio's
    # shells set PIP_REQUIRE_VIRTUALENV=true, so pip would refuse.
    env = dict(os.environ, PIXI_ENV="infer", PIP_REQUIRE_VIRTUALENV="false")
    if platform.system() == "Darwin":
        run("xcode-select","-p")
        script = "env/setup_mac.sh"
    else:
        set_arch()
        script = "env/setup.sh"
    run("bash",script,cwd=APP,env=env)
    if platform.system() == "Darwin": mtlgemm(env)
    run(pixi(),"run","-e","infer","python",ROOT/"tools/verify_runtime.py",cwd=APP)
    STAMP.write_text(COMMIT,encoding="utf-8")

def windows():
    from install_windows import install
    env=install(APP,ROOT)
    run(sys.executable,ROOT/"tools/verify_runtime.py",cwd=APP,env=env)
    STAMP.write_text(COMMIT,encoding="utf-8")

def launch(port):
    if not STAMP.exists(): raise SystemExit("Install first.")
    run(pixi(),"run","-e","infer","python",ROOT/"tools/serve.py","--port",port,cwd=APP)

def reset():
    # Preserve scene assets and model download caches if possible. Never delete projects.
    STAMP.unlink(missing_ok=True)
    for path in (APP/".pixi", ROOT/"winenv", ROOT/"node_modules"):
        if path.exists(): shutil.rmtree(path)
    print("Runtime reset. Downloaded upstream source, checkpoints and projects retained.")

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["prepare","unix","windows","launch","reset"])
    parser.add_argument("--port",default="7860")
    args=parser.parse_args()
    if args.action=="launch": launch(args.port)
    else: globals()[args.action]()
