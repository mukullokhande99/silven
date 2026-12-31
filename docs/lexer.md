# Scalar lexer (Week 5)

Silven's first native frontend component is a C++17 lexer implementing the draft scalar lexical rules. It requires no LLVM or Python dependency. This is a reversible production-oriented implementation choice while the backend/toolchain remains open.

## Build and test

On a host with a C++17 compiler and GNU Make:

```sh
make
build/silvenc --tokens examples/arithmetic.slvn
make test
```

Run the earlier independent reference checks separately (Python 3.10+):

```sh
python -m pip install -r grammar/requirements.txt
python -m unittest discover -s tests -v
```

The --tokens command remains a token-dump utility. Week 6 added --parse (see [parser.md](parser.md)); silvenc does not yet type-check, compile, link or execute .slvn source. No LLVM dependency has been selected or installed by this milestone.

## Interface

- [lexer.hpp](../compiler/lexer.hpp): TokenKind, Token, Span, LexError and lex(string_view). Each token owns its lexeme; source need not remain alive after lex returns.
- [lexer.cpp](../compiler/lexer.cpp): deterministic single-pass scanning with longest-match multi-character operators, ASCII identifier/keyword recognition, comment skipping, strict UTF-8 and integer-token validation.
- The returned stream always ends with one End token (empty lexeme, zero-width span at source end). Whitespace and comments are not returned as tokens. An error aborts lexing without a partial token stream.
- Token spans use 0-based byte offsets [begin,end), 1-based line and byte column; tabs advance one byte, CRLF counts as one newline, LF and lone CR count as newlines. File/source identity is provided by the caller (the CLI uses the input path). Unicode is accepted only in comments and must be valid UTF-8. A leading BOM is prohibited.
- Types and keyword tokens are distinguished from identifiers, integer tokens retain their spelling (decimal/hex/binary), and unary minus is a separate token. Numeric range and signedness are resolved later in type checking, not in the lexer.
- A maximal ASCII identifier-like run beginning with a digit is a single integer candidate; malformed bases, numeric separators and suffixes are rejected rather than silently split. Unsupported punctuation and non-ASCII outside a comment are rejected. Adjacent valid operators can be separate tokens even when the resulting source is syntactically invalid; the native parser enforces grammar.

## CLI output

```text
TokenKind<TAB>begin:end<TAB>line:column<TAB>lexeme
```

Example: `fn` at the start of a file yields `Fn   0:2   1:1   fn`. The tool outputs tokens only after successful lexing. Exit 0: lex success; exit 1: lexical error; exit 2: usage or open/read error.

| Code | Meaning |
| --- | --- |
| E_LITERAL | missing base digits, invalid digits or integer suffix |
| E_CHAR | unsupported character or non-ASCII token |
| E_UTF8 | malformed UTF-8 sequence |
| E_BOM | leading UTF-8 BOM |
| E_COMMENT | unsupported block comment introducer |

Errors report the location of the offending token or byte. For invalid UTF-8, the diagnostic anchors to the sequence's leading byte (the span is one byte). For bad integer candidates, the whole candidate is spanned. These diagnostics are lexer-stage additions; existing scalar semantics remain unchanged.

## Validation and boundaries

The native tests cover keywords, operators, malformed numeric candidates, comments, UTF-8 decoding, exact spans, CR/LF/CRLF, every ASCII byte and unbounded literal spelling before type checking. Make test also checks both example files and a negative CLI diagnostic. The Python grammar, scalar arithmetic, memory and IR reference suites remain separate. A lexically valid stream is not evidence that a program is syntactically or semantically valid. This is not a hardened untrusted-input service; resource limits and multi-error recovery are future work.
