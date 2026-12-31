// SPDX-License-Identifier: Apache-2.0
#pragma once
#include "lexer.hpp"
#include <limits>

namespace silven {

enum class SyntaxKind {
    Program, Function, Parameter, Type, Block, Let, Var, Assign, Return, If, While,
    Binary, Unary, Call, Name, Integer, Boolean, Group
};

using NodeId = std::size_t;
constexpr std::size_t no_token = std::numeric_limits<std::size_t>::max();

struct SyntaxNode {
    SyntaxKind kind;
    Span span;
    std::size_t first_token;
    std::size_t past_token;
    std::size_t focus_token; // operator/keyword/leaf token, or no_token
    std::vector<NodeId> children; // source order, except binary trees encode precedence
};

// Flat arena: stable indexes, no recursive ownership/destruction.
struct SyntaxTree {
    std::vector<Token> tokens;
    std::vector<SyntaxNode> nodes;
    NodeId root;
};

class ParseError : public std::runtime_error {
public:
    ParseError(std::string code, Span span, std::string message);
    const std::string code;
    const Span span;
};

// Expects tokens produced by lex(); rejects missing/premature End.
// On success consumes all non-End tokens. Throws on first error.
SyntaxTree parse(std::vector<Token> tokens);
SyntaxTree parse_source(std::string_view source);

} // namespace silven
