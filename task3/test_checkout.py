"""Automated tests for checkout.py v2 (task3).

Covers:
  1. New v2 behaviour: discount based on eligible, shipping/total on subtotal.
  2. Validation of the new `eligible` field.
  3. Regression: when eligible == subtotal, v2 must behave exactly like v1.
  4. Rules carried over from v1 (duplicates, array handling, CLI).

Folder layout:
    D:\\A03\\task2\\checkout.py      <- v1
    D:\\A03\\task3\\checkout.py      <- v2 (this test's target)

Run (inside task3):
    python -m unittest test_checkout.py -v
"""
import importlib.util
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

import checkout as v2

INVALID = "INVALID_INPUT"
HERE = os.path.dirname(os.path.abspath(__file__))
V1_DIR = os.path.join(HERE, "..", "task2")
V1_PATH = os.path.join(V1_DIR, "checkout.py")


def load_v1():
    """Load v1 from task2 by file path (both files are named checkout.py)."""
    if not os.path.exists(V1_PATH):
        return None
    spec = importlib.util.spec_from_file_location("checkout_v1", V1_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v1 = load_v1()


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


def order(oid, subtotal, shipping, eligible):
    """Build a v2 input order."""
    return {"id": oid, "subtotal": subtotal, "shipping": shipping,
            "eligible": eligible}


# ----------------------------------------------------------------------
# 1. New v2 behaviour
# ----------------------------------------------------------------------
class TestEligibleLogic(unittest.TestCase):
    """Discount uses eligible; free shipping and total use subtotal."""

    CASES = [
        # Subtotal above threshold but eligible is not -> no discount
        (order("E01", 600000, 30000, 400000), ok("E01", 0, 30000, 630000)),
        # Eligible exactly at threshold -> no discount
        (order("E02", 600000, 30000, 460000), ok("E02", 0, 30000, 630000)),
        # Eligible just above threshold -> 11% of eligible
        (order("E03", 600000, 30000, 460001), ok("E03", 50600, 30000, 579400)),
        # Eligible just below cap
        (order("E04", 800000, 30000, 727272), ok("E04", 79999, 30000, 750001)),
        # Eligible reaches cap
        (order("E05", 800000, 30000, 727273), ok("E05", 80000, 30000, 750000)),
        # Free shipping by subtotal even with zero eligible
        (order("E06", 990000, 30000, 0), ok("E06", 0, 0, 990000)),
        # Cap + free shipping, eligible much smaller than subtotal
        (order("E07", 2000000, 30000, 727273), ok("E07", 80000, 0, 1920000)),
        # Eligible below free-shipping threshold does not affect shipping
        (order("E08", 1500000, 30000, 500000), ok("E08", 55000, 0, 1445000)),
        # Zero everything
        (order("E09", 0, 30000, 0), ok("E09", 0, 30000, 30000)),
        # Upper bound
        (order("E10", 1000000000, 1000000000, 1000000000),
         ok("E10", 80000, 0, 999920000)),
    ]

    def test_eligible_cases(self):
        for inp, expected in self.CASES:
            with self.subTest(id=inp["id"]):
                self.assertEqual(v2.calculate(inp), expected)

    def test_extra_field_ignored(self):
        inp = order("E11", 700000, 0, 500000)
        inp["note"] = "extra"
        self.assertEqual(v2.calculate(inp), ok("E11", 55000, 0, 645000))

    def test_discount_never_exceeds_eligible_and_total_non_negative(self):
        rng = random.Random(1)
        for _ in range(2000):
            subtotal = rng.randint(0, 3_000_000)
            eligible = rng.randint(0, subtotal)
            r = v2.calculate(order("R", subtotal, 30000, eligible))
            self.assertLessEqual(r["automatic_discount"], eligible)
            self.assertGreaterEqual(r["total"], 0)


# ----------------------------------------------------------------------
# 2. Validation of eligible
# ----------------------------------------------------------------------
class TestEligibleValidation(unittest.TestCase):

    def test_eligible_equal_subtotal_is_valid(self):
        r = v2.calculate(order("V1", 500000, 30000, 500000))
        self.assertNotIn("error", r)

    def test_invalid_eligible(self):
        cases = [
            order("V2", 500000, 30000, 500001),     # eligible > subtotal
            order("V3", 0, 30000, 1),               # eligible > subtotal (0)
            order("V4", 500000, 30000, -1),         # negative
            order("V5", 500000, 30000, True),       # boolean
            order("V6", 500000, 30000, "100000"),   # string
            order("V7", 500000, 30000, None),       # null
            order("V8", 500000, 30000, 100000.5),   # decimal
            order("V9", 500000, 30000, 100000.0),   # float form
        ]
        for inp in cases:
            with self.subTest(id=inp["id"]):
                self.assertEqual(v2.calculate(inp), err(inp["id"]))

    def test_missing_eligible(self):
        inp = {"id": "V10", "subtotal": 500000, "shipping": 30000}
        self.assertEqual(v2.calculate(inp), err("V10"))

    def test_invalid_subtotal_or_shipping_with_valid_eligible(self):
        cases = [
            order("V11", True, 30000, 0),
            order("V12", "500000", 30000, 0),
            order("V13", 1000000001, 30000, 0),
            order("V14", 500000, None, 0),          # invalid shipping
        ]
        for inp in cases:
            with self.subTest(id=inp["id"]):
                self.assertEqual(v2.calculate(inp), err(inp["id"]))

    def test_non_string_or_missing_id(self):
        for bad_id in [123, {"a": 1}, [1, 2], None, True]:
            with self.subTest(id=bad_id):
                self.assertEqual(
                    v2.calculate(order(bad_id, 100000, 0, 0)),
                    err(None),
                )
        self.assertEqual(
            v2.calculate({"subtotal": 100000, "shipping": 0, "eligible": 0}),
            err(None),
        )

    def test_empty_or_whitespace_id(self):
        for empty_id in ["", "   ", "\t\n"]:
            with self.subTest(id=repr(empty_id)):
                self.assertEqual(
                    v2.calculate(order(empty_id, 100000, 0, 0)),
                    err(empty_id),
                )


# ----------------------------------------------------------------------
# 3. Regression: eligible == subtotal must match v1 exactly
# ----------------------------------------------------------------------
def with_eligible(o):
    """Copy a v1 order and set eligible = subtotal."""
    return {**o, "eligible": o["subtotal"]}


class TestRegressionExpectedValues(unittest.TestCase):
    """Run the v1 expected results (T01-T09) through v2. Needs no v1 code."""

    V1_CASES = [
        ({"id": "T01", "subtotal": 0, "shipping": 30000},
         ok("T01", 0, 30000, 30000)),
        ({"id": "T02", "subtotal": 460000, "shipping": 30000},
         ok("T02", 0, 30000, 490000)),
        ({"id": "T03", "subtotal": 460001, "shipping": 30000},
         ok("T03", 50600, 30000, 439401)),
        ({"id": "T04", "subtotal": 727272, "shipping": 30000},
         ok("T04", 79999, 30000, 677273)),
        ({"id": "T05", "subtotal": 727273, "shipping": 30000},
         ok("T05", 80000, 30000, 677273)),
        ({"id": "T06", "subtotal": 989999, "shipping": 30000},
         ok("T06", 80000, 30000, 939999)),
        ({"id": "T07", "subtotal": 990000, "shipping": 30000},
         ok("T07", 80000, 0, 910000)),
        ({"id": "T08", "subtotal": 1000000000, "shipping": 1000000000},
         ok("T08", 80000, 0, 999920000)),
        ({"id": "T09", "subtotal": 500000, "shipping": 0, "note": "extra"},
         ok("T09", 55000, 0, 445000)),
    ]

    def test_v1_expected_results_still_hold(self):
        for inp, expected in self.V1_CASES:
            with self.subTest(id=inp["id"]):
                self.assertEqual(v2.calculate(with_eligible(inp)), expected)


@unittest.skipIf(v1 is None, f"v1 not found at {V1_PATH}")
class TestRegressionAgainstV1Code(unittest.TestCase):
    """Compare v2 directly with the real v1 code from task2."""

    def test_boundaries_match_v1(self):
        boundaries = [0, 1, 459999, 460000, 460001, 727272, 727273,
                      989999, 990000, 999999, 1000000000]
        for subtotal in boundaries:
            for shipping in [0, 30000, 1000000000]:
                inp = {"id": "B", "subtotal": subtotal, "shipping": shipping}
                with self.subTest(subtotal=subtotal, shipping=shipping):
                    self.assertEqual(v2.calculate(with_eligible(inp)),
                                     v1.calculate(inp))

    def test_random_inputs_match_v1(self):
        rng = random.Random(42)
        for _ in range(5000):
            # Mix values around the thresholds and the full range.
            upper = rng.choice([1_500_000, 1_000_000_000])
            inp = {"id": "R",
                   "subtotal": rng.randint(0, upper),
                   "shipping": rng.randint(0, 100_000)}
            self.assertEqual(v2.calculate(with_eligible(inp)),
                             v1.calculate(inp),
                             msg=f"Mismatch for input {inp}")

    def test_invalid_inputs_match_v1(self):
        bad_values = [-1, 1000000001, True, "100", None, 100.5]
        for bad in bad_values:
            inp = {"id": "X", "subtotal": bad, "shipping": 30000}
            with self.subTest(subtotal=bad):
                # eligible = 0 so only subtotal causes the error
                self.assertEqual(v2.calculate({**inp, "eligible": 0}),
                                 v1.calculate(inp))

    def test_process_array_matches_v1(self):
        orders = [
            {"id": "A", "subtotal": 100000, "shipping": 0},
            {"id": "A", "subtotal": 500000, "shipping": 0},       # duplicate
            {"id": "B", "subtotal": True, "shipping": 0},          # invalid
            {"id": "C", "subtotal": 990000, "shipping": 30000},
            {"id": "D", "subtotal": 727273, "shipping": 30000},
        ]
        self.assertEqual(
            v2.process([with_eligible(o) if type(o["subtotal"]) is int
                        else {**o, "eligible": 0} for o in orders]),
            v1.process(orders),
        )


# ----------------------------------------------------------------------
# 4. Rules carried over from v1 (array handling)
# ----------------------------------------------------------------------
class TestProcessArray(unittest.TestCase):

    def test_duplicate_ids_all_invalid(self):
        results = v2.process([
            order("A", 100000, 0, 0),
            order("A", 500000, 0, 500000),
        ])
        self.assertEqual(results, [err("A"), err("A")])

    def test_duplicate_id_with_invalid_first(self):
        results = v2.process([
            order("B", 100000, 0, 200000),      # invalid: eligible > subtotal
            order("B", 100000, 0, 100000),
        ])
        self.assertEqual(results, [err("B"), err("B")])

    def test_invalid_order_does_not_stop_array(self):
        results = v2.process([
            order("X1", 600000, 0, 460001),
            order("X2", 600000, 0, 700000),     # invalid
            {"id": "X3", "subtotal": 100000, "shipping": 0},   # missing eligible
            order("X4", 200000, 0, 0),
        ])
        self.assertEqual([r["id"] for r in results], ["X1", "X2", "X3", "X4"])
        self.assertEqual(results[0], ok("X1", 50600, 0, 549400))
        self.assertEqual(results[1], err("X2"))
        self.assertEqual(results[2], err("X3"))
        self.assertEqual(results[3], ok("X4", 0, 0, 200000))

    def test_non_object_elements(self):
        for element in [123, "abc", None, [1, 2]]:
            with self.subTest(element=element):
                self.assertEqual(v2.calculate(element), err(None))

    def test_empty_array(self):
        self.assertEqual(v2.process([]), [])


# ----------------------------------------------------------------------
# 5. Command line (end-to-end)
# ----------------------------------------------------------------------
class TestCommandLine(unittest.TestCase):

    def run_program(self, args=None, stdin=None):
        return subprocess.run(
            [sys.executable, os.path.join(HERE, "checkout.py")] + (args or []),
            input=stdin, capture_output=True, text=True,
        )

    def test_sample_v2_file(self):
        proc = self.run_program([os.path.join(HERE, "sample_v2.json")])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout), [
            ok("S1", 0, 30000, 30000),
            ok("S2", 0, 30000, 30001),
            ok("S3", 0, 30000, 489999),
        ])

    @unittest.skipUnless(os.path.exists(os.path.join(V1_DIR, "sample_v1.json")),
                         "sample_v1.json not found in task2")
    def test_sample_v1_rejected_because_eligible_missing(self):
        proc = self.run_program([os.path.join(V1_DIR, "sample_v1.json")])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout),
                         [err("S1"), err("S2"), err("S3")])

    def test_read_from_stdin(self):
        data = json.dumps([order("Z", 990000, 30000, 990000)])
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
