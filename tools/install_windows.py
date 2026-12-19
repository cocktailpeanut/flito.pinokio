"""Experimental native Windows CUDA setup. No WSL, Docker, or silent CPU fallback."""
import os, sys, subprocess, shutil
from pathlib import Path

def install(app, root):
    if sys.platform != "win32": raise RuntimeError("Windows installer requires Windows")
    env = os.environ.copy()
    # pip runs inside the winenv conda env, which is not a venv; Pinokio's shells set PIP_REQUIRE_VIRTUALENV=true.
    env["PIP_REQUIRE_VIRTUALENV"] = "false"
    if not shutil.which("nvidia-smi"): raise SystemExit("Install the NVIDIA display driver (CUDA 12.8 compatible) and retry.")
    # Prefer an existing CUDA 12.8 installation. Otherwise install into Pinokio's
    # isolated conda environment rather than modify the user's system CUDA.
    def cuda128():
        paths=[Path(env["CUDA_PATH_V12_8"])/"bin"/"nvcc.exe"] if env.get("CUDA_PATH_V12_8") else []
        paths.extend([Path(sys.prefix)/"Library"/"bin"/"nvcc.exe", Path(sys.prefix)/"bin"/"nvcc.exe"])
        if shutil.which("nvcc"): paths.append(Path(shutil.which("nvcc")))
        for candidate in paths:
            if candidate.is_file():
                try:
                    version=subprocess.check_output([str(candidate),"--version"],text=True,stderr=subprocess.STDOUT)
                    if "release 12.8" in version: return candidate
                except subprocess.CalledProcessError: pass
        return None
    nvcc=cuda128()
    if not nvcc:
        conda=env.get("CONDA_EXE") or shutil.which("conda")
        if conda:
            print("Installing CUDA 12.8 toolkit in the Winenv conda environment.",flush=True)
            subprocess.run([conda,"install","--yes","--prefix",sys.prefix,"-c","nvidia","-c","conda-forge","cuda-toolkit=12.8"],check=True,env=env)
            nvcc=cuda128()
        if not nvcc:
            raise SystemExit("CUDA 12.8 compiler not found. Install the CUDA Toolkit 12.8, restart Pinokio and retry.")
    env["PATH"]=str(nvcc.parent)+os.pathsep+env["PATH"]
    env["CUDA_PATH"]=str(nvcc.parent.parent)
    if not shutil.which("cl"):
        vswhere=Path(env.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Microsoft Visual Studio"/"Installer"/"vswhere.exe"
        if not vswhere.exists(): raise SystemExit("Install Visual Studio 2022 Build Tools with Desktop development with C++ and Windows SDK.")
        vs=subprocess.check_output([str(vswhere),"-latest","-products","*","-requires","Microsoft.VisualStudio.Component.VC.Tools.x86.x64","-property","installationPath"],text=True).strip()
        vc=Path(vs)/"VC"/"Auxiliary"/"Build"/"vcvars64.bat"
        if not vc.exists(): raise SystemExit("Visual Studio C++ x64 build tools not found.")
        lines=subprocess.check_output('call "'+str(vc)+'" >nul && set',shell=True,text=True,errors="replace").splitlines()
        for line in lines:
            if "=" in line and not line.startswith("="):
                key,value=line.split("=",1); env[key]=value
    env["DISTUTILS_USE_SDK"]="1"
    env["IGNORE_TORCH_VER"]="1"
    env["FORCE_CUDA"]="1"
    env["MAX_JOBS"]=env.get("MAX_JOBS","4")
    env["CUDA_HOME"]=str(nvcc.parent.parent)
    env["CUDA_PATH"]=env["CUDA_HOME"]
    env["PATH"]=str(nvcc.parent)+os.pathsep+env["PATH"]
    env["TORCH_CUDA_ARCH_LIST"]=";".join(dict.fromkeys(x.strip() for x in subprocess.check_output(["nvidia-smi","--query-gpu=compute_cap","--format=csv,noheader"],text=True).splitlines() if x.strip()))
    def pip(*args):
        cmd=[sys.executable,"-m","pip","install",*map(str,args)]
        print("+", *cmd, flush=True)
        subprocess.run(cmd,cwd=app,env=env,check=True)
    pip("setuptools==80.10.2","wheel==0.48.0","ninja","cmake","packaging","psutil","numpy>=2")
    pip("--index-url","https://download.pytorch.org/whl/cu128","torch==2.9.1","torchvision==0.24.1","torchaudio==2.9.1")
    pip("-e",str(app/"libraries"/"plibs"),"-e",str(app/"libraries"/"blender_rendering"),"-e",".[infer,trellis]")
    # onnxruntime-gpu 1.27+ is built for CUDA 13 (cublasLt64_13.dll); 1.26.0 is the last for CUDA 12,
    # so background removal can run on the GPU next to torch's CUDA 12.8.
    pip("open3d","onnxruntime-gpu==1.26.0","spconv-cu126==2.3.8")
    pip("--no-deps","--only-binary=:all:","--index-url","https://download.pytorch.org/whl/cu128","xformers==0.0.33.post2")
    if any(float(cap)>=10.0 for cap in env["TORCH_CUDA_ARCH_LIST"].split(";") if cap):
        # No official flash-attn wheel for torch 2.9; use the prebuilt one (mjun0812/flash-attention-prebuild-wheels,
        # built with the default archs incl. sm_100/sm_120) and only compile if that download fails.
        try:
            pip("https://github.com/mjun0812/flash-attention-prebuild-wheels/releases/download/v0.7.13/flash_attn-2.8.3%2Bcu128torch2.9-cp311-cp311-win_amd64.whl")
        except subprocess.CalledProcessError:
            print("Prebuilt flash-attn wheel unavailable; building from source.",flush=True)
            pip("--no-build-isolation","flash-attn==2.8.3.post2")
    # pytorch3d: Meta publishes no Windows wheels. Use the community prebuilt wheel for
    # torch 2.9.1 + cu128 + cp311 (MiroPsota/torch_packages_builder), and only compile the
    # commit FLiTo pins on Linux if that download fails.
    try:
        pip("https://github.com/MiroPsota/torch_packages_builder/releases/download/pytorch3d-0.7.9%2Bd9839a9/pytorch3d-0.7.9%2Bd9839a9pt2.9.1cu128-cp311-cp311-win_amd64.whl")
    except subprocess.CalledProcessError:
        print("Prebuilt pytorch3d wheel unavailable; building from source.",flush=True)
        pip("--no-build-isolation","git+https://github.com/facebookresearch/pytorch3d.git@590f1630a5c83e053d7f34af2b2c0b4cb3794282")
    # spz: no Windows wheel is published, and a source build links z.dll/zstd.dll that it does not ship.
    # wheels/ holds one built from upstream 8551739 (zlib URL fix, #110), zstd static, z.dll vendored by delvewheel.
    pip(root/"wheels"/"spz-1.1.0-cp311-cp311-win_amd64.whl")
    # kaolin: FLiTo only needs kaolin.utils.testing.check_tensor (TRELLIS flexicubes asserts), as on macOS,
    # and the CUDA build fails under MSVC; install the pure-Python stand-in in tools/kaolin_shim.
    pip(root/"tools"/"kaolin_shim")
    (Path(sys.prefix)/".flito-cuda-home").write_text(env["CUDA_HOME"],encoding="utf-8")
    print("Windows dependency build finished; import/GPU verification follows.",flush=True)
    return env
