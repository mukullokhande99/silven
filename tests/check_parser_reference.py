"""Compare native parser and AST accept/reject decisions to existing grammar fixtures."""
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pyparsing as pp
from grammar.reference_syntax import validate

fixtures = runpy.run_path(str(ROOT / "tests/test_reference_syntax.py"))
body = fixtures["body"]
cases = [(s, True) for s in fixtures["VALID"]]
cases += [(s, False) for s in fixtures["INVALID"]]
cases += [(body(s), True) for s in (
    "return undefined;", "return true;", "let x: i8 = 999; return x;",
    "let x: i32 = 1; x = 2; return x;", "return 1 / 0;", "",
)]
cases += [(p.read_text(encoding="utf-8"), True)
          for p in sorted((ROOT / "examples").glob("*.slvn"))]
exe = ROOT / "build/silvenc"
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "fixture.slvn"
    for i, (source, expected) in enumerate(cases):
        try:
            validate(source)
            reference = True
        except pp.ParseBaseException:
            reference = False
        path.write_bytes(source.encode("utf-8"))
        result = subprocess.run([str(exe), "--parse", str(path)],
                                capture_output=True, text=True, timeout=5)
        assert reference == expected, (i, source, "reference disagreement")
        assert result.returncode == (0 if expected else 1), (i, source, result)
        if expected:
            assert result.stdout.startswith("syntax OK"), result
        else:
            assert not result.stdout and ": E_" in result.stderr, result
        ast = subprocess.run([str(exe), "--ast", str(path)],
                             capture_output=True, text=True, timeout=5)
        assert ast.returncode == (0 if expected else 1), (i, source, ast)
        if expected:
            assert ast.stdout.startswith("AST v0 root="), ast
        else:
            assert not ast.stdout and ": E_" in ast.stderr, ast
print(f"{len(cases)} native/reference parser and AST acceptance cases passed")
