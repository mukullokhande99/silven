"""Internal JSON bridge from native lowering to the scalar reference verifier."""
# SPDX-License-Identifier: Apache-2.0
import json
import re

from compiler.reference_ir import (
    Block, Branch, Function, Instruction, IRValidationError, Jump, Module,
    Return, verify,
)
from semantics.reference_arithmetic import Value


def _obj(x, *keys):
    if type(x) is not dict or set(x) != set(keys):
        raise IRValidationError("unexpected IR object fields")
    return x


def _str(x):
    if type(x) is not str:
        raise IRValidationError("expected IR string")
    return x


def _list(x):
    if type(x) is not list:
        raise IRValidationError("expected IR array")
    return x


def _names(x):
    return tuple(_str(v) for v in _list(x))


def _jump(x):
    x = _obj(x, "kind", "target", "args")
    if x["kind"] != "jump":
        raise IRValidationError("expected jump")
    return Jump(_str(x["target"]), _names(x["args"]))


def _term(x):
    if type(x) is not dict:
        raise IRValidationError("expected IR terminator")
    if x.get("kind") == "jump":
        return _jump(x)
    if x.get("kind") == "return":
        return Return(_str(_obj(x, "kind", "value")["value"]))
    if x.get("kind") == "branch":
        x = _obj(x, "kind", "cond", "yes", "no")
        return Branch(_str(x["cond"]), _jump(x["yes"]), _jump(x["no"]))
    raise IRValidationError("unknown IR terminator")


def _instruction(x):
    x = _obj(x, "out", "type", "op", "args", "imm")
    typ, op, imm = _str(x["type"]), _str(x["op"]), x["imm"]
    if op == "const":
        if typ == "bool":
            if type(imm) is not bool:
                raise IRValidationError("Boolean constant must be JSON Boolean")
        else:
            # Decimal string prevents precision loss in JSON number consumers.
            if type(imm) is not str or not re.fullmatch(r"0|-?[1-9][0-9]{0,19}", imm):
                raise IRValidationError("invalid decimal constant")
            imm = int(imm)
        imm = Value(typ, imm)
    elif op == "call":
        imm = _str(imm)
    elif imm is not None:
        raise IRValidationError("unexpected IR immediate")
    return Instruction(_str(x["out"]), typ, op, _names(x["args"]), imm)


def _block(x):
    x = _obj(x, "name", "params", "instructions", "end")
    params = []
    for p in _list(x["params"]):
        p = _names(p)
        if len(p) != 2:
            raise IRValidationError("invalid parameter pair")
        params.append(p)
    return Block(_str(x["name"]), tuple(params),
                 tuple(_instruction(i) for i in _list(x["instructions"])), _term(x["end"]))


def _function(x):
    x = _obj(x, "name", "result", "blocks")
    return Function(_str(x["name"]), _str(x["result"]),
                    tuple(_block(b) for b in _list(x["blocks"])))


def _unique_object(pairs):
    x = {}
    for k, v in pairs:
        if k in x:
            raise IRValidationError("duplicate JSON object field")
        x[k] = v
    return x


def load_ir(text: str) -> Module:
    """Decode compiler-produced IR v0 and verify its complete graph.

    This versioned bridge is for local compiler tests, not an untrusted-input
    sandbox, stable interchange format or resource-bounded JSON parser.
    """
    try:
        x = _obj(json.loads(text, object_pairs_hook=_unique_object), "format", "functions")
        if x["format"] != "silven-ir-v0":
            raise IRValidationError("unsupported IR format")
        module = Module(tuple(_function(f) for f in _list(x["functions"])))
        verify(module)
        return module
    except (ValueError, TypeError, RecursionError) as error:
        raise IRValidationError(str(error)) from error
