#!/usr/bin/env python3
"""
Checkout system for processing orders.
"""
import json
import sys
from collections import Counter

MIN_VALUE = 0
MAX_VALUE = 1_000_000_000

DISCOUNT_THRESHOLD = 460_000      # discount applies when subtotal > threshold
DISCOUNT_PERCENT = 11
DISCOUNT_CAP = 80_000
FREE_SHIP_THRESHOLD = 990_000     # free shipping when subtotal >= threshold

INVALID = "INVALID_INPUT"


def is_valid_amount(value):
    """Return True if value is a real integer within [0, 1e9].

    Rejects bool, float, str and None.
    """
    # Use `type(...) is int` instead of isinstance() because bool
    # is a subclass of int in Python (isinstance(True, int) is True).
    return type(value) is int and MIN_VALUE <= value <= MAX_VALUE


def calculate(order):
    """Process a single order.

    Returns an error result for any invalid input instead of raising an exception.
    """
    if not isinstance(order, dict):
        return {"id": None, "error": INVALID}

    order_id = order.get("id")

    # id must be a non-empty string; non-string or missing id returns null.
    if not isinstance(order_id, str):
        return {"id": None, "error": INVALID}
    if not order_id.strip():
        return {"id": order_id, "error": INVALID}

    subtotal = order.get("subtotal")
    shipping = order.get("shipping")
    if not (is_valid_amount(subtotal) and is_valid_amount(shipping)):
        return {"id": order_id, "error": INVALID}

    # 1. Automatic discount: 11% of subtotal, rounded down, capped at 80,000.
    #    Integer arithmetic avoids floating-point errors.
    automatic_discount = 0
    if subtotal > DISCOUNT_THRESHOLD:
        automatic_discount = min(
            subtotal * DISCOUNT_PERCENT // 100, DISCOUNT_CAP)

    # 2. Free shipping is based on the subtotal BEFORE discount.
    shipping_out = 0 if subtotal >= FREE_SHIP_THRESHOLD else shipping

    # 3. Vouchers are not supported in v1.
    voucher_discount = 0

    # 4. Final total (shipping after waiver).
    total = subtotal - automatic_discount - voucher_discount + shipping_out

    return {
        "id": order_id,
        "automatic_discount": automatic_discount,
        "voucher_discount": voucher_discount,
        "shipping": shipping_out,
        "total": total,
    }


def process(orders):
    """Process the whole array.

    Every order whose id appears more than once is marked INVALID_INPUT,
    because a duplicated id makes the result ambiguous.
    One invalid order never stops processing of the others.
    """
    # First pass: count string ids across ALL elements (valid or not).
    id_counts = Counter(
        o["id"] for o in orders
        if isinstance(o, dict) and isinstance(o.get("id"), str)
    )

    # Second pass: calculate each order, then reject duplicated ids.
    results = []
    for order in orders:
        result = calculate(order)
        oid = result.get("id")
        if "error" not in result and id_counts[oid] > 1:
            result = {"id": oid, "error": INVALID}
        results.append(result)
    return results


def main():
    # Read from file if a path is given, otherwise from stdin.
    try:
        if len(sys.argv) > 1:
            with open(sys.argv[1], encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = json.load(sys.stdin)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"Failed to read input: {e}", file=sys.stderr)
        return 1

    if not isinstance(data, list):
        print("Input must be a JSON array", file=sys.stderr)
        return 1

    print(json.dumps(process(data), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
