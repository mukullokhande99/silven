"""Hosted native backend differential tests at O0/O2 against verified IR execution."""
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from compiler.ir_bridge import load_ir
from compiler.llvm_lowering import emit_llvm
from compiler.llvm_toolchain import emit_object
from compiler.reference_ir import execute
from semantics.reference_arithmetic import ArithmeticTrap, bounds, INT_TYPES

cases=[(p.name,p.read_text()) for p in sorted((ROOT/"examples").glob("*.slvn"))]
def add(n,b,helpers=""):
    cases.append((n,helpers+"fn main()->i32{"+b+"}"))

add("return width","return -2147483648;")
add("bool","if(!(true==false)){return 42;}else{return 0;}")
add("forward call","return f(9,2);","fn f(a:i32,b:i32)->i32{return a-b;}")
add("recursion","return f(5);","fn f(n:i32)->i32{if(n==0){return 1;}else{return n*f(n-1);}}")
add("loop join","var x:i32=0;var y:i32=9;while(x<5){if(x<3){y=y+2;}else{y=y-1;}x=x+1;}return y;")
add("branch return","if(false){return 1/0;}else{return 17;}")
add("dead trap","while(false){return 1/0;}return -73;")
add("left trap","let a:i8=(127+1)+(1/0);return 0;")
add("left argument trap","let a:i8=f(127+1,1/0);return 0;","fn f(a:i8,b:i8)->i8{return a+b;}")
add("division first","let a:i8=(1/0)+(127+1);return 0;")
for t in INT_TYPES:
    lo,hi=bounds(t)
    # Exercise all operations and signed/unsigned comparisons, including
    # values that differ at the sign bit. Each expression is independently
    # lowered and compared to the reference program's complete result.
    ops=[("add","8+3",11),("sub","8-3",5),("mul","8*3",24),
         ("div","8/3",2),("rem","8%3",2),("max",str(hi),hi),("min",str(lo),lo)]
    if t.startswith("i"):ops += [("negdiv","-7/3",-2),("negrem","-7%3",-1),("neg","-(-7)",7)]
    body=""
    for name,expr,expected in ops:
        body+=f"let {name}:{t}={expr};if({name}=={expected}){{}}else{{return 1;}}"
    body+=f"let aa:{t}={lo};let bb:{t}={hi};if(aa<bb){{}}else{{return 2;}}if(bb>aa){{}}else{{return 3;}}if(aa<=bb){{}}else{{return 4;}}if(bb>=aa){{}}else{{return 5;}}if(aa!=bb){{return 0;}}else{{return 6;}}"
    add(t+" all ops",body)
    for name,expr in (("overflow",f"{hi}+1"),("underflow",f"{lo}-1"),
                      ("multiply",f"{hi}*2"),("divzero","1/0"),("remzero","1%0")):
        add(t+name,f"let a:{t}={expr};return 0;")
    if t.startswith("i"):
        add(t+"min div",f"let a:{t}={lo}/-1;return 0;")
        add(t+"min rem",f"let a:{t}={lo}%-1;return 0;")
        add(t+"negmin",f"let a:{t}={lo};let b:{t}=-a;return 0;")

runs=0
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp); src=path/"test.slvn"; obj=path/"test.o"; exe=path/"test"
    for name,source in cases:
        src.write_text(source)
        lowered=subprocess.run([str(ROOT/"build/silvenc"),"--emit-ir",str(src)],capture_output=True,text=True,check=True)
        m=load_ir(lowered.stdout); ir=emit_llvm(m)
        try:
            expected=(0,f"i32: {execute(m,'main').value}\n","")
        except ArithmeticTrap as e:
            expected=(3,"",str(e)+"\n")
        for opt in (0,2):
            version=emit_object(ir,obj,opt)
            subprocess.run(["cc","-std=c11",str(ROOT/"runtime/host.c"),str(obj),"-o",str(exe)],check=True,capture_output=True)
            r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=5)
            assert (r.returncode,r.stdout,r.stderr)==expected,(name,opt,expected,r.stdout,r.stderr,ir)
            runs+=1
    src.write_text("fn main()->i32{return true;}")
    r=subprocess.run([sys.executable,"-m","compiler.build_native",str(src),"-o",str(path/"bad")],cwd=ROOT,capture_output=True,text=True)
    assert r.returncode==1 and "E_TYPE" in r.stderr and not (path/"bad").exists(),r
    src.write_text("fn main()->i32{return 7;}")
    out=path/"cli"
    subprocess.run([sys.executable,"-m","compiler.build_native",str(src),"-o",str(out)],cwd=ROOT,check=True,capture_output=True)
    assert subprocess.check_output([str(out)],text=True)=="i32: 7\n"
    r=subprocess.run([sys.executable,"-m","compiler.build_native",str(src),"-o",str(out)],cwd=ROOT,capture_output=True,text=True)
    assert r.returncode!=0 and subprocess.check_output([str(out)],text=True)=="i32: 7\n"
print(f"LLVM {version}: {len(cases)} source cases, {runs} native O0/O2 runs, CLI validation passed")
