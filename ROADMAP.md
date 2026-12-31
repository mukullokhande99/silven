# Silven roadmap

Status: early frontend implementation; systems design remains a proposal. Milestones are ordered by dependency, not calendar promises.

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

### Week 3 (2026-12-30): memory model and safety design

- Draft 0.0.4 adds a candidate native layout, bounded-array semantics, whole-object loan discipline, lifetimes, unsafe/raw-pointer obligations, MMIO and DMA design. The grammar is unchanged; ownership and ABI remain open.
- Added a layout, scalar representation, bounds and borrow-state reference oracle with tests. It does not implement source-level ownership or memory safety.

### Week 4 (2026-12-31): compiler architecture and typed IR

- Draft 0.0.5 defines a proposed frontend, typed scalar block-argument IR, checked arithmetic lowering, diagnostics, target strategy and conformance plan.
- Added an executable IR verifier/interpreter with typed arithmetic, calls, branches and loops. It does not compile source or emit native code. C++/LLVM is a proposed implementation stack pending a toolchain spike; memory design remains provisional.

### Week 5 (2026-12-31): native lexer

- Draft 0.0.6 adds documented lexical diagnostics and source spans without changing scalar syntax.
- Implemented a standalone C++17 lexer and silvenc --tokens CLI, GNU Make build and native tests. The C++ frontend choice remains reviewable; LLVM is not yet required.
- Verified native tokenization, lexical errors, Unicode comments and byte offsets; the prior Python reference suite still runs separately.

### Week 6 (2026-12-31): native scalar parser

- Draft 0.0.7 connects the C++17 lexer to a recursive-descent parser and source-spanned syntax tree, preserving the fixed scalar grammar and precedence.
- Added silvenc --parse, native structural/negative tests, and a comparison script for the Week 1 grammar fixtures and examples. No integrated semantic checks or code generation yet.

### Week 7 (2026-12-31): native normalized AST

- Draft 0.0.8 documents a C++17 AST arena and parser-to-AST normalization preserving full spans, anchors, declared types, literal spellings and evaluation order.
- Added AST structural verification, deterministic silvenc --ast debug dumps, native tests and acceptance comparisons. No semantic checking or source-to-IR lowering yet.

### Week 8 (2026-12-31): native scalar semantic analysis

- Draft 0.0.9 connects the AST to a C++17 scalar checker with signature collection, lexical scope, mutability, contextual type constraints, literal range checks, conservative returns and optional hosted entry validation.
- Added typed NodeId annotations, silvenc --check and --check-executable. No new grammar or runtime evaluation; memory and ABI proposals are unchanged.
- Local validation: 162 lexer, 38 parser, 16 AST cases, 87 semantic assertions, 74 Python/native acceptance comparisons and 23 Python reference unit tests passed. Both example CLI checks passed; the semantic suite also passed under GCC undefined-behavior sanitizer.

### Week 9 (2026-12-31): source-to-IR lowering and reference execution

- Draft 0.0.10 adds C++17 lowering of checked scalar ASTs to the existing typed block-argument IR, including calls, precise literal constants, checked arithmetic, branches, early returns and loop-carried bindings.
- Added silvenc --emit-ir, a versioned experimental JSON bridge validated by the Python IR verifier, and a reference runner for hosted main. No native code or new language syntax.
- Added source-level lowering conformance tests covering all integer types and binary operators, direct minimum literals, trap order, scope, recursion, control flow, invalid source/IR, CLI and long expressions.
- Local validation: 162 lexer, 38 parser, 16 AST and 87 semantic checks, 74 native/reference acceptance comparisons, and 32 Python unit tests (including 9 lowering tests) passed. Both example modules returned i32: 0. The 9 lowering tests also passed with a GCC undefined-behavior-sanitized compiler.

### Week 10 (2026-12-31): experimental LLVM native backend

- Draft 0.0.11 adds verified scalar IR to textual LLVM IR lowering, exact-width values, block-argument phi nodes, checked arithmetic guards, calls, branches and loops. LLVM 19 C API adapter emits Linux x86-64 PIC objects; the host C linker produces standalone native executables with a minimal hosted runtime.
- Tested LLVM 19.1.7 via its installed shared library (no Clang executable required). 72 source cases, 144 native executable runs at O0/O2, CLI failure/overwrite checks and existing regression suites passed: 162 lexer, 38 parser, 16 AST, 87 semantic checks, 74 parser/AST acceptance comparisons, 32 Python tests, 205 browser differential cases, four resource-limit cases and 35 link/asset checks.
- This is a replaceable backend/toolchain spike, not a commitment to ctypes, a stable ABI, native memory safety or other targets. Native output is hosted and dynamically linked; native programs do not have the reference interpreter's resource budgets.

### Week 11 (2026-12-31): native conformance and compiler CLI

- Draft 0.0.12 retains the scalar semantics. Added root `./silven` launcher, doctor, frontend/reference commands and native artifact selection (executable, LLVM text, object and assembly). LLVM O0/O1/O2/O3 supported; prior entry points remain compatible.
- Independent dynamic-input arithmetic oracle: 1,112 source-level value/trap cases matched the IR interpreter and 4,448 native executions across four optimization levels. 32 identical repeat object builds matched locally. Existing 72 source cases/144 native O0/O2 executions, CLI smoke checks and frontend/playground regression suites passed.
- Reviewed the private hosted runtime convention and detected LLVM X86/AArch64/RISCV initialization symbols. Cross-linkers and emulators were absent; only Linux x86-64 is tested/supported. No permanent ABI, portability or performance claims.

**Next increment:** Week 12: evaluate optimization behavior, code-size/performance baseline measurements and trap-preservation tests; review portable backend integration and CI. Keep checks and semantics intact, and defer structural memory features to their scoped milestone.

## Parallel user ecosystem

- Ecosystem Week 10 (2026-12-31): static documentation landing page and learning guide for the implemented scalar profile, including examples, types, diagnostics, setup and contributing.
- Ecosystem Week 11 (2026-12-31): experimental bounded browser-local playground with editable source, seven examples, worker execution, exact-width checked BigInt arithmetic and diagnostics. The JavaScript implementation is independent of the native frontend. Local verification: 205 native/reference differential cases, four resource-limit cases and 35 local links/anchors/assets passed; full browser smoke test is included but was blocked by a missing Chromium executable in the development environment. See [ecosystem documentation](docs/user-ecosystem.md). GitHub Pages deployment requires repository configuration and verification.
- Next ecosystem increment: expand interactive tutorials and evaluate a browser port of the canonical frontend, syntax highlighting and compiler inspection views.

The core language track remains independent of the ecosystem track.

## Initial release criteria (v0.1.0, proposed)

- Documented, reproducible compiler build and CLI.
- Working core programs on at least one host target.
- Parser, type checker and code-generation tests in CI.
- Diagnostics for unsupported syntax and features.
- No claim of production readiness, memory safety guarantees or C-level performance without evidence.

Compiler implementation language and backend remain design decisions. LLVM is a candidate; an MLIR-based extension pipeline can be evaluated after the scalar compiler is working.
