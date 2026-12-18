import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";
import { SplatMesh, SparkRenderer } from "@sparkjsdev/spark";
import { jsonRequest, generate, stream, keepAsset } from "./api.js";

const $=id=>document.getElementById(id);
const viewport=$("viewport"), container=$("canvas");
const scene=new THREE.Scene(); scene.background=new THREE.Color("#0e0e0e");
const camera=new THREE.PerspectiveCamera(45,1,.02,150); camera.position.set(5,4.5,7.8);
const renderer=new THREE.WebGLRenderer({antialias:false,alpha:false});
renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.6)); renderer.outputColorSpace=THREE.SRGBColorSpace; container.appendChild(renderer.domElement);
const spark=new SparkRenderer({renderer});scene.add(spark);
const orbit=new OrbitControls(camera,renderer.domElement); orbit.enableDamping=true; orbit.target.set(0,.6,0); orbit.minDistance=.25; orbit.maxDistance=70;
const grid=new THREE.GridHelper(24,24,0x3a3a3a,0x222222); scene.add(grid);
const key=new THREE.DirectionalLight(0xfff8ec,2.5); key.position.set(4,6,3); scene.add(key,new THREE.HemisphereLight(0xffffff,0x555c68,2.0));
const gizmo=new TransformControls(camera,renderer.domElement); gizmo.setSize(.8); gizmo.setColors(0xd0d0d0,0x9a9a9a,0x6a6a6a,0xffffff); scene.add(gizmo.getHelper());
gizmo.addEventListener("dragging-changed",e=>{orbit.enabled=!e.value; if(!e.value) persist()});
gizmo.addEventListener("objectChange",()=>syncProperties());
const resize=new ResizeObserver(()=>{let w=container.clientWidth,h=container.clientHeight;if(w&&h){renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()}});resize.observe(container);
let model=null,selected=null,busy=false,engineAvailable=false,mock=false,toastTimer;
const objects=new Map(); const queue=[]; const raycaster=new THREE.Raycaster(); const floor=new THREE.Plane(new THREE.Vector3(0,1,0),0);
const STORAGE="flito-studio-scene-v1";
const rotation=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),-Math.PI/2);
let loadingScene=false, saveChain=Promise.resolve(), lastScale=1;
gizmo.addEventListener("mouseDown",()=>{lastScale=selected?.group.scale.x||1});
gizmo.addEventListener("objectChange",()=>{if(gizmo.mode==="scale"&&selected){const v=selected.group.scale.toArray();const n=v.reduce((a,b)=>Math.abs(b-lastScale)>Math.abs(a-lastScale)?b:a,v[0]);selected.group.scale.setScalar(Math.max(.01,Math.min(100,n)));syncProperties()}});
function toast(text,error=false){clearTimeout(toastTimer);$("toast").textContent=text;$("toast").className="show"+(error?" error":"");toastTimer=setTimeout(()=>$("toast").className="",5000)}
function progress(text,pct){$("progress").hidden=false;$("progressText").textContent=text;$("progressPct").textContent=pct===null?"":Math.round(pct)+"%";$("progressBar").style.width=(pct??9)+"%"}
function finishProgress(){$("progress").hidden=true}
function setMode(mode){gizmo.setMode(mode); for(const k of ["translate","rotate","scale"]) $(k).classList.toggle("active",k===mode)}
for(const m of ["translate","rotate","scale"]) $(m).onclick=()=>setMode(m);
function setBusy(value){busy=value; $("addImage").disabled=!engineAvailable; $("emptyAdd").disabled=!engineAvailable; $("clearScene").disabled=value; $("openScene").disabled=value; $("exportScene").disabled=value||!objects.size||!engineAvailable; $("delete").disabled=value; syncProperties()}
function serialize(){return {format:"flito-studio",version:1,objects:[...objects.values()].map(o=>({
  id:o.id,name:o.name,asset:o.asset,filename:o.filename,modelId:o.modelId,resultId:o.resultId,meshAsset:o.meshAsset||null,meshFilename:o.meshFilename||null,
  thumbnail:o.thumbnail||null,position:o.group.position.toArray(),quaternion:o.group.quaternion.toArray(),scale:o.group.scale.toArray(),showMesh:o.showMesh||false
}))}}
function persist(){
  if(loadingScene)return;
  const data=JSON.stringify(serialize());
  try{localStorage.setItem(STORAGE,data)}catch{}
  saveChain=saveChain.catch(()=>{}).then(()=>jsonRequest("/studio/api/scene",{method:"PUT",headers:{"Content-Type":"application/json"},body:data})).catch(e=>toast("Unable to save scene on disk: "+e.message,true));
}
function validAsset(s,ext){return typeof s==="string"&&new RegExp("^/studio/objects/[A-Za-z0-9_.-]+\\."+ext+"$").test(s)}
function validVector(x,n){return Array.isArray(x)&&x.length===n&&x.every(v=>typeof v==="number"&&Number.isFinite(v)&&Math.abs(v)<100000)}
function validateManifest(m){
  if(m?.format!=="flito-studio"||m.version!==1||!Array.isArray(m.objects)||m.objects.length>200)throw new Error("Not a FLiTo scene (version 1).");
  const ids=new Set();
  for(const o of m.objects){
    if(typeof o.id!=="string"||ids.has(o.id)||!validAsset(o.asset,"(ply|spz)")||!validVector(o.position,3)||!validVector(o.quaternion,4)||!validVector(o.scale,3)||o.scale.some(s=>s<=0))throw new Error("Invalid object in scene");
    ids.add(o.id);
    if(o.meshAsset&&!validAsset(o.meshAsset,"glb"))throw new Error("Invalid mesh path");
  }
  return m;
}
function renderList(){
  const list=$("objects");list.replaceChildren();
  for(const o of objects.values()){
    const b=document.createElement("button");b.type="button";b.className="object"+(selected===o?" active":"");b.dataset.id=o.id;
    let thumb;
    if(typeof o.thumbnail==="string"&&o.thumbnail.startsWith("data:image/png;base64,")){thumb=document.createElement("img");thumb.src=o.thumbnail;thumb.alt=""}
    else {thumb=document.createElement("span");thumb.textContent="◈"}thumb.className="thumb";
    const body=document.createElement("span");body.className="obj-text";const title=document.createElement("span");title.className="obj-title";title.textContent=o.name;
    const meta=document.createElement("span");meta.className="obj-meta";meta.textContent=o.showMesh?"GLB mesh":o.meshAsset?"Splat · mesh ready":"Gaussian splat";
    body.append(title,meta);b.append(thumb,body);b.onclick=()=>select(o);list.appendChild(b);
  }
  if(!objects.size){const p=document.createElement("p");p.textContent="Your generated objects will appear here.";p.className="muted";list.appendChild(p)}
  $("exportScene").disabled=busy||!objects.size||!engineAvailable;$("objectCount").textContent=objects.size;$("count").textContent=objects.size+" object"+(objects.size===1?"":"s");$("empty").hidden=objects.size>0||busy;
}
function select(o){selected=o;gizmo.detach();if(o)gizmo.attach(o.group);renderList();syncProperties()}
function syncProperties(){
  const o=selected;$("properties").hidden=!o;
  if(!o)return;
  for(const [id,value] of Object.entries({objectName:o.name,px:o.group.position.x.toFixed(2),py:o.group.position.y.toFixed(2),pz:o.group.position.z.toFixed(2),ry:THREE.MathUtils.radToDeg(o.group.rotation.y).toFixed(1),uniformScale:o.group.scale.x.toFixed(2)})) if(document.activeElement!==$(id))$(id).value=value;
  $("mesh").textContent=o.meshAsset?"Download GLB":"Create GLB mesh";
  $("mesh").disabled=!o.meshAsset && (busy||!engineAvailable||!o.resultId||!model?.sdf_mesh?.decoder_id);
  $("toggleMesh").hidden=!o.meshAsset;$("toggleMesh").textContent=o.showMesh?"Show splat":"Show mesh";
  $("meshNote").textContent=o.meshAsset?"":!o.resultId?"Generate again to create a mesh.":!model?.sdf_mesh?.decoder_id?"Mesh decoder is unavailable.":"Converts this object into a vertex-colored GLB.";
}
$("objectName").onchange=()=>{if(selected){selected.name=$("objectName").value.trim()||"Untitled object";renderList();persist()}};
for(const [id,axis] of [["px","x"],["py","y"],["pz","z"]])$(id).onchange=()=>{if(selected&&Number.isFinite($(id).valueAsNumber)){selected.group.position[axis]=Math.max(-1000,Math.min(1000,$(id).valueAsNumber));persist();syncProperties()}};
$("ry").onchange=()=>{if(selected&&Number.isFinite($("ry").valueAsNumber)){selected.group.rotation.y=THREE.MathUtils.degToRad($("ry").valueAsNumber);persist();syncProperties()}};
$("uniformScale").onchange=()=>{if(selected&&Number.isFinite($("uniformScale").valueAsNumber)){selected.group.scale.setScalar(Math.min(100,Math.max(.01,$("uniformScale").valueAsNumber)));persist();syncProperties()}};
function groundPoint(clientX,clientY){const b=renderer.domElement.getBoundingClientRect();raycaster.setFromCamera(new THREE.Vector2((clientX-b.left)/b.width*2-1,-(clientY-b.top)/b.height*2+1),camera);const point=new THREE.Vector3();return raycaster.ray.intersectPlane(floor,point)?point:new THREE.Vector3(0,0,0)}
function nextPosition(){let i=objects.size; if(i===0)return [0,0,0]; const col=(i%2?1:-1)*Math.ceil((i%5)/2);return [col*1.9,0,Math.floor(i/5)*1.9]}
async function addObject(data){
  if(!validAsset(data.asset,"(ply|spz)"))throw new Error("Invalid generated asset");
  const splat=new SplatMesh({url:data.asset}); await splat.initialized;
  const box=splat.getBoundingBox(true); if(box.isEmpty()){splat.dispose();throw new Error("Empty Gaussian asset")}
  const upright=box.clone().applyMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(rotation));
  const size=upright.getSize(new THREE.Vector3()),center=upright.getCenter(new THREE.Vector3());
  const max=Math.max(size.x,size.y,size.z,.0001),factor=1.5/max;
  const group=new THREE.Group(),normalized=new THREE.Group();scene.add(group);group.add(normalized);
  normalized.scale.setScalar(factor);normalized.position.set(-center.x*factor,-upright.min.y*factor,-center.z*factor);
  splat.quaternion.copy(rotation);normalized.add(splat);
  group.position.fromArray(data.position||nextPosition());if(data.quaternion)group.quaternion.fromArray(data.quaternion).normalize();if(data.scale)group.scale.fromArray(data.scale);
  const o={...data,id:data.id||crypto.randomUUID(),name:String(data.name||"Untitled object").slice(0,80),group,normalized,splat,meshNode:null,showMesh:false,
    bounds:new THREE.Box3(new THREE.Vector3(-size.x*factor/2,0,-size.z*factor/2),new THREE.Vector3(size.x*factor/2,size.y*factor,size.z*factor/2))};
  objects.set(o.id,o);group.userData.id=o.id;spark.needsUpdate=true;select(o);
  if(data.meshAsset&&data.showMesh)try{await toggleMesh(o,true)}catch(e){toast("Saved mesh could not load: "+e.message,true)}
  persist();return o;
}
function disposeObject(o){
  if(selected===o){gizmo.detach();selected=null}scene.remove(o.group);o.splat.dispose();
  if(o.meshNode)o.meshNode.traverse(n=>{n.geometry?.dispose();for(const m of Array.isArray(n.material)?n.material:[n.material])if(m){for(const v of Object.values(m))if(v?.isTexture)v.dispose();m.dispose()}});
  objects.delete(o.id);spark.needsUpdate=true;
}
function removeSelected(){if(!selected||busy)return;disposeObject(selected);select(null);persist()}
$("delete").onclick=removeSelected;
function getBox(o){o.group.updateMatrixWorld(true);return o.bounds.clone().applyMatrix4(o.group.matrixWorld)}
function frame(all=false){
  let box=new THREE.Box3();if(selected&&!all)box.copy(getBox(selected));else for(const o of objects.values())box.union(getBox(o));
  if(box.isEmpty()){camera.position.set(5,4.5,7.8);orbit.target.set(0,.6,0);orbit.update();return}
  const center=box.getCenter(new THREE.Vector3()),radius=Math.max(box.getSize(new THREE.Vector3()).length()/2,.2);
  const direction=camera.position.clone().sub(orbit.target).normalize();orbit.target.copy(center);
  const dist=radius/Math.sin(THREE.MathUtils.degToRad(camera.fov/2))*1.3;camera.position.copy(center).addScaledVector(direction,dist);orbit.update();
}
$("fit").onclick=()=>frame();
let startClick=null;
renderer.domElement.addEventListener("pointerdown",e=>{startClick={x:e.clientX,y:e.clientY,button:e.button,gizmo:!!gizmo.axis||gizmo.dragging}});
renderer.domElement.addEventListener("pointerup",e=>{if(!startClick||startClick.button!==0||startClick.gizmo||gizmo.dragging||Math.hypot(e.clientX-startClick.x,e.clientY-startClick.y)>5)return;
  const b=renderer.domElement.getBoundingClientRect();raycaster.setFromCamera(new THREE.Vector2((e.clientX-b.left)/b.width*2-1,-(e.clientY-b.top)/b.height*2+1),camera);
  let hit=null,min=Infinity;for(const o of objects.values()){const p=raycaster.ray.intersectBox(getBox(o),new THREE.Vector3());if(p){let d=p.distanceTo(camera.position);if(d<min){min=d;hit=o}}} select(hit);
});
function enqueue(files,position=null){for(const file of files){
  if(!["image/png","image/jpeg","image/webp"].includes(file.type)){toast("Use a PNG, JPEG or WebP image.",true);continue}
  if(file.size>40*1024*1024){toast("Image is larger than 40 MB.",true);continue}
  queue.push({file,position:position?.slice(),removeBg:$("removeBg").checked});if(position)position=[position[0]+1.6,position[1],position[2]]
}runQueue()}
function stage(e){if(e.type!=="progress")return;const order=["preprocess","sampling","decoding","saving","compressing"],i=order.indexOf(e.step);const pct=i<0?null:Math.min(99,10+((i+(e.progress||0)/100)/order.length)*85);progress(e.message||({preprocess:"Preparing image",sampling:"Generating shape",decoding:"Decoding Gaussians",saving:"Saving object",compressing:"Saving asset"}[e.step]||e.step),pct)}
async function runQueue(){if(busy||!queue.length||!engineAvailable)return;setBusy(true);renderList();
  while(queue.length){let job=queue.shift();try{
    progress("Preparing "+job.file.name,4);
    const data=await generate(job.file,model,job.removeBg,stage);
    progress("Loading splats",98);
    const o=await addObject({name:job.file.name.replace(/\.[^.]+$/,""),asset:data.asset,filename:data.ply_filename,resultId:data.result_id,modelId:data.modelId,thumbnail:data.thumbnail,position:job.position||nextPosition()});
    frame(true);toast(o.name+" added");
  }catch(e){toast("Generation failed: "+e.message,true);console.error(e)}}
  setBusy(false);finishProgress();renderList();
}
for(const id of ["addImage","emptyAdd"])$(id).onclick=()=>$("imageInput").click();
$("imageInput").onchange=()=>{enqueue([...$("imageInput").files]);$("imageInput").value=""};
viewport.addEventListener("dragover",e=>{e.preventDefault();if(engineAvailable)viewport.classList.add("dragging")});
viewport.addEventListener("dragleave",e=>{if(!viewport.contains(e.relatedTarget))viewport.classList.remove("dragging")});
viewport.addEventListener("drop",e=>{e.preventDefault();viewport.classList.remove("dragging");if(!engineAvailable)return toast("Model is not ready.",true);const p=groundPoint(e.clientX,e.clientY);enqueue([...e.dataTransfer.files],[p.x,0,p.z])});
window.addEventListener("dragover",e=>e.preventDefault());window.addEventListener("drop",e=>e.preventDefault());

function download(url,filename){const a=document.createElement("a");a.href=url;a.download=filename||"object";a.click()}
$("downloadSplat").onclick=()=>{if(selected)download(selected.asset,selected.filename||"object.ply")};
async function toggleMesh(o,show=!o.showMesh){
  if(show)await loadMeshNode(o);
  o.showMesh=show;o.splat.opacity=show?0:1;o.splat.needsUpdate=true;spark.needsUpdate=true;if(o.meshNode)o.meshNode.visible=show;renderList();syncProperties();persist();
}
async function loadMeshNode(o){
  if(!o.meshNode){const g=await new GLTFLoader().loadAsync(o.meshAsset);o.meshNode=g.scene;o.meshNode.quaternion.premultiply(rotation);o.meshNode.visible=false;o.normalized.add(o.meshNode)}
  return o.meshNode;
}
async function ensureMesh(o){
  if(!o.meshAsset){
    if(!o.resultId||!model?.sdf_mesh?.decoder_id)throw new Error("Mesh decoder unavailable for "+o.name);
    const data=await stream("/decode-sdf-mesh-stream",{model_id:o.modelId,result_id:o.resultId,colour:"gaussians"},e=>{if(e.type==="progress"){const order=["cells","network","flexicubes","gaussians","colours","glb"];const i=order.indexOf(e.step);progress(o.name+": "+(e.step||"decoding"),i<0?null:((i+e.progress/100)/6)*95)}});
    o.meshAsset=await keepAsset(data.glb_filename);o.meshFilename=data.glb_filename;persist();
  }
  return await loadMeshNode(o);
}
$("exportScene").onclick=async()=>{
  if(busy||!objects.size)return;
  setBusy(true);progress("Preparing scene meshes",3);
  try{
    const output=new THREE.Scene();
    for(const o of objects.values()){
      await ensureMesh(o);
      const group=new THREE.Group();group.name=o.name;group.position.copy(o.group.position);group.quaternion.copy(o.group.quaternion);group.scale.copy(o.group.scale);
      const norm=new THREE.Group();norm.position.copy(o.normalized.position);norm.quaternion.copy(o.normalized.quaternion);norm.scale.copy(o.normalized.scale);
      const mesh=o.meshNode.clone(true);mesh.visible=true;norm.add(mesh);group.add(norm);output.add(group);
    }
    progress("Writing GLB",98);
    const data=await new GLTFExporter().parseAsync(output,{binary:true,onlyVisible:true});
    const url=URL.createObjectURL(new Blob([data],{type:"model/gltf-binary"}));download(url,"flito-scene.glb");setTimeout(()=>URL.revokeObjectURL(url),1000);
    renderList();toast("Scene GLB exported");
  }catch(e){toast("Scene export failed: "+e.message,true)}
  finally{setBusy(false);finishProgress();runQueue()}
};
$("toggleMesh").onclick=async()=>{let o=selected;if(o)try{await toggleMesh(o)}catch(e){toast(e.message,true)}};
$("mesh").onclick=async()=>{
  const o=selected;if(!o)return;if(o.meshAsset)return download(o.meshAsset,o.meshFilename||"object.glb");
  if(busy)return;setBusy(true);progress("Decoding mesh",6);
  try{
    await ensureMesh(o);await toggleMesh(o,true);toast("GLB mesh ready. Click Download GLB to export.");
  }catch(e){toast("Mesh failed: "+e.message,true)}finally{setBusy(false);finishProgress();runQueue()}
};
$("saveScene").onclick=()=>{const blob=new Blob([JSON.stringify(serialize(),null,2)],{type:"application/json"}),url=URL.createObjectURL(blob);download(url,"flito-scene.json");setTimeout(()=>URL.revokeObjectURL(url),1000);toast("Scene manifest saved. Generated assets stay in projects/assets.")};
$("clearScene").onclick=()=>{if(busy||!confirm("Clear the canvas? Generated assets will stay on disk."))return;for(const o of [...objects.values()])disposeObject(o);select(null);persist()};
$("openScene").onclick=()=>$("sceneInput").click();
$("sceneInput").onchange=async()=>{const file=$("sceneInput").files[0];$("sceneInput").value="";if(!file||busy)return;try{const m=validateManifest(JSON.parse(await file.text()));if(objects.size&&!confirm("Replace the current canvas?"))return;await loadScene(m);toast("Scene loaded")}catch(e){toast("Unable to open: "+e.message,true)}};
async function loadScene(m){
  loadingScene=true;setBusy(true);for(const o of [...objects.values()])disposeObject(o);select(null);
  let failures=0;
  try{for(const o of m.objects){try{await addObject(o)}catch(e){failures++;console.error(e)}}}
  finally{loadingScene=false;setBusy(false);select(null);frame();if(!failures)persist();else toast(failures+" saved object(s) could not load. Check projects/assets.",true);runQueue()}
}
document.addEventListener("keydown",e=>{if(["INPUT","TEXTAREA"].includes(document.activeElement?.tagName)||e.ctrlKey||e.metaKey)return;const m={w:"translate",e:"rotate",r:"scale"}[e.key.toLowerCase()];if(m)setMode(m);else if(e.key.toLowerCase()==="f")frame();else if(e.key==="Delete")removeSelected();else if(e.key==="Escape")select(null)});
renderer.setAnimationLoop(()=>{orbit.update();if(!busy||!model?.runs_on_apple_gpu||mock)renderer.render(scene,camera)});
async function connect(){
  $("addImage").disabled=true;$("emptyAdd").disabled=true;
  try{
    const [status,data,info]=await Promise.all([jsonRequest("/health"),jsonRequest("/models"),jsonRequest("/studio/api/info")]);
    mock=info.mock;model=data.models?.[0];if(!model||status.status!=="healthy")throw new Error("Model not ready");
    engineAvailable=true;$("connection").className="connection ready";$("connection").innerHTML="<i></i>"+(mock?"Test engine":"Local · "+model.device);
    $("engineName").textContent=mock?"Mock engine":model.display_name;setBusy(false);
  }catch(e){$("connection").className="connection failed";$("connection").innerHTML="<i></i> Offline";$("engineError").hidden=false;$("engineError").textContent="Model is unavailable. Restart Pinokio. "+e.message}
  try{const disk=await jsonRequest("/studio/api/scene");const saved=disk||JSON.parse(localStorage.getItem(STORAGE)||"null");if(saved)await loadScene(validateManifest(saved))}catch(e){toast("Saved scene could not be restored: "+e.message,true)}
}
connect();
