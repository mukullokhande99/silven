# Compiler architecture (proposal 0.0.5)

**Status:** Week 4 design and executable scalar IR prototype. Weeks 5–9 implemented the native lexer, scalar parser, normalized untyped AST, scalar semantic checker with typed annotations and source-to-IR lowering; Week 10 adds an experimental LLVM 19 hosted Linux x86-64 backend and native executable generation. Stable IR format, permanent runtime ABI and other targets are not implemented. The source grammar and scalar semantics from previous drafts are unchanged.

## 1. Pipeline and design boundary

```
.slvn source
  -> lexer (token + source span)
  -> parser (syntax tree + source spans)
  -> AST construction (normalized untyped syntax representation)
  -> name resolution (function table, lexical scope)
  -> type checking (typed AST, contextual literals, control-flow checks)
  -> scalar Silven IR (verified typed control-flow graph)
  -> target lowering (initial candidate: LLVM IR)
  -> object + hosted runtime / linker
  -> executable
```

Parse and type-check errors prohibit code emission. The lexer/parser cannot choose machine types or promote values; the type checker resolves literal contexts from the language specification. The IR is backend-independent and retains exact widths, signedness, Boolean type, trapping operations and control-flow order. The backend must preserve those semantics.

## 2. Implementation options

| Approach | Advantages | Risks |
| --- | --- | --- |
| C++ with direct LLVM backend | close integration with LLVM, explicit data structures, established native toolchain | build/dependency complexity; C++ memory safety management |
| Rust with LLVM bindings | safer implementation, expressive enums | binding/version compatibility, ecosystem complexity |
| Python compiler/reference | rapid iteration and easy testing | slower frontend, additional distribution/runtime dependency |
| C transpilation | quick portable prototype | C promotions, undefined behavior and trap semantics need explicit handling |
| MLIR-first | extensible dialects and multi-level transformations | additional infrastructure before a small scalar compiler is available |

**Recommendation:** a C++ frontend and a direct LLVM backend (C++17 or newer, exact standard and LLVM release pinned after a toolchain spike). Keep Python reference models for testing and keep the Silven IR contract independent of both. This is a proposal, not an approved irreversible language/toolchain choice. Evaluate MLIR later for domain-specific precision, SIMD and accelerator lowering. Avoid writing custom machine-code emitters initially.

First candidate deployment profile: hosted x86-64 Linux. Next: freestanding RV32 target with explicitly chosen ISA/ABI, linker script, startup and trap runtime. AArch64 and other targets follow only after conformance. Target layouts must be verified instead of assuming candidate native memory layout equals a C ABI.

## 3. Interfaces

- Token: kind, lexeme, byte span, source ID; diagnostics use source location and stable category. Preserve UTF-8 byte offsets even when comments contain multibyte characters.
- AST: function, parameter, block, declaration (let/var), assignment, return, if, while, call, identifier, literal, unary and binary nodes. AST retains syntax and spans without premature literal coercion.
- Typed AST: resolved symbols, explicit scalar types and typed literals; no implicit width conversion. Track mutable bindings and conservative returns. Invalid source produces diagnostics, not partial runnable IR.
- IR module: typed functions containing blocks, with explicit block parameters, ordered instructions and one terminator. Verification is required before execution/lowering. Source spans on IR instructions are planned.
- Backend interface: verified module + target profile -> object or structured diagnostic. No automatic reinterpretation of unsupported operations. Current CLI: silvenc --check and --check-executable perform static checking; --emit-ir emits the experimental JSON bridge. The Python reference runner executes verified source-lowered IR; native build is available through the experimental `./silven build` launcher (Python driver, LLVM 19).

## 4. Scalar IR v0 (in-memory prototype)

Types: bool, i8/i16/i32/i64, u8/u16/u32/u64. Each function has a declared return type and entry block parameters define its signature. The module has unique function identifiers; function-local block names are unique. Every block has typed parameters, ordered instructions with single-assignment results and a return, jump or conditional branch terminator.

Value names are block-local; a use must refer to a parameter or earlier definition in that block. Cross-block data flows through explicit edge arguments rather than direct references. Entry blocks have no predecessor in this profile; other blocks may have backedges. Edge argument count and types must exactly match destination parameters. Variables can be represented by new values and carried across branch joins and loops; the Week 9 AST-to-IR pass performs this transformation. This is a restricted SSA-style representation, not a full SSA construction algorithm.

| Kind | Semantics |
| --- | --- |
| const | already range-checked typed Value; signed minimum literal has its final signed value |
| +, -, *, /, % | same-width/signedness integer operands, same result type, checked |
| neg, not | signed negation (checked), Boolean negation |
| ==, !=, <, <=, >, >= | matching operand types, bool result; bool supports equality only |
| call | statically named function, typed arguments/result, forward calls and recursion |
| jump | transfer to target with typed block arguments |
| branch | bool condition; evaluate only selected successor |
| return | exact declared result type |

Illustrative notation (not a parser or stable textual format):

```
fn add(%x: i32, %y: i32) -> i32:
entry(%x: i32, %y: i32):
  %result: i32 = checked.add %x, %y
  return %result
```

The Python model uses dataclasses instead of textual assembly. It verifies all blocks (even unreachable ones) and executes only reached instructions. Arithmetic delegates to the Week 2 scalar oracle. A bounded step and recursion budget protects the prototype against infinite execution; resource-limit exceptions are not Silven traps. The reference is not a source type checker, optimizer, general serialization verifier or sandbox.

## 5. Checked arithmetic lowering contract

Never replace Silven checks with LLVM poison/undefined behavior or unchecked C arithmetic. A candidate LLVM lowering follows the operation's signedness and width:

- Addition/subtraction/multiplication: compute result plus overflow flag using appropriate signed/unsigned overflow intrinsics or an equivalent proved lowering, then branch to a non-returning trap path on overflow.
- Negation: checked signed subtraction from zero, including minimum value.
- Division and remainder: guard zero divisor and signed MIN/-1 **before** executing the division/remainder instruction. Silven specifies a trap for both signed operations in that case.
- Comparison: select signed or unsigned comparison according to type; Boolean representation internal to backend need not equal its future storage encoding.
- Preserve selected-path evaluation and trap order. Do not hoist possibly trapping instructions into unexecuted branches or remove observable traps. Use a dedicated trap ABI with diagnostic categories once host/freestanding runtime contracts are defined.

LLVM overflow flags or division instructions alone are not a complete trapping implementation. Backend-specific optimizations require tests at different optimization levels and a verified LLVM module. No LLVM code is emitted in Week 4.

## 6. Validation strategy

1. Existing grammar and scalar/memory reference tests stand as independent specification checks.
2. IR verification tests reject missing values, type mismatches, incompatible edges, unsupported operations and invalid call targets.
3. Execute hand-built IR for calls, loops, conditional traps and boundary arithmetic. Differential checks compare results with the scalar oracle; because the interpreter delegates scalar evaluation to that oracle, these checks validate IR wiring/type/control behavior, not an independent arithmetic implementation.
4. Week 9 compares typed source-to-IR lowering and reference execution against program-level expected results and the scalar oracle. Negative source diagnostics are retained; emitted IR source spans remain planned.
5. Once native lowering exists, compare native return values and trap categories against the reference for generated and hand-written scalar programs, O0 vs optimized builds, and eventually RV32 simulation. Do not use process exit code alone for arbitrary-width results: use test harness output or an ABI-aware wrapper.
6. Keep the source spec authoritative; no performance claims before repeatable native benchmarks.

## 7. Hardware extension boundary

Do not add memory, SIMD, posit, custom FP, bit-width or accelerator operations to the scalar IR before their source semantics are defined. Future IR operations must explicitly represent address spaces, placement, memory effects, synchronization and numerical conversion/rounding. A target capability query/lowering can select compatible instructions or a semantics-preserving fallback, or reject unsupported features. The Week 3 ownership, pointer, layout and device contracts remain proposals. Do not lower MMIO to ordinary memory or pretend a hardware effect can be simulated transparently.

## 8. References and next work

- [LLVM Language Reference](https://llvm.org/docs/LangRef.html): integer arithmetic, checked-overflow intrinsics, division and remainder constraints.
- [MLIR Language Reference](https://mlir.llvm.org/docs/LangRef/): dialects and conversion infrastructure.
- [Executable IR reference](../compiler/reference_ir.py) and [tests](../tests/test_reference_ir.py).

Week 10 implements the [hosted native backend spike](native-backend.md). Week 11 adds the user-facing CLI, O0–O3 dynamic native conformance and toolchain discovery; next, evaluate optimization behavior and reproducibility. Keep the implementation stack and trap ABI reviewable.
