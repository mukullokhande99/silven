"""Differential test of the bounded JS playground against native frontend + IR reference."""
# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from compiler.ir_bridge import load_ir
from compiler.reference_ir import execute
from semantics.reference_arithmetic import ArithmeticTrap

EXE = ROOT / "build/silvenc"
cases = [(p.name, p.read_text()) for p in sorted((ROOT / "examples").glob("*.slvn"))]
def add(name, body, helpers=""):
    cases.append((name, helpers + "fn main()->i32{" + body + "}"))

for signed in ("i", "u"):
    for width in (8,16,32,64):
        t = signed + str(width)
        lo = -(1 << (width-1)) if signed == "i" else 0
        hi = (1 << (width-(signed=="i"))) - 1
        for name, expr in (
            ("max", str(hi)), ("min", str(lo)), ("overliteral", str(hi+1)),
            ("addoverflow", f"{hi}+1"), ("underflow", f"{lo}-1"),
            ("muloverflow", f"{hi}*2"), ("divzero", "1/0"), ("remzero", "1%0"),
            ("div", "7/3"), ("rem", "7%3"), ("hex", "0x2a"), ("binary", "0b101010"),
            ("leadingzeros", "00042"),
        ):
            add(t+name, f"let x:{t}={expr}; if(x==x){{return 1;}}else{{return 0;}}")
        for op in ("==","!=","<","<=",">",">="):
            add(t+op, f"let x:{t}={hi}; if(x {op} 7){{return 1;}}else{{return 0;}}")
        add(t+"neg", f"let x:{t}=-0;return 0;")
        if signed == "i":
            for op in ("/","%"):
                add(t+"min"+op, f"let x:{t}={lo}{op}-1;return 0;")
            add(t+"negmin", f"let x:{t}={lo};let y:{t}=-x;return 0;")
            add(t+"negative-division",f"let x:{t}=-7/3;if(x==-2){{return 1;}}else{{return 0;}}")

for name, body, helpers in [
    ("boolean","if(!(true==false)){return 42;}else{return 0;}",""),
    ("two anchors","let a:u64=7;if((a+1)==(2+6)){return 1;}else{return 0;}",""),
    ("default","if(1+2==3){return 1;}else{return 0;}",""),
    ("call width","if(f(255)==255){return 1;}else{return 0;}","fn f(x:u8)->u8{return x;}"),
    ("forward call","return f(9,2);","fn f(a:i32,b:i32)->i32{return a-b;}"),
    ("recursion","return f(5);","fn f(n:i32)->i32{if(n==0){return 1;}else{return n*f(n-1);}}"),
    ("branches","var x:i32=0;if(true){let y:i32=1;x=y;}else{let y:i32=2;x=y;}return x;",""),
    ("loop","var x:i32=0;while(x<5){x=x+1;}return x;",""),
    ("early return","while(true){return 7;}return 0;",""),
    ("not reached","if(false){return 1/0;}return 9;",""),
    ("trap order","let a:i8=(127+1)+(1/0);return 0;",""),
    ("argument trap order","let a:i8=f(127+1,1/0);return 0;","fn f(a:i8,b:i8)->i8{return a+b;}"),
    ("mismatch","let a:i8=5;return a;",""),
    ("boolean compare","if(true<false){return 1;}return 0;",""),
    ("immutable","let a:i32=1;a=2;return a;",""),
    ("shadow","var a:i32=1;if(true){let a:i32=2;}return a;",""),
    ("sibling","if(true){let a:i32=1;}else{let a:i32=2;}return 0;",""),
    ("undeclared","return x;",""),
    ("self initializer","let a:i32=a;return a;",""),
    ("arity","return f();","fn f(x:i32)->i32{return x;}"),
    ("return missing","if(true){return 1;}",""),
    ("unreachable error","return 1;return true;",""),
    ("condition","if(1){return 1;}return 0;",""),
    ("bad literal","return 0b102;",""),
    ("comparison chain","if(1<2<3){return 1;}return 0;",""),
]:
    add(name,body,helpers)
cases.extend([("bad main","fn main()->bool{return true;}"),("no main","fn f()->i32{return 0;}")])

js = """import {run} from './docs/assets/silven.mjs';
import fs from 'node:fs';
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(run)));"""
r = subprocess.run(["node","--input-type=module","-e",js],cwd=ROOT,
                   input=json.dumps([s for _,s in cases]),capture_output=True,text=True,check=True)
actual = json.loads(r.stdout)

def native(source, path):
    path.write_text(source)
    r = subprocess.run([str(EXE),"--emit-ir",str(path)],capture_output=True,text=True)
    if r.returncode:
        m=re.search(r"\bE_[A-Z_]+\b",r.stderr)
        assert m, r.stderr
        code=m.group()
        # Syntax category spelling differs in the browser by design.
        return "E_PARSE" if code.startswith("E_PARSE") or code in ("E_SYNTAX","E_NESTING") else code
    m = load_ir(r.stdout)
    f = next((f for f in m.functions if f.name=="main"),None)
    if f is None or f.result!="i32" or f.param_types:
        return "E_ENTRY"
    try:
        return str(execute(m,"main").value)
    except ArithmeticTrap as e:
        return str(e)

with tempfile.TemporaryDirectory() as tmp:
    for (name,src),out in zip(cases,actual,strict=True):
        expected=native(src,Path(tmp)/"p.slvn")
        got=out["value"] if out["ok"] else out["code"]
        assert got==expected,(name,expected,out,src)

bounded = [
    "fn main()->i32{while(true){}return 0;}",
    "fn main()->i32{return main();}",
    "fn main()->i32{return 1"+"+1"*100+";}",
    "//"+"a"*17000+"\nfn main()->i32{return 0;}",
]
r=subprocess.run(["node","--input-type=module","-e",js],cwd=ROOT,input=json.dumps(bounded),
                 capture_output=True,text=True,check=True)
assert all(x["code"]=="P_LIMIT" for x in json.loads(r.stdout))
print(f"{len(cases)} native/reference differential cases and {len(bounded)} resource-limit cases passed")
