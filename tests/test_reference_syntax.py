# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import unittest
import pyparsing as pp

from grammar.reference_syntax import validate


def body(s):
    return "fn main() -> i32 { " + s + " }"


VALID = [
    body("return 0;"),
    body("return 009;"),
    body("return 0xff + 0XFF - 0b10 + 0B11;"),
    body("let x: i32 = 1; return x;"),
    body("var x: i32 = 0; x = x + 1; return x;"),
    body("return (2 + 3) * 4 / 2 % 7;"),
    body("return -(-1);"),
    body("if (!false) { return 0; } else { return 1; }"),
    body("if (1 <= 2) { return 0; }"),
    body("if (1 >= 2) { return 1; } return 0;"),
    body("if (1 != 2) { return 0; }"),
    body("if (1 < 2) { return 0; }"),
    body("if (2 > 1) { return 0; }"),
    body("if (2 == 2) { return 0; }"),
    body("while (true) { return 0; }"),
    body("while (false) {} return 0;"),
    body("return f(1, g(), 3);"),
    body("return a - b - c;"),
    body("return a / b / c;"),
    body("let fn_value: i32 = 2; return fn_value;"),
    body("let boolish: i32 = 1; return boolish;"),
    body("return 6 / 3; // comment with Unicode: café\n"),
    "fn\r\nmain\t() -> i32 { return 0; } // EOF",
    "fn f(x: bool, y: u64) -> bool { return !x; }",
    "fn a() -> i32 { return 0; } fn b() -> i32 { return a(); }",
    "fn f(i: i8, j: i16, k: i64, l: u8, m: u16, n: u32) -> u64 {}",
]

INVALID = [
    "", "// comment only", body("return 0"),
    body("let x = 1; return x;"),
    body("var x: i32; return x;"),
    body("let if: i32 = 1; return if;"),
    body("let i32: i32 = 1; return i32;"),
    body("let café: i32 = 1; return 0;"),
    body("let 1x: i32 = 1; return 0;"),
    body("let x: Foo = 0; return x;"),
    body("return 0x;"), body("return 0b102;"),
    body("return 123abc;"), body("return 1_000;"),
    body("return 1.5;"), body("return +1;"),
    body("return 1 < 2 < 3;"),
    body("return 1 == 2 == 3;"),
    body("return true && false;"),
    body("return f(1,);"), body("return f(,1);"),
    body("return (1 + 2;"),
    body("if true { return 0; }"),
    body("if (true) return 0;"),
    body("if (true) {} else if (false) {}"),
    body("while true {}"), body("while (true) return 0;"),
    body("f(); return 0;"),
    body("return;"), body("{ return 0; }"),
    body("return 0; /* no block comments */"),
    body("return 1 = 2;"),
    body("return 0;") + " garbage",
    "fn main() { return 0; }",
    "fn main(x: i32,) -> i32 { return x; }",
    "fn fn() -> i32 { return 0; }",
    "fn main() -> void {}",
    "fn main() - > i32 { return 0; }",
    "fn main() -> i32 { return \"hi\"; }",
    "\ufeff" + body("return 0;"),
]


class ReferenceSyntaxTests(unittest.TestCase):
    def test_valid_syntax(self):
        for source in VALID:
            with self.subTest(source=source):
                validate(source)

    def test_invalid_syntax(self):
        for source in INVALID:
            with self.subTest(source=source):
                with self.assertRaises(pp.ParseBaseException):
                    validate(source)

    def test_semantics_explicitly_deferred(self):
        for source in [
            body("return undefined;"),
            body("return true;"),
            body("let x: i8 = 999; return x;"),
            body("let x: i32 = 1; x = 2; return x;"),
            body("return 1 / 0;"),
            body(""),
        ]:
            with self.subTest(source=source):
                validate(source)

    def test_examples(self):
        root = Path(__file__).resolve().parents[1]
        paths = sorted((root / "examples").glob("*.slvn"))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(path=path):
                validate(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
