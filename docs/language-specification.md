# Silven language specification

**Status:** Working draft 0.0.11 (2026-12-31). Proposed semantics, not an implemented or stable standard.

## 1. Scope

Silven is a statically typed, ahead-of-time compiled systems language. It targets ordinary CPU software first, then embedded and heterogeneous platforms through explicit capabilities. The language should require neither a garbage collector nor an operating system in its freestanding profile.

## 2. Source and lexical conventions

The core syntax profile in draft 0.0.2 is fixed for the first frontend prototype. Future revisions may add syntax. The scalar rules in Section 4 remain unchanged; memory design in Section 5 is a proposal.

- Source files use `.slvn`, encoded as UTF-8 without a byte-order mark. Outside comments, tokens and whitespace are ASCII.
- Whitespace is space, tab, CR or LF. It may separate tokens, but not split a token. `//` comments run to CR, LF or end of file and act as whitespace. Block comments are not supported.
- Identifiers are case-sensitive and match `[A-Za-z_][A-Za-z0-9_]*`. Reserved words are `fn let var return if else while true false bool i8 i16 i32 i64 u8 u16 u32 u64`. Prefixes of longer identifiers are not reserved.
- Integer literals are unsigned lexical tokens: decimal (`[0-9]+`), hexadecimal (`0[xX][0-9a-fA-F]+`), and binary (`0[bB][01]+`). Leading decimal zeroes are still decimal. An integer token cannot immediately precede an identifier character. Numeric separators, octal notation, suffixes and floating literals are not in the core.
- A minus sign is a unary operator rather than part of a literal. Negative-literal range checking, including the most-negative signed value, is specified in Section 4.
- Braces delimit blocks. Semicolons terminate declarations, assignments and returns. Parentheses are required for function parameters, call arguments and control-flow conditions. Multi-character operators (`-> == != <= >=`) are contiguous tokens.

### Native lexer interface

The C++17 lexer implements these lexical rules; see [lexer.md](lexer.md) for token kinds, byte spans, diagnostics and CLI documentation. Line and column numbers are one-based (byte columns); CRLF is one newline. Malformed UTF-8 and a leading BOM are rejected. Lexical success does not establish syntactic or semantic validity. No new source syntax is added.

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

See [grammar/README.md](../grammar/README.md) for the executable syntax reference, its dependency, test procedure and limitations. See [examples](../examples) for .slvn source sketches. The [native parser](parser.md) consumes lexer tokens and produces a source-spanned syntax tree. It checks the complete scalar grammar; the Python checker remains a separate reference. The [native AST layer](ast.md) normalizes syntax while retaining source spans, literal spellings and operation order. It remains untyped; the separate [semantic checker](semantic-analysis.md) produces typed annotations. A successful syntax check does not establish semantic validity or executability.

## 4. Core scalar type and execution semantics

Draft 0.0.3 specifies scalar semantics for the initial frontend; it introduces no new grammar productions. The following rules are normative for that draft. The native frontend and reference execution path now implement the initial scalar subset; experimental native code generation is available for hosted Linux x86-64.

### 4.1 Types and value domains

| Type | Mathematical value domain |
| --- | --- |
| `bool` | false, true |
| `i8`, `i16`, `i32`, `i64` | -2^(N-1) through 2^(N-1)-1 |
| `u8`, `u16`, `u32`, `u64` | 0 through 2^N-1 |

N is the declared bit width. These are logical value domains; storage size, alignment and ABI are separate topics for the memory-model milestone. Boolean values are not integers. There are no implicit integer promotions, widening, narrowing, signedness changes, truthiness rules or casts. Explicit conversions, bitwise operations, wrapping and saturating arithmetic are future syntax proposals.

### 4.2 Contextual typing

An initializer, assignment RHS, return expression and function argument inherit the declared type of the binding, target, enclosing return or matching parameter respectively. A control-flow condition expects `bool`.

For an integer arithmetic expression, collect constraints across its arithmetic/unary-minus subexpressions and transparent parentheses. A declared expected integer type and the types of referenced variables and function results constrain the same arithmetic island. All such constraints must agree exactly. Resolve an island before checking the range of its literals. Each integer literal adopts that type; if there are no constraints, the island defaults to `i32`. Defaulting never implicitly converts a typed expression and never widens on overflow.

A call result has its declared type; each argument forms a separate context using its own parameter type. Comparisons produce `bool`, so an enclosing Boolean context does not impose an integer width. The two comparison operands share a common type: integer arithmetic islands on both sides share integer constraints, defaulting to i32 if entirely unconstrained. Boolean equality/inequality instead requires two Boolean operands. A Boolean-producing expression is never implicitly converted into an arithmetic operand. Logical negation expects and produces Boolean.

Examples:

| Expression/context | Result |
| --- | --- |
| `let x: u8 = 200 + 1;` | Both literals are u8; value 201 |
| `let x: i16 = 1 + 2;` | Both literals are i16; value 3 |
| `let p: bool = 1 < 2;` | Integer operands default to i32; p is true |
| `let x: u8 = 256;` | Static E_RANGE |
| `let p: bool = 1;` | Static E_TYPE |
| Given `x: i8`, `return x + 1;` in an i16 function | Static E_TYPE, not promotion |
| Given `x: u8`, `y: i8`, `x == y` | Static E_TYPE |

### 4.3 Literal and unary-minus rules

An unsigned lexical integer token denotes a nonnegative mathematical integer, regardless of base. The token must fit the resolved type. Leading zeroes are decimal, and hexadecimal/binary are not bit-pattern reinterpretations.

For unary minus directly on an integer literal (ignoring only grouping parentheses), interpret the signed mathematical literal and range-check it once in the resolved **signed** integer type. Thus `let x: i8 = -128;` and `let x: i8 = -(128);` are legal, while `let x: i8 = 128;` and `let x: i8 = -129;` are static range errors. Unary minus on unsigned values is a static type error even for zero. All other signed unary-minus operations check overflow at evaluation, so negating a stored i8 value -128 traps.

### 4.4 Operations and traps

Operands are evaluated left to right. Both operands of arithmetic and comparison must have the same resolved type.

| Operation | Allowed operands | Result |
| --- | --- | --- |
| `+`, `-`, `*`, `/`, `%` | same integer type | same integer type |
| unary `-` | signed integer | same integer type |
| `==`, `!=` | same integer type or two bool values | bool |
| `<`, `<=`, `>`, `>=` | same integer type | bool |
| unary `!` | bool | bool |

Checked arithmetic is the default for signed and unsigned integers. Addition, subtraction, multiplication and nonliteral signed negation trap if the mathematical result is outside the result type. Division or remainder by zero traps. For signed MIN divided or reduced modulo -1, both operators trap even though the mathematical remainder itself is zero. Otherwise division truncates toward zero, and the remainder is defined by r = a - trunc(a/b)*b; a nonzero remainder has the sign of a. There is no floating-point intermediate.

An out-of-range literal is a static error. An operation with well-typed operands that overflows is an evaluation trap, even when operands are constant. For example, an i8 binding initialized by `127 + 1` is well typed, but traps when evaluated. A compiler may fold or lower such an expression to a trap but must not introduce a trap on an unexecuted path. Debug/release mode and optimization may not change the semantics. Trap delivery and recovery/freestanding behavior remain open.

### 4.5 Bindings, functions, and control flow

- All function names are collected before checking bodies, permitting forward references and recursion. Duplicate function names and overloads are not allowed.
- Each parameter has a unique name and is immutable. Local bindings are introduced only after their initializer, are lexically scoped to their block, and require an explicit type. A redeclaration in the same scope or shadowing of a visible parameter, local or function name is rejected. Disjoint sibling blocks may reuse a name.
- Local variables cannot be accessed outside their scope. Assignment requires an existing mutable `var` binding and exactly matching RHS type. Function names may be called, not used as first-class values. Calls require exactly the declared number of arguments and matching types, with left-to-right evaluation.
- `if` and `while` conditions must be Boolean; only the selected branch/body is executed. Every core function has an explicit non-void result and all reachable normal exits must return it. The initial frontend may conservatively require a guaranteed return on syntactically reachable paths: a return ends a path; an if with an else ends it if both branches end it; a while alone is not a guaranteed return. Full control-flow analysis is deferred.
- An executable's hosted entry point is exactly `fn main() -> i32`. Source syntax and independent function checking do not require main; executable construction does. The process ABI determines observable exit status.

### 4.6 Diagnostic categories

The initial frontend should report source locations with stable diagnostic categories. Spelling and presentation may evolve.

| Category | Meaning | Stage |
| --- | --- | --- |
| E_LITERAL | malformed integer token (normally rejected by lexer) | static |
| E_TYPE | incompatible operand, context or conversion | static |
| E_RANGE | integer literal outside resolved domain | static |
| E_NAME | unresolved, duplicate or shadowing identifier | static |
| E_MUT | write to immutable binding | static |
| E_ARITY | argument count mismatch | static |
| E_RETURN | possible normal exit without return | static |
| E_ENTRY | invalid or missing hosted entry point | executable validation |
| T_OVERFLOW | out-of-range arithmetic result or MIN / -1 or MIN % -1 | evaluation |
| T_DIV_ZERO | zero divisor | evaluation |

Unsupported operators are rejected by the grammar; the scalar API also reports E_OPERATOR for unsupported operations. The [scalar arithmetic oracle](../semantics/README.md) makes value-domain, contextual type selection, literal and arithmetic rules independently testable, but is not a source-level semantic checker. The native [semantic checker](semantic-analysis.md) now implements scalar source name, scope, call, return and type checks, including contextual literals and optional hosted entry validation. Runtime traps are not evaluated by the checker.

## 5. Memory and interoperability design (proposal)

Week 3 develops a candidate memory model in [memory-model.md](memory-model.md). It distinguishes logical types from native layout, defines candidate scalar encoding and layout calculations, bounds checks, whole-object shared/exclusive loan rules, storage and lifetime boundaries, and outlines explicit unsafe/raw-pointer, MMIO and DMA contracts. The [reference memory oracle](../semantics/reference_memory.py) tests selected rules without allocating real storage or compiling memory operations.

The current grammar and scalar semantics are unchanged. The proposed native profiles are not platform C ABIs; references, arrays, records, pointers, allocators, unsafe syntax, target-specific layouts, and concurrency are not yet source-language features. Ownership and aliasing alternatives require review and frontend experiments before adoption. No memory safety or hardware-access guarantee is claimed.

## 6. Hardware-aware extension direction

Potential extensions include exact-width integer types, explicit packed vectors, fixed-point and custom floating formats, address spaces and accelerator operations. Numerical formats require precise encoding, rounding, exceptional values and conversion specifications. Mapping to instructions or accelerators must preserve the specified semantics; unsupported operations need a correct software fallback or a compile-time diagnostic. Target-specific features must be discoverable and optional.

## 7. Compiler architecture proposal

See [compiler-architecture.md](compiler-architecture.md) for the proposed pipeline, backend-independent scalar IR, checked-arithmetic lowering contract and compiler validation plan. The [native source-to-IR lowering pass](source-to-ir.md) emits typed control-flow graphs that the Python reference verifier and interpreter can validate and execute. The experimental [LLVM backend](native-backend.md) generates hosted Linux x86-64 native executables from verified graphs. No new source-language features are introduced in this draft.

## 8. Open design issues

- Ownership/borrowing versus alternative lifetime systems.
- Trap handling in freestanding builds, and proof-based check elimination.
- C layout, alignment, calling conventions, linker and startup behavior.
- Floating-point semantics, SIMD layout, concurrency and atomics.
- Backend and implementation-language choice after prototyping.

The specification is intentionally incomplete. Syntax acceptance, scalar arithmetic and selected proposed memory rules have reference tests, and the scalar examples now have program-level reference execution tests. Native scalar execution is experimental; memory-model source support remains future work.
