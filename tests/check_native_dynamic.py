"""Independent arithmetic expectations with runtime inputs, all widths and O0--O3."""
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
from semantics.reference_arithmetic import Value, ArithmeticTrap

OPS=("+","-","*","/","%","==","!=","<","<=",">",">=","neg")
HARNESS=r'''
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
extern uint64_t silven_probe(int32_t, uint64_t, uint64_t);
int main(int argc, char **argv) {
    if (argc != 4) return 2;
    uint64_t result=silven_probe((int32_t)strtol(argv[1],0,10),
                                 strtoull(argv[2],0,10),strtoull(argv[3],0,10));
    printf("%" PRIu64 "\n",result);
    return 0;
}
'''
def expected(op,a,b,lo,hi):
    if op=="+":v=a+b
    elif op=="-":v=a-b
    elif op=="*":v=a*b
    elif op=="neg":v=-a
    elif op in ("/","%"):
        if b==0:return "T_DIV_ZERO"
        if lo<0 and a==lo and b==-1:return "T_OVERFLOW"
        q=abs(a)//abs(b)
        if (a<0)!=(b<0):q=-q
        v=q if op=="/" else a-q*b
    else:
        v=int({"==":a==b,"!=":a!=b,"<":a<b,"<=":a<=b,">":a>b,">=":a>=b}[op])
    return v if lo<=v<=hi else "T_OVERFLOW"

def source(t,ops):
    body=""
    for i,op in enumerate(ops):
        stmt=f"return {'-a' if op=='neg' else 'a'+op+'b'};" if op in ("+","-","*","/","%","neg") else f"if(a{op}b){{return 1;}}else{{return 0;}}"
        body+=f"if(k=={i}){{{stmt}}}"
    return f"fn probe(k:i32,a:{t},b:{t})->{t}{{{body}return 0;}} fn main()->i32{{return 0;}}"

def wrapper(width):
    # This is a test-only boundary using raw bit patterns, not a public ABI.
    t=f"i{width}"
    if width==64:
        return "\ndefine i64 @silven_probe(i32 %k, i64 %a, i64 %b) {\nentry:\n  %r = call i64 @slvn_f0(i32 %k, i64 %a, i64 %b)\n  ret i64 %r\n}\n"
    return f"\ndefine i64 @silven_probe(i32 %k, i64 %a, i64 %b) {{\nentry:\n  %x = trunc i64 %a to {t}\n  %y = trunc i64 %b to {t}\n  %r = call {t} @slvn_f0(i32 %k, {t} %x, {t} %y)\n  %out = zext {t} %r to i64\n  ret i64 %out\n}}\n"

runs=0; oracle_cases=0; reproducible=0
with tempfile.TemporaryDirectory() as td:
    d=Path(td); harness=d/"h.c"; harness.write_text(HARNESS)
    subprocess.run(["cc","-std=c11","-Dmain=silven_unused_main","-c",str(ROOT/"runtime/host.c"),"-o",str(d/"host.o")],check=True)
    subprocess.run(["cc","-std=c11","-c",str(harness),"-o",str(d/"h.o")],check=True)
    for sign in ("i","u"):
        for width in (8,16,32,64):
            t=sign+str(width); mask=(1<<width)-1
            lo=-(1<<(width-1)) if sign=="i" else 0
            hi=(1<<(width-1))-1 if sign=="i" else mask
            ops=OPS if sign=="i" else OPS[:-1]
            src=d/"input.slvn";src.write_text(source(t,ops))
            raw=subprocess.check_output([str(ROOT/"build/silvenc"),"--emit-ir",str(src)],text=True)
            m=load_ir(raw); ir=emit_llvm(m)+wrapper(width)
            assert ir==emit_llvm(load_ir(raw))+wrapper(width)
            pairs=[(lo,hi),(hi,lo),(hi,1),(lo,1),(hi,2),(lo,0),
                   (7,3),(0,0),(hi,hi),(lo,lo)]
            if sign=="i":pairs += [(lo,-1),(-7,3),(7,-3),(-7,-3)]
            cases=[]
            for i,op in enumerate(ops):
                for a,b in pairs:
                    want=expected(op,a,b,lo,hi)
                    try:ref=execute(m,"probe",(Value("i32",i),Value(t,a),Value(t,b))).value
                    except ArithmeticTrap as e:ref=str(e)
                    assert ref==want,(t,op,a,b,ref,want)
                    cases.append((i,op,a,b,want));oracle_cases+=1
            for opt in (0,1,2,3):
                obj=d/"program.o"; exe=d/"probe"
                version=emit_object(ir,obj,opt)
                emit_object(ir,d/"repeat.o",opt)
                assert obj.read_bytes()==(d/"repeat.o").read_bytes(),(t,opt)
                reproducible+=1
                subprocess.run(["cc",str(obj),str(d/"host.o"),str(d/"h.o"),"-o",str(exe)],check=True,capture_output=True)
                for i,op,a,b,want in cases:
                    r=subprocess.run([str(exe),str(i),str(a&mask),str(b&mask)],capture_output=True,text=True,timeout=5)
                    exp=(3,"",want+"\n") if isinstance(want,str) else (0,str(want&mask)+"\n","")
                    assert (r.returncode,r.stdout,r.stderr)==exp,(t,opt,op,a,b,exp,r.stdout,r.stderr)
                    runs+=1
print(f"LLVM {version}: {oracle_cases} dynamic oracle cases; {runs} native O0/O1/O2/O3 executions; {reproducible} repeat object comparisons passed")
