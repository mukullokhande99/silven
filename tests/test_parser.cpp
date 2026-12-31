// SPDX-License-Identifier: Apache-2.0
#include "parser.hpp"
#include <cstdlib>
#include <iostream>
#include <string>
using S = silven::SyntaxKind;
using K = silven::TokenKind;
std::size_t cases = 0;
void check(bool ok, const char* msg) {
    if (!ok) { std::cerr << "FAIL: " << msg << '\n'; std::exit(1); }
}
using Tree = silven::SyntaxTree;
const silven::SyntaxNode& child(const Tree& t, const silven::SyntaxNode& n, std::size_t i) {
    return t.nodes.at(n.children.at(i));
}
const silven::SyntaxNode& op(const Tree& t) {
    const auto& f = child(t, t.nodes.at(t.root), 0);
    const auto& b = child(t, f, f.children.size()-1);
    return child(t, child(t, b, 0), 0);
}
std::string_view spelling(const Tree& t, const silven::SyntaxNode& n) {
    return t.tokens.at(n.focus_token).lexeme;
}
std::string wrap(std::string_view e) { return "fn main()->i32{return " + std::string(e) + ";}"; }
void valid(std::string_view s) {
    ++cases;
    const auto t = silven::parse_source(s);
    check(t.nodes.at(t.root).kind == S::Program, "program root");
    check(t.nodes.at(t.root).past_token == t.tokens.size()-1, "complete token consumption");
    for (std::size_t id = 0; id < t.nodes.size(); ++id) {
        const auto& n = t.nodes[id];
        check(n.first_token < n.past_token && n.past_token < t.tokens.size(), "token interval");
        check(n.span.begin == t.tokens[n.first_token].span.begin &&
              n.span.end == t.tokens[n.past_token-1].span.end, "exact span");
        for (auto c : n.children)
            check(c < id && t.nodes[c].first_token >= n.first_token &&
                  t.nodes[c].past_token <= n.past_token, "child interval and arena order");
    }
}
void invalid(std::string_view s, std::string_view code = "E_PARSE") {
    ++cases;
    try { (void)silven::parse_source(s); }
    catch (const silven::ParseError& e) { check(e.code == code, "parse diagnostic"); return; }
    check(false, "expected parser rejection");
}
int main() {
    for (auto s : {"fn f()->i32{}", "fn f(x:bool,y:u64)->bool{return !x;}",
         "fn f()->i32{let x:i32=1;var y:i32=0;y=x;return y;}",
         "fn f()->i32{if(true){return 1;}else{return 2;}}",
         "fn f()->i32{while(false){}return 0;}fn g()->i32{return f();}",
         "fn f()->i32{return g(1,h(),(3));}", "fn f()->bool{return (a<b)==true;}",
         "fn f()->i8{return 999;}", "fn f()->i32{return unknown;}"}) valid(s);
    for (auto s : {"", "fn", "fn f()->i32{", "fn f()->i32{return;}",
         "fn f()->void{}", "fn f(x:i32,)->i32{}", "fn f()->i32{let x=1;}",
         "fn f()->i32{var x:i32;}", "fn f()->i32{f();}", "fn f()->i32{{}}",
         "fn f()->i32{if true{}}", "fn f()->i32{if(true){}else if(false){}}",
         "fn f()->i32{while(true)return 0;}", "fn f()->i32{return 1<2<3;}",
         "fn f()->i32{return f(1,);}", "fn f()->i32{return (1;}",
         "fn f()->i32{return +1;}", "fn f()->i32{return 1=2;}",
         "fn f()->i32{} junk", "fn f()->i32{return 0}"}) invalid(s);
    {
        ++cases;
        auto t = silven::parse_source(wrap("a+b*c-d/e"));
        const auto& r = op(t);
        check(spelling(t,r) == "-" && spelling(t,child(t,r,0)) == "+" &&
              spelling(t,child(t,child(t,r,0),1)) == "*" &&
              spelling(t,child(t,r,1)) == "/", "precedence");
    }
    {
        ++cases;
        auto t = silven::parse_source(wrap("a-b-c"));
        const auto& r = op(t);
        check(spelling(t,r) == "-" && spelling(t,child(t,r,0)) == "-" &&
              spelling(t,child(t,r,1)) == "c", "left associativity");
    }
    {
        ++cases;
        auto t = silven::parse_source(wrap("!-(-128)"));
        const auto& r = op(t);
        check(r.kind == S::Unary && spelling(t,r) == "!" &&
              spelling(t,child(t,r,0)) == "-" &&
              child(t,child(t,r,0),0).kind == S::Group, "unary/group structure");
    }
    {
        ++cases;
        auto t = silven::parse_source("// hi\r\nfn f()->i32{return 0;}");
        const auto& r = t.nodes.at(t.root);
        check(r.span.begin == 7 && r.span.line == 2 && r.span.column == 1, "source start");
    }
    {
        ++cases;
        try { (void)silven::parse_source("fn f()->i32{\nreturn 0\n}"); }
        catch (const silven::ParseError& e) {
            check(e.span.line == 3 && e.span.column == 1 && e.code == "E_PARSE", "error span");
            goto checked;
        }
        check(false,"expected missing semicolon");
        checked:;
    }
    invalid(wrap(std::string(150,'(') + "0" + std::string(150,')')), "E_DEPTH");
    invalid(wrap(std::string(150,'-') + "0"), "E_DEPTH");
    std::string many = "1";
    for (int i=0;i<10000;++i) many += "+1";
    valid(wrap(many)); // iterative additive parsing, flat arena
    {
        ++cases;
        try { (void)silven::parse({}); }
        catch (const silven::ParseError& e) { check(e.code == "E_TOKEN_STREAM","bad token stream"); goto stream_checked; }
        check(false,"expected missing EOF");
        stream_checked:;
    }
    std::cout << cases << " native parser cases passed\n";
}
