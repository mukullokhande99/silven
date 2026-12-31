// SPDX-License-Identifier: Apache-2.0
// Bounded browser-local implementation of the v0.0.10 scalar profile.
// This does not invoke the native compiler or execute JavaScript from source.
const types = new Set(["bool","i8","i16","i32","i64","u8","u16","u32","u64"]);
const keywords = new Set(["fn","let","var","return","if","else","while","true","false",...types]);
const arithmetic = new Set(["+","-","*","/","%"]);
const comparison = new Set(["==","!=","<","<=",">",">="]);
const limits = Object.freeze({source:16384,tokens:3000,depth:64,steps:20000,calls:48});
class Diagnostic extends Error {
  constructor(code, pos, message) { super(message); this.code=code; this.pos=pos; }
}
const fail = (code,x,msg) => { throw new Diagnostic(code,typeof x==="number"?x:x.pos,msg); };
const integer = t => types.has(t) && t!=="bool";
const signed = t => t.startsWith("i");
function bounds(t) {
  const n=BigInt(t.slice(1));
  return signed(t)?[-(1n<<(n-1n)),(1n<<(n-1n))-1n]:[0n,(1n<<n)-1n];
}
function checked(v,t,x,code="T_OVERFLOW") {
  const [lo,hi]=bounds(t);
  if(v<lo||v>hi) fail(code,x,"Value is outside "+t);
  return v;
}
function lex(s) {
  if(s.length>limits.source) fail("P_LIMIT",0,"Source exceeds playground limit");
  const ts=[];
  let p=0;
  const add=(k,v,pos)=>{ if(ts.length>=limits.tokens) fail("P_LIMIT",pos,"Token limit exceeded");ts.push({k,v,pos}); };
  while(p<s.length) {
    const start=p,c=s[p];
    if(/[ \t\r\n]/.test(c)){p++;continue;}
    if(s.startsWith("//",p)){p+=2;while(p<s.length&&!/[\r\n]/.test(s[p]))p++;continue;}
    if(/[A-Za-z_]/.test(c)){
      p++;while(p<s.length&&/[A-Za-z0-9_]/.test(s[p]))p++;
      const v=s.slice(start,p);add(keywords.has(v)?v:"id",v,start);continue;
    }
    if(/[0-9]/.test(c)){
      p++;while(p<s.length&&/[A-Za-z0-9_]/.test(s[p]))p++;
      const v=s.slice(start,p);
      if(!/^(?:0[xX][0-9a-fA-F]+|0[bB][01]+|[0-9]+)$/.test(v))fail("E_LITERAL",start,"Malformed integer literal");
      add("int",v,start);continue;
    }
    const pair=s.slice(p,p+2);
    if(["->","==","!=","<=",">="].includes(pair)){add(pair,pair,p);p+=2;continue;}
    if("(){}:,;=<>+-*/%!".includes(c)){add(c,c,p++);continue;}
    fail("E_LEX",p,"Unsupported source character");
  }
  ts.push({k:"eof",v:"",pos:s.length});
  return ts;
}
function parse(ts) {
  let i=0, nesting=0;
  const peek=()=>ts[i], eat=k=>peek().k===k?ts[i++]:null;
  const need=k=>eat(k)||fail("E_PARSE",peek(),"Expected "+k+", found "+peek().k);
  const type=()=>types.has(peek().k)?ts[i++].k:fail("E_PARSE",peek(),"Expected scalar type");
  const nested=(fn)=>{if(++nesting>limits.depth)fail("P_LIMIT",peek(),"Syntax nesting limit exceeded");try{return fn();}finally{nesting--;}};
  function node(k,t,fields={},children=[]){
    const depth=1+Math.max(0,...children.map(c=>c.depth||0));
    if(depth>limits.depth)fail("P_LIMIT",t,"Expression depth limit exceeded");
    return {k,pos:t.pos,depth,...fields};
  }
  function primary(){return nested(()=>{
    const t=peek();
    if(eat("int")) return node("int",t,{text:t.v});
    if(eat("true")||eat("false"))return node("bool",t,{value:t.k==="true"});
    if(eat("(")){const e=expr();need(")");return e;}
    if(eat("id")){
      if(!eat("("))return node("name",t,{name:t.v});
      const args=[];if(!eat(")")){do{args.push(expr());}while(eat(","));need(")");}
      return node("call",t,{name:t.v,args},args);
    }
    fail("E_PARSE",t,"Expected expression");
  });}
  function unary(){return nested(()=>{
    const t=peek();if(eat("-")||eat("!")){const a=unary();return node("unary",t,{op:t.k,a},[a]);}return primary();
  });}
  function chain(next,ops){let a=next();while(ops.includes(peek().k)){const t=ts[i++],b=next();a=node("binary",t,{op:t.k,a,b},[a,b]);}return a;}
  const product=()=>chain(unary,["*","/","%"]),sum=()=>chain(product,["+","-"]);
  function expr(){const a=sum(),t=peek();if(!comparison.has(t.k))return a;i++;const b=sum();return node("binary",t,{op:t.k,a,b},[a,b]);}
  function block(){return nested(()=>{
    need("{");const body=[];while(!eat("}"))body.push(stmt());return body;
  });}
  function stmt(){
    const t=peek();
    if(eat("let")||eat("var")){const name=need("id");need(":");const typ=type();need("=");const e=expr();need(";");return {k:t.k,pos:name.pos,name:name.v,typ,e};}
    if(eat("id")){need("=");const e=expr();need(";");return {k:"assign",pos:t.pos,name:t.v,e};}
    if(eat("return")){const e=expr();need(";");return {k:"return",pos:t.pos,e};}
    if(eat("if")||eat("while")){need("(");const e=expr();need(")");const body=block(),other=t.k==="if"&&eat("else")?block():null;return {k:t.k,pos:t.pos,e,body,other};}
    fail("E_PARSE",t,"Expected statement");
  }
  const fs=[];
  while(peek().k!=="eof"){
    need("fn");const name=need("id");need("(");const params=[];
    if(!eat(")")){do{const n=need("id");need(":");params.push({name:n.v,pos:n.pos,typ:type(),mutable:false});}while(eat(","));need(")");}
    need("->");const typ=type();fs.push({name:name.v,pos:name.pos,params,typ,body:block()});
  }
  if(!fs.length)fail("E_PARSE",peek(),"Expected at least one function");
  return fs;
}
function analyze(fs) {
  const funcs=new Map();
  for(const f of fs){if(funcs.has(f.name))fail("E_NAME",f,"Duplicate function "+f.name);funcs.set(f.name,f);}
  const lookup=(scopes,name)=>{for(let i=scopes.length-1;i>=0;i--)if(scopes[i].has(name))return scopes[i].get(name);return null;};
  function declare(s,scopes){if(funcs.has(s.name)||lookup(scopes,s.name))fail("E_NAME",s,"Duplicate or shadowing binding "+s.name);scopes.at(-1).set(s.name,s);}
  const requireType=(t,expected,x)=>{if(expected&&t!==expected)fail("E_TYPE",x,"Expected "+expected+", found "+t);return t;};
  const island=e=>e.k==="int"||(e.k==="unary"&&e.op==="-")||(e.k==="binary"&&arithmetic.has(e.op));
  function anchors(e,scopes,arr){
    if(e.k==="int")return;
    if(island(e)){anchors(e.a,scopes,arr);if(e.b)anchors(e.b,scopes,arr);return;}
    arr.push(check(e,scopes));
  }
  function resolve(arr,x,expected){
    const a=expected?[expected,...arr]:arr;
    const t=a[0]||"i32";
    if(a.some(v=>v!==t))fail("E_TYPE",x,"Conflicting scalar types");
    return t;
  }
  function magnitude(e,t,negative){
    let text=e.text,base=10n;
    if(/^0[xX]/.test(text)){base=16n;text=text.slice(2);}
    else if(/^0[bB]/.test(text)){base=2n;text=text.slice(2);}
    const [lo,hi]=bounds(t),cap=negative?-lo:hi;
    let v=0n;for(const d of text){v=v*base+BigInt(parseInt(d,Number(base)));if(v>cap)fail("E_RANGE",e,"Literal is outside "+t);}
    return negative?-v:v;
  }
  function assignIsland(e,t,scopes){
    if(!island(e)){check(e,scopes,t);return;}
    if(!integer(t))fail("E_TYPE",e,"Expected integer type");
    e.typ=t;
    if(e.k==="int"){e.value=magnitude(e,t,false);return;}
    if(e.k==="unary"){
      if(!signed(t))fail("E_TYPE",e,"Unary minus requires a signed integer");
      if(e.a.k==="int"){e.value=magnitude(e.a,t,true);return;}
    }
    assignIsland(e.a,t,scopes);if(e.b)assignIsland(e.b,t,scopes);
  }
  function check(e,scopes,expected=null){
    if(e.typ)return requireType(e.typ,expected,e);
    let t;
    if(island(e)){const a=[];anchors(e,scopes,a);t=resolve(a,e,expected);assignIsland(e,t,scopes);return t;}
    switch(e.k){
      case "bool":t="bool";break;
      case "name":{const b=lookup(scopes,e.name);if(!b)fail("E_NAME",e,"Unknown value "+e.name);t=b.typ;break;}
      case "call":{const f=funcs.get(e.name);if(!f)fail("E_NAME",e,"Unknown function "+e.name);if(f.params.length!==e.args.length)fail("E_ARITY",e,"Wrong argument count");e.args.forEach((a,i)=>check(a,scopes,f.params[i].typ));t=f.typ;break;}
      case "unary":check(e.a,scopes,"bool");t="bool";break;
      case "binary":{const a=[];anchors(e.a,scopes,a);anchors(e.b,scopes,a);const common=resolve(a,e,null);if(common==="bool"&&!["==","!="].includes(e.op))fail("E_TYPE",e,"Boolean ordering is not allowed");check(e.a,scopes,common);check(e.b,scopes,common);t="bool";break;}
      default:throw new Error("Unexpected expression");
    }
    e.typ=requireType(t,expected,e);return e.typ;
  }
  function block(body,scopes,ret){
    scopes.push(new Map());let guaranteed=false;
    for(const s of body){
      let r=false;
      if(s.k==="let"||s.k==="var"){check(s.e,scopes,s.typ);declare({...s,mutable:s.k==="var"},scopes);}
      else if(s.k==="assign"){const b=lookup(scopes,s.name);if(!b)fail("E_NAME",s,"Unknown binding "+s.name);if(!b.mutable)fail("E_MUT",s,"Immutable binding "+s.name);check(s.e,scopes,b.typ);}
      else if(s.k==="return"){check(s.e,scopes,ret);r=true;}
      else{check(s.e,scopes,"bool");const a=block(s.body,scopes,ret),b=s.other?block(s.other,scopes,ret):false;r=s.k==="if"&&a&&b;}
      guaranteed=guaranteed||r;
    }
    scopes.pop();return guaranteed;
  }
  for(const f of fs){const scopes=[new Map()];for(const p of f.params)declare(p,scopes);if(!block(f.body,scopes,f.typ))fail("E_RETURN",f,"Function may not return");}
  const main=funcs.get("main");if(!main||main.params.length||main.typ!=="i32")fail("E_ENTRY",main||0,"Expected fn main() -> i32");
  return funcs;
}
function execute(funcs) {
  let steps=0,depth=0;
  const tick=x=>{if(++steps>limits.steps)fail("P_LIMIT",x,"Execution step limit exceeded");};
  const find=(scopes,name)=>{for(let i=scopes.length-1;i>=0;i--)if(scopes[i].has(name))return scopes[i];throw new Error("Invalid binding");};
  function evalExpr(e,scopes){
    tick(e);
    if(e.k==="int"||e.k==="bool"||(e.k==="unary"&&e.value!==undefined))return e.value;
    if(e.k==="name")return find(scopes,e.name).get(e.name);
    if(e.k==="call")return call(funcs.get(e.name),e.args.map(a=>evalExpr(a,scopes)));
    const a=evalExpr(e.a,scopes);
    if(e.k==="unary")return e.op==="!"?!a:checked(-a,e.typ,e);
    const b=evalExpr(e.b,scopes);
    switch(e.op){
      case "==":return a===b;case "!=":return a!==b;case "<":return a<b;case "<=":return a<=b;case ">":return a>b;case ">=":return a>=b;
      case "+":return checked(a+b,e.typ,e);case "-":return checked(a-b,e.typ,e);case "*":return checked(a*b,e.typ,e);
      case "/":case "%":
        if(b===0n)fail("T_DIV_ZERO",e,"Division or remainder by zero");
        if(signed(e.typ)&&a===bounds(e.typ)[0]&&b===-1n)fail("T_OVERFLOW",e,"Signed minimum divided by -1");
        return checked(e.op==="/"?a/b:a%b,e.typ,e);
      default:throw new Error("Invalid operation");
    }
  }
  function block(body,scopes){
    scopes.push(new Map());
    try{for(const s of body){
      tick(s);
      if(s.k==="let"||s.k==="var")scopes.at(-1).set(s.name,evalExpr(s.e,scopes));
      else if(s.k==="assign")find(scopes,s.name).set(s.name,evalExpr(s.e,scopes));
      else if(s.k==="return")return {value:evalExpr(s.e,scopes)};
      else if(s.k==="if"){const chosen=evalExpr(s.e,scopes)?s.body:s.other;const r=chosen&&block(chosen,scopes);if(r)return r;}
      else while(evalExpr(s.e,scopes)){const r=block(s.body,scopes);if(r)return r;}
    }}finally{scopes.pop();}
    return null;
  }
  function call(f,args){
    tick(f);if(++depth>limits.calls)fail("P_LIMIT",f,"Call depth limit exceeded");
    try{return block(f.body,[new Map(f.params.map((p,i)=>[p.name,args[i]]))]).value;}
    finally{depth--;}
  }
  return {value:call(funcs.get("main"),[]).toString(),steps};
}
export function run(source) {
  try {
    const tokens=lex(source), funcs=analyze(parse(tokens));
    return {ok:true,type:"i32",...execute(funcs),tokens:tokens.length-1,functions:funcs.size};
  } catch(e) {
    if(!(e instanceof Diagnostic))throw e;
    const lines=source.slice(0,e.pos).split(/\r\n|\r|\n/);
    return {ok:false,code:e.code,message:e.message,line:lines.length,column:new TextEncoder().encode(lines.at(-1)).length+1};
  }
}
