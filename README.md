# Silven

**An open-source, hardware-aware systems programming language.**

Silven explores a modern successor to C for an era of heterogeneous computing. Its goals are low-level control, predictable execution costs, safety by default, explicit numerical precision, and incremental interoperability with existing C software.

**Project status:** Pre-alpha; scalar compiler prototype development. The core syntax has an executable reference checker, and scalar arithmetic plus proposed memory rules have tested reference oracles; a typed scalar IR prototype verifies and executes both hand-built and source-lowered graphs. A native C++17 lexer, recursive-descent parser, normalized source-spanned AST, scalar semantic checker and source-to-IR lowering are implemented; an experimental LLVM 19 hosted Linux x86-64 backend emits native executables; no stable release, memory-safety guarantee or performance guarantee yet.

## A first look

Core scalar syntax (executable through the reference interpreter):

```
fn add(a: i32, b: i32) -> i32 {
    return a + b;
}

fn main() -> i32 {
    let result: i32 = add(20, 22);
    return result - 42;
}
```

| Project convention | Value |
| --- | --- |
| Language | Silven |
| Source extension | `.slvn` |
| Planned compiler | `silvenc` |
| First release target | v0.1.0 |
| License | Apache-2.0 |

## Goals

- Ahead-of-time compilation without mandatory garbage collection.
- Statically typed core with explicit arithmetic and memory semantics.
- C ABI interoperability and support for freestanding systems.
- First-class exact-width arithmetic, packed SIMD, storage placement and accelerator capabilities as later extensions.
- Architecture-independent semantics, reproducible evaluation and explicit hardware target requirements.

## Build the frontend

Requires a C++17 compiler and GNU Make. Reference execution and lowering tests also require Python 3.10 or newer. LLVM is not required for the frontend/reference path. The optional [native backend](docs/native-backend.md) needs LLVM 19 and a C linker.

```sh
make
build/silvenc --tokens examples/arithmetic.slvn
build/silvenc --parse examples/arithmetic.slvn
build/silvenc --ast examples/arithmetic.slvn
build/silvenc --check examples/arithmetic.slvn
build/silvenc --emit-ir examples/arithmetic.slvn
python3 -m compiler.run_ir examples/arithmetic.slvn
make test
make test-ir
```

## Experimental native build

```sh
./silven doctor
./silven build examples/arithmetic.slvn -o build/arithmetic-native
./build/arithmetic-native
```

Use `./silven build --help` to select native executable, object, assembly or LLVM IR. Run `make test-native` for native conformance. See [native backend](docs/native-backend.md) for setup, checked arithmetic, limitations and tests.

## Documentation

- [User ecosystem site and playground](docs/index.html) (serve locally with `python3 -m http.server 8000 --directory docs`; see [deployment and tests](docs/user-ecosystem.md)).

- [Design philosophy](docs/design-philosophy.md)
- [Language specification (working draft)](docs/language-specification.md)
- [Development roadmap](ROADMAP.md)
- [Syntax reference and tests](grammar/README.md)
- [Scalar semantics reference](semantics/README.md)
- [Memory model and safety proposal](docs/memory-model.md)
- [Compiler architecture and typed IR proposal](docs/compiler-architecture.md)
- [Native lexer and CLI](docs/lexer.md)
- [Native parser](docs/parser.md)
- [Native AST](docs/ast.md)
- [Native semantic analysis](docs/semantic-analysis.md)
- [Source-to-IR lowering and reference execution](docs/source-to-ir.md)
- [Example source programs](examples)
- [Contributing](CONTRIBUTING.md)

The first milestone is a small, tested scalar compiler for a host platform, followed by embedded RISC-V support and hardware-aware extensions.

Silven is licensed under the [Apache License 2.0](LICENSE).
