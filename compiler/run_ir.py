"""Execute a checked Silven source module via the experimental reference IR."""
# SPDX-License-Identifier: Apache-2.0
import argparse
from pathlib import Path
import subprocess
import sys

from compiler.ir_bridge import load_ir
from compiler.reference_ir import execute, IRResourceLimit, IRValidationError
from semantics.reference_arithmetic import ArithmeticTrap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--compiler", type=Path,
                        default=Path(__file__).resolve().parents[1] / "build/silvenc")
    args = parser.parse_args()
    try:
        lowered = subprocess.run([str(args.compiler.resolve()), "--emit-ir", str(args.source)],
                                 capture_output=True, text=True)
        if lowered.returncode:
            sys.stderr.write(lowered.stderr)
            return 1
        module = load_ir(lowered.stdout)
        entry = next((f for f in module.functions if f.name == "main"), None)
        if entry is None or entry.result != "i32" or entry.param_types:
            print("E_ENTRY: hosted entry must be fn main() -> i32", file=sys.stderr)
            return 1
        result = execute(module, "main")
        print(f"{result.typ}: {result.value}")
        return 0
    except ArithmeticTrap as error:
        print(error, file=sys.stderr)
        return 3
    except IRResourceLimit as error:
        print(f"reference resource limit: {error}", file=sys.stderr)
        return 4
    except (IRValidationError, OSError) as error:
        print(f"reference error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
