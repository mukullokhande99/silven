// SPDX-License-Identifier: Apache-2.0
#include "ast.hpp"
#include <sstream>
#include <utility>

namespace silven {
using A = AstKind;
using S = SyntaxKind;
using K = TokenKind;
namespace {
void require(bool ok, const char* msg) { if (!ok) throw AstError(msg); }
bool scalar(K k) {
    switch(k) {
        case K::Bool: case K::I8: case K::I16: case K::I32: case K::I64:
        case K::U8: case K::U16: case K::U32: case K::U64: return true;
        default: return false;
    }
}
bool expr(A k) {
    return k == A::Binary || k == A::Unary || k == A::Call ||
           k == A::Name || k == A::Integer || k == A::Boolean;
}
bool stmt(A k) {
    return k == A::Let || k == A::Var || k == A::Assign || k == A::Return ||
           k == A::If || k == A::While;
}
bool binary(K k) {
    switch(k) {
        case K::Plus: case K::Minus: case K::Star: case K::Slash: case K::Percent:
        case K::Equal: case K::NotEqual: case K::Less: case K::LessEqual:
        case K::Greater: case K::GreaterEqual: return true;
        default: return false;
    }
}
bool contains(Span outer, Span inner) {
    return outer.begin <= inner.begin && inner.begin < inner.end && inner.end <= outer.end
           && inner.line > 0 && inner.column > 0;
}
A convert(S s) {
    switch(s) {
#define MAP(k) case S::k: return A::k
        MAP(Program); MAP(Function); MAP(Parameter); MAP(Block); MAP(Let); MAP(Var);
        MAP(Assign); MAP(Return); MAP(If); MAP(While); MAP(Binary); MAP(Unary);
        MAP(Call); MAP(Name); MAP(Integer); MAP(Boolean);
#undef MAP
        default: throw AstError("unexpected syntax kind in AST conversion");
    }
}
} // namespace

Ast lower_ast(const SyntaxTree& tree) {
    require(!tree.nodes.empty() && tree.root == tree.nodes.size()-1, "invalid syntax root");
    std::vector<bool> metadata(tree.nodes.size(), false);
    std::vector<unsigned> parents(tree.nodes.size(), 0);
    // Mark declaration names/types and callee/assignment names as metadata.
    // Parser arena children always precede parent.
    for (NodeId id=0; id<tree.nodes.size(); ++id) {
        const auto& n=tree.nodes[id];
        require(n.first_token<n.past_token && n.past_token<tree.tokens.size(), "invalid syntax interval");
        for(auto c:n.children) {
            require(c<id && ++parents[c]==1, "invalid syntax edge");
        }
        auto mark=[&](std::size_t i,S kind) {
            require(i<n.children.size(), "missing syntax metadata");
            auto c=n.children[i];
            require(tree.nodes[c].kind==kind, "wrong syntax metadata kind");
            metadata[c]=true;
        };
        switch(n.kind) {
            case S::Function:
                require(n.children.size()>=3,"invalid function syntax");
                mark(0,S::Name); mark(n.children.size()-2,S::Type); break;
            case S::Parameter: case S::Let: case S::Var:
                mark(0,S::Name); mark(1,S::Type); break;
            case S::Call: case S::Assign: mark(0,S::Name); break;
            default: break;
        }
    }
    for(NodeId id=0;id<tree.root;++id)
        require(parents[id]==1, "unreachable syntax node");
    Ast ast{{},0};
    std::vector<NodeId> mapped(tree.nodes.size(),no_token);
    auto focus=[&](const SyntaxNode& n)->const Token& {
        require(n.focus_token>=n.first_token && n.focus_token<n.past_token,"invalid focus token");
        return tree.tokens[n.focus_token];
    };
    for(NodeId id=0;id<tree.nodes.size();++id) {
        if(metadata[id]) continue;
        const auto& n=tree.nodes[id];
        if(n.kind==S::Group) {
            require(n.children.size()==1 && mapped[n.children[0]]!=no_token,"invalid group");
            mapped[id]=mapped[n.children[0]];
            ast.nodes[mapped[id]].span=n.span; // preserve parentheses in full span
            continue;
        }
        AstNode out{convert(n.kind),n.span,n.span,K::End,"",std::nullopt,{}};
        auto set_anchor=[&](const SyntaxNode& src) {
            const auto& t=focus(src);
            out.anchor=t.span; out.token=t.kind; out.text=t.lexeme;
        };
        if(n.focus_token!=no_token) set_anchor(n);
        switch(n.kind) {
            case S::Function: case S::Parameter: case S::Let: case S::Var: {
                set_anchor(tree.nodes[n.children[0]]);
                const auto ti=n.kind==S::Function?n.children.size()-2:1;
                const auto& t=focus(tree.nodes[n.children[ti]]);
                out.declared_type=DeclaredType{t.kind,t.span};
                break;
            }
            case S::Call: case S::Assign: set_anchor(tree.nodes[n.children[0]]); break;
            default: break;
        }
        for(auto c:n.children) if(!metadata[c]) {
            require(mapped[c]!=no_token,"missing AST child");
            out.children.push_back(mapped[c]);
        }
        mapped[id]=ast.nodes.size();
        ast.nodes.push_back(std::move(out));
    }
    ast.root=mapped[tree.root];
    verify_ast(ast);
    return ast;
}

Ast ast_from_source(std::string_view source) { return lower_ast(parse_source(source)); }

void verify_ast(const Ast& ast) {
    require(!ast.nodes.empty() && ast.root==ast.nodes.size()-1 &&
            ast.nodes[ast.root].kind==A::Program,"invalid AST root");
    std::vector<unsigned> parents(ast.nodes.size(),0);
    for(NodeId id=0;id<ast.nodes.size();++id) {
        const auto& n=ast.nodes[id];
        const auto count=n.children.size();
        require(contains(n.span,n.anchor),"invalid anchor span");
        for(auto c:n.children) {
            require(c<id && ++parents[c]==1,"invalid AST edge");
            require(contains(n.span,ast.nodes[c].span),"child outside parent");
        }
        auto kind=[&](std::size_t i){return ast.nodes[n.children.at(i)].kind;};
        auto arity=[&](std::size_t k){require(count==k,"invalid AST arity");};
        auto is_expr=[&](std::size_t i){require(expr(kind(i)),"expected expression child");};
        auto is_block=[&](std::size_t i){require(kind(i)==A::Block,"expected block child");};
        auto named=[&](){require(n.token==K::Identifier&&!n.text.empty(),"expected name metadata");};
        const bool typed=n.kind==A::Function||n.kind==A::Parameter||n.kind==A::Let||n.kind==A::Var;
        require(n.declared_type.has_value()==typed,"unexpected or missing declared type");
        if(typed) require(scalar(n.declared_type->kind)&&contains(n.span,n.declared_type->span),"invalid declared type");
        switch(n.kind) {
            case A::Program:
                require(id==ast.root&&count>0,"invalid program");
                for(std::size_t i=0;i<count;++i) require(kind(i)==A::Function,"expected function");
                break;
            case A::Function:
                named(); require(count>=1,"missing function body");
                for(std::size_t i=0;i+1<count;++i) require(kind(i)==A::Parameter,"expected parameter");
                is_block(count-1); break;
            case A::Parameter: named(); arity(0); break;
            case A::Block:
                for(std::size_t i=0;i<count;++i) require(stmt(kind(i)),"expected statement");
                break;
            case A::Let: case A::Var: case A::Assign: named(); arity(1); is_expr(0); break;
            case A::Return: arity(1); is_expr(0); require(n.token==K::Return,"invalid return"); break;
            case A::If:
                require(count==2||count==3,"invalid if arity"); is_expr(0); is_block(1);
                if(count==3) is_block(2);
                require(n.token==K::If,"invalid if"); break;
            case A::While: arity(2); is_expr(0); is_block(1); require(n.token==K::While,"invalid while"); break;
            case A::Binary: arity(2); is_expr(0); is_expr(1); require(binary(n.token),"invalid binary op"); break;
            case A::Unary: arity(1); is_expr(0); require(n.token==K::Minus||n.token==K::Bang,"invalid unary op"); break;
            case A::Call:
                named(); for(std::size_t i=0;i<count;++i) is_expr(i); break;
            case A::Name: named(); arity(0); break;
            case A::Integer: arity(0); require(n.token==K::Integer&&!n.text.empty(),"invalid integer"); break;
            case A::Boolean: arity(0); require(n.token==K::True||n.token==K::False,"invalid bool"); break;
            default: throw AstError("invalid AST kind");
        }
    }
    for(NodeId id=0;id<ast.root;++id) require(parents[id]==1,"unreachable AST node");
}

std::string_view ast_kind_name(A k) noexcept {
    switch(k) {
#define NAME(x) case A::x: return #x
        NAME(Program); NAME(Function); NAME(Parameter); NAME(Block); NAME(Let); NAME(Var);
        NAME(Assign); NAME(Return); NAME(If); NAME(While); NAME(Binary); NAME(Unary);
        NAME(Call); NAME(Name); NAME(Integer); NAME(Boolean);
#undef NAME
    }
    return "Unknown";
}

std::string dump_ast(const Ast& ast) {
    verify_ast(ast);
    std::ostringstream out;
    out << "AST v0 root=" << ast.root << '\n';
    for(NodeId id=0;id<ast.nodes.size();++id) {
        const auto& n=ast.nodes[id];
        out << id << ' ' << ast_kind_name(n.kind);
        if(!n.text.empty()) out << ' ' << n.text;
        if(n.declared_type) out << " type=" << token_name(n.declared_type->kind);
        out << " [" << n.span.begin << ':' << n.span.end << ") anchor="
            << n.anchor.line << ':' << n.anchor.column << " children=[";
        for(std::size_t i=0;i<n.children.size();++i) {
            if(i) out << ',';
            out << n.children[i];
        }
        out << "]\n";
    }
    return out.str();
}
} // namespace silven
