# Task 1 — Clean orders & fix the report

Read `orders.csv`, apply the business rules, and emit cleaned data plus a corrected report; also point out the errors in the draft report (`report.txt`).

## How to run

Open the notebook and Run All:

```bash
jupyter notebook task1/task1.ipynb   # or open with VS Code / JupyterLab
```

The notebook has 3 cells:

1. Defines `process_orders(input_path, output_dir)`.
2. Runs it on `../orders.csv` and writes the 3 result files.
3. Reconciliation `assert`s (if they run without error, the data is consistent).

Pre-computed results are in `task1/outputs/`.

## Rules applied

- Process in row order; duplicate `order_id` → keep the **first** row, later ones are `DUPLICATE`.
- Only `COMPLETED` orders count (others → `STATUS`).
- `amount` must be a **non-negative integer** (0 is valid; missing → `MISSING_AMOUNT`; negative → `NEGATIVE_AMOUNT`).
- Only `VND` and `USD` are supported; 1 USD = 24,300 VND (otherwise → `CURRENCY`).
- No missing data is filled in.
- Each excluded row gets **one** reason by priority:
  `DUPLICATE → STATUS → MISSING_AMOUNT → NEGATIVE_AMOUNT → CURRENCY`.

## Output files (`outputs/`)

| File | Contents |
|------|----------|
| `clean.csv` | `order_id, customer_id, revenue_vnd` — valid orders only, converted to VND |
| `excluded.csv` | `row, order_id, reason` — `row` is the line number in the CSV (header = row 1) |
| `summary.json` | `valid_orders`, `revenue_vnd`, `revenue_by_customer` (only customers with valid orders) |
| `report.txt` | Corrected report + analysis |

## Actual results

- Total **50 orders** → **20 valid**, **30 excluded**.
- Exclusion reasons: `STATUS` (22), `DUPLICATE` (5), `MISSING_AMOUNT` (1), `NEGATIVE_AMOUNT` (1), `CURRENCY` (1).
- **Valid revenue: 10,018,900 VND**.
- Top customer: **C02 — 2,480,000 VND**.

## Errors in the draft report

The draft reported 50 orders and **23,300,146 VND** because it **summed the raw `amount` column** without:

1. Excluding invalid orders (duplicates, non-`COMPLETED`, missing/negative amounts, unsupported currency).
2. Converting USD to VND (it mixed two currencies in one sum).

It also concluded "highest revenue = highest profit → give the entire promotion budget to that customer", which is **unsupported**: revenue is not profit.

## Can profit / budget allocation be determined?

**No**, not with the current data. The dataset only has revenue, no costs, so profit cannot be derived. At minimum you would need:

- **Costs:** cost of goods (`product_cost`), shipping cost, operational cost, marketing cost, customer acquisition cost (CAC).
- **Customer:** customer lifetime value (CLV), segment, retention rate.
- **Business/campaign:** profit margin, campaign cost & revenue & ROI.

## Reconciliation

The `assert`s in cell 3 verify:

1. `len(orders) == len(clean) + len(excluded)` (no rows lost).
2. No duplicate `order_id` remains in `clean.csv`.
3. Every `revenue_vnd ≥ 0` and is an integer.
4. `summary.revenue_vnd == sum of revenue_vnd` in `clean.csv`.
5. `sum of revenue_by_customer == revenue_vnd`.
