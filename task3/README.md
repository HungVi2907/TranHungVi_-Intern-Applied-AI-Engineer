# Task 3 — Checkout calculator (v2)

Extends Task 2: adds an `eligible` field (total value of items eligible for promotions). The JSON interface is unchanged; only `eligible` is added to the input.

## How to run

Standard library only.

```bash
python checkout.py sample_v2.json
# or
cat sample_v2.json | python checkout.py
```

## Run the tests

```bash
cd task3
python -m unittest test_checkout -v
```

Current status: **25/25 tests pass**, covering:

1. v2 behavior: discount based on `eligible`; shipping/total based on `subtotal`.
2. Validation of the new `eligible` field and `id` edge cases (empty/whitespace, non-string/missing returning `null`).
3. **Regression:** when `eligible == subtotal`, v2 produces exactly the same output as v1.
4. Rules inherited from v1 (duplicate `id`, array handling, CLI including non-UTF-8 exit code 1).

## Changes from v1

| | v1 (Task 2) | v2 (Task 3) |
|---|---|---|
| Discount condition | `subtotal > 460,000` | **`eligible > 460,000`** |
| Discount amount | 11% of **subtotal**, cap 80,000 | 11% of **eligible**, cap 80,000 |
| Free shipping | `subtotal >= 990,000` | `subtotal >= 990,000` (unchanged) |
| `total` formula | based on `subtotal` | based on `subtotal` (unchanged) |

In short: **all conditions and discounts** (including a combined cap if a voucher is added later) use `eligible`; **free shipping and the final total still use the full `subtotal`**.

## Validation of `eligible`

- Required, integer, satisfying `0 <= eligible <= subtotal`.
- Checked **after** `subtotal` so the comparison is always between two valid integers.
- Violation → `{"id": ..., "error": "INVALID_INPUT"}`.

All other validation rules (integer type, `[0; 1e9]` range, rejecting bool/string/null/float, `id` as a non-empty unique string with `"id": null` when missing/non-string, one invalid element not stopping the array, non-UTF-8 returning exit code 1) are unchanged from v1.

### Standalone structure

`task3/checkout.py` intentionally stays self-contained rather than importing from `task2` or a shared `common/` module, so both `task2/` and `task3/` can be run directly from their own folders without `PYTHONPATH` or `sys.path` workarounds.

## Formats

**Input:**
```json
{ "id": "S1", "subtotal": 500000, "shipping": 30000, "eligible": 300000 }
```

**Output:** same as v1 — `id, automatic_discount, voucher_discount, shipping, total`, or `id, error` if invalid.

## Files in this folder

- `checkout.py` — the v2 program (changed lines are marked `[v2]`).
- `test_checkout.py` — the test suite (dynamically imports v1 from `../task2` for regression comparison).
- `sample_v2.json` — the brief's sample input.
- `data_output_sample_v2.json` — actual output of `python checkout.py sample_v2.json`.
- `input_test_v2.json` / `output_test_v2.json` — a 10-element edge-case input and its actual output (v2-specific: eligible-based discount, `0 ≤ eligible ≤ subtotal` validation, free shipping on subtotal, and the `eligible == subtotal` regression case).
