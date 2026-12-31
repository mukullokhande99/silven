# Native scalar parser (Week 6)

The C++17 recursive-descent parser consumes the native lexer token stream and implements the scalar EBNF in [the language specification](language-specification.md). It accepts entire programs, not partial expressions, and reports the first error. No grammar extension, semantic analysis, native code generation or LLVM dependency is introduced.

## Build and run

```sh
make
build/silvenc --parse examples/arithmetic.slvn
make test
```

Expected output for the arithmetic example: `syntax OK (functions=2, nodes=30)`. The node count describes the current syntax tree, not an instruction count or performance metric. Existing `--tokens` remains available. Exit status 0 means syntax accepted, 1 means a lexer/parser error, 2 means CLI usage or source open/read failure.

To run acceptance comparisons against the existing Python grammar:

```sh
python -m pip install -r grammar/requirements.txt
python tests/check_parser_reference.py
python -m unittest discover -s tests -v
```

## Parser and syntax tree contract

- [parser.hpp](../compiler/parser.hpp): SyntaxKind, SyntaxNode, SyntaxTree, ParseError, parse(vector<Token>) and parse_source(string_view). Input to parse must come from the lexer; it guards missing/premature EOF. The tree owns its tokens and a flat arena of syntax nodes.
- Every node stores its half-open token interval, source byte span and ordered child node IDs; leaf/operator/keyword nodes have a focus token, or no_token otherwise. The interval retains delimiter and grouping tokens through the owned token stream; whitespace/comments are not tokens. This is an initial syntax representation, **not** a finalized typed AST.
- Function children: name, zero or more Parameter nodes (each name/type), return type, block. Declaration: name/type/initializer. Assignment: name/value. Return: expression. If: condition/then block/optional else block. While: condition/body. Call: callee name then arguments. Binary: left/right. Unary and Group: one child.
- Expression binding follows primary, unary, multiplication/division/remainder, addition/subtraction, comparison. Binary arithmetic folds left; unary associates right; unparenthesized chained comparisons are rejected. Explicit Group nodes preserve grouping and signed-min literal context for future semantic analysis.
- No scoped symbols, type inference, return completeness, literal-range checks or arithmetic evaluation occurs here. A syntactically accepted example can still violate semantic rules.
- Block nesting, unary operators and nested parenthesized/call expressions share a conservative 128-level parser recursion limit (including blocks). The prototype diagnoses larger inputs rather than risking recursive stack exhaustion; this is an implementation limit, not a language grammar rule. Long flat arithmetic chains are parsed iteratively and arena destruction is nonrecursive. Overall input size is not bounded yet.

## Diagnostics

| Code | Meaning |
| --- | --- |
| E_PARSE | unexpected token, missing delimiter, malformed statement/expression or chained comparison |
| E_DEPTH | reference frontend nesting limit reached |
| E_TOKEN_STREAM | missing or premature End in API input |

Diagnostics use the unexpected token's span (EOF included); identifiers, types and delimiters follow the existing lexer rules. Lexical errors are reported unchanged. The CLI emits no success output for rejected source. Multi-error recovery is deferred.

## Validation

Native tests exercise complete functions, control flow, calls, operator precedence, associativity, source locations, malformed grammar, depth limits and long chains. The comparison script uses the original Week 1 positive/negative fixtures, semantic-deferral examples and both checked-in source examples. This is finite conformance evidence, not a formal grammar-equivalence proof. The next milestone will formalize the AST interface, preserve stable spans and tree invariants, and add deterministic AST dumps before semantic checking.
