// SPDX-License-Identifier: Apache-2.0
#include "lexer.hpp"
#include <array>
#include <utility>

namespace silven {
using K = TokenKind;

LexError::LexError(std::string c, Span s, std::string message)
    : std::runtime_error(std::move(message)), code(std::move(c)), span(s) {}

namespace {
bool digit(unsigned char c) { return c >= '0' && c <= '9'; }
bool letter(unsigned char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_';
}
bool ident(unsigned char c) { return letter(c) || digit(c); }
bool hex(unsigned char c) {
    return digit(c) || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
}
bool space(unsigned char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; }
constexpr std::array<std::pair<std::string_view, K>, 18> keywords{{
    {"fn", K::Fn}, {"let", K::Let}, {"var", K::Var}, {"return", K::Return},
    {"if", K::If}, {"else", K::Else}, {"while", K::While},
    {"true", K::True}, {"false", K::False}, {"bool", K::Bool},
    {"i8", K::I8}, {"i16", K::I16}, {"i32", K::I32}, {"i64", K::I64},
    {"u8", K::U8}, {"u16", K::U16}, {"u32", K::U32}, {"u64", K::U64},
}};

class Scanner {
    std::string_view s;
    std::size_t pos = 0, line = 1, col = 1;
    std::vector<Token> tokens;

    bool eof() const { return pos == s.size(); }
    unsigned char ch(std::size_t ahead = 0) const {
        return ahead < s.size() - pos ? static_cast<unsigned char>(s[pos + ahead]) : 0;
    }
    Span at() const { return {pos, pos, line, col}; }
    void advance() {
        const auto c = ch();
        if (c == '\r') {
            ++line;
            col = 1;
        } else if (c == '\n') {
            if (pos == 0 || s[pos - 1] != '\r') ++line;
            col = 1;
        } else {
            ++col;
        }
        ++pos;
    }
    [[noreturn]] void fail(const char* code, Span start, std::size_t end, const char* msg) const {
        start.end = end;
        throw LexError(code, start, msg);
    }
    void emit(K kind, Span start) {
        start.end = pos;
        tokens.push_back({kind, std::string(s.substr(start.begin, pos - start.begin)), start});
    }
    // Strict UTF-8: reject overlong encodings, surrogate code points and > U+10FFFF.
    std::size_t utf8_size() const {
        const auto c = ch();
        std::size_t n = 0;
        if (c >= 0xc2 && c <= 0xdf) n = 2;
        else if (c >= 0xe0 && c <= 0xef) n = 3;
        else if (c >= 0xf0 && c <= 0xf4) n = 4;
        if (n == 0 || n > s.size() - pos)
            fail("E_UTF8", at(), pos + 1, "invalid UTF-8 sequence");
        for (std::size_t i = 1; i < n; ++i)
            if ((ch(i) & 0xc0) != 0x80)
                fail("E_UTF8", at(), pos + 1, "invalid UTF-8 continuation");
        if ((c == 0xe0 && ch(1) < 0xa0) || (c == 0xed && ch(1) >= 0xa0) ||
            (c == 0xf0 && ch(1) < 0x90) || (c == 0xf4 && ch(1) > 0x8f))
            fail("E_UTF8", at(), pos + 1, "invalid UTF-8 code point");
        return n;
    }
    void skip_comment() {
        advance();
        advance();
        while (!eof() && ch() != '\r' && ch() != '\n') {
            const auto n = ch() < 0x80 ? 1 : utf8_size();
            for (std::size_t i = 0; i < n; ++i) advance();
        }
    }
    void word(Span start) {
        while (!eof() && ident(ch())) advance();
        const auto w = s.substr(start.begin, pos - start.begin);
        for (const auto& kw : keywords)
            if (w == kw.first) { emit(kw.second, start); return; }
        emit(K::Identifier, start);
    }
    void number(Span start) {
        // Consume the maximal ASCII identifier-like run; reject invalid digits
        // and suffixes as one malformed integer, rather than silently splitting.
        while (!eof() && ident(ch())) advance();
        const auto w = s.substr(start.begin, pos - start.begin);
        std::size_t offset = 0;
        int base = 10;
        if (w.size() >= 2 && w[0] == '0') {
            if (w[1] == 'x' || w[1] == 'X') { base = 16; offset = 2; }
            if (w[1] == 'b' || w[1] == 'B') { base = 2; offset = 2; }
        }
        if (offset == w.size())
            fail("E_LITERAL", start, pos, "missing digits after integer prefix");
        for (std::size_t i = offset; i < w.size(); ++i) {
            const auto c = static_cast<unsigned char>(w[i]);
            const bool ok = base == 16 ? hex(c) : base == 2 ? c == '0' || c == '1' : digit(c);
            if (!ok) fail("E_LITERAL", start, pos, "invalid digit or integer suffix");
        }
        emit(K::Integer, start);
    }
    void symbol(Span start) {
        K kind;
        bool two = false;
        switch (ch()) {
            case '(': kind = K::LParen; break;
            case ')': kind = K::RParen; break;
            case '{': kind = K::LBrace; break;
            case '}': kind = K::RBrace; break;
            case ':': kind = K::Colon; break;
            case ',': kind = K::Comma; break;
            case ';': kind = K::Semicolon; break;
            case '+': kind = K::Plus; break;
            case '*': kind = K::Star; break;
            case '/': kind = K::Slash; break;
            case '%': kind = K::Percent; break;
            case '-': two = ch(1) == '>'; kind = two ? K::Arrow : K::Minus; break;
            case '=': two = ch(1) == '='; kind = two ? K::Equal : K::Assign; break;
            case '!': two = ch(1) == '='; kind = two ? K::NotEqual : K::Bang; break;
            case '<': two = ch(1) == '='; kind = two ? K::LessEqual : K::Less; break;
            case '>': two = ch(1) == '='; kind = two ? K::GreaterEqual : K::Greater; break;
            default: fail("E_CHAR", start, pos + 1, "unsupported source character");
        }
        advance();
        if (two) advance();
        emit(kind, start);
    }

public:
    explicit Scanner(std::string_view source) : s(source) {}
    std::vector<Token> scan() {
        if (s.substr(0, 3) == "\xef\xbb\xbf")
            fail("E_BOM", at(), 3, "UTF-8 BOM is not allowed");
        while (!eof()) {
            const auto c = ch();
            const auto start = at();
            if (space(c)) { advance(); continue; }
            if (c == '/' && ch(1) == '/') { skip_comment(); continue; }
            if (c == '/' && ch(1) == '*')
                fail("E_COMMENT", start, pos + 2, "block comments are not supported");
            if (c >= 0x80)
                fail("E_CHAR", start, pos + utf8_size(), "non-ASCII character outside comment");
            if (letter(c)) word(start);
            else if (digit(c)) number(start);
            else symbol(start);
        }
        emit(K::End, at());
        return std::move(tokens);
    }
};
} // namespace

std::vector<Token> lex(std::string_view source) { return Scanner(source).scan(); }

std::string_view token_name(K kind) noexcept {
    switch (kind) {
#define SILVEN_TOKEN(x) case K::x: return #x
        SILVEN_TOKEN(End); SILVEN_TOKEN(Identifier); SILVEN_TOKEN(Integer);
        SILVEN_TOKEN(Fn); SILVEN_TOKEN(Let); SILVEN_TOKEN(Var); SILVEN_TOKEN(Return);
        SILVEN_TOKEN(If); SILVEN_TOKEN(Else); SILVEN_TOKEN(While); SILVEN_TOKEN(True); SILVEN_TOKEN(False);
        SILVEN_TOKEN(Bool); SILVEN_TOKEN(I8); SILVEN_TOKEN(I16); SILVEN_TOKEN(I32); SILVEN_TOKEN(I64);
        SILVEN_TOKEN(U8); SILVEN_TOKEN(U16); SILVEN_TOKEN(U32); SILVEN_TOKEN(U64);
        SILVEN_TOKEN(LParen); SILVEN_TOKEN(RParen); SILVEN_TOKEN(LBrace); SILVEN_TOKEN(RBrace);
        SILVEN_TOKEN(Colon); SILVEN_TOKEN(Comma); SILVEN_TOKEN(Semicolon); SILVEN_TOKEN(Arrow);
        SILVEN_TOKEN(Assign); SILVEN_TOKEN(Equal); SILVEN_TOKEN(NotEqual);
        SILVEN_TOKEN(Less); SILVEN_TOKEN(LessEqual); SILVEN_TOKEN(Greater); SILVEN_TOKEN(GreaterEqual);
        SILVEN_TOKEN(Plus); SILVEN_TOKEN(Minus); SILVEN_TOKEN(Star); SILVEN_TOKEN(Slash);
        SILVEN_TOKEN(Percent); SILVEN_TOKEN(Bang);
#undef SILVEN_TOKEN
    }
    return "Unknown";
}
} // namespace silven
