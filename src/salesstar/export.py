"""Write the model as one Parquet file per table."""

from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

TABLES = (
    "dim_date",
    "dim_store",
    "dim_product",
    "dim_promotion",
    "dim_payment_method",
    "fact_sales",
)

REJECTED = """
SELECT strftime(s.extract_month, '%Y-%m') AS extract_month, s.file_line, s.reject_reason,
    r.* EXCLUDE (extract_month, file_line)
FROM stg_sales AS s
JOIN raw_sales AS r USING (extract_month, file_line)
WHERE s.reject_reason IS NOT NULL
ORDER BY s.extract_month, s.file_line
"""


def export(con: duckdb.DuckDBPyConnection, output_dir: Path) -> None:
    """Write everything next to the target first, so a failed export leaves the old files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir, prefix=".building-") as building:
        staging = Path(building)
        for table in TABLES:
            con.table(table).write_parquet(str(staging / f"{table}.parquet"))
        con.sql(REJECTED).write_csv(str(staging / "rejected_sales.csv"), header=True)
        for path in staging.iterdir():
            path.replace(output_dir / path.name)
