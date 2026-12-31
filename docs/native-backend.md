# Native LLVM backend spike (Week 10)

**Experimental hosted Linux x86-64 target.** This is an end-to-end native compiler prototype for the existing scalar subset, not a production ABI, memory-safe systems compiler or multi-target release. The language grammar and scalar semantics are unchanged.

## Use

Needs GNU Make, a C++17 compiler, Python 3.10+, LLVM **19** shared library and a C11 host compiler/linker (`cc`). No Clang executable or LLVM headers are required in this prototype.

```sh
make
python3 -m compiler.build_native examples/arithmetic.slvn -o build/arithmetic-native
./build/arithmetic-native
python3 -m compiler.build_native examples/control_flow.slvn -O2 -o build/control-native
./build/control-native
python3 -m compiler.build_native examples/arithmetic.slvn --emit-llvm -o build/arithmetic.ll
python3 tests/check_native.py
```

The native executable prints the full typed result (`i32: 0` for the existing examples) and returns process status 0 on success. A checked arithmetic trap prints its category to stderr and exits 3. It is dynamically linked to the host C runtime; execution needs neither the Python interpreter nor LLVM libraries. The prototype refuses existing output paths; choose a new path or remove an old generated output yourself. If library discovery fails, set `SILVEN_LLVM_LIB` to an installed LLVM 19 shared library path. The build driver verifies LLVM's actual major version.

## Pipeline

1. C++17 frontend validates source and emits scalar block-argument IR JSON.
2. Python bridge decodes and verifies the typed graph.
3. LLVM lowering emits exact-width i1/i8/i16/i32/i64 SSA values. Signedness selects the operation and comparison predicates, not an alternative LLVM integer type.
4. Explicit edge-split blocks convert block arguments into phi nodes with correct predecessors. Calls use private generated function identifiers; internal Silven functions do not define a public foreign-function ABI.
5. LLVM C API parses and verifies the generated module. A generic host x86-64 target machine emits a PIC object. Optional `-O2` runs the LLVM standard optimization pipeline and verifies again before emission.
6. The system C compiler links the object with a minimal hosted runtime. Only a private `silven_entry` entry wrapper and trap helper bridge to C.

## Checked arithmetic

- Signed and unsigned addition/subtraction/multiplication use the corresponding LLVM overflow intrinsics. Nonliteral signed negation uses checked subtraction from zero.
- Branch to a non-returning trap before use of an overflowing value; no unchecked nsw/nuw promises substitute for checks.
- Guard zero divisors and signed MIN/-1 before both division and remainder; neither invalid operation is evaluated.
- Preserve left-to-right expression/call evaluation and reached-path traps. Constant signed-minimum literals are already represented correctly by the frontend.
- Boolean operations use i1, and comparisons choose signed/unsigned predicates from checked types.

See [LLVM Language Reference](https://llvm.org/docs/LangRef.html) and [LLVM C API](https://llvm.org/doxygen/group__LLVMC.html). The separate reference interpreter remains the semantic oracle. Native execution has no interpreter step or recursion limits and is **not suitable for untrusted source execution in a hosted service**. OS process limits or isolation would be required for such a service. No source-level memory operations exist yet.

## Implementation trade-offs

The available toolchain has LLVM 19.1.7 as a shared library but no clang/llc/compiler headers. Textual IR plus a small Python ctypes C-API adapter allows the real LLVM backend to be evaluated without importing LLVM into the C++ frontend. It is deliberately a replaceable spike. Future work may move the adapter to native LLVM C++ APIs or a different driver after version, portability and build-dependency review. The JSON bridge is internal; only trusted, verified compiler-produced IR is in scope.

## Next increment

Week 11: broaden native conformance and independently test optimizations, add an easier compiler CLI/build integration, assess the hosted ABI and reproducibility, and evaluate wider target toolchains. Do not lock target order or add source-language memory features merely to match a particular hardware platform.
