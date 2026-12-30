"""Draft v0.0.4 layout and whole-object loan oracle; no real allocation."""
# SPDX-License-Identifier: Apache-2.0
from dataclasses import dataclass
from semantics.reference_arithmetic import Value, INT_TYPES


class MemoryRuleError(ValueError):
    """A failed proposed memory-model rule."""


def require(test, code):
    if not test:
        raise MemoryRuleError(code)


@dataclass(frozen=True)
class Profile:
    address_bits: int = 32
    endian: str = "little"

    def __post_init__(self):
        require(type(self.address_bits) is int and self.address_bits in (32, 64)
                and self.endian in ("little", "big"), "E_LAYOUT")

    @property
    def max_object(self):
        return (1 << (self.address_bits - 1)) - 1


@dataclass(frozen=True)
class Layout:
    size: int
    alignment: int

    def __post_init__(self):
        a, s = self.alignment, self.size
        require(type(a) is int and type(s) is int and a > 0 and s > 0
                and a & (a - 1) == 0 and s % a == 0, "E_LAYOUT")


def validate_layout(layout, profile):
    require(isinstance(layout, Layout) and layout.size <= profile.max_object, "E_LAYOUT")


def scalar_layout(typ):
    require(typ == "bool" or typ in INT_TYPES, "E_LAYOUT")
    size = 1 if typ == "bool" else INT_TYPES[typ][0] // 8
    return Layout(size, size)


def align_up(offset, alignment, profile):
    require(type(offset) is int and offset >= 0 and type(alignment) is int
            and alignment > 0 and alignment & (alignment - 1) == 0, "E_LAYOUT")
    result = (offset + alignment - 1) // alignment * alignment
    require(result <= profile.max_object, "E_LAYOUT")
    return result


def array_layout(element, length, profile):
    validate_layout(element, profile)
    require(type(length) is int and 0 < length <= profile.max_object // element.size, "E_LAYOUT")
    return Layout(element.size * length, element.alignment)


def record_layout(fields, profile):
    fields = tuple(fields)
    require(bool(fields), "E_LAYOUT")
    offsets, offset, alignment = [], 0, 1
    for field in fields:
        validate_layout(field, profile)
        offset = align_up(offset, field.alignment, profile)
        offsets.append(offset)
        require(field.size <= profile.max_object - offset, "E_LAYOUT")
        offset += field.size
        alignment = max(alignment, field.alignment)
    return Layout(align_up(offset, alignment, profile), alignment), tuple(offsets)


def array_offset(element, length, index, profile):
    array_layout(element, length, profile)
    require(type(index) is int and 0 <= index < length, "T_BOUNDS")
    return index * element.size


def encode_scalar(value, profile):
    layout = scalar_layout(value.typ)
    return int(value.value).to_bytes(layout.size, profile.endian,
                                     signed=value.typ.startswith("i"))


def decode_scalar(typ, data, profile):
    layout = scalar_layout(typ)
    require(isinstance(data, bytes) and len(data) == layout.size, "E_LAYOUT")
    if typ == "bool":
        require(data[0] in (0, 1), "T_REPR")
        return Value("bool", bool(data[0]))
    return Value(typ, int.from_bytes(data, profile.endian, signed=typ.startswith("i")))


@dataclass(frozen=True, eq=False)
class Owner:
    serial: int


@dataclass(frozen=True, eq=False)
class Loan:
    owner: Owner
    exclusive: bool


@dataclass
class _Object:
    mutable: bool
    loans: set


class BorrowModel:
    """Whole-object state machine, with explicit release standing for scope exit.

    Tokens are identity-based within one model; no physical allocation or
    static lifetime inference. Owners and loans cannot be fabricated by ID.
    """
    def __init__(self):
        self._objects = {}
        self._next = 0

    def create(self, mutable=True):
        require(type(mutable) is bool, "E_MUT")
        owner = Owner(self._next)
        self._next += 1
        self._objects[owner] = _Object(mutable, set())
        return owner

    def _live(self, owner):
        require(isinstance(owner, Owner) and owner in self._objects, "E_LIFETIME")
        return self._objects[owner]

    def borrow(self, owner, exclusive=False):
        obj = self._live(owner)
        require(type(exclusive) is bool, "E_ALIAS")
        if exclusive:
            require(obj.mutable, "E_MUT")
            require(not obj.loans, "E_ALIAS")
        else:
            require(not any(t.exclusive for t in obj.loans), "E_ALIAS")
        loan = Loan(owner, exclusive)
        obj.loans.add(loan)
        return loan

    def owner_access(self, owner, write=False):
        obj = self._live(owner)
        require(type(write) is bool, "E_MUT")
        if write:
            require(obj.mutable, "E_MUT")
            require(not obj.loans, "E_ALIAS")
        else:
            require(not any(t.exclusive for t in obj.loans), "E_ALIAS")

    def loan_access(self, loan, write=False):
        require(isinstance(loan, Loan), "E_LIFETIME")
        obj = self._live(loan.owner)
        require(loan in obj.loans, "E_LIFETIME")
        require(type(write) is bool, "E_MUT")
        if write:
            require(loan.exclusive and obj.mutable, "E_MUT")

    def release(self, loan):
        self.loan_access(loan)
        self._live(loan.owner).loans.remove(loan)

    def end(self, owner):
        obj = self._live(owner)
        require(not obj.loans, "E_ALIAS")
        del self._objects[owner]
