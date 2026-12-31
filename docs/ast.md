# Native AST (Week 7)

The C++17 AST layer normalizes the parser's source-spanned syntax tree into a separate flat, owned arena for later semantic analysis. Grammar and scalar semantics are unchanged. This is an **untyped** AST: no name resolution, contextual integer typing, range checks, mutability checks, return analysis, code generation or execution occurs.

## Build and inspect

```sh
make
build/silvenc --ast examples/arithmetic.slvn
make test
python -m pip install -r grammar/requirements.txt
python tests/check_parser_reference.py
python -m unittest discover -s tests -v
```

The AST dump format is a deterministic, human-readable debug listing ("AST v0"), not a stable interchange format. It prints each arena node's ID, kind, optional text, declared type, byte interval, anchor location and child IDs. The CLI preserves --parse and --tokens; lexing/parsing errors return exit 1 without a partial AST. E_AST indicates a failed internal AST invariant.

## Representation

- [ast.hpp](../compiler/ast.hpp) defines Ast, AstNode, AstKind, DeclaredType, lower_ast, ast_from_source, verify_ast and dump_ast.
- Every node has a full half-open source byte span, an anchor span located on its name/operator/literal/keyword (structural nodes use their full span), an optional text spelling, a token kind, optional declared scalar type with its own span, and child IDs. No source tokens need to survive after lowering.
- Function, parameter, declaration, assignment and call names become metadata rather than separate Name children. Declared types become metadata, not expression result types. Identifier expressions remain Name nodes.
- Explicit grouping nodes disappear after precedence has been encoded by the parser; the normalized expression's full span includes its outer grouping, and the anchor remains the original token.
- Integer literal spelling is preserved verbatim without conversion. Unary minus remains a distinct AST operation. Thus -128 and -(128) both lower to Unary(Minus, Integer("128")), while -(-128) retains two Unary nodes. The future type checker recognizes the direct-literal special case and must not accidentally fold the second negation.
- Evaluation order is preserved: binary children are left/right, calls retain argument order, statements are in source order, and no constant folding occurs.

| Node | Children | Metadata |
| --- | --- | --- |
| Program | one or more functions | none |
| Function | parameters followed by body | name, declared return type |
| Parameter | none | name, declared type |
| Block | statements | none |
| Let / Var | initializer | name, declared type |
| Assign | value | target name |
| Return | expression | keyword |
| If | condition, then block, optional else block | keyword |
| While | condition, body | keyword |
| Binary / Unary | two / one expressions | operator |
| Call | arguments | callee name |
| Name / Integer / Boolean | none | original token |

The verifier checks the root, child-before-parent indexing, single-parent tree coverage, span containment, node arity/role, operator categories and declared-type metadata. The input to lower_ast is a trusted parser-produced tree; the verifier is not an arbitrary serialized-input validator or a semantic checker. There is no recursive AST allocation/destruction, lowering or dump traversal, so long flat chains do not require recursive AST stack traversal. The earlier parser nesting limit remains.

## Next: semantic analysis

Collect function declarations/signatures before resolving bodies; track lexical scopes and immutable/mutable bindings; type-check contextual integer arithmetic, Boolean conditions, calls, assignments, returns and literal ranges. Keep source locations for diagnostics and preserve unresolved AST separately from typed annotations or a typed AST. Do not alter the Week 2 trap rules or wrap overflow silently.
