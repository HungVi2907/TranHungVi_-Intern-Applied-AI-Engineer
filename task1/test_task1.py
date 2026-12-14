"""Automated tests for task1.py.

Run:
    python -m unittest test_task1 -v
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TASK1_DIR = Path(__file__).resolve().parent
REPO_ROOT = TASK1_DIR.parent
if str(TASK1_DIR) not in sys.path:
    sys.path.insert(0, str(TASK1_DIR))

from task1 import process_orders, reconcile  # noqa: E402


class TestTask1Orders(unittest.TestCase):
    """Verify business rules, reconciliation, and CLI behavior."""

    def test_summary_and_reconciliation_on_orders_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            clean_df, excluded_df, summary = process_orders(
                REPO_ROOT / "orders.csv",
                out_dir,
            )
            reconcile(REPO_ROOT / "orders.csv", clean_df, excluded_df, summary)

            self.assertEqual(summary["valid_orders"], 20)
            self.assertEqual(len(excluded_df), 30)
            self.assertEqual(summary["revenue_vnd"], 10_018_900)

            top_customer = max(
                summary["revenue_by_customer"].items(),
                key=lambda item: item[1],
            )
            self.assertEqual(top_customer, ("C02", 2_480_000))

    def test_exclusion_priority_o012(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, excluded_df, _ = process_orders(
                REPO_ROOT / "orders.csv",
                Path(tmp),
            )
            o012_rows = excluded_df[excluded_df["order_id"] == "O012"]
            by_row = dict(zip(o012_rows["row"], o012_rows["reason"]))
            self.assertEqual(by_row[13], "MISSING_AMOUNT")
            self.assertEqual(by_row[15], "DUPLICATE")

    def test_zero_amount_o030_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean_df, _, _ = process_orders(
                REPO_ROOT / "orders.csv",
                Path(tmp),
            )
            row = clean_df[clean_df["order_id"] == "O030"]
            self.assertEqual(len(row), 1)
            self.assertEqual(int(row.iloc[0]["revenue_vnd"]), 0)

    def test_usd_conversion_o006(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean_df, _, _ = process_orders(
                REPO_ROOT / "orders.csv",
                Path(tmp),
            )
            row = clean_df[clean_df["order_id"] == "O006"]
            self.assertEqual(len(row), 1)
            self.assertEqual(int(row.iloc[0]["revenue_vnd"]), 558_900)

    def test_strip_status_and_currency_case_sensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_path = tmp_path / "orders.csv"
            csv_path.write_text(
                "order_id,customer_id,status,amount,currency\n"
                "O1,C1, COMPLETED ,1000, VND \n"
                "O2,C1,completed,1000,VND\n"
                "O3,C1,COMPLETED,1000,vnd\n",
                encoding="utf-8",
            )
            clean_df, excluded_df, summary = process_orders(csv_path, tmp_path / "out")
            self.assertEqual(list(clean_df["order_id"]), ["O1"])
            self.assertEqual(summary["revenue_vnd"], 1000)
            reasons = dict(zip(excluded_df["order_id"], excluded_df["reason"]))
            self.assertEqual(reasons, {"O2": "STATUS", "O3": "CURRENCY"})

    def test_non_integer_amount_raises_with_row_and_order_id(self):
        for bad_amount in ("1.5", "abc"):
            with self.subTest(amount=bad_amount):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    csv_path = tmp_path / "orders.csv"
                    csv_path.write_text(
                        "order_id,customer_id,status,amount,currency\n"
                        f"O999,C1,COMPLETED,{bad_amount},VND\n",
                        encoding="utf-8",
                    )
                    with self.assertRaises(ValueError) as ctx:
                        process_orders(csv_path, tmp_path / "out")
                    msg = str(ctx.exception)
                    self.assertIn("row 2", msg)
                    self.assertIn("O999", msg)

    def test_run_cli_from_different_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_dir = tmp_path / "out"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TASK1_DIR / "task1.py"),
                    "--output-dir",
                    str(out_dir),
                ],
                cwd=tmp_path,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["valid_orders"], 20)
            self.assertEqual(summary["revenue_vnd"], 10_018_900)


if __name__ == "__main__":
    unittest.main()
