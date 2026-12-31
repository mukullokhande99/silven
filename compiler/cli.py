"""User-facing Silven CLI, keeping the native C++ frontend interface intact."""
# SPDX-License-Identifier: Apache-2.0
import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from compiler import build_native
from compiler.llvm_toolchain import load_llvm, LLVMError

ROOT=Path(__file__).resolve().parents[1]
FRONTEND=ROOT/"build/silvenc"
FRONTEND_ACTIONS={"check":"--check","check-executable":"--check-executable",
                  "tokens":"--tokens","parse":"--parse","ast":"--ast","ir":"--emit-ir"}

def doctor():
    print(f"host: {platform.system()} {platform.machine()}")
    ready=FRONTEND.is_file() and platform.system()=="Linux" and platform.machine() in ("x86_64","AMD64")
    print("frontend:", "built" if FRONTEND.is_file() else "missing (run make)")
    try:
        lib,version=load_llvm()
        print("LLVM:",version)
        for target in ("X86","AArch64","RISCV"):
            present=all(hasattr(lib,"LLVMInitialize"+target+s) for s in ("TargetInfo","Target","TargetMC","AsmPrinter"))
            print(f"  {target} initialization symbols: {'present' if present else 'missing'}")
            if target=="X86" and not present:ready=False
    except LLVMError as e:
        print("LLVM:",e);ready=False
    for tool in ("cc","clang","llc","aarch64-linux-gnu-gcc","riscv64-linux-gnu-gcc","qemu-aarch64","qemu-riscv64","qemu-riscv32"):
        exists=shutil.which(tool)
        print(f"{tool}: {exists or 'not found'}")
        if tool=="cc" and not exists:ready=False
    print("hosted prototype prerequisites:", "available" if ready else "incomplete")
    print("Other target symbols are discovery only; cross-target compilation and execution are not supported.")
    return 0 if ready else 1

def main(argv=None):
    args=list(sys.argv[1:] if argv is None else argv)
    if args and args[0]=="build":
        return build_native.main(args[1:])
    p=argparse.ArgumentParser(prog="silven",description=__doc__)
    p.add_argument("--version",action="version",version="Silven draft 0.0.12 (experimental)")
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("build",help="compile to native executable, object, assembly or LLVM IR")
    sub.add_parser("doctor",help="inspect host compiler prerequisites")
    for action in (*FRONTEND_ACTIONS,"run-reference"):
        a=sub.add_parser(action)
        a.add_argument("source",type=Path)
    ns=p.parse_args(args)
    if ns.action=="doctor":return doctor()
    if not FRONTEND.is_file():
        print("frontend missing; run make in the repository root",file=sys.stderr)
        return 1
    try:
        if ns.action=="run-reference":
            return subprocess.run([sys.executable,"-m","compiler.run_ir",str(ns.source.resolve())],cwd=ROOT).returncode
        return subprocess.run([str(FRONTEND),FRONTEND_ACTIONS[ns.action],str(ns.source)]).returncode
    except OSError as e:
        print(e,file=sys.stderr);return 1

if __name__=="__main__":
    sys.exit(main())
