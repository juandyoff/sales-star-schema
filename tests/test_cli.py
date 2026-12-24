import csv

import duckdb
import pytest

from salesstar import cli, pipeline
from salesstar.export import TABLES
from tests.conftest import sale


def test_writes_every_table_and_the_rejected_lines(raw, tmp_path, capsys):
    raw.month(sales=[sale(), sale("B001-2", quantity="0"), sale("B001-3", sku="ZZ")])
    out = tmp_path / "out"

    assert cli.main([str(raw.path), "-o", str(out)]) == 0

    assert sorted(path.name for path in out.iterdir()) == sorted(
        [*(f"{table}.parquet" for table in TABLES), "rejected_sales.csv"]
    )
    fact = duckdb.read_parquet(str(out / "fact_sales.parquet"))
    assert fact.shape[0] == 2
    assert str(dict(zip(fact.columns, fact.types, strict=True))["net_sales_amount"]) == (
        "DECIMAL(14,2)"
    )
    with (out / "rejected_sales.csv").open(encoding="utf-8") as file:
        (row,) = csv.DictReader(file)
    assert (row["extract_month"], row["file_line"], row["reject_reason"], row["quantity"]) == (
        "2026-10",
        "3",
        "invalid quantity",
        "0",
    )
    text = capsys.readouterr().out
    assert "Rejected lines: 1" in text
    assert "Lines with an unknown code: 1 (S/ 20.00)" in text
    assert "2026-10           40.00      25.0        2       20.00        0.00" in text


def test_running_twice_gives_the_same_model(raw, tmp_path):
    raw.month(sales=[sale(), sale("B001-2", sku="F1")])
    out = tmp_path / "out"
    contents = []
    for _ in range(2):
        assert cli.main([str(raw.path), "-o", str(out)]) == 0
        contents.append(
            [duckdb.read_parquet(str(out / f"{table}.parquet")).fetchall() for table in TABLES]
        )
    assert contents[0] == contents[1]


def test_month_with_only_returns(raw, tmp_path, capsys):
    raw.month(sales=[sale(kind="RETURN", sku="ZZ")])
    assert cli.main([str(raw.path), "-o", str(tmp_path / "out")]) == 0
    assert "2026-10          -20.00         -        0           -       20.00" in (
        capsys.readouterr().out
    )


def test_folders_from_the_environment(raw, tmp_path, monkeypatch):
    raw.month(sales=[sale()])
    monkeypatch.setenv("SALES_RAW_DIR", str(raw.path))
    monkeypatch.setenv("SALES_OUTPUT_DIR", str(tmp_path / "env-out"))
    assert cli.main([]) == 0
    assert (tmp_path / "env-out" / "fact_sales.parquet").is_file()


def test_bad_extract_is_reported_without_a_traceback(tmp_path, capsys):
    assert cli.main([str(tmp_path / "nope")]) == 1
    assert "error: extract folder not found" in capsys.readouterr().err


@pytest.mark.parametrize("failing_group", ["source", "model"])
def test_failed_check_leaves_the_published_files_alone(
    raw, tmp_path, monkeypatch, capsys, failing_group
):
    raw.month(sales=[sale()])
    out = tmp_path / "out"
    assert cli.main([str(raw.path), "-o", str(out)]) == 0
    before = (out / "fact_sales.parquet").read_bytes()

    raw.month(sales=[sale(), sale("B001-2")])
    monkeypatch.setattr(
        pipeline, "run_checks", lambda con, group: ["  broken"] if group == failing_group else []
    )
    assert cli.main([str(raw.path), "-o", str(out)]) == 1
    assert "broken" in capsys.readouterr().err
    assert (out / "fact_sales.parquet").read_bytes() == before
