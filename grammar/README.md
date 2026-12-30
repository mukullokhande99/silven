# Syntax reference checker

The Python/pyparsing implementation validates the **draft v0.0.2 syntax only**. It is an executable companion to the [language specification](../docs/language-specification.md), not the production lexer, parser, type checker, compiler or interpreter. Python is not a decision about the eventual implementation language.

From the repository root with Python 3.10+:

```sh
python -m pip install -r grammar/requirements.txt
python grammar/reference_syntax.py examples/*.slvn
python -m unittest discover -s tests -v
```

The test fixtures exercise grammar acceptance and rejection and intentionally accept syntactically valid programs with unresolved names, wrong return types, overflow or missing return statements. Those errors belong to later semantic validation. No program is executed. Use bounded input during prototyping; the reference is not hardened against arbitrary untrusted source.
