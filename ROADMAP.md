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

**Next increment:** Week 2: type rules and arithmetic semantics, especially contextual literal typing, signed minimum, checked overflow, comparisons and semantic diagnostics. Memory model and compiler architecture follow. M0 remains in progress until the specification is reviewed and remaining core issues are resolved.

## Initial release criteria (v0.1.0, proposed)

- Documented, reproducible compiler build and CLI.
- Working core programs on at least one host target.
- Parser, type checker and code-generation tests in CI.
- Diagnostics for unsupported syntax and features.
- No claim of production readiness, memory safety guarantees or C-level performance without evidence.

Compiler implementation language and backend remain design decisions. LLVM is a candidate; an MLIR-based extension pipeline can be evaluated after the scalar compiler is working.
