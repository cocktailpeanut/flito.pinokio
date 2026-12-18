const assert=require("node:assert/strict");
const launcher=require("../pinokio.js");
const install=require("../install.js"),start=require("../start.js"),update=require("../update.js"),reset=require("../reset.js");
function info({installed=false,running="",local={}}={}){return {
  exists:p=>installed,
  running:p=>p===running,
  local:()=>local
}}
async function main(){
  assert.equal(launcher.version,"8.0.0");
  assert.equal((await launcher.menu(null,info()))[0].text,"Install");
  assert.equal((await launcher.menu(null,info({installed:true})))[0].text,"Start");
  assert.equal((await launcher.menu(null,info({running:"install.js"})))[0].text,"Installing");
  const url="http://127.0.0.1:7860/studio/";
  assert.equal((await launcher.menu(null,info({running:"start.js",local:{url}})))[0].href,url);
  assert(install.run.some(x=>x.when?.includes("win32")&&x.params.conda.python==="python=3.11"));
  assert(install.run.some(x=>x.when?.includes("darwin")));
  for(const x of start.run.filter(x=>x.method==="shell.run"))assert(new RegExp(x.params.on[0].event.slice(1,-1)).test("STUDIO_READY http://127.0.0.1:7860"));
  assert.equal(update.run.at(-1).params.uri,"install.js");
  assert(reset.run[0].params.message.includes("reset"));
  console.log("PASS: Pinokio menu / platform branches / readiness regex / update / reset");
}
main().catch(e=>{console.error(e);process.exitCode=1});
