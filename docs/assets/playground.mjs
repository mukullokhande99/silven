// SPDX-License-Identifier: Apache-2.0
const examples={
  first:"fn main() -> i32 {\n    return 42;\n}\n",
  bindings:"fn main() -> i32 {\n    let base: i32 = 40;\n    var count: i32 = 1;\n    count = count + 1;\n    return base + count;\n}\n",
  loop:"fn sum_to(n: i32) -> i32 {\n    var i: i32 = 1;\n    var total: i32 = 0;\n    while (i <= n) {\n        total = total + i;\n        i = i + 1;\n    }\n    return total;\n}\n\nfn main() -> i32 {\n    if (sum_to(10) == 55) {\n        return 55;\n    } else {\n        return 0;\n    }\n}\n",
  recursion:"fn factorial(n: i32) -> i32 {\n    if (n == 0) { return 1; }\n    else { return n * factorial(n - 1); }\n}\n\nfn main() -> i32 {\n    return factorial(5);\n}\n",
  wide:"fn main() -> i32 {\n    let max: u64 = 0xffffffffffffffff;\n    let min: i64 = -9223372036854775808;\n    if (max / 3 == 6148914691236517205) {\n        if (min < -1) { return 1; }\n    }\n    return 0;\n}\n",
  overflow:"fn main() -> i32 {\n    let x: i8 = 127 + 1;\n    return 0;\n}\n",
  typeError:"fn main() -> i32 {\n    let x: i8 = 5;\n    return x + 1; // no widening\n}\n"
};
const $=id=>document.getElementById(id);
const source=$("source"),select=$("example"),result=$("result"),meta=$("meta"),status=$("status"),button=$("run");
let active=null,timer=null;
function stop(){if(active)active.terminate();active=null;clearTimeout(timer);button.disabled=false;}
function show(r){
  stop();
  if(r.ok){status.textContent="Completed";result.dataset.state="success";result.textContent=r.type+": "+r.value;meta.textContent=r.steps+" interpreter steps · "+r.tokens+" tokens · "+r.functions+" function(s)";}
  else{status.textContent="Diagnostic";result.dataset.state="error";result.textContent=r.code+(r.line?" · "+r.line+":"+r.column:"")+"\n"+r.message;meta.textContent="";if(r.line){const lines=source.value.split(/\r\n|\r|\n/);const line=lines[r.line-1]||"";result.textContent+="\n\n"+line;}}
}
function reset(){stop();source.value=examples[select.value];status.textContent="Ready";result.dataset.state="";result.textContent="Run the program to see its return value or diagnostic.";meta.textContent="";}
function launch(){
  stop();button.disabled=true;status.textContent="Running";result.dataset.state="";result.textContent="Checking and executing…";meta.textContent="";
  try{
    const worker=new Worker(new URL("./worker.mjs",import.meta.url),{type:"module"});active=worker;
    worker.onmessage=e=>{if(active===worker)show(e.data);};
    worker.onerror=()=>{if(active===worker)show({ok:false,code:"P_INTERNAL",message:"Worker could not run. Serve the site over HTTP(S), not file://."});};
    timer=setTimeout(()=>{if(active===worker)show({ok:false,code:"P_LIMIT",message:"Worker execution timed out."});},3000);
    worker.postMessage(source.value);
  }catch{show({ok:false,code:"P_INTERNAL",message:"This browser could not start the interpreter worker."});}
}
const chosen=new URL(location.href).searchParams.get("example");if(Object.hasOwn(examples,chosen))select.value=chosen;
select.addEventListener("change",reset);$("reset").addEventListener("click",reset);button.addEventListener("click",launch);
source.addEventListener("input",()=>{stop();status.textContent="Edited";result.dataset.state="";result.textContent="Run the edited program.";meta.textContent="";});
let escapeTab=false;
source.addEventListener("keydown",e=>{
  if(e.key==="Escape"){escapeTab=true;return;}
  if(e.key==="Tab"&&!e.shiftKey&&!escapeTab){e.preventDefault();source.setRangeText("    ",source.selectionStart,source.selectionEnd,"end");source.dispatchEvent(new Event("input"));}else escapeTab=false;
  if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)){e.preventDefault();launch();}
});
reset();
