// SPDX-License-Identifier: Apache-2.0
#include "parser.hpp"
#include <utility>

namespace silven {
using K = TokenKind;
using S = SyntaxKind;

ParseError::ParseError(std::string c, Span s, std::string message)
    : std::runtime_error(std::move(message)), code(std::move(c)), span(s) {}

namespace {
bool is_type(K k) {
    switch (k) {
        case K::Bool: case K::I8: case K::I16: case K::I32: case K::I64:
        case K::U8: case K::U16: case K::U32: case K::U64: return true;
        default: return false;
    }
}
bool comparison(K k) {
    return k == K::Equal || k == K::NotEqual || k == K::Less || k == K::LessEqual ||
           k == K::Greater || k == K::GreaterEqual;
}
bool additive(K k) { return k == K::Plus || k == K::Minus; }
bool multiplicative(K k) { return k == K::Star || k == K::Slash || k == K::Percent; }

class Parser {
    SyntaxTree tree;
    std::size_t pos = 0, depth = 0;
    static constexpr std::size_t max_depth = 128;
    K current() const { return tree.tokens[pos].kind; }
    bool at(K k) const { return current() == k; }
    [[noreturn]] void error(std::string msg, const char* code = "E_PARSE") const {
        throw ParseError(code, tree.tokens[pos].span, std::move(msg));
    }
    std::size_t take(K k) {
        if (!at(k)) error("expected " + std::string(token_name(k)) +
                          ", found " + std::string(token_name(current())));
        if (k == K::End) error("internal attempt to consume End");
        return pos++;
    }
    bool accept(K k) {
        if (!at(k)) return false;
        take(k);
        return true;
    }
    class Nest {
        Parser& p;
    public:
        explicit Nest(Parser& parser) : p(parser) {
            if (p.depth >= max_depth) p.error("nesting limit exceeded", "E_DEPTH");
            ++p.depth;
        }
        ~Nest() { --p.depth; }
        Nest(const Nest&) = delete;
        Nest& operator=(const Nest&) = delete;
    };
    NodeId make(S kind, std::size_t start, std::vector<NodeId> children = {},
                std::size_t focus = no_token) {
        Span span = tree.tokens[start].span;
        if (pos > start) span.end = tree.tokens[pos - 1].span.end;
        const auto id = tree.nodes.size();
        tree.nodes.push_back({kind, span, start, pos, focus, std::move(children)});
        return id;
    }
    NodeId name() {
        const auto start = take(K::Identifier);
        return make(S::Name, start, {}, start);
    }
    NodeId type() {
        if (!is_type(current())) error("expected scalar type, found " + std::string(token_name(current())));
        const auto start = pos++;
        return make(S::Type, start, {}, start);
    }
    NodeId parameter() {
        const auto start = pos;
        const auto n = name();
        take(K::Colon);
        const auto t = type();
        return make(S::Parameter, start, {n, t});
    }
    NodeId function() {
        const auto start = take(K::Fn);
        std::vector<NodeId> children{name()};
        take(K::LParen);
        if (!at(K::RParen)) {
            children.push_back(parameter());
            while (accept(K::Comma)) children.push_back(parameter());
        }
        take(K::RParen);
        take(K::Arrow);
        children.push_back(type());
        children.push_back(block());
        return make(S::Function, start, std::move(children), start);
    }
    NodeId block() {
        Nest guard(*this);
        const auto start = take(K::LBrace);
        std::vector<NodeId> children;
        while (!at(K::RBrace)) {
            if (at(K::End)) error("expected RBrace, found End");
            children.push_back(statement());
        }
        take(K::RBrace);
        return make(S::Block, start, std::move(children));
    }
    NodeId statement() {
        const auto start = pos;
        const auto k = current();
        if (k == K::Let || k == K::Var) {
            take(k);
            const auto n = name();
            take(K::Colon);
            const auto t = type();
            take(K::Assign);
            const auto e = expression();
            take(K::Semicolon);
            return make(k == K::Let ? S::Let : S::Var, start, {n, t, e}, start);
        }
        if (k == K::Identifier) {
            const auto n = name();
            const auto op = take(K::Assign);
            const auto e = expression();
            take(K::Semicolon);
            return make(S::Assign, start, {n, e}, op);
        }
        if (k == K::Return) {
            take(k);
            const auto e = expression();
            take(K::Semicolon);
            return make(S::Return, start, {e}, start);
        }
        if (k == K::If || k == K::While) {
            take(k);
            take(K::LParen);
            const auto cond = expression();
            take(K::RParen);
            const auto body = block();
            std::vector<NodeId> children{cond, body};
            if (k == K::If && accept(K::Else)) children.push_back(block());
            return make(k == K::If ? S::If : S::While, start, std::move(children), start);
        }
        error("expected statement, found " + std::string(token_name(k)));
    }
    NodeId expression() {
        auto lhs = sum();
        if (comparison(current())) {
            const auto op = pos++;
            const auto rhs = sum();
            lhs = make(S::Binary, tree.nodes[lhs].first_token, {lhs, rhs}, op);
            if (comparison(current())) error("chained comparisons require parentheses");
        }
        return lhs;
    }
    NodeId sum() {
        auto lhs = product();
        while (additive(current())) {
            const auto op = pos++;
            const auto rhs = product();
            lhs = make(S::Binary, tree.nodes[lhs].first_token, {lhs, rhs}, op);
        }
        return lhs;
    }
    NodeId product() {
        auto lhs = unary();
        while (multiplicative(current())) {
            const auto op = pos++;
            const auto rhs = unary();
            lhs = make(S::Binary, tree.nodes[lhs].first_token, {lhs, rhs}, op);
        }
        return lhs;
    }
    NodeId unary() {
        if (at(K::Minus) || at(K::Bang)) {
            Nest guard(*this);
            const auto op = pos++;
            const auto child = unary();
            return make(S::Unary, op, {child}, op);
        }
        return primary();
    }
    NodeId primary() {
        const auto start = pos;
        if (at(K::Integer)) {
            ++pos;
            return make(S::Integer, start, {}, start);
        }
        if (at(K::True) || at(K::False)) {
            ++pos;
            return make(S::Boolean, start, {}, start);
        }
        if (at(K::Identifier)) {
            const auto n = name();
            if (!accept(K::LParen)) return n;
            Nest guard(*this);
            std::vector<NodeId> children{n};
            if (!at(K::RParen)) {
                children.push_back(expression());
                while (accept(K::Comma)) children.push_back(expression());
            }
            take(K::RParen);
            return make(S::Call, start, std::move(children), start);
        }
        if (at(K::LParen)) {
            Nest guard(*this);
            take(K::LParen);
            const auto child = expression();
            take(K::RParen);
            return make(S::Group, start, {child});
        }
        error("expected expression, found " + std::string(token_name(current())));
    }
public:
    explicit Parser(std::vector<Token> tokens) : tree{std::move(tokens), {}, 0} {}
    SyntaxTree run() {
        if (tree.tokens.empty())
            throw ParseError("E_TOKEN_STREAM", {0,0,1,1}, "missing End token");
        for (std::size_t i = 0; i + 1 < tree.tokens.size(); ++i)
            if (tree.tokens[i].kind == K::End)
                throw ParseError("E_TOKEN_STREAM", tree.tokens[i].span, "premature End token");
        if (tree.tokens.back().kind != K::End)
            throw ParseError("E_TOKEN_STREAM", tree.tokens.back().span, "missing End token");
        if (at(K::End)) error("expected at least one function");
        std::vector<NodeId> functions;
        while (!at(K::End)) functions.push_back(function());
        tree.root = make(S::Program, 0, std::move(functions));
        return std::move(tree);
    }
};
} // namespace

SyntaxTree parse(std::vector<Token> tokens) { return Parser(std::move(tokens)).run(); }
SyntaxTree parse_source(std::string_view source) { return parse(lex(source)); }

} // namespace silven
