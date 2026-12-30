# Memory model and safety design (proposal 0.0.4)
 
**Status:** Week 3 design draft. All choices below are candidates for review, not implemented language guarantees. The existing scalar grammar is unchanged. The prototype is a mathematical layout and access-checking oracle, not a production allocator, borrow checker, ABI, or hardware driver.

## 1. Design objective

Silven should offer C-level access without requiring garbage collection or permitting silent out-of-bounds access in its safe subset. Keep value semantics separate from representation, distinguish ordinary memory from device memory, and make the cost of checks and allocations predictable. Optimizers may remove checks only when their success is proved, not by changing safety semantics in release builds.

## 2. Representation and layout

Candidate native layout profiles for the reference model are S32 and S64: byte-addressed, 8-bit bytes, 32- and 64-bit address arithmetic respectively. Both exemplify little-endian targets; the reference encoding model also permits a big-endian profile. These profiles are **not** claims about any platform C ABI. No serialized format should depend on host layout.

| Scalar | Size (bytes) | Candidate native alignment |
| --- | ---: | ---: |
| bool | 1 | 1 |
| i8/u8 | 1 | 1 |
| i16/u16 | 2 | 2 |
| i32/u32 | 4 | 4 |
| i64/u64 | 8 | 8 |

Signed stored integers use two's complement; bool has canonical bytes 0 and 1. A checked decode rejects any other Boolean byte. Endianness defines byte ordering, not arithmetic. Explicit conversions are needed when exchanging bytes across endian boundaries.

Arrays of a complete element type have a constant positive length N, contiguous elements in index order, alignment of the element and stride equal to its padded size. Total size is N times stride. A future slice may describe an empty view but zero-length owning arrays are deliberately deferred.

Candidate native records preserve declaration order, align each field to its own alignment, and round the final size up to the maximum field alignment. Padding is not a value and must not be read as a typed value or assumed initialized. Empty records, packed layouts, bit fields, unions and zero-sized types are deferred. Explicit C-layout and wire-format representations must be specified separately; matching size alone does not establish interoperability.

All alignments are positive powers of two. Candidate maximum single-object size is 2^(address_bits-1)-1 bytes, a conservative bound for signed pointer differences, not an allocation promise. Layout arithmetic must reject overflow/oversized objects, including alignment padding and array multiplication, before allocation. The underlying allocator and address space may impose lower limits.

Example native layout: record [u8, u32, u16] has field offsets [0,4,8], size 12 bytes, alignment 4 bytes. A length-3 array of this record occupies 36 bytes, each element beginning at offset 0, 12 or 24.

## 3. Storage and lifetimes

| Storage | Proposed lifetime | Ownership and allocation |
| --- | --- | --- |
| Automatic local | Entry into initialized binding to block exit | compiler-managed; stack or registers as appropriate |
| Static | program lifetime | immutable initially; mutable statics require a separate synchronization design |
| Heap | explicit object construction to destruction | explicit allocator/owner, no implicit allocation |
| Scratchpad/device buffer | target/platform contract, or programmer-managed region | explicit placement and transfer; unsupported targets diagnose |

Initialization must complete before safe reads. Destruction invalidates all derived access rights; no safe API may outlive its allocation. Copying small scalar values is distinct from copying references. Moving an owned non-copy resource should invalidate its source, but move/drop syntax, destruction order and error unwinding are open. Stack exhaustion and allocator failure handling also need specification; the model does not implement them.

## 4. Candidate ownership and aliasing rules

| Approach | Strength | Cost/risk |
| --- | --- | --- |
| Lexical ownership plus shared/exclusive borrowing | predictable, no runtime reference counting; conservative static reasoning | restrictive with long-lived views and complex graphs |
| Nonlexical/flow-sensitive borrowing | better ergonomics, same intended safety | significantly more complex frontend and diagnostics |
| Region/arena capabilities | useful for embedded/DMA buffers and bulk lifetimes | escape prevention and aliasing within a region still required |
| Runtime reference/borrow checking or GC | simpler dynamic graph usage | hidden overhead or runtime dependencies; unsuitable as mandatory policy |

**Recommended first prototype:** lexical scopes, whole-object loans, explicit ownership, checked views and a small trusted unsafe boundary. This is a reversible candidate, not a decision to adopt a complete Rust-like ownership system. Regions and flow-sensitive loans can be investigated after the core compiler.

A shared loan permits reading; multiple shared loans may coexist. An exclusive loan permits reading/writing and requires a mutable object and absence of all other loans. While exclusive loan is active, owner access is prohibited; while shared loans are active, owner reads are allowed but owner writes, move and destruction are prohibited. Loans expire at lexical scope exit (explicit release in the oracle). A loan may not outlive its owner; dangling, escaped, or released reference use is rejected. Mutable references are non-copyable in the proposed static model. For now, borrow splitting, subobjects, reborrows, interior mutability, dynamic alias analysis, cross-thread sharing and reference-valued heap objects remain open. No claim is made that a static checker has been implemented.

## 5. Bounded arrays and views

Proposed safe array indexing requires an integer index, 0 <= index < length; a failed dynamic check traps before any memory access. Negative indices never wrap. An implementation may reject a statically impossible index as an early diagnostic only if the source semantics for that case are finalized; the oracle models runtime traps.

The address is base + index * stride using validated layout and provenance. A valid offset is not by itself a valid pointer: the object's storage must still be live, initialized and accessible under the active loan, and the actual base address must satisfy alignment and address-space rules. No unchecked slicing, implicit pointer decay, or C-style one-past dereference. A proposed slice carries a base/reference plus length governed by owner lifetime; fat-pointer representation, zero-length views and slice arithmetic are deferred. SIMD/custom sub-byte storage is also deferred; do not infer packing from mathematical integer width.

## 6. Raw pointers and unsafe boundaries

A future raw-pointer type is explicitly separate from safe references. Raw pointer conversion/dereference, arbitrary physical addresses, pointer arithmetic outside a verified object, FFI calls without a verified safe contract and reinterpretation of storage as another type require an explicit unsafe API or block. Unsafe is not permission to violate safe invariants after returning. An unsafe abstraction must document preconditions: provenance, nullability, bounds, alignment, initialization, type representation, lifetime, aliasing and platform permissions. The exact syntax, pointer representation, provenance model, integer round trips and behavior on contract violation remain open. A safe wrapper must not allow raw pointers to bypass its lifetime or alias guarantees.

No raw-pointer type or unsafe syntax is added to the active grammar in this increment.

## 7. MMIO, DMA and concurrency

MMIO is a separate effectful operation, not an ordinary dereference. Device access needs an explicitly authorized region and operation width/alignment supported by the platform; register side effects, access permissions, ordering and barriers must follow the device specification. Volatile means the compiler must preserve the required observable accesses; it is not atomicity, synchronization, or a replacement for platform fences. An MMIO access must not be speculatively executed, combined or removed contrary to its specified effects. No generic software fallback may mimic a physical register.

DMA buffers and accelerators need explicit borrower/owner transitions: CPU ownership -> device ownership -> completion and platform synchronization -> CPU ownership. CPU access while a device has exclusive ownership is forbidden in the candidate safe interface. Cache coherence, cache maintenance, interrupt synchronization, memory ordering, atomics, asynchronous lifetime extension and access-control configuration are target-dependent design work. Neither this model nor its tests validate any peripheral or concurrent execution.

## 8. Diagnostics and testable boundaries

| Proposed category | Meaning |
| --- | --- |
| E_LAYOUT | invalid or oversized layout |
| T_BOUNDS | index outside array extent |
| T_REPR | noncanonical Boolean byte on checked decode |
| E_MUT | write/exclusive loan of immutable object |
| E_ALIAS | conflicting loan/access or destruction |
| E_LIFETIME | access through unknown, ended or released object/loan |

The language's static/runtime assignment for alias and lifetime failures remains subject to frontend design. The reference model reports them dynamically for experimentation, not as evidence of compile-time checking.

See [reference memory oracle](../semantics/reference_memory.py) and [tests](../tests/test_reference_memory.py). They cover layout, integer/Boolean byte representations, bounds, and whole-object lease transitions. They do not parse memory syntax, allocate actual storage, produce machine addresses, verify compiler-generated code, or implement a production borrow checker.

## 9. Required decisions before systems-core implementation

- Verify target-specific ABI sizes, alignments, and calling conventions; pin target profiles separately.
- Choose ownership/drop/allocator syntax, move semantics, and lifetime inference after implementation experiments.
- Specify slice/reference representations, provenance, zero-sized and packed types, casts and initialization tracking.
- Define trap strategy for bare metal, C FFI contracts, device memory effects, DMA, atomics and concurrency.
- Add source-level positive/negative conformance tests once the grammar and frontend can express memory operations.

For Week 4, keep compiler design centered on the already specified scalar subset; reserve explicit IR types, checked arithmetic and future memory/effect hooks without prematurely implementing systems features.
