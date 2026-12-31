# Scalar source-to-IR lowering (Week 9)

The C++17 frontend now translates a checked scalar module into the Week 4 block-argument IR. The Python bridge reconstructs the existing reference IR dataclasses and verifies the complete module before interpretation. This is not native code generation.

## Build and run

```sh
make
build/silvenc --emit-ir examples/control_flow.slvn
python3 -m compiler.run_ir examples/control_flow.slvn
make test-ir
```

The runner prints `i32: 0` for the supplied example. It requires a hosted `fn main() -> i32` in the verified module, prints the full result (rather than truncating to process exit status), and uses exit status 0 for successful reference execution, 1 for compiler/entry/bridge errors, 3 for arithmetic traps, and 4 for reference resource limits. `--emit-ir` checks modules without requiring main; invalid source produces no IR on stdout.

## Lowering contract

- Constants retain exact scalar type and magnitude. Direct signed negative literals (including minimum i64) become one signed constant; other negations remain checked IR operations.
- Names resolve via semantic declaration NodeIds rather than spelling. Bindings map to block-local SSA-style values; assignment changes the mapping without a memory operation. Function parameters preserve source order, and calls refer to the resolved function.
- Instruction order is left-to-right, including function argument evaluation. Arithmetic and comparisons retain the exact IR operator and type; no constant evaluation or optimization is performed.
- Each branch receives the currently visible environment as explicit block arguments. The join receives values from every falling-through arm, with local bindings removed. If both arms return, no join is emitted.
- While loops pass the environment through a header, condition, body and exit. A falling-through body passes updated values on the backedge; an early return emits no backedge. Conditions are evaluated only in the header.
- Semantic analysis checks even unreachable statements; the lowering pass omits instructions after a guaranteed return. The interpreter evaluates only reached blocks.
- Expressions are lowered with an iterative postorder stack. Statement nesting is bounded by the parser. Passing every visible binding, including immutable ones, is deliberately conservative; liveness-based pruning is future work.

## Internal bridge

`silvenc --emit-ir` prints deterministic JSON with format tag `silven-ir-v0`. Functions have name, result type and blocks. Blocks carry name, ordered parameter pairs, instructions and a terminator. Instructions contain out, type, op, args and imm. Constants store decimal integer strings (avoiding 64-bit JSON number precision loss) or JSON Booleans; calls store the callee name. Jump/branch/return terminators use explicit value names and edge arguments. The bridge is experimental, not a stable or general-purpose interchange format.

`compiler.ir_bridge.load_ir` validates the shape and uses the existing `reference_ir.verify` for block-local use/definitions, type rules, calls, terminator structure and edge signatures. Reference execution uses the prior scalar arithmetic oracle, so differential tests verify lowering and wiring, not an independent implementation of arithmetic.

## Scope

The initial bridge does not carry emitted IR source spans, perform optimization, allocate storage, implement ownership or use LLVM. Runtime traps are reported as categories by the reference interpreter; native trap ABI, calling convention, linker and target capability design remain open. The interpreter has bounded steps and recursion and is not a security sandbox. A native backend must preserve the same selected-path trap behavior and exact widths.
