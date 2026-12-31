// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "semantic.hpp"

namespace silven {
// Checks a source AST and emits the experimental scalar IR v0 JSON bridge.
// The receiving reference verifier validates the resulting graph.
std::string emit_ir(const Ast& ast);
} // namespace silven
