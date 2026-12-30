"""Executable reference for the draft 0.0.2 syntax, not a compiler."""
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import argparse
import sys

import pyparsing as pp

pp.ParserElement.enable_packrat()

KEYWORDS = (
    "fn", "let", "var", "return", "if", "else", "while", "true", "false",
    "bool", "i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64",
)
TYPES = KEYWORDS[9:]
IDENT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_"


def keyword(value):
    return pp.Keyword(value, ident_chars=IDENT_CHARS)


def one_of(*tokens):
    return pp.MatchFirst([pp.Literal(t) for t in tokens])


def build_grammar():
    # A reserved word is excluded only when it is a complete identifier.
    reserved = "|".join(KEYWORDS)
    ident = pp.Regex(r"(?!(?:" + reserved + r")(?![A-Za-z0-9_]))[A-Za-z_][A-Za-z0-9_]*")
    integer = pp.Regex(r"(?:0[xX][0-9a-fA-F]+|0[bB][01]+|[0-9]+)(?![A-Za-z0-9_])")
    typ = pp.MatchFirst([keyword(t) for t in TYPES])
    expr, unary, block, stmt = (pp.Forward() for _ in range(4))
    args = expr + pp.ZeroOrMore("," + expr)
    primary = (
        integer | keyword("true") | keyword("false")
        | (ident + pp.Optional("(" + pp.Optional(args) + ")"))
        | ("(" + expr + ")")
    )
    unary <<= (one_of("-", "!") + unary) | primary
    product = unary + pp.ZeroOrMore(one_of("*", "/", "%") + unary)
    total = product + pp.ZeroOrMore(one_of("+", "-") + product)
    expr <<= total + pp.Optional(one_of("==", "!=", "<=", ">=", "<", ">") + total)
    declaration = (keyword("let") | keyword("var")) + ident + ":" + typ + "=" + expr + ";"
    assignment = ident + "=" + expr + ";"
    ret = keyword("return") + expr + ";"
    conditional = keyword("if") + "(" + expr + ")" + block + pp.Optional(keyword("else") + block)
    loop = keyword("while") + "(" + expr + ")" + block
    stmt <<= declaration | assignment | ret | conditional | loop
    block <<= "{" + pp.ZeroOrMore(stmt) + "}"
    parameter = ident + ":" + typ
    parameters = parameter + pp.ZeroOrMore("," + parameter)
    function = keyword("fn") + ident + "(" + pp.Optional(parameters) + ")" + "->" + typ + block
    program = pp.OneOrMore(function)
    program.ignore(pp.Regex(r"//[^\r\n]*"))
    return program


GRAMMAR = build_grammar()


def validate(source: str) -> None:
    """Raise ParseException for bad syntax; do not check types or execute."""
    GRAMMAR.parse_string(source, parse_all=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    failed = False
    for path in args.files:
        try:
            validate(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, pp.ParseBaseException) as error:
            print(f"{path}: {error}", file=sys.stderr)
            failed = True
        else:
            print(f"{path}: syntax OK")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
