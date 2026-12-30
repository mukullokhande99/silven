# Silven language specification

**Status:** Working draft 0.0.1 (2026-12-30). Proposed semantics, not an implemented or stable standard.

## 1. Scope

Silven is a statically typed, ahead-of-time compiled systems language. It targets ordinary CPU software first, then embedded and heterogeneous platforms through explicit capabilities. The language should require neither a garbage collector nor an operating system in its freestanding profile.

## 2. Source and lexical conventions

Source files use the `.slvn` extension and UTF-8 encoding. Identifiers initially use ASCII letters, digits and underscores, beginning with a letter or underscore. Keywords are case-sensitive. Single-line comments begin with `//`. Braces delimit blocks; semicolons terminate declarations and expression statements.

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

### Initial grammar sketch (EBNF)

```ebnf
program    = { function } ;
function   = "fn", IDENT, "(", [ parameters ], ")", "->", type, block ;
parameters = parameter, { ",", parameter } ;
parameter  = IDENT, ":", type ;
type       = IDENT ;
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

This grammar deliberately omits pointers, structs, modules, generics, arrays and hardware extensions until their semantics are specified.

## 4. Initial type and execution semantics

- `bool`, `i8`, `i16`, `i32`, `i64`, `u8`, `u16`, `u32`, `u64`; no implicit signedness or width conversion. Integer literals require a compatible contextual type and must fit it.
- Conditions require `bool`. Arithmetic requires two operands of the same integer type. Comparisons produce `bool`.
- Arithmetic is checked by default: overflow, division by zero and signed minimum divided by -1 trap. Explicit wrapping and saturating operations are planned, not implicit build-mode changes.
- Integer division truncates toward zero; remainder has the dividend's sign. Unary minus is permitted on signed integers; logical negation requires a Boolean.
- Local bindings are initialized before use, lexically scoped, and cannot be reassigned unless declared with `var`. Shadowing is initially prohibited to simplify diagnostics.
- Evaluation order is left to right; arithmetic precedence follows the grammar.
- All non-void functions must return a value on every reachable exit. The hosted initial entry point is `fn main() -> i32`; the operating system's process ABI determines observable exit status.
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

The specification is intentionally incomplete. Examples are design sketches until a compiler and conformance tests exist.
