# User ecosystem, Weeks 10–11 (2026-12-31)

This track is independent of the core compiler roadmap. It targets the **draft 0.0.10 scalar subset**; it makes no changes to the language or native compiler.

## Documentation site

Static HTML and CSS in this directory contain the landing page, practical guide, contribution links, and browser playground. The intended GitHub Pages configuration is the default branch (`master`), `/docs` folder. The `.nojekyll` marker keeps the static files unmodified. If Pages is not yet enabled, a repository administrator can select Settings → Pages → Deploy from a branch → master /docs. Verify the deployment URL before advertising it as live.

For local preview, run from the repository root:

```sh
python3 -m http.server 8000 --directory docs
```

Open http://localhost:8000/ in a browser. Use HTTP(S), not file URLs, because ES module workers require normal origin handling.

## Playground

The browser frontend, checker and interpreter are an independent bounded JavaScript implementation of the supported scalar grammar and semantics, **not** a port of the native compiler or an LLVM backend. All program processing is local. There is no eval, dynamic code generation, native subprocess, network API exposed to Silven programs, or server-side execution. A fresh module Worker per run is terminated on completion, edit, reset or a 3-second timeout. Source, tokens, nesting, execution steps and call depth are independently bounded (16,384 UTF-16 code units, 3,000 tokens, depth 64, 20,000 interpreter steps, 48 calls); P_LIMIT is an environment resource diagnostic, not a language trap. Integer values use BigInt and checked width bounds. The browser rejects unsupported grammar, checks all functions including unreachable statements, and evaluates only reached statements.

The playground has a plain-text editable source panel, seven examples, execution result and diagnostics; syntax highlighting and AST/IR views are later work. Workers and the CSP reduce exposure, but the implementation is not a general-purpose sandbox and has not undergone a security audit. Static limits and diagnostics may differ from the native frontend (especially byte-encoding and nesting details); the repository specification and reference are authoritative.

## Tests

```sh
make
python3 tests/check_playground.py
python3 tests/check_site.py --links-only
# Optional full UI smoke checks, in an environment with Python Playwright and Chromium:
python3 tests/check_site.py
```

The first script uses Node.js (modern version with ES modules and BigInt), the native compiler and Python reference IR executor to compare browser results and diagnostic categories. It covers all integer widths, operators, overflow/underflow, literal bases, calls, lexical scope, selected-path traps, evaluation order, recursion and loops, and independently exercises browser limits. The latter script checks local links/anchors and optionally exercises seven examples and editing in Chromium, including desktop/mobile layout checks. Browser support is intended for current module-worker-capable browsers; broader compatibility and visual checks remain follow-up work.

Core development continues with Week 10 native backend feasibility. Ecosystem follow-ups: syntax-highlighted editor, source/AST/IR views when supported, documentation expansion, and browser-port evaluation of the official frontend.
