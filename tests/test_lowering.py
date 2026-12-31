# SPDX-License-Identifier: Apache-2.0
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compiler.ir_bridge import load_ir
from compiler.reference_ir import execute, IRValidationError, IRResourceLimit, Branch, Jump
from semantics.reference_arithmetic import Value, ArithmeticTrap, INT_TYPES, bounds, binary

ROOT = Path(__file__).resolve().parents[1]
EXE = Path(os.environ.get("SILVENC_TEST_EXE", ROOT / "build/silvenc")).resolve()


class LoweringTests(unittest.TestCase):
    def compile(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "test.slvn"
            f.write_text(text, encoding="utf-8")
            return subprocess.run([str(EXE), "--emit-ir", str(f)], capture_output=True, text=True)

    def lower(self, text):
        result = self.compile(text)
        self.assertEqual(result.returncode, 0, result.stderr)
        return load_ir(result.stdout)

    def eval(self, text, name="f", args=(), **limits):
        return execute(self.lower(text), name, args, **limits)

    def test_examples(self):
        for p in sorted((ROOT / "examples").glob("*.slvn")):
            with self.subTest(p=p.name):
                self.assertEqual(self.eval(p.read_text(), "main"), Value("i32", 0))

    def test_all_widths_and_operations(self):
        for typ in INT_TYPES:
            lo, hi = bounds(typ)
            for op in ("+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">="):
                result = typ if op in ("+", "-", "*", "/", "%") else "bool"
                m = self.lower(f"fn f(a:{typ},b:{typ})->{result}{{return a{op}b;}}")
                for a, b in ((lo, hi), (hi, 0), (hi, 1), (hi, hi), (lo, max(lo, -1)), (7, 3)):
                    va, vb = Value(typ, a), Value(typ, b)
                    try:
                        expected = binary(op, va, vb)
                    except ArithmeticTrap as trap:
                        with self.assertRaisesRegex(ArithmeticTrap, str(trap)):
                            execute(m, "f", (va, vb))
                    else:
                        self.assertEqual(execute(m, "f", (va, vb)), expected)

    def test_constants_and_negation(self):
        for typ in INT_TYPES:
            lo, hi = bounds(typ)
            for value in (lo, hi, 0):
                self.assertEqual(self.eval(f"fn f()->{typ}{{return {value};}}"), Value(typ, value))
        self.assertEqual(self.eval("fn f()->i64{return -(0x8000000000000000);}"), Value("i64", -(2**63)))
        self.assertEqual(self.eval("fn f()->u64{return 0xffffffffffffffff;}"), Value("u64", 2**64-1))
        self.assertEqual(self.eval("fn f()->bool{return !(false==true);}"), Value("bool", True))
        for expr in ("-(-128)", "127+1", "-128/-1", "-128%-1"):
            with self.subTest(expr=expr), self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
                self.eval(f"fn f()->i8{{return {expr};}}")

    def test_forward_recursion_and_argument_order(self):
        m = self.lower("fn f()->i32{return g(9,2);} fn g(a:i32,b:i32)->i32{return a-b;}")
        self.assertEqual(execute(m, "f"), Value("i32", 7))
        self.assertEqual(self.eval("fn f(n:i32)->i32{if(n==0){return 1;}else{return n*f(n-1);}}",
                                   args=(Value("i32", 5),)), Value("i32", 120))
        # Both operands/arguments could trap; the leftmost reached one wins.
        for expr in ("(127+1)+(1/0)", "g(127+1,1/0)"):
            with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
                self.eval(f"fn f()->i8{{return {expr};}} fn g(a:i8,b:i8)->i8{{return a+b;}}")

    def test_control_flow_and_scopes(self):
        m = self.lower("""fn f(p:bool)->i32{
            var x:i32=10; var y:i32=2;
            if(p){let t:i32=3;x=x+t;}else{let t:i32=4;y=y+t;}
            while(y<8){var t:i32=1;y=y+t; if(y==7){x=x+2;}else{x=x+1;}}
            return x*10+y;
        }""")
        self.assertEqual(execute(m,"f",(Value("bool",True),)), Value("i32",208))
        self.assertEqual(execute(m,"f",(Value("bool",False),)), Value("i32",138))
        self.assertTrue(any(isinstance(b.end,Branch) for b in m.functions[0].blocks))
        self.assertTrue(any(isinstance(b.end,Jump) for b in m.functions[0].blocks))
        for src, expected in (
            ("fn f()->i32{if(false){return 1/0;}return 7;}",7),
            ("fn f()->i32{if(true){return 7;}else{return 1/0;}}",7),
            ("fn f()->i32{while(false){return 1/0;}return 7;}",7),
            ("fn f()->i32{return 7;return 1/0;}",7),
            ("fn f()->i32{var x:i32=0;while(x<2){if(x==1){return 7;}x=x+1;}return 9;}",7),
            ("fn f()->i32{var x:i32=0;while(x<3){var y:i32=0;while(y<2){y=y+1;}x=x+y;}return x;}",4),
        ):
            self.assertEqual(self.eval(src), Value("i32",expected),src)

    def test_semantic_errors_emit_nothing(self):
        for src, code in (
            ("fn f()->i8{return 128;}", "E_RANGE"),
            ("fn f()->i8{return true;}", "E_TYPE"),
            ("fn f()->i32{return x;}", "E_NAME"),
            ("fn f()->i32{return 1;return false;}", "E_TYPE"),
            ("fn f()->i32{}", "E_RETURN"),
        ):
            r = self.compile(src)
            self.assertEqual(r.returncode, 1)
            self.assertEqual(r.stdout, "")
            self.assertIn(code,r.stderr)

    def test_bridge_rejects_invalid_graph_and_schema(self):
        text = self.compile("fn f()->i32{return 1;}").stdout
        data = json.loads(text)
        self.assertEqual(self.compile("fn f()->i32{return 1;}").stdout, text)
        data["functions"][0]["blocks"][0]["end"]["value"] = "missing"
        with self.assertRaises(IRValidationError):
            load_ir(json.dumps(data))
        for text in ('{}','{"format":"bad","functions":[]}', '{"format":"silven-ir-v0","functions":[],"functions":[]}'):
            with self.assertRaises(IRValidationError):
                load_ir(text)

    def test_runner_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.slvn"
            for source, code, message in (
                ("fn main()->i32{return 42;}", 0, "i32: 42"),
                ("fn main()->i32{return 1/0;}", 3, "T_DIV_ZERO"),
                ("fn f()->i32{return 0;}", 1, "E_ENTRY"),
                ("fn main()->bool{return true;}", 1, "E_ENTRY"),
                ("fn main()->i32{while(true){}return 0;}", 4, "reference resource limit"),
            ):
                path.write_text(source, encoding="utf-8")
                r = subprocess.run([sys.executable, "-m", "compiler.run_ir", str(path), "--compiler", str(EXE)],
                                   cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertIn(message, r.stdout if code == 0 else r.stderr)

    def test_long_chain_and_reference_limits(self):
        self.assertEqual(self.eval("fn f()->i32{return 1"+"+1"*10000+";}", max_steps=30000), Value("i32",10001))
        with self.assertRaises(IRResourceLimit):
            self.eval("fn f()->i32{while(true){}return 0;}", max_steps=20)
        with self.assertRaises(IRResourceLimit):
            self.eval("fn f()->i32{return f();}", max_depth=5)


if __name__ == "__main__":
    unittest.main()
