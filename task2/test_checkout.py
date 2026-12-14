"""Automated tests for checkout.py.

Run:
    python -m unittest test_checkout.py -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from checkout import calculate, process

INVALID = "INVALID_INPUT"
HERE = os.path.dirname(os.path.abspath(__file__))


def ok(oid, discount, shipping, total):
    """Build the expected result for a valid order."""
    return {
        "id": oid,
        "automatic_discount": discount,
        "voucher_discount": 0,
        "shipping": shipping,
        "total": total,
    }


def err(oid):
    """Build the expected result for an invalid order."""
    return {"id": oid, "error": INVALID}


class TestValidOrders(unittest.TestCase):
    """Boundary cases for discount, cap and free shipping."""

    CASES = [
        # (input, expected)
        ({"id": "T01", "subtotal": 0, "shipping": 30000},
         ok("T01", 0, 30000, 30000)),
        ({"id": "T02", "subtotal": 460000, "shipping": 30000},
         ok("T02", 0, 30000, 490000)),           # at threshold: no discount
        ({"id": "T03", "subtotal": 460001, "shipping": 30000},
         ok("T03", 50600, 30000, 439401)),       # just above threshold
        ({"id": "T04", "subtotal": 727272, "shipping": 30000},
         ok("T04", 79999, 30000, 677273)),       # just below cap
        ({"id": "T05", "subtotal": 727273, "shipping": 30000},
         ok("T05", 80000, 30000, 677273)),       # reaches cap
        ({"id": "T06", "subtotal": 989999, "shipping": 30000},
         ok("T06", 80000, 30000, 939999)),       # just below free shipping
        ({"id": "T07", "subtotal": 990000, "shipping": 30000},
         ok("T07", 80000, 0, 910000)),           # free shipping
        ({"id": "T08", "subtotal": 1000000000, "shipping": 1000000000},
         ok("T08", 80000, 0, 999920000)),        # upper bound
        ({"id": "T09", "subtotal": 500000, "shipping": 0, "note": "extra"},
         ok("T09", 55000, 0, 445000)),           # extra field ignored
    ]

    def test_valid_cases(self):
        for order, expected in self.CASES:
            with self.subTest(id=order["id"]):
                self.assertEqual(calculate(order), expected)


class TestInvalidOrders(unittest.TestCase):
    """Wrong types, out-of-range values and malformed elements."""

    CASES = [
        {"id": "T10", "subtotal": -1, "shipping": 30000},          # negative
        {"id": "T11", "subtotal": 1000000001, "shipping": 30000},  # above max
        {"id": "T12", "subtotal": True, "shipping": 30000},        # boolean
        {"id": "T13", "subtotal": "100000", "shipping": 30000},    # string
        {"id": "T14", "subtotal": 100000, "shipping": None},       # null
        {"id": "T15", "subtotal": 100000.5, "shipping": 30000},    # decimal
        {"id": "T16", "subtotal": 100000.0, "shipping": 30000},    # float form
        {"id": "T17", "subtotal": 100000},                         # missing field
    ]

    def test_invalid_cases(self):
        for order in self.CASES:
            with self.subTest(id=order["id"]):
                self.assertEqual(calculate(order), err(order["id"]))

    def test_non_string_id(self):
        for bad_id in [123, {"a": 1}, [1, 2], None, True]:
            with self.subTest(id=bad_id):
                self.assertEqual(
                    calculate({"id": bad_id, "subtotal": 100000, "shipping": 0}),
                    err(None),
                )
        self.assertEqual(
            calculate({"subtotal": 100000, "shipping": 0}),
            err(None),
        )

    def test_empty_or_whitespace_id(self):
        for empty_id in ["", "   ", "\t\n"]:
            with self.subTest(id=repr(empty_id)):
                self.assertEqual(
                    calculate({"id": empty_id, "subtotal": 100000, "shipping": 0}),
                    err(empty_id),
                )

    def test_non_object_elements(self):
        for element in [123, "abc", None, [1, 2]]:
            with self.subTest(element=element):
                self.assertEqual(calculate(element), err(None))


class TestProcessArray(unittest.TestCase):
    """Behaviour across the whole array."""

    def test_duplicate_ids_all_invalid(self):
        results = process([
            {"id": "A", "subtotal": 100000, "shipping": 0},
            {"id": "A", "subtotal": 500000, "shipping": 0},
        ])
        self.assertEqual(results, [err("A"), err("A")])

    def test_duplicate_id_with_invalid_first(self):
        results = process([
            {"id": "B", "subtotal": True, "shipping": 0},
            {"id": "B", "subtotal": 100000, "shipping": 0},
        ])
        self.assertEqual(results, [err("B"), err("B")])

    def test_invalid_order_does_not_stop_array(self):
        results = process([
            {"id": "X1", "subtotal": 100000, "shipping": 0},
            {"id": "X2", "subtotal": "bad", "shipping": 0},
            {"id": "X3", "subtotal": 200000, "shipping": 0},
        ])
        self.assertEqual(len(results), 3)
        self.assertEqual([r["id"] for r in results], ["X1", "X2", "X3"])
        self.assertEqual(results[1], err("X2"))
        self.assertEqual(results[2]["total"], 200000)

    def test_empty_array(self):
        self.assertEqual(process([]), [])


class TestCommandLine(unittest.TestCase):
    """End-to-end: run checkout.py as a real program."""

    def run_program(self, args=None, stdin=None):
        return subprocess.run(
            [sys.executable, os.path.join(HERE, "checkout.py")] + (args or []),
            input=stdin, capture_output=True, text=True,
        )

    def test_sample_file(self):
        proc = self.run_program([os.path.join(HERE, "sample_v1.json")])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout), [
            ok("S1", 0, 30000, 30000),
            ok("S2", 0, 30000, 30001),
            ok("S3", 0, 30000, 489999),
        ])

    def test_read_from_stdin(self):
        data = json.dumps([{"id": "Z", "subtotal": 990000, "shipping": 30000}])
        proc = self.run_program(stdin=data)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout), [ok("Z", 80000, 0, 910000)])

    def test_input_not_array(self):
        proc = self.run_program(stdin='{"id": "Z"}')
        self.assertEqual(proc.returncode, 1)

    def test_broken_json(self):
        proc = self.run_program(stdin="[{bad json")
        self.assertEqual(proc.returncode, 1)

    def test_non_utf8_input_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(b"\xff\xfe\xfd")
            tmp_path = tmp.name
        try:
            proc = self.run_program([tmp_path])
            self.assertEqual(proc.returncode, 1)
            self.assertTrue(proc.stderr)
        finally:
            os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
