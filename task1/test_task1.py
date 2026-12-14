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

try:
    from task1.task1 import process_orders, reconcile  # noqa: E402
except ImportError:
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

    def test_strip_order_id_and_customer_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_path = tmp_path / "orders.csv"
            out_dir = tmp_path / "out"
            csv_path.write_text(
                "order_id,customer_id,status,amount,currency\n"
                " O1 , C1 ,COMPLETED,1000,VND\n"
                "O1,C1,COMPLETED,2000,VND\n",
                encoding="utf-8",
            )
            clean_df, excluded_df, summary = process_orders(csv_path, out_dir)
            self.assertEqual(clean_df["order_id"].tolist(), ["O1"])
            self.assertEqual(clean_df["customer_id"].tolist(), ["C1"])
            self.assertEqual(len(excluded_df), 1)
            self.assertEqual(excluded_df.iloc[0]["order_id"], "O1")
            self.assertEqual(excluded_df.iloc[0]["reason"], "DUPLICATE")
            self.assertEqual(summary["revenue_by_customer"], {"C1": 1000})

            clean_csv = (out_dir / "clean.csv").read_text(encoding="utf-8")
            excluded_csv = (out_dir / "excluded.csv").read_text(encoding="utf-8")
            self.assertIn("O1,C1,1000", clean_csv)
            self.assertIn("3,O1,DUPLICATE", excluded_csv)

    def test_reconcile_raises_value_error_on_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean_df, excluded_df, summary = process_orders(
                REPO_ROOT / "orders.csv",
                Path(tmp),
            )

            cases = []

            cases.append((
                "row_count_mismatch",
                clean_df,
                excluded_df.iloc[:-1],
                summary,
            ))

            dup_clean = clean_df.copy()
            dup_clean.loc[dup_clean.index[1], "order_id"] = dup_clean.loc[dup_clean.index[0], "order_id"]
            cases.append(("duplicate_order_id", dup_clean, excluded_df, summary))

            neg_clean = clean_df.copy()
            neg_clean.loc[neg_clean.index[0], "revenue_vnd"] = -1
            cases.append(("negative_revenue", neg_clean, excluded_df, summary))

            bad_summary_rev = dict(summary, revenue_vnd=summary["revenue_vnd"] + 1)
            cases.append(("summary_revenue_mismatch", clean_df, excluded_df, bad_summary_rev))

            bad_cust = dict(summary["revenue_by_customer"])
            first_cust = next(iter(bad_cust))
            bad_cust[first_cust] += 1
            bad_summary_cust = dict(summary, revenue_by_customer=bad_cust)
            cases.append(("customer_revenue_mismatch", clean_df, excluded_df, bad_summary_cust))

            bad_excl = excluded_df.copy()
            bad_excl.loc[bad_excl.index[0], "reason"] = "UNKNOWN"
            cases.append(("invalid_reason", clean_df, bad_excl, summary))

            for label, c_df, e_df, summ in cases:
                with self.subTest(case=label):
                    with self.assertRaises(ValueError):
                        reconcile(REPO_ROOT / "orders.csv", c_df, e_df, summ)


if __name__ == "__main__":
    unittest.main()
