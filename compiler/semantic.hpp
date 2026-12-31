// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "ast.hpp"
#include <cstdint>

namespace silven {
struct Annotation {
    std::optional<TokenKind> type;
    std::optional<NodeId> declaration;
    std::optional<std::uint64_t> magnitude;
    bool negative_literal_operand = false;
};
struct SemanticResult {
    std::vector<Annotation> nodes; // Indexed by original AST NodeId.
};
class SemanticError : public std::runtime_error {
public:
    SemanticError(std::string code, Span span, std::string message);
    const std::string code;
    const Span span;
};
// Verifies the AST, then checks a complete scalar module. No evaluation.
SemanticResult analyze(const Ast& ast, bool require_main = false);
} // namespace silven
