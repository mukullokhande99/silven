"""Experimental verified scalar IR -> textual LLVM IR lowering."""
# SPDX-License-Identifier: Apache-2.0
from compiler.reference_ir import Branch, Jump, Return, verify, IRValidationError
from semantics.reference_arithmetic import INT_TYPES, bounds

def llvm_type(t):
    return "i1" if t == "bool" else "i" + t[1:]

def emit_llvm(module):
    """Lower a verified compiler-produced module, with a hosted i32 entry."""
    funcs = verify(module)
    entry = funcs.get("main")
    if entry is None or entry.result != "i32" or entry.param_types:
        raise IRValidationError("E_ENTRY: hosted entry must be fn main() -> i32")
    fnames = {f.name: f"@slvn_f{i}" for i, f in enumerate(module.functions)}
    intrinsics = set()
    functions = []

    for f in module.functions:
        blocks = {b.name: i for i, b in enumerate(f.blocks)}
        vals = {}  # (block number, source value) -> (LLVM name, Silven type)
        for bi,b in enumerate(f.blocks):
            for j,(name,t) in enumerate(b.params):
                vals[bi,name] = (f"%p{bi}_{j}",t)
            for j,ins in enumerate(b.instructions):
                vals[bi,ins.out] = (f"%v{bi}_{j}",ins.typ)
        # Edge splitting makes each phi predecessor unique, even when both
        # arms have the same destination or a checked op splits its block.
        edges = {}
        incoming = {i: [] for i in range(len(f.blocks))}
        for bi,b in enumerate(f.blocks):
            jumps = (b.end,) if isinstance(b.end,Jump) else (b.end.yes,b.end.no) if isinstance(b.end,Branch) else ()
            for ei,j in enumerate(jumps):
                label=f"e{bi}_{ei}"
                edges[bi,ei]=(label,blocks[j.target])
                incoming[blocks[j.target]].append((label,bi,j.args))
        params = ", ".join(f"{llvm_type(t)} {vals[0,n][0]}" for n,t in f.blocks[0].params)
        lines = [f"define internal {llvm_type(f.result)} {fnames[f.name]}({params}) {{"]
        for bi,b in enumerate(f.blocks):
            lines.append(f"b{bi}:")
            if bi:
                for pi,(n,t) in enumerate(b.params):
                    if not incoming[bi]:
                        raise IRValidationError("unsupported unreachable parameterized block")
                    arms=", ".join(f"[ {vals[p,aa[pi]][0]}, %{lab} ]" for lab,p,aa in incoming[bi])
                    lines.append(f"  {vals[bi,n][0]} = phi {llvm_type(t)} {arms}")
            for j,ins in enumerate(b.instructions):
                out,t=vals[bi,ins.out]; lt=llvm_type(t)
                args=[vals[bi,a] for a in ins.args]
                a=args[0][0] if args else None
                bval=args[1][0] if len(args)>1 else None
                stem=f"{bi}_{j}"
                def guard(flag, code, suffix):
                    trap=f"trap{stem}_{suffix}"; cont=f"ok{stem}_{suffix}"
                    lines.extend([f"  br i1 {flag}, label %{trap}, label %{cont}", f"{trap}:",
                                  f"  call void @silven_trap(i32 {code})", "  unreachable", f"{cont}:"])
                if ins.op=="const":
                    value=int(ins.imm.value)
                    lines.append(f"  {out} = add {lt} 0, {value}")
                elif ins.op=="call":
                    actual=", ".join(f"{llvm_type(at)} {av}" for av,at in args)
                    lines.append(f"  {out} = call {lt} {fnames[ins.imm]}({actual})")
                elif ins.op=="not":
                    lines.append(f"  {out} = xor i1 {a}, true")
                elif ins.op in ("+","-","*","neg"):
                    op={"+":"add","-":"sub","*":"mul","neg":"sub"}[ins.op]
                    sign="s" if INT_TYPES[t][1] else "u"
                    intrinsic=f"@llvm.{sign}{op}.with.overflow.{lt}"
                    pair=f"{{ {lt}, i1 }}"
                    intrinsics.add(f"declare {pair} {intrinsic}({lt}, {lt})")
                    left,right=("0",a) if ins.op=="neg" else (a,bval)
                    tmp=f"%pair{stem}"; flag=f"%ov{stem}"
                    lines.extend([f"  {tmp} = call {pair} {intrinsic}({lt} {left}, {lt} {right})",
                                  f"  {out} = extractvalue {pair} {tmp}, 0",
                                  f"  {flag} = extractvalue {pair} {tmp}, 1"])
                    guard(flag,1,"overflow")
                elif ins.op in ("/","%"):
                    zero=f"%z{stem}"
                    lines.append(f"  {zero} = icmp eq {lt} {bval}, 0")
                    guard(zero,2,"zero")
                    sign="s" if INT_TYPES[t][1] else "u"
                    if sign=="s":
                        mn=f"%mn{stem}"; minus=f"%m1{stem}"; ov=f"%ov{stem}"
                        lines.extend([f"  {mn} = icmp eq {lt} {a}, {bounds(t)[0]}",
                                      f"  {minus} = icmp eq {lt} {bval}, -1",
                                      f"  {ov} = and i1 {mn}, {minus}"])
                        guard(ov,1,"overflow")
                    op="div" if ins.op=="/" else "rem"
                    lines.append(f"  {out} = {sign}{op} {lt} {a}, {bval}")
                else:
                    at=args[0][1]
                    pred={"==":"eq","!=":"ne","<":"lt","<=":"le",">":"gt",">=":"ge"}[ins.op]
                    if pred not in ("eq","ne"):
                        pred=("s" if INT_TYPES[at][1] else "u")+pred
                    lines.append(f"  {out} = icmp {pred} {llvm_type(at)} {a}, {bval}")
            if isinstance(b.end,Return):
                lines.append(f"  ret {llvm_type(f.result)} {vals[bi,b.end.value][0]}")
            elif isinstance(b.end,Jump):
                lines.append(f"  br label %{edges[bi,0][0]}")
            else:
                cond=vals[bi,b.end.cond][0]
                lines.append(f"  br i1 {cond}, label %{edges[bi,0][0]}, label %{edges[bi,1][0]}")
        for label,target in edges.values():
            lines.extend([f"{label}:",f"  br label %b{target}"])
        lines.append("}")
        functions.append("\n".join(lines))
    wrapper=f"define i32 @silven_entry() {{\nentry:\n  %r = call i32 {fnames['main']}()\n  ret i32 %r\n}}"
    return "\n\n".join(["; Silven experimental scalar LLVM IR", "declare void @silven_trap(i32) noreturn",
                        "\n".join(sorted(intrinsics)),*functions,wrapper])+"\n"
