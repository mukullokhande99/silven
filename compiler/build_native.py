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

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("-o", "--output", type=Path,required=True)
    p.add_argument("-O",type=int,choices=(0,2),default=0)
    p.add_argument("--emit-llvm",action="store_true",help="write LLVM IR instead of executable")
    p.add_argument("--compiler",type=Path,default=ROOT/"build/silvenc")
    args=p.parse_args()
    if args.source.resolve()==args.output.resolve():
        p.error("output must differ from source")
    if args.output.exists():
        p.error("output already exists; choose another path")
    try:
        lower=subprocess.run([str(args.compiler.resolve()),"--emit-ir",str(args.source)],capture_output=True,text=True)
        if lower.returncode:
            sys.stderr.write(lower.stderr); return 1
        ir=emit_llvm(load_ir(lower.stdout))
        if args.emit_llvm:
            # exclusive creation avoids clobbering an existing file.
            with args.output.open("x") as stream: stream.write(ir)
            return 0
        # Build in a private temporary directory on the destination filesystem.
        with tempfile.TemporaryDirectory(dir=args.output.resolve().parent) as tmp:
            obj=Path(tmp)/"program.o"; exe=Path(tmp)/"program"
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
