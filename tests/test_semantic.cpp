// SPDX-License-Identifier: Apache-2.0
#include "semantic.hpp"
#include <cstdlib>
#include <iostream>
#include <string>

using namespace silven;
namespace {
unsigned checks=0;
void require(bool ok) {
    ++checks;
    if(!ok) { std::cerr<<"semantic assertion "<<checks<<" failed\n"; std::exit(1); }
}
void good(const std::string& s,bool entry=false) {
    const auto a=ast_from_source(s);
    require(analyze(a,entry).nodes.size()==a.nodes.size());
}
void bad(const std::string& s,const std::string& code,bool entry=false) {
    try { analyze(ast_from_source(s),entry); }
    catch(const SemanticError& e) {
        if(e.code!=code) std::cerr<<"expected "<<code<<", got "<<e.code<<": "<<e.what()<<" in "<<s<<"\n";
        require(e.code==code && e.span.line>=1 && e.span.column>=1); return;
    }
    std::cerr<<"unexpected success: "<<s<<"\n"; require(false);
}
}
int main() {
    good("fn main()->i32{return later(1);} fn later(x:i32)->i32{if(x==0){return 0;}else{return later(x-1);}}",true);
    good("fn f(x:i8)->i8{var y:i8=x;while(y<10){y=y+1;}return y;}");
    good("fn f(p:bool)->i32{if(p){let x:i32=1;return x;}else{let x:i32=2;return x;}}");
    good("fn f()->bool{return (1+2)<3;}");
    good("fn f()->bool{return !((true==false)!=true);}");
    good("fn f(x:u64)->bool{return (1+2)==(x+3);}");
    good("fn f()->i8{return 127+1;}");
    good("fn f()->i8{return -(-128);}");
    good("fn f()->i8{return -128/-1;}");
    good("fn f()->u8{return 1/0;}");
    good("fn f()->u8{return 000255;}");
    good("fn f()->i64{return -(0X8000000000000000);}");
    good("fn f()->u64{return 0xffffffffffffffff;}");
    good("fn f()->u8{return 0b11111111;}");
    struct Boundary {const char* t;const char* max;const char* above;const char* min;const char* below;};
    for(const auto& b: {
        Boundary{"i8","127","128","-128","-129"}, Boundary{"i16","32767","32768","-32768","-32769"},
        Boundary{"i32","2147483647","2147483648","-2147483648","-2147483649"},
        Boundary{"i64","9223372036854775807","9223372036854775808","-9223372036854775808","-9223372036854775809"},
        Boundary{"u8","255","256","0","-0"}, Boundary{"u16","65535","65536","0","-0"},
        Boundary{"u32","4294967295","4294967296","0","-0"},
        Boundary{"u64","18446744073709551615","18446744073709551616","0","-0"}}) {
        auto src=[&](const char* v){return std::string("fn f()->")+b.t+"{return "+v+";}";};
        good(src(b.max)); good(src(b.min)); bad(src(b.above),"E_RANGE");
        bad(src(b.below),b.t[0]=='i'?"E_RANGE":"E_TYPE");
    }
    bad("fn f()->bool{return 2147483648==1;}","E_RANGE");
    bad("fn f()->i32{return 999999999999999999999999999999999999999;}","E_RANGE");
    bad("fn f()->bool{return 1;}","E_TYPE");
    bad("fn f()->i16{return true+1;}","E_TYPE");
    bad("fn f(x:i8)->i16{return 1+x;}","E_TYPE");
    bad("fn f(x:u8,y:i8)->bool{return x==y;}","E_TYPE");
    bad("fn f()->bool{return true<false;}","E_TYPE");
    bad("fn f()->bool{return !1;}","E_TYPE");
    bad("fn f()->i32{if(1){return 0;}return 1;}","E_TYPE");
    bad("fn f()->i32{while(1){return 0;}return 1;}","E_TYPE");
    bad("fn f()->i32{return 0;} fn f()->i32{return 0;}","E_NAME");
    bad("fn f(x:i32,x:i32)->i32{return x;}","E_NAME");
    bad("fn f(x:i32)->i32{let x:i32=1;return x;}","E_NAME");
    bad("fn f()->i32{let f:i32=1;return f;}","E_NAME");
    bad("fn f()->i32{let x:i32=x;return x;}","E_NAME");
    bad("fn f()->i32{if(true){let x:i32=1;}return x;}","E_NAME");
    bad("fn f()->i32{return f;}","E_NAME");
    bad("fn f()->i32{return g();}","E_NAME");
    bad("fn f()->i32{let x:i32=0;return x();}","E_NAME");
    bad("fn f()->i32{x=1;return 0;}","E_NAME");
    bad("fn f(x:i32)->i32{x=1;return x;}","E_MUT");
    bad("fn f()->i32{let x:i32=0;x=1;return x;}","E_MUT");
    bad("fn f()->i32{var x:i32=0;x=true;return x;}","E_TYPE");
    bad("fn f(x:i32)->i32{return x;} fn g()->i32{return f();}","E_ARITY");
    bad("fn f(x:i32)->i32{return x;} fn g()->i32{return f(true);}","E_TYPE");
    bad("fn f()->i32{}","E_RETURN");
    bad("fn f()->i32{if(true){return 0;}}","E_RETURN");
    bad("fn f()->i32{while(true){return 0;}}","E_RETURN");
    bad("fn f()->i32{return 0;return true;}","E_TYPE");
    bad("fn f()->i32{return 0;}","E_ENTRY",true);
    bad("fn main(x:i32)->i32{return x;}","E_ENTRY",true);
    bad("fn main()->bool{return true;}","E_ENTRY",true);
    {
        const auto a=ast_from_source("fn f(x:u16)->bool{return (1+2)==x;} fn g()->i64{return -(9223372036854775808);}");
        const auto r=analyze(a);
        unsigned literals=0,names=0;
        for(NodeId i=0;i<a.nodes.size();++i) {
            const auto& x=a.nodes[i]; const auto& ann=r.nodes[i];
            if(x.kind==AstKind::Integer) {
                ++literals;
                require(ann.type==(x.text=="9223372036854775808"?TokenKind::I64:TokenKind::U16));
                if(x.text=="9223372036854775808") require(ann.negative_literal_operand&&ann.magnitude==(std::uint64_t{1}<<63));
            }
            if(x.kind==AstKind::Name) { ++names; require(ann.declaration&&a.nodes[*ann.declaration].kind==AstKind::Parameter); }
        }
        require(literals==3&&names==1);
    }
    {
        const auto a=ast_from_source("fn f()->bool{return 1==2;}");
        const auto r=analyze(a);
        for(NodeId i=0;i<a.nodes.size();++i) if(a.nodes[i].kind==AstKind::Integer) require(r.nodes[i].type==TokenKind::I32);
    }
    std::string chain="fn f()->i32{return 1";
    for(unsigned i=0;i<10000;++i) chain+="+1";
    good(chain+";}");
    std::cout<<"semantic: "<<checks<<" checks passed\n";
}
