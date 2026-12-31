// SPDX-License-Identifier: Apache-2.0
#include "semantic.hpp"
#include <array>
#include <limits>
#include <unordered_map>

namespace silven {
SemanticError::SemanticError(std::string c, Span s, std::string m)
    : std::runtime_error(std::move(m)), code(std::move(c)), span(s) {}
namespace {
using K = TokenKind;
using A = AstKind;
using Mask = unsigned;
constexpr std::array<K,9> types{K::Bool,K::I8,K::I16,K::I32,K::I64,K::U8,K::U16,K::U32,K::U64};
constexpr Mask all = 511, integers = 510, signed_ints = 30;
Mask bit(K k) {
    for (unsigned i=0;i<types.size();++i) if (types[i]==k) return 1u<<i;
    throw AstError("invalid declared scalar type");
}
bool is_signed(K k) { return (bit(k)&signed_ints)!=0; }
unsigned width(K k) {
    switch(k) {
        case K::I8: case K::U8: return 8;
        case K::I16: case K::U16: return 16;
        case K::I32: case K::U32: return 32;
        case K::I64: case K::U64: return 64;
        default: throw AstError("invalid integer type");
    }
}
using Symbols = std::unordered_map<std::string,NodeId>;
class Checker {
    const Ast& ast;
    SemanticResult result;
    Symbols functions;
    std::vector<Symbols> scopes;
    std::vector<NodeId> parent;
    std::vector<unsigned> rank;
    std::vector<Mask> masks;
    const AstNode& n(NodeId i) const { return ast.nodes.at(i); }
    K declared(NodeId i) const { return n(i).declared_type.value().kind; }
    [[noreturn]] void fail(NodeId i, const char* code, std::string msg) const {
        throw SemanticError(code,n(i).anchor,std::move(msg));
    }
    NodeId find(NodeId i) {
        while(parent[i]!=i) { parent[i]=parent[parent[i]]; i=parent[i]; }
        return i;
    }
    void restrict_to(NodeId i, Mask mask, NodeId where) {
        auto r=find(i);
        masks[r]&=mask;
        if(!masks[r]) fail(where,"E_TYPE","incompatible scalar types");
    }
    void unify(NodeId a,NodeId b,NodeId where) {
        a=find(a); b=find(b);
        if(a==b) return;
        const auto mask=masks[a]&masks[b];
        if(!mask) fail(where,"E_TYPE","incompatible scalar types");
        if(rank[a]<rank[b]) std::swap(a,b);
        parent[b]=a; masks[a]=mask;
        if(rank[a]==rank[b]) ++rank[a];
    }
    std::optional<NodeId> lookup(const std::string& name) const {
        for(auto s=scopes.rbegin();s!=scopes.rend();++s) {
            auto p=s->find(name); if(p!=s->end()) return p->second;
        }
        return std::nullopt;
    }
    void declare(NodeId i) {
        if(lookup(n(i).text)||functions.count(n(i).text))
            fail(i,"E_NAME","duplicate or shadowing binding: "+n(i).text);
        scopes.back().emplace(n(i).text,i);
        result.nodes[i].type=declared(i);
    }
    std::uint64_t magnitude(NodeId i,K t,bool negative) const {
        const auto w=width(t);
        std::uint64_t limit;
        if(is_signed(t)) limit=(std::uint64_t{1}<<(w-1))-(negative?0:1);
        else limit=w==64?std::numeric_limits<std::uint64_t>::max():(std::uint64_t{1}<<w)-1;
        const auto& s=n(i).text;
        unsigned base=10; std::size_t start=0;
        if(s.size()>1&&s[0]=='0') {
            if(s[1]=='x'||s[1]=='X') { base=16; start=2; }
            if(s[1]=='b'||s[1]=='B') { base=2; start=2; }
        }
        std::uint64_t v=0;
        for(auto j=start;j<s.size();++j) {
            const char c=s[j];
            unsigned d=c>='0'&&c<='9'?unsigned(c-'0'):
                c>='a'&&c<='f'?unsigned(c-'a'+10):unsigned(c-'A'+10);
            if(d>=base) fail(i,"E_LITERAL","invalid integer digit");
            if(d>limit||v>(limit-d)/base) fail(i,"E_RANGE","integer literal outside resolved type");
            v=v*base+d;
        }
        return v;
    }
    void expression(NodeId root,K expected) {
        restrict_to(root,bit(expected),root);
        std::vector<NodeId> todo{root}, visited;
        while(!todo.empty()) {
            auto i=todo.back(); todo.pop_back(); visited.push_back(i);
            const auto& x=n(i); const auto& c=x.children;
            switch(x.kind) {
                case A::Integer: restrict_to(i,integers,i); break;
                case A::Boolean: restrict_to(i,bit(K::Bool),i); break;
                case A::Name: {
                    auto d=lookup(x.text);
                    if(!d) fail(i,"E_NAME","unknown value: "+x.text);
                    result.nodes[i].declaration=*d;
                    restrict_to(i,bit(declared(*d)),i);
                    break;
                }
                case A::Call: {
                    auto f=functions.find(x.text);
                    if(f==functions.end()) fail(i,"E_NAME","unknown function: "+x.text);
                    const auto d=f->second;
                    const auto& sig=n(d).children;
                    if(c.size()!=sig.size()-1) fail(i,"E_ARITY","wrong argument count: "+x.text);
                    result.nodes[i].declaration=d;
                    restrict_to(i,bit(declared(d)),i);
                    for(std::size_t j=0;j<c.size();++j) restrict_to(c[j],bit(declared(sig[j])),c[j]);
                    break;
                }
                case A::Unary:
                    if(x.token==K::Minus) {
                        unify(i,c[0],i); restrict_to(i,signed_ints,i);
                        if(n(c[0]).kind==A::Integer) result.nodes[c[0]].negative_literal_operand=true;
                    } else {
                        restrict_to(i,bit(K::Bool),i); restrict_to(c[0],bit(K::Bool),i);
                    }
                    break;
                case A::Binary:
                    unify(c[0],c[1],i);
                    switch(x.token) {
                        case K::Plus: case K::Minus: case K::Star: case K::Slash: case K::Percent:
                            unify(i,c[0],i); restrict_to(i,integers,i); break;
                        case K::Less: case K::LessEqual: case K::Greater: case K::GreaterEqual:
                            restrict_to(c[0],integers,i);
                            [[fallthrough]];
                        case K::Equal: case K::NotEqual: restrict_to(i,bit(K::Bool),i); break;
                        default: throw AstError("unexpected binary operator");
                    }
                    break;
                default: throw AstError("expected expression");
            }
            todo.insert(todo.end(),c.rbegin(),c.rend());
        }
        // All constraints have now been collected. Only unconstrained integer
        // islands may have multiple possible types; prefer i32.
        for(auto i:visited) {
            auto m=masks[find(i)];
            K t=K::I32;
            if(!(m&bit(K::I32))) {
                for(auto candidate:types) if(m&bit(candidate)) { t=candidate; break; }
            }
            auto& a=result.nodes[i]; a.type=t;
            if(n(i).kind==A::Integer) a.magnitude=magnitude(i,t,a.negative_literal_operand);
        }
    }
    bool block(NodeId i,K ret) {
        scopes.emplace_back();
        bool guaranteed=false;
        for(auto s:n(i).children) {
            const auto& x=n(s); const auto& c=x.children;
            bool returns=false;
            switch(x.kind) {
                case A::Let: case A::Var:
                    expression(c[0],declared(s)); declare(s); break;
                case A::Assign: {
                    auto d=lookup(x.text);
                    if(!d) fail(s,"E_NAME","unknown assignment target: "+x.text);
                    if(n(*d).kind!=A::Var) fail(s,"E_MUT","immutable assignment target: "+x.text);
                    result.nodes[s].declaration=*d;
                    result.nodes[s].type=declared(*d);
                    expression(c[0],declared(*d)); break;
                }
                case A::Return: expression(c[0],ret); returns=true; break;
                case A::If: {
                    expression(c[0],K::Bool);
                    const bool yes=block(c[1],ret);
                    const bool no=c.size()==3 ? block(c[2],ret) : false;
                    returns=yes&&no; break;
                }
                case A::While: expression(c[0],K::Bool); block(c[1],ret); break;
                default: throw AstError("expected statement");
            }
            guaranteed=guaranteed||returns;
        }
        scopes.pop_back();
        return guaranteed;
    }
public:
    explicit Checker(const Ast& a):ast(a),result{std::vector<Annotation>(a.nodes.size())},
        parent(a.nodes.size()),rank(a.nodes.size(),0),masks(a.nodes.size(),all) {
        for(NodeId i=0;i<parent.size();++i) parent[i]=i;
    }
    SemanticResult run(bool require_main) {
        const auto& fs=n(ast.root).children;
        for(auto f:fs) {
            if(!functions.emplace(n(f).text,f).second) fail(f,"E_NAME","duplicate function: "+n(f).text);
            result.nodes[f].type=declared(f);
        }
        for(auto f:fs) {
            const auto& children=n(f).children;
            scopes.emplace_back();
            for(std::size_t j=0;j+1<children.size();++j) declare(children[j]);
            if(!block(children.back(),declared(f))) fail(f,"E_RETURN","function may exit without returning");
            scopes.pop_back();
        }
        if(require_main) {
            auto f=functions.find("main");
            if(f==functions.end()) fail(ast.root,"E_ENTRY","missing hosted main");
            if(n(f->second).children.size()!=1||declared(f->second)!=K::I32)
                fail(f->second,"E_ENTRY","hosted entry must be fn main() -> i32");
        }
        return std::move(result);
    }
};
} // namespace
SemanticResult analyze(const Ast& ast,bool require_main) {
    verify_ast(ast);
    return Checker(ast).run(require_main);
}
} // namespace silven
