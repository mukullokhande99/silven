# SPDX-License-Identifier: Apache-2.0
import itertools
import unittest
from semantics.reference_arithmetic import Value, INT_TYPES, bounds
from semantics.reference_memory import (
    Profile, Layout, MemoryRuleError, scalar_layout, align_up, array_layout,
    record_layout, array_offset, encode_scalar, decode_scalar, BorrowModel, Owner, Loan,
)


class LayoutTests(unittest.TestCase):
    def test_scalar_and_known_records(self):
        for typ in ("bool", *INT_TYPES):
            n = 1 if typ == "bool" else INT_TYPES[typ][0] // 8
            self.assertEqual(scalar_layout(typ), Layout(n, n))
        for p in (Profile(32), Profile(64)):
            layout, offsets = record_layout([Layout(1, 1), Layout(4, 4), Layout(2, 2)], p)
            self.assertEqual((layout, offsets), (Layout(12, 4), (0, 4, 8)))
            self.assertEqual(array_layout(layout, 3, p), Layout(36, 4))
            self.assertEqual(array_offset(layout, 3, 2, p), 24)

    def test_record_layout_permutations(self):
        candidates = [Layout(x, x) for x in (1, 2, 4, 8)] + [Layout(12, 4)]
        for p in (Profile(32), Profile(64)):
            for n in (1, 2, 3, 4):
                for fields in itertools.product(candidates, repeat=n):
                    layout, offsets = record_layout(fields, p)
                    cursor = 0
                    for field, off in zip(fields, offsets):
                        while cursor % field.alignment:
                            cursor += 1
                        self.assertEqual(off, cursor)
                        cursor += field.size
                    a = max(f.alignment for f in fields)
                    while cursor % a:
                        cursor += 1
                    self.assertEqual(layout, Layout(cursor, a))

    def test_all_small_indices(self):
        for stride in (1, 2, 4, 8, 12):
            e = Layout(stride, 4 if stride == 12 else stride)
            p = Profile()
            for n in range(1, 257):
                for i in range(-1, n + 1):
                    if 0 <= i < n:
                        self.assertEqual(array_offset(e, n, i, p), i * stride)
                    else:
                        with self.assertRaisesRegex(MemoryRuleError, "T_BOUNDS"):
                            array_offset(e, n, i, p)

    def test_invalid_and_overflow(self):
        for size, alignment in [(0,1), (3,2), (3,3), (-1,1), (True,1), (1,0)]:
            with self.assertRaisesRegex(MemoryRuleError, "E_LAYOUT"):
                Layout(size, alignment)
        for bits in (32, 64):
            p = Profile(bits)
            m = p.max_object
            self.assertEqual(array_layout(Layout(1,1), m, p).size, m)
            for n in (0, -1, True, m+1):
                with self.assertRaisesRegex(MemoryRuleError, "E_LAYOUT"):
                    array_layout(Layout(1,1), n, p)
            with self.assertRaisesRegex(MemoryRuleError, "E_LAYOUT"):
                array_layout(Layout(8,8), m//8+1, p)
            with self.assertRaisesRegex(MemoryRuleError, "E_LAYOUT"):
                align_up(m, 8, p)
            with self.assertRaisesRegex(MemoryRuleError, "E_LAYOUT"):
                record_layout([Layout(m,1), Layout(1,1)], p)
            with self.assertRaisesRegex(MemoryRuleError, "E_LAYOUT"):
                record_layout([], p)
        with self.assertRaisesRegex(MemoryRuleError, "T_BOUNDS"):
            array_offset(Layout(1,1), 1, True, Profile())

    def test_scalar_byte_encoding(self):
        for endian in ("little", "big"):
            p = Profile(32, endian)
            self.assertEqual(encode_scalar(Value("u32", 0x12345678), p),
                             b"\x78\x56\x34\x12" if endian == "little" else b"\x12\x34\x56\x78")
            for typ in INT_TYPES:
                lo, hi = bounds(typ)
                for x in {lo, hi, 0, 1, max(lo, -1)}:
                    v = Value(typ, x)
                    self.assertEqual(decode_scalar(typ, encode_scalar(v, p), p), v)
            for typ in ("i8", "u8"):
                lo, hi = bounds(typ)
                for x in range(lo, hi + 1):
                    v = Value(typ, x)
                    self.assertEqual(encode_scalar(v, p), bytes([x % 256]))
                    self.assertEqual(decode_scalar(typ, bytes([x % 256]), p), v)
            for raw in range(256):
                if raw in (0,1):
                    v = Value("bool", bool(raw))
                    self.assertEqual(decode_scalar("bool", bytes([raw]), p), v)
                    self.assertEqual(encode_scalar(v, p), bytes([raw]))
                else:
                    with self.assertRaisesRegex(MemoryRuleError, "T_REPR"):
                        decode_scalar("bool", bytes([raw]), p)


class BorrowTests(unittest.TestCase):
    def test_shared_exclusive_and_release(self):
        m = BorrowModel()
        o = m.create()
        a, b = m.borrow(o), m.borrow(o)
        m.owner_access(o)
        m.loan_access(a)
        m.loan_access(b)
        for action in (lambda: m.owner_access(o, True), lambda: m.borrow(o, True), lambda: m.end(o)):
            with self.assertRaisesRegex(MemoryRuleError, "E_ALIAS"):
                action()
        with self.assertRaisesRegex(MemoryRuleError, "E_MUT"):
            m.loan_access(a, True)
        m.release(a)
        with self.assertRaisesRegex(MemoryRuleError, "E_ALIAS"):
            m.borrow(o, True)
        m.release(b)
        x = m.borrow(o, True)
        m.loan_access(x, True)
        for action in (lambda: m.borrow(o), lambda: m.borrow(o, True), lambda: m.owner_access(o),
                       lambda: m.owner_access(o, True), lambda: m.end(o)):
            with self.assertRaisesRegex(MemoryRuleError, "E_ALIAS"):
                action()
        m.release(x)
        m.owner_access(o, True)
        m.end(o)

    def test_immutable_dangling_and_foreign_tokens(self):
        m = BorrowModel()
        o = m.create(False)
        with self.assertRaisesRegex(MemoryRuleError, "E_MUT"):
            m.borrow(o, True)
        with self.assertRaisesRegex(MemoryRuleError, "E_MUT"):
            m.owner_access(o, True)
        x = m.borrow(o)
        with self.assertRaisesRegex(MemoryRuleError, "E_LIFETIME"):
            m.loan_access(Loan(o, False))
        with self.assertRaisesRegex(MemoryRuleError, "E_LIFETIME"):
            m.owner_access(Owner(o.serial))
        with self.assertRaisesRegex(MemoryRuleError, "E_LIFETIME"):
            BorrowModel().owner_access(o)
        m.release(x)
        for action in (lambda: m.loan_access(x), lambda: m.release(x)):
            with self.assertRaisesRegex(MemoryRuleError, "E_LIFETIME"):
                action()
        m.end(o)
        for action in (lambda: m.owner_access(o), lambda: m.borrow(o), lambda: m.end(o),
                       lambda: m.loan_access(x)):
            with self.assertRaisesRegex(MemoryRuleError, "E_LIFETIME"):
                action()
        fresh = m.create()
        m.owner_access(fresh)
        with self.assertRaisesRegex(MemoryRuleError, "E_LIFETIME"):
            m.owner_access(o)


if __name__ == "__main__":
    unittest.main()
