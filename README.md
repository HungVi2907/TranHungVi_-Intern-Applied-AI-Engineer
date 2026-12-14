# A03 Take-home Assignment

Solution to the A03 take-home assignment, covering three tasks:

- **Task 1** — clean the order data and fix the faulty report (`task1/`).
- **Task 2** — checkout payment calculator, version **v1** (`task2/`).
- **Task 3** — extend the checkout calculator with an `eligible` field, version **v2** (`task3/`).

Each subfolder has its own README with detailed run instructions, results, and tests.

## Project structure

```
A03/
├── DE_BAI.md               # Original assignment brief
├── orders.csv              # Task 1 input data
├── report.txt              # Draft (faulty) report to review in Task 1
├── sample_v1.json          # Task 2 sample input
├── sample_v2.json          # Task 3 sample input
├── starter.py              # Starter file suggested by the brief
├── requirements.txt        # Python dependencies
│
├── task1/                  # Task 1
│   ├── task1.py            # Processing + reconciliation CLI/module
│   ├── test_task1.py       # Automated test suite (9 tests)
│   ├── outputs/            # Results: clean.csv, excluded.csv, summary.json, report.txt
│   └── README.md
│
├── task2/                  # Task 2 (v1)
│   ├── checkout.py         # v1 program
│   ├── test_checkout.py    # Automated test suite (14 tests)
│   ├── sample_v1.json      # Brief's sample input
│   ├── data_output_sample_v1.json  # Actual run output of sample_v1.json
│   ├── input_test_v1.json / output_test_v1.json  # 15-element edge-case fixture + output
│   └── README.md
│
└── task3/                  # Task 3 (v2)
    ├── checkout.py         # v2 program (adds eligible)
    ├── test_checkout.py    # Automated test suite (25 tests, incl. regression)
    ├── sample_v2.json      # Brief's sample input
    ├── data_output_sample_v2.json  # Actual run output of sample_v2.json
    ├── input_test_v2.json / output_test_v2.json  # 10-element edge-case fixture + output
    └── README.md
```

## Requirements

- Python 3.10+.
- Only Task 1 needs a third-party library (`pandas`). Task 2 and Task 3 use the standard library only.

Setup (a virtualenv is recommended):

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## Quick start

```bash
# Task 1: run CLI from any directory
python task1/task1.py
python -m unittest task1/test_task1.py -v   # or: cd task1 && python -m unittest test_task1 -v

# Task 2 (v1)
python task2/checkout.py task2/sample_v1.json
cd task2 && python -m unittest test_checkout -v

# Task 3 (v2)
python task3/checkout.py task3/sample_v2.json
cd task3 && python -m unittest test_checkout -v
```

## Actual results

- **Task 1:** 50 input rows (45 distinct `order_id`s) → **20 valid orders**, **30 excluded**; total valid revenue **10,018,900 VND**; top customer **C02 (2,480,000 VND)**; **9/9 tests pass**. (The draft report was wrong: it reported 50 orders and 23,300,146 VND by summing the raw `amount` column without filtering or converting currency.)
- **Task 2 (v1):** **14/14 tests pass**.
- **Task 3 (v2):** **25/25 tests pass** (including regression: when `eligible == subtotal`, v2 produces exactly the same output as v1).

## Assumptions & limitations

- **Task 1:** no missing data is filled in; `orders.csv` is read with `dtype=str, keep_default_na=False` so `amount` is not coerced to float; `order_id`, `customer_id`, `status`, and `currency` are `.strip()`ped while preserving case-sensitivity; non-integer/malformed `amount` raises `ValueError` with row number and `order_id` (no reason code exists in the brief, so we stop rather than silently excluding); USD is converted at 1 USD = 24,300 VND; each excluded row is assigned **one** reason by priority: `DUPLICATE → STATUS → MISSING_AMOUNT → NEGATIVE_AMOUNT → CURRENCY`. An amount of 0 is valid.
- **Task 2 & 3:** `id` must be a **non-empty unique string** (empty/whitespace-only strings are `INVALID_INPUT`; missing or non-string `id` returns `"id": null`). `subtotal`/`shipping`/`eligible` must be integers in `[0; 1,000,000,000]`; `bool`, strings, `null`, and decimals are rejected. Extra fields are ignored. A single invalid element never stops processing of the rest of the array. Non-UTF-8 input exits with code `1`.
- No UI, database, or cloud deployment (as scoped by the brief). All data is synthetic.

## Design decisions & trade-offs

- **Duplicate `id` rejects ALL elements with that `id`:** when an `id` appears more than once, we cannot determine which element is the intended one, so every element carrying that `id` is marked `INVALID_INPUT`. An alternative would be keeping the first occurrence; the consequence of rejecting all is that one invalid order with a duplicate `id` also causes a valid order sharing that `id` to be rejected.
- **In v2, `eligible` is strictly required (not defaulted to `subtotal`):** missing `eligible` is rejected as `INVALID_INPUT` rather than silently assuming `eligible = subtotal`, preventing accidental discounts on ineligible items. The trade-off is that legacy v1 requests are rejected (verified by `test_sample_v1_rejected_because_eligible_missing`).
- **`type(x) is int` instead of `isinstance(x, int)`:** in Python `bool` is a subclass of `int` (`isinstance(True, int)` is `True`), so exact type checking is required to reject booleans.
- **Integer arithmetic (`* 11 // 100`) instead of `int(x * 0.11)`:** avoids binary floating-point rounding inaccuracies when computing the 11% discount.
- **Independent `task2/` and `task3/` modules:** `task3/checkout.py` is kept self-contained rather than sharing a `common/` module so each folder can be executed standalone without `PYTHONPATH` or `sys.path` setup.

## How results were verified

- **Task 1:** `reconcile()` in `task1/task1.py` raises `ValueError` if any of 6 checks fail: (1) `input rows = valid + excluded`; (2) no duplicate `order_id` remains in `clean.csv`; (3) every `revenue_vnd ≥ 0`; (4) `summary.revenue_vnd = sum of revenue_vnd`; (5) sum of `revenue_by_customer = revenue_vnd`; (6) all exclusion reasons are valid. Verified by 9 unit tests in `task1/test_task1.py`.
- **Task 2 & 3:** the `unittest` suite checks each rule (discount threshold, 80,000 cap, free shipping, total formula, type validation, array handling, duplicate `id`, CLI interface), and Task 3 adds a regression group comparing against v1.

## Note on AI usage

My workflow followed these steps:

1. **Read the brief** — I read the assignment first to pin down what each task requires and which resources are allowed.
2. **Analyze each task** — for every task I identified the problems and worked out a solution myself.
3. **Discuss with AI** — I then discussed my approach with AI (Claude Code) to get additional perspectives and sanity-check the edge cases.
4. **Implement & test** — I implemented the solution and wrote/ran the tests.
5. **Conclude** — I reviewed the results against the brief and drew the final conclusions.

In short, AI was used as a thinking partner and to help draft code, tests, and documentation — not as a replacement for understanding the problem. All business logic was decided and reviewed by me against the brief, and every result was verified with the tests/reconciliation described above; actual run outputs are included in each folder.
