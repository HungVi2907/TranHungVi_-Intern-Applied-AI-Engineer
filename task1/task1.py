#!/usr/bin/env python3
"""Task 1: Clean order data and reconcile outputs."""
import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

TASK1_DIR = Path(__file__).resolve().parent
REPO_ROOT = TASK1_DIR.parent
DEFAULT_INPUT = REPO_ROOT / "orders.csv"
DEFAULT_OUTPUT_DIR = TASK1_DIR / "outputs"

EXCHANGE_RATE = 24300
REQUIRED_COLUMNS = {"order_id", "customer_id", "status", "amount", "currency"}
ALLOWED_REASONS = {
    "DUPLICATE",
    "STATUS",
    "MISSING_AMOUNT",
    "NEGATIVE_AMOUNT",
    "CURRENCY",
}


def process_orders(input_path, output_dir="."):
    """Process orders according to the given business rules.

    Writes clean.csv, excluded.csv, and summary.json into output_dir,
    and returns (clean_df, excluded_df, summary).
    """
    df = pd.read_csv(input_path, dtype=str, keep_default_na=False)

    if not REQUIRED_COLUMNS.issubset(df.columns):
        raise ValueError(
            f"Missing columns: {REQUIRED_COLUMNS - set(df.columns)}"
        )

    seen_order_ids = set()
    cleaned_rows = []
    excluded_rows = []

    def exclude(row_number, order_id, reason):
        excluded_rows.append({
            "row": row_number,
            "order_id": order_id,
            "reason": reason,
        })

    for row_number, (_, row) in enumerate(df.iterrows(), start=2):
        order_id = row["order_id"].strip()
        if not order_id:
            raise ValueError(f"Missing order_id at CSV row {row_number}")

        # Rule 1: Duplicate
        if order_id in seen_order_ids:
            exclude(row_number, order_id, "DUPLICATE")
            continue

        # Mark as seen immediately, even if this row is invalid
        seen_order_ids.add(order_id)

        # Rule 2: Status (strip surrounding whitespace, keep case-sensitive)
        status = row["status"].strip()
        if status != "COMPLETED":
            exclude(row_number, order_id, "STATUS")
            continue

        # Rule 3: Missing amount
        amount_raw = row["amount"]
        if not amount_raw.strip():
            exclude(row_number, order_id, "MISSING_AMOUNT")
            continue

        try:
            amount = Decimal(amount_raw.strip())
        except InvalidOperation:
            raise ValueError(
                f"Invalid amount {amount_raw!r} at CSV row {row_number} "
                f"(order_id={order_id})"
            )

        if not amount.is_finite():
            raise ValueError(
                f"Non-finite amount {amount_raw!r} at CSV row {row_number} "
                f"(order_id={order_id})"
            )

        # Rule 4: Negative amount
        if amount < 0:
            exclude(row_number, order_id, "NEGATIVE_AMOUNT")
            continue

        # Rule 5: Unsupported currency (strip surrounding whitespace, case-sensitive)
        currency = row["currency"].strip()
        if currency not in ("VND", "USD"):
            exclude(row_number, order_id, "CURRENCY")
            continue

        # Enforce integer amount (stop rather than silently excluding)
        if amount != amount.to_integral_value():
            raise ValueError(
                f"Non-integer amount {amount_raw!r} at CSV row {row_number} "
                f"(order_id={order_id})"
            )

        customer_id = row["customer_id"].strip()
        if not customer_id:
            raise ValueError(
                f"Missing customer_id at CSV row {row_number} "
                f"(order_id={order_id})"
            )

        amount_int = int(amount)
        revenue_vnd = amount_int * EXCHANGE_RATE if currency == "USD" else amount_int

        cleaned_rows.append({
            "order_id": order_id,
            "customer_id": customer_id,
            "revenue_vnd": revenue_vnd,
        })

    clean_df = pd.DataFrame(
        cleaned_rows,
        columns=["order_id", "customer_id", "revenue_vnd"],
    )
    excluded_df = pd.DataFrame(
        excluded_rows,
        columns=["row", "order_id", "reason"],
    )

    revenue_by_customer = (
        clean_df.groupby("customer_id")["revenue_vnd"]
        .sum()
        .to_dict()
    )

    summary = {
        "valid_orders": len(clean_df),
        "revenue_vnd": int(clean_df["revenue_vnd"].sum()),
        "revenue_by_customer": {
            str(customer): int(revenue)
            for customer, revenue in revenue_by_customer.items()
        },
    }

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    clean_df.to_csv(output_dir / "clean.csv", index=False)
    excluded_df.to_csv(output_dir / "excluded.csv", index=False)

    with open(output_dir / "summary.json", "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4, ensure_ascii=False)

    return clean_df, excluded_df, summary


def reconcile(input_path, clean_df, excluded_df, summary):
    """Verify consistency across input, clean_df, excluded_df, and summary."""
    df = pd.read_csv(input_path, dtype=str, keep_default_na=False)

    # 1. Every input row is either valid or excluded
    total_processed = len(clean_df) + len(excluded_df)
    if len(df) != total_processed:
        raise ValueError(
            f"Row count mismatch: input has {len(df)} rows, "
            f"but clean ({len(clean_df)}) + excluded ({len(excluded_df)}) = {total_processed}"
        )

    # 2. No duplicated order IDs in clean data
    if not clean_df["order_id"].is_unique:
        raise ValueError("Duplicate order_id found in clean_df")

    # 3. All valid revenue values are non-negative integers
    if not (clean_df["revenue_vnd"] >= 0).all():
        raise ValueError("Negative revenue_vnd found in clean_df")

    # 4. Summary revenue matches clean.csv
    clean_revenue_sum = int(clean_df["revenue_vnd"].sum())
    if summary["revenue_vnd"] != clean_revenue_sum:
        raise ValueError(
            f"Revenue mismatch: summary has {summary['revenue_vnd']}, "
            f"but clean_df sums to {clean_revenue_sum}"
        )

    # 5. Customer revenue must reconcile with total revenue
    customer_revenue_sum = sum(summary["revenue_by_customer"].values())
    if customer_revenue_sum != summary["revenue_vnd"]:
        raise ValueError(
            f"Customer revenue sum ({customer_revenue_sum}) "
            f"does not match summary revenue ({summary['revenue_vnd']})"
        )

    # 6. Exclusion reasons must be valid
    invalid_reasons = set(excluded_df["reason"]) - ALLOWED_REASONS
    if invalid_reasons:
        raise ValueError(
            f"Invalid exclusion reason(s) found: {sorted(invalid_reasons)}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Clean orders CSV and generate summary outputs."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to input orders.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory to write clean.csv, excluded.csv, and summary.json",
    )
    args = parser.parse_args()

    clean_df, excluded_df, summary = process_orders(
        input_path=args.input,
        output_dir=args.output_dir,
    )
    reconcile(args.input, clean_df, excluded_df, summary)

    print(
        f"Processed {len(clean_df) + len(excluded_df)} rows: "
        f"{len(clean_df)} valid, {len(excluded_df)} excluded, "
        f"revenue_vnd={summary['revenue_vnd']:,}"
    )


if __name__ == "__main__":
    main()
