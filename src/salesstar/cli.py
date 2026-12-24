"""Command line entry point."""

import argparse
import os
import sys
from pathlib import Path

import duckdb

from salesstar.export import TABLES, export
from salesstar.extracts import ExtractError
from salesstar.pipeline import SQL_DIR, ModelError, build


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    # Windows consoles may use a code page without some of the characters in the data.
    sys.stdout.reconfigure(errors="replace")
    try:
        con = build(args.raw_dir)
        export(con, args.output)
    except (ExtractError, ModelError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except PermissionError as error:
        print(f"error: cannot write {error.filename}: is it open elsewhere?", file=sys.stderr)
        return 1
    print(summary(con))
    print(f"\nWritten to {args.output}")
    return 0


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="sales-star", description="Build the sales star schema from monthly extracts."
    )
    parser.add_argument(
        "raw_dir",
        nargs="?",
        type=Path,
        default=Path(os.environ.get("SALES_RAW_DIR", "data/raw")),
        help="folder with one YYYY-MM folder per extract (SALES_RAW_DIR, default data/raw)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(os.environ.get("SALES_OUTPUT_DIR", "warehouse")),
        help="folder for the Parquet files (SALES_OUTPUT_DIR, default warehouse)",
    )
    return parser.parse_args(argv)


def summary(con: duckdb.DuckDBPyConnection) -> str:
    lines = ["Rows"]
    lines += [f"  {table:<20}{con.table(table).shape[0]:>10,}" for table in TABLES]

    rejected = con.execute(
        "SELECT reject_reason, count(*) FROM stg_sales WHERE reject_reason IS NOT NULL "
        "GROUP BY ALL ORDER BY ALL"
    ).fetchall()
    lines.append(f"\nRejected lines: {sum(count for _, count in rejected)}")
    lines += [f"  {reason:<28}{count:>4}" for reason, count in rejected]

    unknown = con.execute(
        "SELECT count(*), coalesce(sum(net_sales_amount), 0) FROM fact_sales "
        "WHERE -1 IN (store_key, product_key, promotion_key, payment_method_key)"
    ).fetchone()
    lines.append(f"Lines with an unknown code: {unknown[0]} (S/ {unknown[1]:,.2f})")

    lines.append(
        f"\n{'Month':<9}{'Net sales':>14}{'Margin %':>10}{'Tickets':>9}"
        f"{'Avg ticket':>12}{'Returns':>12}"
    )
    monthly = con.execute((SQL_DIR / "monthly_summary.sql").read_text(encoding="utf-8"))
    for month, net, margin, tickets, average, returns in monthly.fetchall():
        margin_text = "-" if margin is None else f"{margin:.1f}"
        average_text = "-" if average is None else f"{average:,.2f}"
        lines.append(
            f"{month:<9}{net:>14,.2f}{margin_text:>10}{tickets:>9,}"
            f"{average_text:>12}{returns:>12,.2f}"
        )
    return "\n".join(lines)
