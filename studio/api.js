export async function jsonRequest(path, options) {
  const r=await fetch(path,options); if(!r.ok) {
    const detail=await r.text(); throw new Error(`${r.status}: ${detail.slice(0,240)}`);
  }
  return r.json();
}
export function form(fields) {
  const fd=new FormData(); for(const [k,v] of Object.entries(fields)) fd.append(k,typeof v==="object" && !(v instanceof Blob)?JSON.stringify(v):v); return fd;
}
export async function stream(path, fields, onEvent) {
  const r=await fetch(path,{method:"POST",body:form(fields)});
  if(!r.ok) throw new Error(`Request failed: ${r.status} ${await r.text()}`);
  if(!r.body) throw new Error("No streaming response");
  const reader=r.body.getReader(),decoder=new TextDecoder(); let pending="",completed=null;
  const handle=async raw=>{
    const data=raw.split(/\r?\n/).filter(line=>line.startsWith("data:")).map(line=>line.slice(5).trimStart()).join("\n");
    if(!data) return;
    const event=JSON.parse(data);
    if(event.type==="error") throw new Error(event.message||"Model error");
    if(event.type==="complete") completed={...event};
    if(event.type==="ply_ready" && completed) Object.assign(completed,event,{type:"complete"});
    await onEvent?.(event);
  };
  try {
    while(true){ const {done,value}=await reader.read(); pending+=decoder.decode(value||new Uint8Array(),{stream:!done});
      const chunks=pending.split(/\r?\n\r?\n/); pending=chunks.pop(); for(const part of chunks) await handle(part);
      if(done) { if(pending.trim()) await handle(pending);break; }
    }
  } finally { reader.releaseLock(); }
  if(!completed) throw new Error("Model stream ended without a result"); return completed;
}
export async function keepAsset(name) {
  if(!name) throw new Error("Model returned no file name");
  return (await jsonRequest("/studio/api/keep/"+encodeURIComponent(name),{method:"POST"})).url;
}
async function thumbnail(base64){
  if(!base64)return null;
  const img=new Image();img.src="data:image/png;base64,"+base64;
  await img.decode();
  const canvas=document.createElement("canvas");canvas.width=80;canvas.height=80;
  const ctx=canvas.getContext("2d"),scale=Math.min(80/img.width,80/img.height);
  ctx.drawImage(img,(80-img.width*scale)/2,(80-img.height*scale)/2,img.width*scale,img.height*scale);
  return canvas.toDataURL("image/png");
}
export async function generate(file,model,removeBg,onEvent) {
  const pre=await jsonRequest("/preprocess",{method:"POST",body:form({image:file,crop:"true",remove_bg:String(removeBg),keep_optical_axis:"true"})});
  const id=model.model_id, map=v=>({[id]:v});
  const result=await stream("/generate-stream",{preprocess_id:pre.preprocess_id,model_ids:id,
    sampling_steps_by_model:map(model.default_sampling_steps),cfg_scale_by_model:map(model.default_cfg_scale),
    inference_mode_by_model:map(model.default_inference_mode),ode_sampling_method_by_model:map(model.default_ode_sampling_method),compress_spz:"false"},onEvent);
  return {...result,asset:await keepAsset(result.ply_filename),thumbnail:await thumbnail(pre.image_base64),modelId:id};
}
