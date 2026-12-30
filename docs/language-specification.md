# Silven language specification

**Status:** Working draft 0.0.2 (2026-12-30). Proposed semantics, not an implemented or stable standard.

## 1. Scope

Silven is a statically typed, ahead-of-time compiled systems language. It targets ordinary CPU software first, then embedded and heterogeneous platforms through explicit capabilities. The language should require neither a garbage collector nor an operating system in its freestanding profile.

## 2. Source and lexical conventions

The core syntax profile in draft 0.0.2 is fixed for the first frontend prototype. Future revisions may add syntax; semantic issues below remain open.

- Source files use `.slvn`, encoded as UTF-8 without a byte-order mark. Outside comments, tokens and whitespace are ASCII.
- Whitespace is space, tab, CR or LF. It may separate tokens, but not split a token. `//` comments run to CR, LF or end of file and act as whitespace. Block comments are not supported.
- Identifiers are case-sensitive and match `[A-Za-z_][A-Za-z0-9_]*`. Reserved words are `fn let var return if else while true false bool i8 i16 i32 i64 u8 u16 u32 u64`. Prefixes of longer identifiers are not reserved.
- Integer literals are unsigned lexical tokens: decimal (`[0-9]+`), hexadecimal (`0[xX][0-9a-fA-F]+`), and binary (`0[bB][01]+`). Leading decimal zeroes are still decimal. An integer token cannot immediately precede an identifier character. Numeric separators, octal notation, suffixes and floating literals are not in the core.
- A minus sign is a unary operator rather than part of a literal. Negative-literal range checking, including the most-negative signed value, is a semantic issue for the next draft.
- Braces delimit blocks. Semicolons terminate declarations, assignments and returns. Parentheses are required for function parameters, call arguments and control-flow conditions. Multi-character operators (`-> == != <= >=`) are contiguous tokens.

## 3. Proposed core syntax

```
fn add(a: i32, b: i32) -> i32 {
    return a + b;
}

fn main() -> i32 {
    let x: i32 = add(20, 22);
    return x - 42;
}
```

`let` creates an immutable local binding; `var` creates a mutable binding. Function parameters are immutable by default. Explicit parameter and return types are required in the first implementation. Local type inference can follow later.

### Core grammar (EBNF)

```ebnf
program    = function, { function } ;
function   = "fn", IDENT, "(", [ parameters ], ")", "->", type, block ;
parameters = parameter, { ",", parameter } ;
parameter  = IDENT, ":", type ;
type       = "bool" | "i8" | "i16" | "i32" | "i64"
           | "u8" | "u16" | "u32" | "u64" ;
block      = "{", { statement }, "}" ;
statement  = ("let" | "var"), IDENT, ":", type, "=", expression, ";"
           | IDENT, "=", expression, ";"
           | "return", expression, ";"
           | "if", "(", expression, ")", block, [ "else", block ]
           | "while", "(", expression, ")", block ;
expression = comparison ;
comparison = sum, [ ("==" | "!=" | "<" | "<=" | ">" | ">="), sum ] ;
sum        = product, { ("+" | "-"), product } ;
product    = unary, { ("*" | "/" | "%"), unary } ;
unary      = ("-" | "!"), unary | primary ;
primary    = INTEGER | "true" | "false"
           | IDENT, [ "(", [ expression, { ",", expression } ], ")" ]
           | "(", expression, ")" ;
```

A program contains at least one function definition. An empty block is syntactically valid. The grammar allows forward calls and does not resolve names, types or control-flow completeness; these are semantic checks. Control flow requires explicit brace-delimited bodies. `else if`, trailing commas, standalone blocks and expression statements (including discarded calls), logical binary operators, pointers, arrays, structs, modules, generics and hardware extensions are deliberately outside the initial syntax.

### Precedence and associativity

| Highest to lowest | Operators | Associativity |
| --- | --- | --- |
| Primary | literal, identifier, grouping, named call | n/a |
| Unary | `-`, `!` | right |
| Multiplicative | `*`, `/`, `%` | left |
| Additive | `+`, `-` | left |
| Comparison | `==`, `!=`, `<`, `<=`, `>`, `>=` | non-associative |

All comparisons have the same precedence in this draft. Unparenthesized chained comparisons are rejected rather than given C-like coercion semantics. Assignment is a statement, not an expression.

### Reference conformance

See [grammar/README.md](../grammar/README.md) for the executable syntax reference, its dependency, test procedure and limitations. See [examples](../examples) for .slvn source sketches. A successful syntax check does not establish semantic validity or executability.

## 4. Initial type and execution semantics

- `bool`, `i8`, `i16`, `i32`, `i64`, `u8`, `u16`, `u32`, `u64`; no implicit signedness or width conversion. Integer literals require a compatible contextual type and must fit it.
- Conditions require `bool`. Arithmetic requires two operands of the same integer type. Comparisons produce `bool`.
- Arithmetic is checked by default: overflow, division by zero and signed minimum divided by -1 trap. Explicit wrapping and saturating operations are planned, not implicit build-mode changes.
- Integer division truncates toward zero; remainder has the dividend's sign. Unary minus is permitted on signed integers; logical negation requires a Boolean.
- Local bindings are initialized before use, lexically scoped, and cannot be reassigned unless declared with `var`. Shadowing is initially prohibited to simplify diagnostics.
- Evaluation order is left to right; arithmetic precedence follows the grammar.
- All core functions have a non-void return type and must return a value on every reachable exit. The hosted initial entry point is `fn main() -> i32`; the operating system's process ABI determines observable exit status.
- Unsupported or ambiguous constructs are diagnosed rather than silently accepted.

## 5. Memory and interoperability direction

Later drafts must define references, lifetime and aliasing rules, arrays and bounds, allocation, layout, raw pointers, unsafe operations and C ABI interoperability. Safe operations should not permit dangling references or unchecked memory access. Raw pointer dereference, foreign calls with unverified contracts and MMIO require explicit unsafe boundaries. No claim of memory safety is made until these rules are implemented and tested.

## 6. Hardware-aware extension direction

Potential extensions include exact-width integer types, explicit packed vectors, fixed-point and custom floating formats, address spaces and accelerator operations. Numerical formats require precise encoding, rounding, exceptional values and conversion specifications. Mapping to instructions or accelerators must preserve the specified semantics; unsupported operations need a correct software fallback or a compile-time diagnostic. Target-specific features must be discoverable and optional.

## 7. Open design issues

- Ownership/borrowing versus alternative lifetime systems.
- Trap handling in freestanding builds, and proof-based check elimination.
- C layout, alignment, calling conventions, linker and startup behavior.
- Floating-point semantics, SIMD layout, concurrency and atomics.
- Backend and implementation-language choice after prototyping.

The specification is intentionally incomplete. Syntax acceptance cases exist, but examples remain non-executable design sketches until a compiler and semantic/execution conformance tests exist.
