# sales-star-schema

[![CI](https://github.com/juandyoff/sales-star-schema/actions/workflows/ci.yml/badge.svg)](https://github.com/juandyoff/sales-star-schema/actions/workflows/ci.yml)

A supermarket chain exports its point-of-sale tickets and master data every month as CSV.
This project loads those extracts into a star schema in Parquet that Power BI can import as is.
Past sales keep the store format and product category they had on the day of the sale, so
remodeling a store does not rewrite last year's report.

## Run it

Requires Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python scripts/generate_extracts.py  # 14 months of synthetic data in data/raw
sales-star data/raw -o warehouse
```

Without arguments the command reads `SALES_RAW_DIR` and `SALES_OUTPUT_DIR`, or falls back to
`data/raw` and `warehouse`. The input is one `YYYY-MM` folder per extract with `stores.csv`,
`products.csv`, `promotions.csv` and `sales.csv`; the expected columns are listed in
[`extracts.py`](src/salesstar/extracts.py). The chain and all its data are invented.

Output of the commands above:

```
Rows
  dim_date                   730
  dim_store                   10
  dim_product                 23
  dim_promotion                5
  dim_payment_method           6
  fact_sales              83,854

Rejected lines: 70
  duplicate line                14
  invalid date                  14
  invalid discount              14
  invalid price                 14
  invalid quantity              14
Lines with an unknown code: 28 (S/ 391.49)

Month         Net sales  Margin %  Tickets  Avg ticket     Returns
2025-10       85,875.94      25.6    2,108       40.95      452.74
2025-11       96,361.35      22.3    2,138       45.23      341.98
2025-12      136,079.44      18.9    2,858       47.87      726.30
...
2026-10       93,294.41      24.2    2,275       41.20      435.17
2026-11      110,063.85      20.9    2,558       43.24      542.44
```

Rejected lines go to `warehouse/rejected_sales.csv` with their file line and reason.

## Tests

```bash
pytest
ruff check .
```

## Model

The grain of `fact_sales` is one ticket line.

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : date_key
    dim_store ||--o{ fact_sales : store_key
    dim_product ||--o{ fact_sales : product_key
    dim_promotion ||--o{ fact_sales : promotion_key
    dim_payment_method ||--o{ fact_sales : payment_method_key

    fact_sales {
        int ticket_key "one per store and ticket"
        bool is_return "returns are negative"
        decimal quantity "units or kg"
        decimal net_sales_amount "excludes IGV"
        decimal igv_amount
        decimal discount_amount "includes IGV"
        decimal cost_amount "null when unknown"
    }
    dim_store {
        string store_id
        string format "versioned"
        date valid_from
        date valid_to
    }
    dim_product {
        string sku
        string category "versioned"
        date valid_from
        date valid_to
    }
    dim_date {
        date date
        bool is_holiday "Peru"
    }
```

## Power BI

1. Get data > Parquet, once per file in `warehouse`.
2. Create the five relationships above, many to one, single direction.
3. Mark `dim_date` as date table on the `date` column, and sort `month_name` by `month`.
4. Paste [`powerbi/measures.dax`](powerbi/measures.dax) into the DAX query view, run it and
   choose "Update model with changes".

| Measure | Definition |
|---|---|
| Net Sales | Sales minus returns, without IGV |
| Gross Margin, Gross Margin % | Over the lines with a known cost only |
| Tickets, Average Ticket | Sale tickets; returns do not count as tickets |
| Returns | Value of returned goods, shown as positive |
| Net Sales YTD, PY, YoY % | Year to date, same period last year and growth |
| Comparable Sales YoY % | Growth of the stores that were open a year before the period |

The measures were run in Power BI Desktop on the generated data and match the SQL. The
growth pair for the last two months, useful to check an import:

| Month | Net Sales | Net Sales YoY % | Comparable Sales YoY % |
|---|---|---|---|
| 2026-10 | 93,294.41 | 8.6 % | -1.2 % |
| 2026-11 | 110,063.85 | 14.2 % | 4.5 % |

In October the chain grew only because of the store opened in July.

## Design decisions

- **Every run rebuilds the whole model.** Reruns and corrected old months need no special
  handling, and the full history takes seconds. The cost is that surrogate keys can change
  between runs, so nothing outside the model should store them. Past tens of millions of
  lines, the fact table should load by month.
- **Store and product attributes are versioned (SCD type 2), promotions are not.** A fixed
  promotion name should also show on old sales; a store format should not. Unit cost changes
  almost monthly, so it is stored on the fact instead of opening a product version each time.
- **An unknown code keeps the sale, an invalid amount does not.** A SKU missing from the master
  still brought in money, so it goes to an "Unknown" member (key -1). A line without a valid
  price, quantity or date cannot be added up, so it is rejected with a reason.
- **IGV is removed per line and only where it applies.** Fresh fruit and vegetables are exempt.
  Dividing a monthly total by 1.18 would understate their sales.
- **The model is checked before it is published.** The queries in
  [`sql/checks`](src/salesstar/sql/checks) return offending rows: orphan keys, overlapping
  versions, totals that differ from the source. If any returns rows, the previous files stay.
