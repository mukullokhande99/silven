"""Smoke and non-clobber tests for the user-facing build driver."""
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/"silven"
with tempfile.TemporaryDirectory() as td:
    d=Path(td); src=d/"program.slvn";src.write_text("fn main()->i32{return 42;}")
    def run(*args):
        return subprocess.run([str(CLI),*map(str,args)],cwd=d,capture_output=True,text=True,timeout=15)
    assert "0.0.12" in run("--version").stdout
    r=run("doctor");assert r.returncode==0 and "prerequisites: available" in r.stdout,r
    for mode in ("check","check-executable","tokens","parse","ast","ir","run-reference"):
        r=run(mode,"program.slvn");assert r.returncode==0,(mode,r)
    for artifact,mode,opt in (("a","exe",3),("a.o","object",2),("a.s","asm",1),("a.ll","llvm",0)):
        r=run("build","program.slvn","--emit",mode,f"-O{opt}","-o",artifact)
        assert r.returncode==0 and (d/artifact).is_file(),r
    assert subprocess.check_output([str(d/"a")],text=True)=="i32: 42\n"
    assert (d/"a.o").read_bytes()[:4]==b"\x7fELF"
    assert "silven_entry" in (d/"a.s").read_text()
    assert "define i32 @silven_entry" in (d/"a.ll").read_text()
    r=run("build","program.slvn","--emit-llvm","-o","b.ll")
    assert r.returncode==0 and (d/"a.ll").read_bytes()==(d/"b.ll").read_bytes()
    r=run("build","program.slvn","--emit","llvm","-O2","-o","bad.ll")
    assert r.returncode!=0 and not (d/"bad.ll").exists()
    r=run("build","program.slvn","-o","a");assert r.returncode!=0
    assert subprocess.check_output([str(d/"a")],text=True)=="i32: 42\n"
    r=run("build","program.slvn","-o","program.slvn");assert r.returncode!=0
    src.write_text("fn main()->i32{return true;}")
    r=run("build","program.slvn","-o","bad");assert r.returncode!=0 and "E_TYPE" in r.stderr and not (d/"bad").exists()
print("CLI: version, doctor, seven frontend/reference commands, four artifacts, alias, non-clobber and diagnostics passed")
