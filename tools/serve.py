"""Mount the local Studio frontend on the original FLiTo FastAPI server.
The upstream checkpoint, generation, and mesh decoding code remains unchanged.
"""
from pathlib import Path
import argparse, os, runpy, sys, shutil, re, json, threading
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "app"
ASSETS = UPSTREAM / "results" / "viewer_assets"
PROJECTS = ROOT / "projects"
KEPT = PROJECTS / "assets"

class Revalidated(StaticFiles):
    """Without a Cache-Control header browsers guess how long to keep a file, so after an
    update they can pair the new page with an old stylesheet or script. no-cache makes them
    check the ETag on every load; unchanged files still come back as a cheap 304."""
    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response

def mount_studio(app: FastAPI, source_assets=ASSETS, kept_assets=KEPT, mock=False):
    kept_assets.mkdir(parents=True, exist_ok=True)
    app.mount("/studio/static", Revalidated(directory=ROOT/"studio"), name="studio-static")
    app.mount("/studio/vendor/three", StaticFiles(directory=ROOT/"node_modules"/"three"), name="three")
    app.mount("/studio/vendor/spark", StaticFiles(directory=ROOT/"node_modules"/"@sparkjsdev"/"spark"/"dist"), name="spark")
    app.mount("/studio/objects", StaticFiles(directory=kept_assets), name="objects")

    @app.get("/studio",include_in_schema=False)
    def redirect(): return RedirectResponse("/studio/")
    @app.get("/studio/",include_in_schema=False)
    def studio():
        # Version the entry files by their modification time, so copies a browser cached before
        # the no-cache header existed are replaced too.
        html=(ROOT/"studio"/"index.html").read_text(encoding="utf-8")
        for name in ("style.css","app.js"):
            version=int((ROOT/"studio"/name).stat().st_mtime)
            html=html.replace(f'"/studio/static/{name}"',f'"/studio/static/{name}?v={version}"')
        return HTMLResponse(html,headers={"Cache-Control":"no-store"})
    @app.get("/studio/api/info")
    def info(): return {"mock":mock,"license":"Research only — Apple FLiTo model license"}
    scene_file=kept_assets.parent/"scene.json"
    scene_lock=threading.Lock()
    @app.get("/studio/api/scene")
    def load_scene():
        with scene_lock:
            return json.loads(scene_file.read_text(encoding="utf-8")) if scene_file.is_file() else None
    @app.put("/studio/api/scene")
    async def save_scene(request: Request):
        # Validate basic manifest shape and cap local disk writes.
        raw=await request.body()
        if len(raw)>8*1024*1024: raise HTTPException(413,"Scene manifest exceeds 8 MB")
        try: value=json.loads(raw)
        except (ValueError,UnicodeError): raise HTTPException(400,"Invalid scene JSON")
        if not isinstance(value,dict) or value.get("format")!="flito-studio" or value.get("version")!=1 or not isinstance(value.get("objects"),list) or len(value["objects"])>200:
            raise HTTPException(400,"Invalid scene manifest")
        with scene_lock:
            temp=scene_file.with_suffix(".tmp")
            temp.write_bytes(raw)
            os.replace(temp,scene_file)
        return {"saved":True}
    @app.post("/studio/api/keep/{filename}")
    def keep(filename: str):
        if not re.fullmatch(r"[\w.-]+\.(ply|spz|glb)",filename,flags=re.ASCII):
            raise HTTPException(400,"Invalid generated asset name")
        src=source_assets/filename
        dst=kept_assets/filename
        if not dst.is_file():
            if not src.is_file(): raise HTTPException(404,"Generated asset no longer available")
            temp=dst.with_suffix(dst.suffix+".tmp")
            shutil.copyfile(src,temp)
            os.replace(temp,dst)
        return {"url":"/studio/objects/"+filename,"filename":filename}

def persist_tokens(app):
    """Capture upstream's own generated CPU latent so mesh decoding still works
    after restart or eviction. Only read locally created tensor files."""
    route=next(r for r in app.routes if getattr(r,"path",None)=="/generate-stream")
    g=route.endpoint.__globals__
    remember,read=g["remember_result"],g["stored_result"]
    folder=PROJECTS/"tokens"
    folder.mkdir(parents=True,exist_ok=True)
    def save(*args,**kwargs):
        result_id=remember(*args,**kwargs)
        output=kwargs["output_dir"] if "output_dir" in kwargs else args[2]
        path=folder/(result_id+".pt")
        tmp=path.with_suffix(".tmp")
        shutil.copyfile(Path(output)/"latent.pt",tmp)
        os.replace(tmp,path)
        return result_id
    def restore(result_id):
        value=read(result_id)
        if value is not None: return value
        if not re.fullmatch(r"[a-f0-9]{12}",result_id): return None
        path=folder/(result_id+".pt")
        if not path.is_file(): return None
        import torch
        return torch.load(path,map_location="cpu",weights_only=True)
    g["remember_result"]=save
    g["stored_result"]=restore

def gpu_gib():
    """Total memory of the CUDA card FLiTo runs on, in GiB, or None without CUDA (e.g. macOS)."""
    import torch
    return torch.cuda.get_device_properties(0).total_memory/2**30 if torch.cuda.is_available() else None

def memory_args():
    """Fit FLiTo on smaller CUDA cards. Its SDF mesh step peaks at about 12 GB of PyTorch memory with
    FlexiCubes on the GPU (about 10 GB on the CPU), plus CUDA's overhead and the desktop; background
    removal on CUDA takes about 1 GB more."""
    gib=gpu_gib()
    if gib is None: return []
    extra=[]
    if gib<15:  # 12 GB-class cards
        print("GPU under 16 GB: running FlexiCubes on the CPU so SDF meshes fit (2-3 s slower per mesh).",flush=True)
        extra+=["--sdf_mesh_flexicubes_device","cpu"]
    if gib<17:  # 12 and 16 GB-class cards
        print("GPU of 16 GB or less: background removal runs on the CPU to save about 1 GB (about 0.5 s slower per image).",flush=True)
        extra+=["--rembg_device","cpu"]
    return extra

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=7860)
    args=p.parse_args()
    if not (ROOT/".installed").exists(): raise SystemExit("Install FLiTo first.")
    if sys.platform=="win32":
        cuda_home=Path(sys.prefix)/".flito-cuda-home"
        if cuda_home.is_file():
            home=cuda_home.read_text(encoding="utf-8").strip()
            os.environ["CUDA_HOME"]=home
            os.environ["CUDA_PATH"]=home
            os.environ["PATH"]=str(Path(home)/"bin")+os.pathsep+os.environ["PATH"]
        os.environ.setdefault("TORCHDYNAMO_DISABLE","1")
        # No Triton on Windows (compiling gave no speedup); skip xFormers' Triton check and its warning traceback.
        os.environ.setdefault("XFORMERS_FORCE_DISABLE_TRITON","1")
        os.environ.setdefault("ATTN_BACKEND","xformers")
        os.environ.setdefault("SPARSE_ATTN_BACKEND","xformers")
        os.environ.setdefault("SPARSE_BACKEND","spconv")
    elif sys.platform.startswith("linux"):
        # torch.compile's Triton kernels need a C compiler at runtime, which the wheel-based linuxenv does not
        # ship (upstream's Pixi env did); compiling also gave no speedup for the one-step model (measured on Windows).
        os.environ.setdefault("TORCHDYNAMO_DISABLE","1")
    original=uvicorn.run
    def launch(app,*a,**kw):
        # Upstream demo is permissive; this same-origin local UI needs no CORS.
        app.user_middleware=[m for m in app.user_middleware if m.cls.__name__!="CORSMiddleware"]
        persist_tokens(app)
        mount_studio(app)
        kw["host"]="127.0.0.1"
        # Uvicorn invokes startup after binding. Its normal listening line is the true readiness signal.
        class ReadyServer(uvicorn.Server):
            async def startup(self,sockets=None):
                await super().startup(sockets=sockets)
                if self.started: print(f"STUDIO_READY http://127.0.0.1:{args.port}",flush=True)
        config=uvicorn.Config(app,host="127.0.0.1",port=args.port,log_level="info")
        ReadyServer(config).run()
    uvicorn.run=launch
    os.chdir(UPSTREAM)
    path=UPSTREAM/"demos/flito/fastapi_flito_demo.py"
    sys.path.insert(0,str(path.parent))
    sys.argv=[str(path),"--port",str(args.port),"--rembg_model","u2net","--first_splat_format","ply","--no_sdf_mesh_warmup"]
    sys.argv+=memory_args()
    try: runpy.run_path(str(path),run_name="__main__")
    finally: uvicorn.run=original

if __name__=="__main__": main()
