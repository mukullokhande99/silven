# Native semantic analysis (Week 8)

The C++17 scalar checker implements Section 4 of the language specification without changing syntax. Run:

```sh
make
build/silvenc --check examples/arithmetic.slvn
build/silvenc --check-executable examples/control_flow.slvn
make test
```

The first command checks a module without requiring a hosted entry; the second additionally requires exactly `fn main() -> i32`. Neither builds or runs an executable. Success prints a summary; failure exits 1 with a source anchor, stable category and message. Diagnostics fail fast; when several errors exist, the order is an implementation detail.

## Design

- Collect function signatures before visiting bodies. Resolve references to AST NodeIds. Parameters and let bindings are immutable; assignments must name a visible var. A binding enters scope only after its initializer. Shadowing of visible bindings and functions is rejected; sibling scopes may reuse names.
- Check every statement, including unreachable ones. The conservative guaranteed-return rule accepts returns and if/else with two guaranteed-return arms, but not while alone.
- Use per-expression disjoint-set constraints to unify arithmetic widths and comparison operand types, with operator constraints and independent call-argument contexts. Collect all constraints before validating literals. Unconstrained integer islands select i32; there are no implicit conversions.
- Literal accumulation is checked against the resolved value-domain limit without overflowing uint64. Signed minimum magnitudes are supported only directly beneath unary minus (grouping has already been normalized). The AST and its original spelling remain intact.
- Expression traversal is iterative, including long left-associative chains. Nested blocks use the existing parser nesting bound.

## Compiler interface

`analyze(ast, require_main=false)` verifies the AST and returns a parallel annotation arena, indexed by original NodeId. Expressions and typed declarations carry scalar types; name references, calls and assignments carry declaration IDs. Integer nodes carry their checked unsigned magnitude and a direct-negative-literal operand flag. A flagged integer with magnitude 2^(N-1) is not independently representable as its signed type: the [Week 9 lowering pass](source-to-ir.md) emits the complete signed literal as one constant, not emit an invalid intermediate positive constant and negate it. All other negation remains checked evaluation.

Exceptions carry E_TYPE, E_RANGE, E_NAME, E_MUT, E_ARITY, E_RETURN or E_ENTRY and a source anchor. Lexical, syntax and internal AST errors retain their earlier categories.

## Validation and limitations

Native tests exercise all eight integer boundaries, Boolean contexts, mixed-width rejection, forward calls, recursion, scoping, mutability, return completeness, entry validation, typed annotations, a 10,000-operator chain and accepted runtime-trapping expressions. Existing syntax, AST, arithmetic, memory and IR reference tests remain independent. This pass performs no evaluation, constant folding, source-to-IR conversion, optimization, backend work, ownership checking or memory safety enforcement. The annotation representation is internal and may evolve during lowering.
