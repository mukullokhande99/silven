# SPDX-License-Identifier: Apache-2.0
import itertools
import unittest
from compiler.reference_ir import (
    Block, Branch, Function, Instruction as I, Jump, Module, Return,
    IRValidationError, IRResourceLimit, execute, verify,
)
from semantics.reference_arithmetic import Value, ArithmeticTrap, INT_TYPES, bounds, binary


def const(out, typ, value):
    return I(out, typ, "const", imm=Value(typ, value))


def one(params, result, instructions, end):
    return Module((Function("f", result, (Block("entry", params, instructions, end),)),))


def sum_module():
    # Loop-carried values are block arguments, not mutable IR registers.
    init = Block("entry", (("n", "i32"),),
                 (const("zero", "i32", 0), const("one", "i32", 1)),
                 Jump("check", ("n", "one", "zero")))
    check = Block("check", (("n", "i32"), ("i", "i32"), ("s", "i32")),
                  (I("continue", "bool", "<=", ("i", "n")),),
                  Branch("continue", Jump("body", ("n", "i", "s")), Jump("exit", ("s",))))
    body = Block("body", check.params,
                 (const("one", "i32", 1), I("sum", "i32", "+", ("s", "i")),
                  I("next", "i32", "+", ("i", "one"))),
                 Jump("check", ("n", "next", "sum")))
    exit_ = Block("exit", (("result", "i32"),), (), Return("result"))
    return Module((Function("sum", "i32", (init, check, body, exit_)),))


class IRTests(unittest.TestCase):
    def test_loop(self):
        m = sum_module()
        for n in range(-3, 101):
            self.assertEqual(execute(m, "sum", (Value("i32", n),)),
                             Value("i32", max(0, n) * (max(0, n) + 1) // 2))

    def test_calls_and_forward_reference(self):
        main = Function("main", "i32", (Block("entry", (),
                        (const("a", "i32", 20), const("b", "i32", 22),
                         I("r", "i32", "call", ("a", "b"), "add")), Return("r")),))
        add = Function("add", "i32", (Block("entry", (("a", "i32"), ("b", "i32")),
                        (I("r", "i32", "+", ("a", "b")),), Return("r")),))
        self.assertEqual(execute(Module((main, add)), "main"), Value("i32", 42))

    def test_conditional_trap_only_when_selected(self):
        m = Module((Function("f", "i8", (
            Block("entry", (("choose", "bool"),), (), Branch("choose", Jump("trap"), Jump("ok"))),
            Block("trap", (), (const("x", "i8", 127), const("one", "i8", 1),
                               I("r", "i8", "+", ("x", "one"))), Return("r")),
            Block("ok", (), (const("r", "i8", 7),), Return("r")),
        )),))
        self.assertEqual(execute(m, "f", (Value("bool", False),)), Value("i8", 7))
        with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
            execute(m, "f", (Value("bool", True),))

    def test_binary_boundaries(self):
        for typ in INT_TYPES:
            lo, hi = bounds(typ)
            vals = sorted({lo, hi, 0, 1, max(lo, -1)})
            for op in ("+", "-", "*", "/", "%", "<", "<=", ">", ">=", "==", "!="):
                result = typ if op in "+-*/%" else "bool"
                m = one((("x", typ), ("y", typ)), result, (I("r", result, op, ("x", "y")),), Return("r"))
                for x, y in itertools.product(vals, repeat=2):
                    a, b = Value(typ, x), Value(typ, y)
                    try:
                        expected = binary(op, a, b)
                    except ArithmeticTrap as e:
                        with self.assertRaisesRegex(ArithmeticTrap, str(e)):
                            execute(m, "f", (a, b))
                    else:
                        self.assertEqual(execute(m, "f", (a, b)), expected)

    def test_unary_boolean(self):
        m = one((("x", "bool"),), "bool", (I("r", "bool", "not", ("x",)),), Return("r"))
        self.assertEqual(execute(m, "f", (Value("bool", True),)), Value("bool", False))
        m = one((("x", "i8"),), "i8", (I("r", "i8", "neg", ("x",)),), Return("r"))
        self.assertEqual(execute(m, "f", (Value("i8", 10),)), Value("i8", -10))
        with self.assertRaisesRegex(ArithmeticTrap, "T_OVERFLOW"):
            execute(m, "f", (Value("i8", -128),))

    def test_reject_invalid_ir(self):
        bad = [
            one((), "i32", (), Return("x")),
            one((("x", "i32"),), "i32", (const("x", "i32", 1),), Return("x")),
            one((("x", "i32"), ("y", "u32")), "i32", (I("r", "i32", "+", ("x", "y")),), Return("r")),
            one((("x", "bool"), ("y", "bool")), "bool", (I("r", "bool", "<", ("x", "y")),), Return("r")),
            one((("x", "i32"),), "bool", (), Return("x")),
            one((), "i32", (), Jump("missing")),
            one((("x", "i32"),), "i32", (I("r", "i32", "call", ("x",), "missing"),), Return("r")),
            one((("x", "u8"),), "u8", (I("r", "u8", "neg", ("x",)),), Return("r")),
            one((("x", "i32"),), "i32", (I("r", "i32", "load", ("x",)),), Return("r")),
            one((), "i32", (I("r", "i32", "const", imm=Value("u32", 1)),), Return("r")),
            Module((Function("f", "i32", (Block("entry", (("x","i32"),), (), Jump("b")),
                                          Block("b", (("y","i32"),), (), Return("y")))),)),
            Module((Function("f", "i32", (Block("entry", (("x","i32"),), (), Jump("b")),
                                          Block("b", (), (), Return("x")))),)),
        ]
        for i, m in enumerate(bad):
            with self.subTest(i=i), self.assertRaises(IRValidationError):
                verify(m)

    def test_resource_limits(self):
        with self.assertRaises(IRResourceLimit):
            execute(sum_module(), "sum", (Value("i32", 100),), max_steps=10)
        m = one((("x", "i32"),), "i32", (I("r", "i32", "call", ("x",), "f"),), Return("r"))
        with self.assertRaises(IRResourceLimit):
            execute(m, "f", (Value("i32", 0),), max_depth=5)


if __name__ == "__main__":
    unittest.main()
