# Silven roadmap

Status: design stage. Milestones are ordered by dependency, not calendar promises.

| Milestone | Deliverables | Exit criteria |
| --- | --- | --- |
| M0: Specification | Core syntax, type rules, diagnostics, design proposals | Reviewed spec and example programs |
| M1: Frontend | Lexer, parser, AST, semantic analysis | Positive and negative tests; deterministic diagnostics |
| M2: Native compiler | Typed IR, initial host backend, CLI | Compile and run integer functions, control flow and arithmetic checks |
| M3: Systems core | Arrays, structs, references, explicit unsafe, C ABI | Layout, lifetime, bounds and FFI conformance tests |
| M4: Embedded | RV32 freestanding target, startup/linking, MMIO | Build and execute a small firmware test in a simulator |
| M5: Transprecision | Exact-width integers, packed vectors, selected numeric formats | Bit-accurate reference tests and software/hardware comparisons |
| M6: Heterogeneous | Explicit target capabilities, address spaces, accelerator interfaces | Correct fallback or diagnostic and reproducible performance comparisons |

## Progress log

### Week 1 (2026-12-30): core syntax and grammar

- Draft 0.0.2 specifies lexical rules, reserved words, integer literals, grammar, precedence, associativity, and syntax boundaries.
- Added a lightweight executable syntax reference and positive/negative acceptance cases; this is not the production compiler.
- Added example .slvn source programs.

### Week 2 (2026-12-30): scalar type and arithmetic semantics

- Draft 0.0.3 specifies contextual literal typing, no implicit promotions, signed minimum literals, Boolean comparisons, overflow and division/remainder traps, binding scope, function types and diagnostic categories.
- Added a scalar oracle and exhaustive i8/u8 binary-operation checks, plus wider-type boundary tests. This is not an integrated source type checker.

**Next increment:** Week 3: memory model and safety design, including layout, ownership/lifetime alternatives, aliasing, arrays, raw pointers, MMIO and unsafe boundaries. M0 remains in progress.

## Initial release criteria (v0.1.0, proposed)

- Documented, reproducible compiler build and CLI.
- Working core programs on at least one host target.
- Parser, type checker and code-generation tests in CI.
- Diagnostics for unsupported syntax and features.
- No claim of production readiness, memory safety guarantees or C-level performance without evidence.

Compiler implementation language and backend remain design decisions. LLVM is a candidate; an MLIR-based extension pipeline can be evaluated after the scalar compiler is working.
