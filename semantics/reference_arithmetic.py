"""Silven v0.0.3 scalar arithmetic oracle; not a source type checker."""
# SPDX-License-Identifier: Apache-2.0
from dataclasses import dataclass
import re

INT_TYPES = {f"{prefix}{bits}": (bits, prefix == "i")
             for prefix in ("i", "u") for bits in (8, 16, 32, 64)}


class SemanticError(ValueError):
    """Static type or literal error."""


class ArithmeticTrap(ArithmeticError):
    """Checked arithmetic failure at evaluation."""


def bounds(typ: str) -> tuple[int, int]:
    if typ not in INT_TYPES:
        raise SemanticError("E_TYPE: expected integer type")
    n, signed = INT_TYPES[typ]
    return (-(1 << (n - 1)), (1 << (n - 1)) - 1) if signed else (0, (1 << n) - 1)


@dataclass(frozen=True)
class Value:
    typ: str
    value: int | bool

    def __post_init__(self):
        if self.typ == "bool":
            if type(self.value) is not bool:
                raise SemanticError("E_TYPE: expected Boolean")
        else:
            lo, hi = bounds(self.typ)
            if type(self.value) is not int:
                raise SemanticError("E_TYPE: expected integer")
            if not lo <= self.value <= hi:
                raise SemanticError("E_RANGE: value outside type")


def choose_int_type(expected: str | None = None, anchors=()) -> str:
    """Resolve a single arithmetic island's context and typed anchors."""
    candidates = ([expected] if expected is not None else []) + list(anchors)
    if any(t not in INT_TYPES for t in candidates):
        raise SemanticError("E_TYPE: expected integer")
    if len(set(candidates)) > 1:
        raise SemanticError("E_TYPE: conflicting integer types")
    return candidates[0] if candidates else "i32"


def literal(token: str, typ: str = "i32", *, negative: bool = False) -> Value:
    """Type a lexical integer or a unary minus applied directly to a literal."""
    if not re.fullmatch(r"(?:0[xX][0-9a-fA-F]+|0[bB][01]+|[0-9]+)", token):
        raise SemanticError("E_LITERAL: malformed integer token")
    lo, hi = bounds(typ)
    if negative and lo == 0:
        raise SemanticError("E_TYPE: unsigned unary minus")
    # Chunk conversion avoids Python's configurable decimal-digit limit.
    base = 16 if token[:2].lower() == "0x" else 2 if token[:2].lower() == "0b" else 10
    digits = token[2:] if base != 10 else token
    limit = -lo if negative else hi
    v = 0
    for digit in digits:
        v = v * base + int(digit, base)
        if v > limit:
            raise SemanticError("E_RANGE: integer literal out of range")
    return Value(typ, -v if negative else v)


def checked(typ: str, n: int) -> Value:
    lo, hi = bounds(typ)
    if not lo <= n <= hi:
        raise ArithmeticTrap("T_OVERFLOW")
    return Value(typ, n)


def unary(op: str, a: Value) -> Value:
    if op == "!" and a.typ == "bool":
        return Value("bool", not a.value)
    if op == "-" and a.typ in INT_TYPES and INT_TYPES[a.typ][1]:
        return checked(a.typ, -a.value)
    raise SemanticError("E_TYPE: invalid unary operation")


def binary(op: str, a: Value, b: Value) -> Value:
    if a.typ != b.typ:
        raise SemanticError("E_TYPE: operands must have identical types")
    x, y = a.value, b.value
    if op in ("==", "!="):
        return Value("bool", (x == y) if op == "==" else (x != y))
    if a.typ == "bool":
        raise SemanticError("E_TYPE: Boolean ordering/arithmetic not allowed")
    if op == "<":
        return Value("bool", x < y)
    if op == "<=":
        return Value("bool", x <= y)
    if op == ">":
        return Value("bool", x > y)
    if op == ">=":
        return Value("bool", x >= y)
    if op == "+":
        return checked(a.typ, x + y)
    if op == "-":
        return checked(a.typ, x - y)
    if op == "*":
        return checked(a.typ, x * y)
    if op in ("/", "%"):
        if y == 0:
            raise ArithmeticTrap("T_DIV_ZERO")
        lo, _ = bounds(a.typ)
        if lo < 0 and x == lo and y == -1:
            raise ArithmeticTrap("T_OVERFLOW")
        q = abs(x) // abs(y)
        if (x < 0) != (y < 0):
            q = -q
        return checked(a.typ, q if op == "/" else x - q * y)
    raise SemanticError("E_OPERATOR: unsupported binary operator")
