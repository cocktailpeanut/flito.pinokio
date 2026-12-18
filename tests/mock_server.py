"""Local-only test fixture. Synthetic geometry, not FLiTo inference."""
import json, sys, math, struct, random, uuid, base64, io, tempfile
from pathlib import Path
from fastapi import FastAPI, Form, UploadFile, File
from fastapi.responses import StreamingResponse
from PIL import Image
import uvicorn
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"tools"))
from serve import mount_studio
testdir=tempfile.TemporaryDirectory();base=Path(testdir.name);source=base/"source";source.mkdir()
app=FastAPI()
mount_studio(app,source,base/"saved",mock=True)
model={"model_id":"a","display_name":"FLiTo synthetic test","device":"cpu","default_sampling_steps":1,"default_cfg_scale":1.0,"default_inference_mode":"meanflow","default_ode_sampling_method":"euler","sdf_mesh":{"decoder_id":"test"}}
@app.get("/health")
def health():return {"status":"healthy"}
@app.get("/models")
def models():return {"models":[model]}
@app.post("/preprocess")
async def pre(image:UploadFile=File(...),crop:str=Form(...),remove_bg:str=Form(...)):
    im=Image.open(io.BytesIO(await image.read())).convert("RGBA");im.thumbnail((80,80));b=io.BytesIO();im.save(b,format="PNG")
    return {"preprocess_id":uuid.uuid4().hex,"image_base64":base64.b64encode(b.getvalue()).decode()}
def sse(*events):
    return StreamingResponse(iter("data: "+json.dumps(e)+"\n\n" for e in events),media_type="text/event-stream")
def ply(path):
    props=["x","y","z","nx","ny","nz","f_dc_0","f_dc_1","f_dc_2","opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"]
    n=2500; rng=random.Random(42)
    header="ply\nformat binary_little_endian 1.0\nelement vertex "+str(n)+"\n"+"".join("property float "+p+"\n" for p in props)+"end_header\n"
    with path.open("wb") as f:
        f.write(header.encode())
        for i in range(n):
            a=rng.uniform(0,2*math.pi);z=rng.uniform(-.85,.85);r=.52*math.sqrt(max(0,1-z*z/.85**2));x=r*math.cos(a);y=r*math.sin(a)
            color=[.1,.72,.47] if z<0 else [.95,.63,.2]
            dc=[(v-.5)/.28209479177387814 for v in color]
            f.write(struct.pack("<17f",x,y,z,0,0,0,*dc,4,-3.5,-3.5,-3.5,1,0,0,0))
def glb(path):
    # Stand-in triangle with a valid glTF binary payload.
    raw=struct.pack("<9f",-.4,0,0,.4,0,0,0,0,.8)
    doc={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0}],"meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],"buffers":[{"byteLength":len(raw)}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":len(raw),"target":34962}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-.4,0,0],"max":[.4,0,.8]}]}
    blob=json.dumps(doc,separators=(",",":")).encode();blob+=b" "*((-len(blob))%4)
    path.write_bytes(struct.pack("<4sII",b"glTF",2,12+8+len(blob)+8+len(raw))+struct.pack("<I4s",len(blob),b"JSON")+blob+struct.pack("<I4s",len(raw),b"BIN\0")+raw)
@app.post("/generate-stream")
def gen(preprocess_id:str=Form(...),model_ids:str=Form(...),sampling_steps_by_model:str=Form(...),cfg_scale_by_model:str=Form(...),inference_mode_by_model:str=Form(...),ode_sampling_method_by_model:str=Form(...),compress_spz:str=Form(...)):
    assert json.loads(sampling_steps_by_model)=={"a":1} and model_ids=="a"
    name=uuid.uuid4().hex+".ply";ply(source/name)
    return sse({"type":"progress","step":"sampling","progress":50},{"type":"complete","model_id":"a","result_id":uuid.uuid4().hex,"ply_filename":name,"ply_url":"./assets/"+name})
@app.post("/decode-sdf-mesh-stream")
def mesh(result_id:str=Form(...),model_id:str=Form(...),colour:str=Form(...)):
    name=uuid.uuid4().hex+".glb";glb(source/name)
    return sse({"type":"progress","step":"network","progress":100},{"type":"complete","glb_filename":name,"glb_url":"./assets/"+name})
if __name__=="__main__":uvicorn.run(app,host="127.0.0.1",port=8091)
