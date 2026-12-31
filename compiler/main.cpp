// SPDX-License-Identifier: Apache-2.0
#include "lexer.hpp"
#include "parser.hpp"
#include "ast.hpp"
#include "semantic.hpp"
#include "lowering.hpp"
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

int main(int argc, char** argv) {
    if (argc != 3 || (std::string_view(argv[1]) != "--tokens" && std::string_view(argv[1]) != "--parse" && std::string_view(argv[1]) != "--ast" && std::string_view(argv[1]) != "--check" && std::string_view(argv[1]) != "--check-executable" && std::string_view(argv[1]) != "--emit-ir")) {
        std::cerr << "usage: silvenc --tokens|--parse|--ast|--check|--check-executable|--emit-ir FILE.slvn\n";
        return 2;
    }
    std::ifstream file(argv[2], std::ios::binary);
    if (!file) { std::cerr << argv[2] << ": cannot open source\n"; return 2; }
    const std::string source((std::istreambuf_iterator<char>(file)), {});
    if (file.bad()) { std::cerr << argv[2] << ": read failed\n"; return 2; }
    try {
        if (std::string_view(argv[1]) == "--emit-ir") {
            std::cout << silven::emit_ir(silven::ast_from_source(source));
            return 0;
        }
        if (std::string_view(argv[1]) == "--check" || std::string_view(argv[1]) == "--check-executable") {
            const auto ast = silven::ast_from_source(source);
            const auto checked = silven::analyze(ast, std::string_view(argv[1]) == "--check-executable");
            std::size_t typed = 0;
            for (const auto& a : checked.nodes) if (a.type) ++typed;
            std::cout << "semantic OK (functions=" << ast.nodes.at(ast.root).children.size()
                      << ", typed nodes=" << typed << ")\n";
            return 0;
        }
        if (std::string_view(argv[1]) == "--ast") {
            std::cout << silven::dump_ast(silven::ast_from_source(source));
            return 0;
        }
        if (std::string_view(argv[1]) == "--parse") {
            const auto tree = silven::parse_source(source);
            std::cout << "syntax OK (functions=" << tree.nodes.at(tree.root).children.size()
                      << ", nodes=" << tree.nodes.size() << ")\n";
            return 0;
        }
        const auto tokens = silven::lex(source);
        for (const auto& t : tokens)
            std::cout << silven::token_name(t.kind) << '\t' << t.span.begin << ':' << t.span.end
                      << '\t' << t.span.line << ':' << t.span.column << '\t' << t.lexeme << '\n';
    } catch (const silven::SemanticError& e) {
        std::cerr << argv[2] << ':' << e.span.line << ':' << e.span.column
                  << ": " << e.code << ": " << e.what() << '\n';
        return 1;
    } catch (const silven::AstError& e) {
        std::cerr << argv[2] << ": E_AST: " << e.what() << '\n';
        return 1;
    } catch (const silven::ParseError& e) {
        std::cerr << argv[2] << ':' << e.span.line << ':' << e.span.column
                  << ": " << e.code << ": " << e.what() << '\n';
        return 1;
    } catch (const silven::LexError& e) {
        std::cerr << argv[2] << ':' << e.span.line << ':' << e.span.column
                  << ": " << e.code << ": " << e.what() << '\n';
        return 1;
    }
    return 0;
}
