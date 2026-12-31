"""Silven scalar IR draft: in-memory verifier/interpreter, not a compiler."""
# SPDX-License-Identifier: Apache-2.0
from dataclasses import dataclass
from semantics.reference_arithmetic import INT_TYPES, Value, binary, unary

TYPES = frozenset((*INT_TYPES, "bool"))
ARITH = frozenset(("+", "-", "*", "/", "%"))
ORDER = frozenset(("<", "<=", ">", ">="))
EQUALITY = frozenset(("==", "!="))


class IRValidationError(ValueError):
    pass


class IRResourceLimit(RuntimeError):
    """Reference executor limit, not a Silven language trap."""


def require(ok, msg):
    if not ok:
        raise IRValidationError(msg)


@dataclass(frozen=True)
class Instruction:
    out: str
    typ: str
    op: str
    args: tuple[str, ...] = ()
    imm: Value | str | None = None


@dataclass(frozen=True)
class Jump:
    target: str
    args: tuple[str, ...] = ()


@dataclass(frozen=True)
class Branch:
    cond: str
    yes: Jump
    no: Jump


@dataclass(frozen=True)
class Return:
    value: str


@dataclass(frozen=True)
class Block:
    name: str
    params: tuple[tuple[str, str], ...]
    instructions: tuple[Instruction, ...]
    end: Jump | Branch | Return


@dataclass(frozen=True)
class Function:
    name: str
    result: str
    blocks: tuple[Block, ...]

    @property
    def param_types(self):
        return tuple(t for _, t in self.blocks[0].params)


@dataclass(frozen=True)
class Module:
    functions: tuple[Function, ...]


def verify(module: Module):
    """Check block-local definitions, edges, calls, operation and return types."""
    functions = {}
    for f in module.functions:
        require(bool(f.name) and f.name not in functions, "duplicate/empty function")
        require(f.result in TYPES and bool(f.blocks), "invalid function signature")
        functions[f.name] = f
    require(bool(functions), "empty module")
    for f in module.functions:
        blocks = {}
        for b in f.blocks:
            require(bool(b.name) and b.name not in blocks, "duplicate/empty block")
            require(all(t in TYPES for _, t in b.params), "invalid block parameter type")
            blocks[b.name] = b
        for b in f.blocks:
            env = {}

            def define(name, typ):
                require(bool(name) and name not in env and typ in TYPES, "invalid/duplicate definition")
                env[name] = typ

            def use(name):
                require(name in env, "undefined or cross-block value: " + name)
                return env[name]

            def edge(j):
                require(isinstance(j, Jump) and j.target in blocks, "invalid branch target")
                require(j.target != f.blocks[0].name, "branch to entry block")
                require(tuple(use(a) for a in j.args) == tuple(t for _, t in blocks[j.target].params),
                        "edge argument types/arity")

            for name, typ in b.params:
                define(name, typ)
            for i in b.instructions:
                args = tuple(use(a) for a in i.args)
                if i.op == "const":
                    require(not args and isinstance(i.imm, Value) and i.imm.typ == i.typ,
                            "invalid typed constant")
                elif i.op == "call":
                    require(isinstance(i.imm, str) and i.imm in functions, "unknown callee")
                    callee = functions[i.imm]
                    require(args == callee.param_types and i.typ == callee.result, "call signature mismatch")
                elif i.op == "neg":
                    require(i.imm is None and len(args) == 1 and args[0] in INT_TYPES
                            and INT_TYPES[args[0]][1] and i.typ == args[0], "invalid neg")
                elif i.op == "not":
                    require(i.imm is None and args == ("bool",) and i.typ == "bool", "invalid not")
                elif i.op in ARITH | ORDER | EQUALITY:
                    require(i.imm is None and len(args) == 2 and args[0] == args[1], "binary operand mismatch")
                    t = args[0]
                    require(t in INT_TYPES or (t == "bool" and i.op in EQUALITY), "invalid binary type")
                    require(i.typ == (t if i.op in ARITH else "bool"), "invalid binary result type")
                else:
                    raise IRValidationError("unsupported op: " + i.op)
                define(i.out, i.typ)
            if isinstance(b.end, Return):
                require(use(b.end.value) == f.result, "return type mismatch")
            elif isinstance(b.end, Jump):
                edge(b.end)
            elif isinstance(b.end, Branch):
                require(use(b.end.cond) == "bool", "branch condition must be bool")
                edge(b.end.yes)
                edge(b.end.no)
            else:
                raise IRValidationError("missing/invalid terminator")
    return functions


def execute(module, name, args=(), *, max_steps=10000, max_depth=64):
    """Execute verified scalar IR. Each instruction/terminator takes one step."""
    functions = verify(module)
    require(name in functions, "unknown entry function")
    require(type(max_steps) is int and max_steps > 0 and type(max_depth) is int
            and 0 < max_depth <= 64, "invalid resource limit")
    steps = max_steps

    def tick():
        nonlocal steps
        if steps <= 0:
            raise IRResourceLimit("step budget exhausted")
        steps -= 1

    def invoke(f, values, depth):
        if depth > max_depth:
            raise IRResourceLimit("call depth exhausted")
        require(all(isinstance(v, Value) for v in values)
                and tuple(v.typ for v in values) == f.param_types, "entry arguments mismatch")
        blocks = {b.name: b for b in f.blocks}
        block = f.blocks[0]
        while True:
            env = dict(zip((n for n, _ in block.params), values))
            for i in block.instructions:
                tick()
                operands = tuple(env[a] for a in i.args)
                if i.op == "const":
                    result = i.imm
                elif i.op == "call":
                    result = invoke(functions[i.imm], operands, depth + 1)
                elif i.op in ("neg", "not"):
                    result = unary("-" if i.op == "neg" else "!", operands[0])
                else:
                    result = binary(i.op, *operands)
                env[i.out] = result
            tick()
            term = block.end
            if isinstance(term, Return):
                return env[term.value]
            if isinstance(term, Branch):
                term = term.yes if env[term.cond].value else term.no
            values = tuple(env[a] for a in term.args)
            block = blocks[term.target]

    return invoke(functions[name], tuple(args), 1)
