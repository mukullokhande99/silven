"""Prototype hosted Silven native compiler: verified IR -> LLVM -> ELF executable."""
# SPDX-License-Identifier: Apache-2.0
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from compiler.ir_bridge import load_ir
from compiler.llvm_lowering import emit_llvm
from compiler.llvm_toolchain import emit_object, LLVMError
from compiler.reference_ir import IRValidationError

ROOT=Path(__file__).resolve().parents[1]

def main(argv=None):
    p=argparse.ArgumentParser(prog="silven build" if argv is not None else None,description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("-o", "--output", type=Path,required=True)
    p.add_argument("-O",type=int,choices=(0,1,2,3),default=0)
    kind=p.add_mutually_exclusive_group()
    kind.add_argument("--emit",choices=("exe","object","asm","llvm"),default="exe",
                      help="select executable, object, assembly, or unoptimized LLVM IR")
    kind.add_argument("--emit-llvm",action="store_const",const="llvm",dest="emit",
                      help="compatibility alias for --emit llvm")
    p.add_argument("--compiler",type=Path,default=ROOT/"build/silvenc")
    args=p.parse_args(argv)
    if args.emit=="llvm" and args.O!=0:
        p.error("--emit llvm shows unoptimized IR; use -O0")
    if args.source.resolve()==args.output.resolve():
        p.error("output must differ from source")
    if args.output.exists():
        p.error("output already exists; choose another path")
    try:
        lower=subprocess.run([str(args.compiler.resolve()),"--emit-ir",str(args.source)],capture_output=True,text=True)
        if lower.returncode:
            sys.stderr.write(lower.stderr); return 1
        ir=emit_llvm(load_ir(lower.stdout))
        if args.emit=="llvm":
            with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as tmp:
                text=Path(tmp)/"program.ll"
                text.write_text(ir,encoding="utf-8")
                os.link(text,args.output)
            return 0
        # Build in a private temporary directory on the destination filesystem.
        with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as tmp:
            obj=Path(tmp)/"program.o"; exe=Path(tmp)/"program"
            if args.emit in ("object","asm"):
                version=emit_object(ir,obj,args.O,assembly=args.emit=="asm")
                os.link(obj,args.output)
                print(f"built {args.output} (LLVM {version}, -O{args.O}, {args.emit})")
                return 0
            version=emit_object(ir,obj,args.O)
            r=subprocess.run(["cc","-std=c11",str(ROOT/"runtime/host.c"),str(obj),"-o",str(exe)],capture_output=True,text=True)
            if r.returncode:
                raise LLVMError("link: "+r.stderr)
            os.link(exe,args.output)  # atomic publish, never overwrites existing files
        print(f"built {args.output} (LLVM {version}, -O{args.O})")
        return 0
    except (OSError, LLVMError, IRValidationError) as e:
        print(f"native build error: {e}",file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
