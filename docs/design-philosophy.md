# Design philosophy

Silven's long-term goal is a practical successor to C for systems software, not a C syntax clone or a promise to replace existing code overnight.

## Principles

1. Predictable cost: no mandatory garbage collector, hidden allocation, or implicit accelerator transfers.
2. Explicit precision: machine integers and numerical formats with defined conversion and arithmetic behavior.
3. Safety by default: checked operations and explicit unsafe boundaries; eliminate checks only when correctness can be demonstrated.
4. Hardware access without mandatory abstractions: freestanding builds, device access and optional SIMD/accelerator facilities.
5. Interoperability over reinvention: C ABI bindings, object files and existing libraries are essential for incremental adoption.
6. Portability: separate language semantics from target capabilities, with documented fallback and diagnostics.
7. Evidence before claims: measure generated code, runtime, code size and memory consumption against optimized C under equivalent conditions.

## Non-goals for the initial release

A self-hosted compiler, a full standard library, operating-system kernel replacement, complete C compatibility, automatic heterogeneous scheduling and guaranteed acceleration are out of scope for the first milestone.

## Research and evaluation

Compare the core language and generated code with C and relevant systems languages. Treat custom precision, explicit storage and heterogeneous execution as research hypotheses, not unique features or proven performance gains. Keep the project independent of any specific commercial chip or confidential hardware.
