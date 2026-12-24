"""Find monthly extract folders and load their CSV files untyped into DuckDB."""

import re
from datetime import date
from pathlib import Path

import duckdb

SOURCES = {
    "stores": ("store_id", "name", "format", "district", "region", "area_m2", "opened_on"),
    "products": (
        "sku",
        "description",
        "category",
        "subcategory",
        "brand",
        "igv_affected",
        "unit_cost",
    ),
    "promotions": ("promotion_id", "name", "mechanic"),
    "sales": (
        "store_id",
        "ticket_number",
        "line",
        "sold_at",
        "ticket_type",
        "sku",
        "quantity",
        "unit_price",
        "discount_amount",
        "promotion_id",
        "payment_method",
    ),
}

MONTH_FOLDER = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


class ExtractError(Exception):
    """The extract cannot be loaded as delivered."""


def find_extracts(raw_dir: Path) -> list[Path]:
    if not raw_dir.is_dir():
        raise ExtractError(f"extract folder not found: {raw_dir}")
    folders = sorted(
        path for path in raw_dir.iterdir() if path.is_dir() and MONTH_FOLDER.fullmatch(path.name)
    )
    if not folders:
        raise ExtractError(f"no YYYY-MM folders in {raw_dir}")
    return folders


def load_raw(con: duckdb.DuckDBPyConnection, folders: list[Path]) -> None:
    """Create one raw_<source> table per source with every column as text."""
    for source, columns in SOURCES.items():
        text_columns = ", ".join(f"{column} VARCHAR" for column in columns)
        con.execute(
            f"CREATE TABLE raw_{source} (extract_month DATE, file_line BIGINT, {text_columns})"
        )
        for folder in folders:
            _load_file(con, source, columns, folder)


def _load_file(
    con: duckdb.DuckDBPyConnection, source: str, columns: tuple[str, ...], folder: Path
) -> None:
    path = folder / f"{source}.csv"
    label = f"{folder.name}/{path.name}"
    if not path.is_file():
        raise ExtractError(f"{label}: file is missing")
    try:
        relation = con.read_csv(str(path), header=True, all_varchar=True, delimiter=",")
        missing = [column for column in columns if column not in relation.columns]
        if missing:
            raise ExtractError(f"{label}: missing columns {', '.join(missing)}")
        trimmed = ", ".join(f"nullif(trim({column}), '')" for column in columns)
        # The header is line 1, so the first record is line 2.
        relation.query(
            "extract",
            f"INSERT INTO raw_{source} "
            f"SELECT DATE '{_month_start(folder)}', row_number() OVER () + 1, {trimmed} "
            "FROM extract",
        )
    except duckdb.Error as error:
        reason = str(error).splitlines()[0]
        raise ExtractError(f"{label}: {reason}") from error


def _month_start(folder: Path) -> date:
    return date.fromisoformat(f"{folder.name}-01")
