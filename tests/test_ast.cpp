// SPDX-License-Identifier: Apache-2.0
#include "ast.hpp"
#include <cstdlib>
#include <iostream>
#include <string>
using A=silven::AstKind;
using K=silven::TokenKind;
std::size_t cases=0;
void check(bool ok,const char* msg){if(!ok){std::cerr<<"FAIL: "<<msg<<'\n';std::exit(1);}}
using silven::Ast;
const silven::AstNode& child(const Ast& a,const silven::AstNode& n,std::size_t i){return a.nodes.at(n.children.at(i));}
std::string wrap(std::string_view s){return "fn f()->i8{return "+std::string(s)+";}";}
const silven::AstNode& returned(const Ast& a){
    const auto& f=child(a,a.nodes[a.root],0);
    return child(a,child(a,child(a,f,f.children.size()-1),0),0);
}
void invalid(Ast a){
    ++cases;
    try{silven::verify_ast(a);}catch(const silven::AstError&){return;}
    check(false,"expected invalid AST");
}
int main(){
    {
        ++cases;
        auto a=silven::ast_from_source("fn add(x:i32,y:i32)->i32{return x+y;}fn main()->i32{let z:i32=add(20,22);return z;}");
        auto& f=child(a,a.nodes[a.root],0);
        check(f.kind==A::Function&&f.text=="add"&&f.declared_type->kind==K::I32&&f.children.size()==3,"function metadata");
        check(child(a,f,0).kind==A::Parameter&&child(a,f,0).text=="x"&&child(a,f,0).children.empty(),"parameter");
        auto& main=child(a,a.nodes[a.root],1);
        auto& decl=child(a,child(a,main,0),0);
        auto& call=child(a,decl,0);
        check(decl.kind==A::Let&&decl.text=="z"&&decl.declared_type->kind==K::I32&&call.kind==A::Call&&call.text=="add"&&call.children.size()==2,"declaration/call");
        check(child(a,call,0).text=="20"&&child(a,call,1).text=="22","call order");
    }
    for(auto source:{"-128","-(128)","-((128))","(-128)"}){
        ++cases;
        auto a=silven::ast_from_source(wrap(source));
        auto& n=returned(a);
        auto& x=child(a,n,0);
        check(n.kind==A::Unary&&n.token==K::Minus&&x.kind==A::Integer&&x.text=="128","signed-min normalization");
        check(x.anchor.end-x.anchor.begin==3,"literal anchor");
    }
    {
        ++cases;
        auto a=silven::ast_from_source(wrap("-(-128)"));
        auto& n=returned(a);
        check(child(a,n,0).kind==A::Unary,"double negation remains");
    }
    {
        ++cases;
        auto a=silven::ast_from_source(wrap("1+(2*3)"));
        auto& n=returned(a);
        auto& rhs=child(a,n,1);
        check(n.token==K::Plus&&rhs.token==K::Star&&rhs.span.end-rhs.span.begin==5&&rhs.anchor.end-rhs.anchor.begin==1,"precedence/span");
        auto b=silven::ast_from_source(wrap("1+2*3"));
        check(a.nodes.size()==b.nodes.size(),"group removal");
    }
    {
        ++cases;
        auto a=silven::ast_from_source("fn f()->i32{var x:i32=1;while(x<3){x=x+1;}if(x==3){return x;}else{return 0;}}");
        auto& f=child(a,a.nodes[a.root],0);
        auto& b=child(a,f,0);
        check(child(a,b,0).kind==A::Var&&child(a,b,1).kind==A::While&&child(a,b,2).kind==A::If,"control flow");
        auto& assign=child(a,child(a,child(a,b,1),1),0);
        check(assign.kind==A::Assign&&assign.text=="x"&&assign.children.size()==1,"assignment");
        check(child(a,b,2).children.size()==3,"else body");
    }
    {
        ++cases;
        const auto s="fn f()->i8{return -(0x80);}";
        auto a=silven::ast_from_source(s);
        auto b=silven::ast_from_source(s);
        check(silven::dump_ast(a)==silven::dump_ast(b),"deterministic dump");
        check(silven::dump_ast(a).find("Integer 0x80")!=std::string::npos,"literal spelling");
        check(silven::dump_ast(a).find("AST v0 root=")==0,"dump version");
    }
    {
        auto a=silven::ast_from_source(wrap("1+2"));
        auto b=a;b.root=0;invalid(b);
        b=a;b.nodes[b.root].children[0]=b.root;invalid(b);
        b=a;b.nodes[b.root].children.clear();invalid(b);
        b=a;b.nodes[0].span.end=0;invalid(b);
        b=a;b.nodes[0].declared_type=silven::DeclaredType{K::I8,b.nodes[0].span};invalid(b);
        b=a;b.nodes[0].token=K::Bool;invalid(b);
    }
    {
        ++cases;
        std::string s="1";for(int i=0;i<10000;++i)s+="+1";
        auto a=silven::ast_from_source(wrap(s));
        check(a.nodes.size()==20005,"long-chain flat arena");
        check(!silven::dump_ast(a).empty(),"non-recursive dump");
    }
    std::cout<<cases<<" native AST cases passed\n";
}
