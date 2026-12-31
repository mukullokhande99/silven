// SPDX-License-Identifier: Apache-2.0
#include "lowering.hpp"
#include <map>
#include <utility>

namespace silven {
namespace {
using A=AstKind;
using K=TokenKind;
using Env=std::map<NodeId,std::string>;
struct Flow { std::size_t block; Env env; };
struct Block {
    std::string name;
    std::vector<std::pair<std::string,std::string>> params;
    std::vector<std::string> instructions;
    std::string end;
};
// All names originate from ASCII identifiers or generated names; operators
// and type names are fixed strings. No arbitrary source text is serialized.
std::string quote(std::string_view s) { return "\""+std::string(s)+"\""; }
std::string array(const std::vector<std::string>& values) {
    std::string out="[";
    for(std::size_t i=0;i<values.size();++i) { if(i) out+=","; out+=values[i]; }
    return out+"]";
}
std::string names(const std::vector<std::string>& values) {
    std::vector<std::string> quoted;
    for(const auto& v:values) quoted.push_back(quote(v));
    return array(quoted);
}
std::string type_name(K k) {
    switch(k) {
        case K::Bool: return "bool";
        case K::I8: return "i8"; case K::I16: return "i16";
        case K::I32: return "i32"; case K::I64: return "i64";
        case K::U8: return "u8"; case K::U16: return "u16";
        case K::U32: return "u32"; case K::U64: return "u64";
        default: throw AstError("invalid IR scalar type");
    }
}
std::string binary_op(K k) {
    switch(k) {
        case K::Plus: return "+"; case K::Minus: return "-";
        case K::Star: return "*"; case K::Slash: return "/";
        case K::Percent: return "%"; case K::Equal: return "==";
        case K::NotEqual: return "!="; case K::Less: return "<";
        case K::LessEqual: return "<="; case K::Greater: return ">";
        case K::GreaterEqual: return ">=";
        default: throw AstError("invalid IR binary operator");
    }
}
class Lower {
    const Ast& ast;
    const SemanticResult& sem;
    std::vector<Block> blocks;
    std::size_t next_value=0;
    const AstNode& n(NodeId i) const { return ast.nodes.at(i); }
    const Annotation& ann(NodeId i) const { return sem.nodes.at(i); }
    std::string type(NodeId i) const { return type_name(ann(i).type.value()); }
    std::string value() { return "v"+std::to_string(next_value++); }
    Flow new_block(const Env& incoming) {
        Flow f{blocks.size(),{}};
        Block b{"b"+std::to_string(f.block),{},{},{}};
        for(const auto& item:incoming) {
            auto v=value();
            b.params.emplace_back(v,type(item.first)); f.env.emplace(item.first,v);
        }
        blocks.push_back(std::move(b));
        return f;
    }
    std::string edge(const Flow& from,const Flow& to) const {
        std::vector<std::string> args;
        for(const auto& item:to.env) args.push_back(from.env.at(item.first));
        return "{\"kind\":\"jump\",\"target\":"+quote(blocks.at(to.block).name)+",\"args\":"+names(args)+"}";
    }
    void end(const Flow& f,std::string term) {
        auto& b=blocks.at(f.block);
        if(!b.end.empty()) throw AstError("duplicate IR terminator");
        b.end=std::move(term);
    }
    std::string instruct(const Flow& f,NodeId i,const std::string& op,
                         const std::vector<std::string>& args={},std::string imm="null") {
        auto v=value();
        blocks.at(f.block).instructions.push_back(
            "{\"out\":"+quote(v)+",\"type\":"+quote(type(i))+",\"op\":"+quote(op)+
            ",\"args\":"+names(args)+",\"imm\":"+imm+"}");
        return v;
    }
    bool direct_negative(NodeId i) const {
        const auto& x=n(i);
        return x.kind==A::Unary&&x.token==K::Minus&&
            n(x.children[0]).kind==A::Integer&&ann(x.children[0]).negative_literal_operand;
    }
    std::string expr(const Flow& f,NodeId root) {
        // Postorder stack preserves left-to-right evaluation, without recursive
        // traversal of arbitrarily long flat arithmetic chains.
        std::vector<std::pair<NodeId,bool>> todo{{root,false}};
        std::vector<std::string> vals;
        while(!todo.empty()) {
            auto [i,ready]=todo.back(); todo.pop_back();
            const auto& x=n(i);
            if(!ready&&!direct_negative(i)) {
                todo.emplace_back(i,true);
                for(auto it=x.children.rbegin();it!=x.children.rend();++it) todo.emplace_back(*it,false);
                continue;
            }
            if(direct_negative(i)) {
                const auto mag=ann(x.children[0]).magnitude.value();
                vals.push_back(instruct(f,i,"const",{},quote((mag?"-":"")+std::to_string(mag))));
                continue;
            }
            const auto count=x.children.size();
            if(count>vals.size()) throw AstError("IR expression stack underflow");
            std::vector<std::string> args(vals.end()-count,vals.end());
            vals.resize(vals.size()-count);
            switch(x.kind) {
                case A::Integer:
                    if(ann(i).negative_literal_operand) throw AstError("unconsumed negative literal");
                    vals.push_back(instruct(f,i,"const",{},quote(std::to_string(ann(i).magnitude.value())))); break;
                case A::Boolean:
                    vals.push_back(instruct(f,i,"const",{},x.token==K::True?"true":"false")); break;
                case A::Name: vals.push_back(f.env.at(ann(i).declaration.value())); break;
                case A::Call:
                    vals.push_back(instruct(f,i,"call",args,quote(n(ann(i).declaration.value()).text))); break;
                case A::Unary: vals.push_back(instruct(f,i,x.token==K::Minus?"neg":"not",args)); break;
                case A::Binary: vals.push_back(instruct(f,i,binary_op(x.token),args)); break;
                default: throw AstError("invalid IR expression");
            }
        }
        if(vals.size()!=1) throw AstError("invalid IR expression result");
        return vals.back();
    }
    std::optional<Flow> body(NodeId i,Flow f) {
        const auto visible=f.env; // remove declarations local to this block on exit
        for(auto s:n(i).children) {
            const auto& x=n(s); const auto& c=x.children;
            switch(x.kind) {
                case A::Let: case A::Var: {
                    auto v=expr(f,c[0]); f.env.emplace(s,std::move(v)); break;
                }
                case A::Assign: {
                    auto v=expr(f,c[0]); f.env.at(ann(s).declaration.value())=std::move(v); break;
                }
                case A::Return: {
                    auto v=expr(f,c[0]); end(f,"{\"kind\":\"return\",\"value\":"+quote(v)+"}");
                    return std::nullopt; // Unreachable statements were checked by analyze().
                }
                case A::If: {
                    auto cond=expr(f,c[0]);
                    auto yes=new_block(f.env), no=new_block(f.env);
                    end(f,"{\"kind\":\"branch\",\"cond\":"+quote(cond)+
                          ",\"yes\":"+edge(f,yes)+",\"no\":"+edge(f,no)+"}");
                    auto yf=body(c[1],yes);
                    auto nf=c.size()==3?body(c[2],no):std::optional<Flow>(no);
                    if(!yf&&!nf) return std::nullopt;
                    auto join=new_block(f.env);
                    if(yf) end(*yf,edge(*yf,join));
                    if(nf) end(*nf,edge(*nf,join));
                    f=std::move(join); break;
                }
                case A::While: {
                    auto head=new_block(f.env), loop=new_block(f.env), exit=new_block(f.env);
                    end(f,edge(f,head));
                    auto cond=expr(head,c[0]);
                    end(head,"{\"kind\":\"branch\",\"cond\":"+quote(cond)+
                             ",\"yes\":"+edge(head,loop)+",\"no\":"+edge(head,exit)+"}");
                    auto back=body(c[1],loop);
                    if(back) end(*back,edge(*back,head));
                    f=std::move(exit); break;
                }
                default: throw AstError("invalid IR statement");
            }
        }
        for(auto it=f.env.begin();it!=f.env.end();) {
            if(!visible.count(it->first)) it=f.env.erase(it); else ++it;
        }
        return f;
    }
    std::string function(NodeId i) {
        blocks.clear(); next_value=0;
        const auto& x=n(i);
        Env params;
        // Parameters occur in source order in the child-before-parent arena.
        for(std::size_t j=0;j+1<x.children.size();++j) params.emplace(x.children[j],"");
        auto entry=new_block(params);
        if(body(x.children.back(),entry)) throw AstError("unterminated checked function");
        std::vector<std::string> serialized;
        for(const auto& b:blocks) {
            if(b.end.empty()) throw AstError("unterminated IR block");
            std::vector<std::string> ps;
            for(const auto& p:b.params) ps.push_back("["+quote(p.first)+","+quote(p.second)+"]");
            serialized.push_back("{\"name\":"+quote(b.name)+",\"params\":"+array(ps)+
                 ",\"instructions\":"+array(b.instructions)+",\"end\":"+b.end+"}");
        }
        return "{\"name\":"+quote(x.text)+",\"result\":"+quote(type(i))+",\"blocks\":"+array(serialized)+"}";
    }
public:
    Lower(const Ast& a,const SemanticResult& s):ast(a),sem(s) {}
    std::string run() {
        std::vector<std::string> fs;
        for(auto f:n(ast.root).children) fs.push_back(function(f));
        return "{\"format\":\"silven-ir-v0\",\"functions\":"+array(fs)+"}\n";
    }
};
} // namespace
std::string emit_ir(const Ast& ast) {
    auto typed=analyze(ast);
    return Lower(ast,typed).run();
}
} // namespace silven
