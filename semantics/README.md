# Scalar semantics reference

The Python standard-library oracle implements draft v0.0.3's scalar type domain, contextual integer-type selection, literal range checks, unary and binary operations, and checked arithmetic traps.

Run the test suite from the repository root:

```sh
python -m pip install -r grammar/requirements.txt
python -m unittest discover -s tests -v
```

The oracle consumes already typed scalar values, not .slvn text. It does not perform source-level type inference, name resolution, control-flow checking, code generation or program execution. The separate syntax checker remains Week 1's reference. A production frontend must connect both layers and provide source locations and diagnostics. The implementation language and backend remain undecided.

The test suite exhaustively compares all operand pairs for i8 and u8 across five arithmetic and six comparison operators, with independent bounded-integer expectations. Wider types use targeted boundary cases. These checks are not a proof of compiler correctness or evidence of generated-code performance.
