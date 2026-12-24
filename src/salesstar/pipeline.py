"""Run the SQL that turns monthly extracts into the star schema."""

from pathlib import Path

import duckdb

from salesstar.extracts import ExtractError, find_extracts, load_raw

SQL_DIR = Path(__file__).parent / "sql"


def build(raw_dir: Path) -> duckdb.DuckDBPyConnection:
    """Rebuild the model in memory from every extract."""
    con = duckdb.connect()
    load_raw(con, find_extracts(raw_dir))
    run_script(con, "01_staging.sql")
    failures = run_checks(con, "source")
    if failures:
        raise ExtractError("master data is not usable:\n" + "\n".join(failures))
    return con


def run_script(con: duckdb.DuckDBPyConnection, name: str) -> None:
    con.execute((SQL_DIR / name).read_text(encoding="utf-8"))


def run_checks(con: duckdb.DuckDBPyConnection, group: str) -> list[str]:
    """Each check file selects offending rows; describe the ones that return any."""
    failures = []
    for path in sorted((SQL_DIR / "checks" / group).glob("*.sql")):
        result = con.execute(path.read_text(encoding="utf-8"))
        columns = [column[0] for column in result.description]
        rows = result.fetchall()
        if rows:
            first = ", ".join(f"{c}={v}" for c, v in zip(columns, rows[0], strict=True))
            failures.append(f"  {path.stem}: {len(rows)} row(s), first: {first}")
    return failures
