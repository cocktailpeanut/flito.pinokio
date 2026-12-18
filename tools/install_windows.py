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
    pip("open3d","onnxruntime-gpu","spconv-cu126==2.3.8")
    pip("--no-deps","--only-binary=:all:","--index-url","https://download.pytorch.org/whl/cu128","xformers==0.0.33.post2")
    if any(float(cap)>=10.0 for cap in env["TORCH_CUDA_ARCH_LIST"].split(";") if cap):
        pip("--no-build-isolation","flash-attn==2.8.3.post2")
    pip("--no-build-isolation","git+https://github.com/facebookresearch/pytorch3d.git@590f1630a5c83e053d7f34af2b2c0b4cb3794282")
    pip("git+https://github.com/nianticlabs/spz.git@affd0ecea7fbb4c265ee119475af7ee5b2997482")
    # Kaolin for FlexiCubes. The native C++ build follows upstream's pinned source.
    kaolin=app/".win-build"/"kaolin"
    kaolin.parent.mkdir(exist_ok=True)
    if not kaolin.exists():
        subprocess.run(["git","clone","--recursive","https://github.com/NVIDIAGameWorks/kaolin.git",str(kaolin)],check=True,env=env)
    subprocess.run(["git","checkout","3915474ca2af92a569f6180c6a42efd92b17de26"],cwd=kaolin,check=True,env=env)
    subprocess.run(["git","submodule","update","--init","--recursive"],cwd=kaolin,check=True,env=env)
    pip("-r",kaolin/"tools"/"build_requirements.txt","-r",kaolin/"tools"/"viz_requirements.txt","-r",kaolin/"tools"/"requirements.txt")
    # Match the editable source install used by FLiTo on Linux.
    subprocess.run([sys.executable,"setup.py","develop"],cwd=kaolin,env=env,check=True)
    (Path(sys.prefix)/".flito-cuda-home").write_text(env["CUDA_HOME"],encoding="utf-8")
    print("Windows dependency build finished; import/GPU verification follows.",flush=True)
    return env
