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
    """macOS: Apple's pinned Pixi environment. (Linux installs from prebuilt wheels: see linux().)"""
    if platform.system() != "Darwin": raise SystemExit("The Pixi install is for macOS; Linux uses `setup.py linux`.")
    # Upstream's post-install runs pip inside its pixi (conda) env, which is not a venv; Pinokio's
    # shells set PIP_REQUIRE_VIRTUALENV=true, so pip would refuse.
    env = dict(os.environ, PIXI_ENV="infer", PIP_REQUIRE_VIRTUALENV="false")
    run("xcode-select","-p")
    run("bash","env/setup_mac.sh",cwd=APP,env=env)
    mtlgemm(env)
    run(pixi(),"run","-e","infer","python",ROOT/"tools/verify_runtime.py",cwd=APP)
    STAMP.write_text(COMMIT,encoding="utf-8")

def linux():
    from install_linux import install
    env=install(APP,ROOT)
    run(sys.executable,ROOT/"tools/verify_runtime.py",cwd=APP,env=env)
    STAMP.write_text(COMMIT,encoding="utf-8")

def quiet_activate_hooks():
    """Conda's vs2017 and cuda-nvcc activation hooks start with `@echo on`. In Pinokio's shell the
    prompt lines they echo look like the command already finished, so start.js stops before
    serve.py runs. Turn their echo off; nothing else in the hooks changes."""
    for bat in (Path(sys.prefix)/"etc"/"conda"/"activate.d").glob("*.bat"):
        data=bat.read_bytes()
        if data[:8].lower()==b"@echo on":
            bat.write_bytes(b"@echo off"+data[8:])
            print("Quieted activation hook:",bat.name,flush=True)

def windows():
    from install_windows import install
    env=install(APP,ROOT)
    quiet_activate_hooks()
    run(sys.executable,ROOT/"tools/verify_runtime.py",cwd=APP,env=env)
    STAMP.write_text(COMMIT,encoding="utf-8")

def launch(port):
    if not STAMP.exists(): raise SystemExit("Install first.")
    run(pixi(),"run","-e","infer","python",ROOT/"tools/serve.py","--port",port,cwd=APP)

def reset():
    # Preserve scene assets and model download caches if possible. Never delete projects.
    STAMP.unlink(missing_ok=True)
    for path in (APP/".pixi", ROOT/"winenv", ROOT/"linuxenv", ROOT/"node_modules"):
        if path.exists(): shutil.rmtree(path)
    print("Runtime reset. Downloaded upstream source, checkpoints and projects retained.")

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["prepare","unix","linux","windows","launch","reset"])
    parser.add_argument("--port",default="7860")
    args=parser.parse_args()
    if args.action=="launch": launch(args.port)
    else: globals()[args.action]()
