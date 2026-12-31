// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <cstddef>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace silven {

enum class TokenKind {
    End, Identifier, Integer,
    Fn, Let, Var, Return, If, Else, While, True, False,
    Bool, I8, I16, I32, I64, U8, U16, U32, U64,
    LParen, RParen, LBrace, RBrace, Colon, Comma, Semicolon,
    Arrow, Assign, Equal, NotEqual, Less, LessEqual, Greater, GreaterEqual,
    Plus, Minus, Star, Slash, Percent, Bang,
};

struct Span {
    std::size_t begin;  // zero-based UTF-8 byte offset, inclusive
    std::size_t end;    // zero-based UTF-8 byte offset, exclusive
    std::size_t line;   // one-based
    std::size_t column; // one-based byte column, tabs count as one
};

struct Token {
    TokenKind kind;
    std::string lexeme; // owned; independent of source lifetime
    Span span;
};

class LexError : public std::runtime_error {
public:
    LexError(std::string code, Span span, std::string message);
    const std::string code;
    const Span span;
};

// All-or-error, no partial output; appends exactly one End token.
std::vector<Token> lex(std::string_view source);
std::string_view token_name(TokenKind kind) noexcept;

} // namespace silven
