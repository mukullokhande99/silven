# SPDX-License-Identifier: Apache-2.0
import operator
import unittest

from semantics.reference_arithmetic import (
    INT_TYPES, Value, SemanticError, ArithmeticTrap, bounds, choose_int_type,
    literal, unary, binary,
)


class ScalarSemanticsTests(unittest.TestCase):
    def test_all_integer_widths(self):
        for typ, (width, signed) in INT_TYPES.items():
            lo = -(2 ** (width - 1)) if signed else 0
            hi = 2 ** (width - int(signed)) - 1
            self.assertEqual(bounds(typ), (lo, hi))
            self.assertEqual(literal(str(hi), typ).value, hi)
            self.assertEqual(literal(hex(hi), typ).value, hi)
            self.assertEqual(literal(bin(hi), typ).value, hi)
            with self.assertRaisesRegex(SemanticError, "E_RANGE"):
                literal(str(hi + 1), typ)
            with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
                binary("+", Value(typ, hi), Value(typ, 1))
            with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
                binary("-", Value(typ, lo), Value(typ, 1))
            self.assertEqual(binary("*", Value(typ, hi), Value(typ, 1)).value, hi)
            with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
                binary("*", Value(typ, hi), Value(typ, 2))
            for op in ("/", "%"):
                with self.assertRaisesRegex(ArithmeticTrap, "T_DIV_ZERO"):
                    binary(op, Value(typ, hi), Value(typ, 0))
            if signed:
                self.assertEqual(literal(str(-lo), typ, negative=True).value, lo)
                with self.assertRaisesRegex(SemanticError, "E_RANGE"):
                    literal(str(-lo + 1), typ, negative=True)
                with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
                    unary("-", Value(typ, lo))
                for op in ("/", "%"):
                    with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
                        binary(op, Value(typ, lo), Value(typ, -1))
            else:
                with self.assertRaisesRegex(SemanticError, "E_TYPE"):
                    literal("0", typ, negative=True)
                with self.assertRaisesRegex(SemanticError, "E_TYPE"):
                    unary("-", Value(typ, 0))

    def test_context_and_literal_rules(self):
        self.assertEqual(choose_int_type(), "i32")
        self.assertEqual(choose_int_type("u16"), "u16")
        self.assertEqual(choose_int_type(anchors=["i64", "i64"]), "i64")
        self.assertEqual(choose_int_type("i8", ["i8"]), "i8")
        for expected, anchors in [("bool", []), ("i8", ["u8"]), (None, ["i8", "i16"])]:
            with self.assertRaisesRegex(SemanticError, "E_TYPE"):
                choose_int_type(expected, anchors)
        self.assertEqual(literal("009").value, 9)
        self.assertEqual(literal("0" * 5000 + "1").value, 1)
        with self.assertRaisesRegex(SemanticError, "E_RANGE"):
            literal("9" * 5000)
        for token in ("", "-1", "0x", "0b102", "1_0", "１２", "1.5"):
            with self.assertRaisesRegex(SemanticError, "E_LITERAL"):
                literal(token)

    def test_type_errors_and_booleans(self):
        t, f = Value("bool", True), Value("bool", False)
        self.assertEqual(unary("!", t), f)
        self.assertEqual(binary("==", t, f), f)
        self.assertEqual(binary("!=", t, f), t)
        for op in ("+", "-", "*", "/", "%", "<", "<=", ">", ">="):
            with self.assertRaisesRegex(SemanticError, "E_TYPE"):
                binary(op, t, f)
        for op in ("+", "==", "<"):
            for a, b in [(Value("i8", 1), Value("u8", 1)),
                         (Value("i8", 1), Value("i16", 1)), (t, Value("i8", 1))]:
                with self.assertRaisesRegex(SemanticError, "E_TYPE"):
                    binary(op, a, b)
        for typ, val in [("bool", 1), ("i8", True), ("u8", -1), ("unknown", 0)]:
            with self.assertRaises(SemanticError):
                Value(typ, val)
        with self.assertRaises(SemanticError):
            unary("!", Value("i8", 1))
        with self.assertRaises(SemanticError):
            binary("&", Value("i8", 1), Value("i8", 1))

    def test_wide_division_without_float_rounding(self):
        for x, y, q, r in [
            (2**63 - 1, 3, 3074457345618258602, 1),
            (-(2**63), 3, -3074457345618258602, -2),
            (2**63 - 1, -3, -3074457345618258602, 1),
            (-(2**63), -3, 3074457345618258602, -2),
        ]:
            a, b = Value("i64", x), Value("i64", y)
            self.assertEqual(binary("/", a, b).value, q)
            self.assertEqual(binary("%", a, b).value, r)
        a, b = Value("u64", 2**64 - 1), Value("u64", 7)
        self.assertEqual(binary("/", a, b).value, (2**64 - 1) // 7)

    def test_exhaustive_8bit_binary_operations(self):
        comparisons = {"==": operator.eq, "!=": operator.ne, "<": operator.lt,
                       "<=": operator.le, ">": operator.gt, ">=": operator.ge}
        for typ, lo, hi in (("i8", -128, 127), ("u8", 0, 255)):
            vals = [Value(typ, x) for x in range(lo, hi + 1)]
            for a in vals:
                for b in vals:
                    x, y = a.value, b.value
                    results = {"+": x + y, "-": x - y, "*": x * y}
                    # 8-bit quotients are safe to compute independently via float truncation.
                    if y == 0:
                        results.update({"/": "T_DIV_ZERO", "%": "T_DIV_ZERO"})
                    elif typ == "i8" and x == -128 and y == -1:
                        results.update({"/": "T_OVERFLOW", "%": "T_OVERFLOW"})
                    else:
                        q = int(x / y)
                        results.update({"/": q, "%": x - q * y})
                    for op, expected in results.items():
                        if isinstance(expected, int) and not lo <= expected <= hi:
                            expected = "T_OVERFLOW"
                        if isinstance(expected, str):
                            try:
                                actual = binary(op, a, b)
                            except ArithmeticTrap as error:
                                self.assertEqual(str(error), expected, (typ, x, op, y))
                            else:
                                self.fail(f"{typ}: {x} {op} {y} should trap; got {actual}")
                        else:
                            self.assertEqual(binary(op, a, b), Value(typ, expected), (typ, x, op, y))
                    for op, fn in comparisons.items():
                        self.assertEqual(binary(op, a, b), Value("bool", fn(x, y)), (typ, x, op, y))


if __name__ == "__main__":
    unittest.main()
