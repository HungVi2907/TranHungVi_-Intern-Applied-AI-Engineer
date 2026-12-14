# Task 1 — Clean orders & fix the report

Read `orders.csv`, apply the business rules, and emit cleaned data plus a corrected report; also point out the errors in the draft report (`report.txt`).

## How to run

Run the CLI script from **any** directory (paths are resolved relative to `task1.py`, not the current working directory):

```bash
python task1/task1.py
# Or specify custom paths:
python task1/task1.py --input path/to/orders.csv --output-dir path/to/outputs
```

## Run the tests

```bash
python -m unittest task1/test_task1.py -v
# or from inside task1/
cd task1 && python -m unittest test_task1 -v
```

Current status: **9/9 tests pass**, covering summary metrics, exclusion priority (`O012`), zero amount (`O030`), USD conversion (`O006`), `order_id`/`customer_id` stripping, whitespace/case handling on `status`/`currency`, non-integer amount error reporting, `reconcile()` `ValueError` checks, and running `task1.py` from another directory.

Pre-computed results are in `task1/outputs/`.

## Rules applied

- Process in row order; duplicate `order_id` → keep the **first** row, later ones are `DUPLICATE`.
- Only `COMPLETED` orders count (others → `STATUS`).
- `amount` must be a **non-negative integer** (0 is valid; missing → `MISSING_AMOUNT`; negative → `NEGATIVE_AMOUNT`).
- Only `VND` and `USD` are supported; 1 USD = 24,300 VND (otherwise → `CURRENCY`).
- No missing data is filled in.
- Each excluded row gets **one** reason by priority:
  `DUPLICATE → STATUS → MISSING_AMOUNT → NEGATIVE_AMOUNT → CURRENCY`.

## Assumptions & error handling

- `orders.csv` is read with `dtype=str, keep_default_na=False` so `amount` is never coerced to float by pandas; empty/whitespace-only `amount` is treated as `MISSING_AMOUNT`.
- `order_id`, `customer_id`, `status`, and `currency` are normalized with `.strip()` (before deduplication, comparison, and file output) while keeping **case-sensitivity** (e.g. `" COMPLETED "` is valid, `"completed"` is excluded as `STATUS`).
- Non-integer or malformed `amount` values (e.g. `"1.5"`, `"abc"`) raise a `ValueError` with the CSV row number and `order_id`: the brief has no exclusion reason code for this case, so the script stops rather than silently excluding the row.

## Output files (`outputs/`)

| File | Contents |
|------|----------|
| `clean.csv` | `order_id, customer_id, revenue_vnd` — valid orders only, converted to VND |
| `excluded.csv` | `row, order_id, reason` — `row` is the line number in the CSV (header = row 1) |
| `summary.json` | `valid_orders`, `revenue_vnd`, `revenue_by_customer` (only customers with valid orders) |
| `report.txt` | Corrected report + analysis |

## Actual results

- Total **50 input rows** (representing only **45 distinct `order_id`s**) → **20 valid**, **30 excluded**.
- Exclusion reasons: `STATUS` (22), `DUPLICATE` (5), `MISSING_AMOUNT` (1), `NEGATIVE_AMOUNT` (1), `CURRENCY` (1).
- **Valid revenue: 10,018,900 VND**.
- Top customer: **C02 — 2,480,000 VND**.

## Errors in the draft report

The draft reported 50 orders and **23,300,146 VND** because it **summed the raw `amount` column** without:

1. Excluding invalid orders (duplicates, non-`COMPLETED`, missing/negative amounts, unsupported currency).
2. Converting USD to VND (it mixed currencies in one sum — for example, summing **200 EUR** and **23 USD** as if they were VND).

It also concluded "highest revenue = highest profit → give the entire promotion budget to that customer", which is **unsupported**: revenue is not profit. Moreover, **C02 (2,480,000 VND)** only leads **C01 (1,910,000 VND)** by **570,000 VND**, so even on revenue alone there is no sufficient basis to allocate the entire budget to a single customer.

## Can profit / budget allocation be determined?

**No**, not with the current data. The dataset only has revenue, no costs, so profit cannot be derived. At minimum you would need:

- **Costs:** cost of goods (`product_cost`), shipping cost, operational cost, marketing cost, customer acquisition cost (CAC).
- **Customer:** customer lifetime value (CLV), segment, retention rate.
- **Business/campaign:** profit margin, campaign cost & revenue & ROI.

## Reconciliation

`reconcile()` in `task1.py` verifies 6 checks and raises `ValueError` with a clear message on any mismatch:

1. `len(orders) == len(clean) + len(excluded)` (no rows lost).
2. No duplicate `order_id` remains in `clean.csv`.
3. Every `revenue_vnd ≥ 0` and is an integer.
4. `summary.revenue_vnd == sum of revenue_vnd` in `clean.csv`.
5. `sum of revenue_by_customer == revenue_vnd`.
6. Every reason in `excluded.csv` is in `{DUPLICATE, STATUS, MISSING_AMOUNT, NEGATIVE_AMOUNT, CURRENCY}`.
