// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "parser.hpp"
#include <optional>

namespace silven {

enum class AstKind {
    Program, Function, Parameter, Block, Let, Var, Assign, Return, If, While,
    Binary, Unary, Call, Name, Integer, Boolean
};
struct DeclaredType {
    TokenKind kind;
    Span span;
};
struct AstNode {
    AstKind kind;
    Span span;    // entire construct, including transparent grouping
    Span anchor;  // name/operator/literal/keyword, or span for structural nodes
    TokenKind token;
    std::string text;
    std::optional<DeclaredType> declared_type;
    std::vector<NodeId> children;
};
struct Ast {
    std::vector<AstNode> nodes;
    NodeId root;
};

class AstError : public std::runtime_error {
public:
    using std::runtime_error::runtime_error;
};

// Input must be a syntax tree produced by parse(). No name/type resolution.
Ast lower_ast(const SyntaxTree& tree);
Ast ast_from_source(std::string_view source);
void verify_ast(const Ast& ast);
std::string dump_ast(const Ast& ast);
std::string_view ast_kind_name(AstKind kind) noexcept;

} // namespace silven
