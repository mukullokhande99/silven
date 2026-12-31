// SPDX-License-Identifier: Apache-2.0
#include "lexer.hpp"
#include <iostream>
#include <string>
#include <vector>
#include <initializer_list>
#include <cstdlib>

using K = silven::TokenKind;
std::size_t cases = 0;
void check(bool ok, const char* msg) {
    if (!ok) { std::cerr << "FAIL: " << msg << '\n'; std::exit(1); }
}
void good(std::string_view s, std::initializer_list<K> kinds) {
    ++cases;
    auto t = silven::lex(s);
    check(t.size() == kinds.size()+1, "token count");
    std::size_t i = 0, end = 0;
    for (auto k : kinds) {
        check(t[i].kind == k, "token kind");
        check(t[i].span.begin >= end && t[i].span.end > t[i].span.begin, "span order");
        check(t[i].lexeme == s.substr(t[i].span.begin, t[i].span.end-t[i].span.begin), "source slice");
        end = t[i++].span.end;
    }
    check(t.back().kind == K::End && t.back().lexeme.empty() &&
          t.back().span.begin == s.size() && t.back().span.end == s.size(), "EOF");
}
void bad(std::string_view s, std::string_view code, std::size_t begin, std::size_t end) {
    ++cases;
    try { (void)silven::lex(s); }
    catch (const silven::LexError& e) {
        check(e.code == code && e.span.begin == begin && e.span.end == end, "diagnostic");
        return;
    }
    check(false, "expected lexical error");
}
int main() {
    good("", {});
    good(" \t\r\n//comment", {});
    good("fn let var return if else while true false bool i8 i16 i32 i64 u8 u16 u32 u64",
         {K::Fn,K::Let,K::Var,K::Return,K::If,K::Else,K::While,K::True,K::False,
          K::Bool,K::I8,K::I16,K::I32,K::I64,K::U8,K::U16,K::U32,K::U64});
    good("fn2 I32 _x boolish u640", {K::Identifier,K::Identifier,K::Identifier,K::Identifier,K::Identifier});
    good("(){}:,; -> = == != < <= > >= + - * / % !",
         {K::LParen,K::RParen,K::LBrace,K::RBrace,K::Colon,K::Comma,K::Semicolon,
          K::Arrow,K::Assign,K::Equal,K::NotEqual,K::Less,K::LessEqual,K::Greater,K::GreaterEqual,
          K::Plus,K::Minus,K::Star,K::Slash,K::Percent,K::Bang});
    good("0 009 0xFf 0X10 0b101 0B0 -128 --1", {K::Integer,K::Integer,K::Integer,K::Integer,
         K::Integer,K::Integer,K::Minus,K::Integer,K::Minus,K::Minus,K::Integer});
    good("fn main()->i32{return 0;}", {K::Fn,K::Identifier,K::LParen,K::RParen,K::Arrow,K::I32,K::LBrace,
         K::Return,K::Integer,K::Semicolon,K::RBrace});
    good("a / b //division\r\nc", {K::Identifier,K::Slash,K::Identifier,K::Identifier});
    good("a - > b = = c", {K::Identifier,K::Minus,K::Greater,K::Identifier,K::Assign,K::Assign,K::Identifier});
    good("//\xc3\xa9\xe2\x82\xac\xf0\x9f\x98\x80\nfn", {K::Fn});
    good(std::string(10000, '9'), {K::Integer}); // range check deferred
    for (auto s : {"0x", "0Xg", "0b2", "0b", "0B102", "123abc", "1_000", "42u8", "0xFFz", "0o7"})
        bad(s, "E_LITERAL", 0, std::string_view(s).size());
    bad("1.25", "E_CHAR", 1, 2);
    bad("/* no */", "E_COMMENT", 0, 2);
    bad("a & b", "E_CHAR", 2, 3);
    bad("a || b", "E_CHAR", 2, 3);
    bad("\xef\xbb\xbf" "fn", "E_BOM", 0, 3);
    bad("\xc3\xa9", "E_CHAR", 0, 2);
    bad("//\xc0\x80", "E_UTF8", 2, 3);
    bad("//\xed\xa0\x80", "E_UTF8", 2, 3);
    bad("//\xf4\x90\x80\x80", "E_UTF8", 2, 3);
    bad("//\xe2\x82", "E_UTF8", 2, 3);
    bad("//\xe2" "A", "E_UTF8", 2, 3);
    bad(std::string_view("\0", 1), "E_CHAR", 0, 1);
    {
        ++cases;
        auto t = silven::lex("//\xc3\xa9\r\n\tfn\rlet\nvar");
        check(t[0].span.begin == 7 && t[0].span.line == 2 && t[0].span.column == 2, "CRLF/tab offset");
        check(t[1].span.line == 3 && t[1].span.column == 1, "CR offset");
        check(t[2].span.line == 4 && t[2].span.column == 1, "LF offset");
        check(t.back().span.column == 4, "EOF column");
    }
    // Every ASCII byte classified in isolation. ASCII whitespace, identifiers,
    // integers or supported single-char punctuation are the only successes.
    const std::string punctuation = "(){}:,;=<>+-*/%!";
    for (int i = 0; i < 128; ++i) {
        ++cases;
        const char c = static_cast<char>(i);
        const std::string s(1,c);
        const bool whitespace = c == ' ' || c == '\t' || c == '\r' || c == '\n';
        const bool alnum = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                           (c >= '0' && c <= '9') || c == '_';
        try {
            auto t = silven::lex(s);
            check(whitespace || alnum || punctuation.find(c) != std::string::npos, "unexpected ASCII acceptance");
            check(t.size() == (whitespace ? 1u : 2u), "ASCII token count");
        } catch (const silven::LexError& e) {
            check(!whitespace && !alnum && punctuation.find(c) == std::string::npos, "unexpected ASCII rejection");
            check(e.code == "E_CHAR" && e.span.begin == 0 && e.span.end == 1, "ASCII diagnostic");
        }
    }
    std::cout << cases << " lexer cases passed\n";
}
