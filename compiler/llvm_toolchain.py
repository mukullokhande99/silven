"""LLVM 19 C-API spike: parse, verify, optimize and emit a hosted x86-64 object."""
# SPDX-License-Identifier: Apache-2.0
import ctypes as C
import ctypes.util
import os
import platform

class LLVMError(RuntimeError):
    pass

def load_llvm():
    """Locate and validate the selected LLVM shared library (no initialization)."""
    library=os.environ.get("SILVEN_LLVM_LIB") or ctypes.util.find_library("LLVM-19") or ctypes.util.find_library("LLVM")
    if not library:
        raise LLVMError("LLVM 19 shared library not found; set SILVEN_LLVM_LIB")
    try:
        lib=C.CDLL(library)
        version=lib.LLVMGetVersion
        version.restype=None
        version.argtypes=[C.POINTER(C.c_uint)]*3
        major,minor,patch=C.c_uint(),C.c_uint(),C.c_uint()
        version(C.byref(major),C.byref(minor),C.byref(patch))
    except (OSError, AttributeError) as e:
        raise LLVMError(str(e)) from e
    if major.value!=19:
        raise LLVMError(f"LLVM 19 required for this spike; found {major.value}")
    return lib,f"{major.value}.{minor.value}.{patch.value}"

def emit_object(ir, output, opt=0, *, assembly=False):
    if platform.machine() not in ("x86_64","AMD64") or platform.system() != "Linux":
        raise LLVMError("this prototype supports hosted Linux x86-64 only")
    if opt not in (0,1,2,3):
        raise LLVMError("supported optimization levels: 0, 1, 2, 3")
    lib,version=load_llvm()
    P=C.c_void_p; S=C.c_char_p; I=C.c_int; U=C.c_uint; PP=C.POINTER(P)
    def bind(name,result,*args):
        try: fn=getattr(lib,name)
        except AttributeError as e: raise LLVMError(f"missing LLVM C API {name}") from e
        fn.restype=result; fn.argtypes=list(args)
        return fn
    for suffix in ("TargetInfo","Target","TargetMC","AsmPrinter"):
        bind("LLVMInitializeX86"+suffix,None)()
    dispose_message=bind("LLVMDisposeMessage",None,P)
    def consume(p):
        if not p: return ""
        try: return C.string_at(p).decode("utf-8","replace")
        finally: dispose_message(p)
    def check(status,msg,where):
        detail=consume(msg.value)
        if status: raise LLVMError(f"{where}: {detail}")
    context=bind("LLVMContextCreate",P)()
    dispose_context=bind("LLVMContextDispose",None,P)
    module=P(); machine=None; layout=None; tripleptr=None
    dispose_module=bind("LLVMDisposeModule",None,P)
    dispose_machine=bind("LLVMDisposeTargetMachine",None,P)
    dispose_layout=bind("LLVMDisposeTargetData",None,P)
    try:
        raw=ir.encode()
        buffer=bind("LLVMCreateMemoryBufferWithMemoryRangeCopy",P,S,C.c_size_t,S)(raw,len(raw),b"silven")
        msg=P()
        check(bind("LLVMParseIRInContext",I,P,P,PP,PP)(context,buffer,C.byref(module),C.byref(msg)),msg,"parse")
        verify=bind("LLVMVerifyModule",I,P,I,PP)
        msg=P();check(verify(module,2,C.byref(msg)),msg,"verify")
        tripleptr=bind("LLVMGetDefaultTargetTriple",P)()
        triple=C.string_at(tripleptr)
        target=P();msg=P()
        check(bind("LLVMGetTargetFromTriple",I,S,PP,PP)(triple,C.byref(target),C.byref(msg)),msg,"target")
        # PIC object, default code model; generic CPU avoids host-specific ISA.
        machine=bind("LLVMCreateTargetMachine",P,P,S,S,S,I,I,I)(target,triple,b"generic",b"",opt,2,0)
        if not machine: raise LLVMError("cannot create target machine")
        bind("LLVMSetTarget",None,P,S)(module,triple)
        layout=bind("LLVMCreateTargetDataLayout",P,P)(machine)
        layoutstr=bind("LLVMCopyStringRepOfTargetData",P,P)(layout)
        try: bind("LLVMSetDataLayout",None,P,S)(module,C.string_at(layoutstr))
        finally: dispose_message(layoutstr)
        if opt:
            opts=bind("LLVMCreatePassBuilderOptions",P)()
            try:
                error=bind("LLVMRunPasses",P,P,S,P,P)(module,f"default<O{opt}>".encode(),machine,opts)
                if error:
                    p=bind("LLVMGetErrorMessage",P,P)(error)
                    try: raise LLVMError(C.string_at(p).decode("utf-8","replace"))
                    finally: bind("LLVMDisposeErrorMessage",None,P)(p)
            finally: bind("LLVMDisposePassBuilderOptions",None,P)(opts)
            msg=P();check(verify(module,2,C.byref(msg)),msg,"post-opt verify")
        msg=P()
        check(bind("LLVMTargetMachineEmitToFile",I,P,P,S,I,PP)(machine,module,os.fsencode(output),0 if assembly else 1,C.byref(msg)),msg,"target emission")
        return version
    finally:
        if layout: dispose_layout(layout)
        if machine: dispose_machine(machine)
        if tripleptr: dispose_message(tripleptr)
        if module: dispose_module(module)
        dispose_context(context)
