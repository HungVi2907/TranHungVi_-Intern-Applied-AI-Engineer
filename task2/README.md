# Task 2 — Checkout calculator (v1)

The program reads a **JSON array** of orders and returns a **JSON array** of results, following the payment rules (all amounts in VND).

## How to run

Standard library only (nothing to install).

```bash
# Read from a file
python checkout.py sample_v1.json

# Read from stdin
cat sample_v1.json | python checkout.py
```

Output is printed to stdout as a JSON array.

## Run the tests

```bash
cd task2
python -m unittest test_checkout -v
```

Current status: **12/12 tests pass**. The suite covers discount thresholds, the 80,000 cap, free shipping, the total formula, type validation, arrays containing invalid elements, duplicate `id`, and the CLI interface (file + stdin).

## Business rules

- `subtotal > 460,000` → automatic discount of **11% of subtotal**, **rounded down**, capped at **80,000 VND**. No discount on shipping.
- `subtotal >= 990,000` → **free shipping** (based on subtotal **before** discount).
- No vouchers → `voucher_discount` is always `0`.
- `total = subtotal - automatic_discount - voucher_discount + shipping` (shipping after waiver).
- Integer arithmetic (`// 100`) to avoid floating-point errors.

## Input validation

- `id`: string, **unique** within the array.
- `subtotal`, `shipping`: integers in `[0; 1,000,000,000]`.
- **Rejects** `bool` (even though `True/False` are `int` in Python — the code uses `type(x) is int`), strings, `null`, and decimals.
- Extra fields → ignored.
- An invalid element → `{"id": ..., "error": "INVALID_INPUT"}`; **one invalid element never stops the whole array**.

### Duplicate `id` handling

The brief requires unique ids. If an id appears more than once, **every** element carrying that id is marked `INVALID_INPUT`, because the correct one cannot be determined.

## Formats

**Input** (per element):
```json
{ "id": "S1", "subtotal": 500000, "shipping": 30000 }
```

**Output** — valid:
```json
{ "id": "S1", "automatic_discount": 55000, "voucher_discount": 0, "shipping": 30000, "total": 475000 }
```

**Output** — invalid:
```json
{ "id": "S1", "error": "INVALID_INPUT" }
```

## Files in this folder

- `checkout.py` — the program.
- `test_checkout.py` — the test suite.
- `sample_v1.json` — the brief's sample input.
- `data_output_sample_v1.json` — actual output of `python checkout.py sample_v1.json`.
- `input_test_v1.json` / `output_test_v1.json` — a 15-element edge-case input and its actual output (discount boundaries, the 80,000 cap, free-shipping threshold, out-of-range/negative amounts, and type rejection: bool, string, null, decimal).
