import pytest

from salesstar.extracts import ExtractError
from salesstar.pipeline import build
from tests.conftest import PRODUCTS, STORES, sale


def reasons(con):
    return dict(con.execute("SELECT file_line, reject_reason FROM stg_sales").fetchall())


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        (sale(ticket=""), "missing ticket identifier"),
        (sale(line="x"), "missing ticket identifier"),
        (sale(sold_at="2026-13-40"), "invalid date"),
        (sale(sold_at="2026-09-30 23:59:59"), "date outside extract month"),
        (sale(kind="VOID"), "unknown ticket type"),
        (sale(kind=""), "unknown ticket type"),
        (sale(quantity="0"), "invalid quantity"),
        (sale(quantity="-2"), "invalid quantity"),
        (sale(price="S/ 10"), "invalid price"),
        (sale(price=""), "invalid price"),
        (sale(discount="23.61"), "invalid discount"),
        (sale(discount="-1"), "invalid discount"),
        (sale(), None),
        (sale(discount=""), None),
        (sale(discount="23.60"), None),
        (sale(kind="return"), None),
    ],
)
def test_sales_line_validation(raw, line, reason):
    raw.month(sales=[line])
    assert reasons(build(raw.path)) == {2: reason}


def test_repeated_line_keeps_the_first_valid_one(raw):
    raw.month(sales=[sale(quantity="0"), sale(), sale()])
    assert reasons(build(raw.path)) == {2: "invalid quantity", 3: None, 4: "duplicate line"}


def test_same_ticket_number_in_another_store_is_not_a_duplicate(raw):
    raw.month(sales=[sale(), sale(store="T02")])
    assert reasons(build(raw.path)) == {2: None, 3: None}


def test_missing_folder(tmp_path):
    with pytest.raises(ExtractError, match="extract folder not found"):
        build(tmp_path / "nope")


def test_folder_without_months(tmp_path):
    (tmp_path / "2026-13").mkdir()
    with pytest.raises(ExtractError, match="no YYYY-MM folders"):
        build(tmp_path)


def test_missing_file(raw):
    raw.month()
    (raw.path / "2026-10" / "stores.csv").unlink()
    with pytest.raises(ExtractError, match=r"2026-10/stores\.csv: file is missing"):
        build(raw.path)


def test_missing_column(raw):
    raw.month()
    (raw.path / "2026-10" / "promotions.csv").write_text("promotion_id,name\nP1,Cyber\n")
    with pytest.raises(ExtractError, match=r"promotions\.csv: missing columns mechanic"):
        build(raw.path)


def test_truncated_row_names_the_file(raw):
    raw.month(sales=[sale(), "T01,B001-2,1"])
    with pytest.raises(ExtractError, match=r"2026-10/sales\.csv"):
        build(raw.path)


def test_duplicate_master_code_stops_the_load(raw):
    raw.month(products=[PRODUCTS[0], PRODUCTS[0]])
    with pytest.raises(ExtractError, match="master_duplicate_code.*code=A1"):
        build(raw.path)


@pytest.mark.parametrize("area", ["", "0", "abc"])
def test_unusable_master_value_stops_the_load(raw, area):
    raw.month(stores=[STORES[0].replace(",300,", f",{area},")])
    with pytest.raises(ExtractError, match="master_missing_required_value.*source=stores"):
        build(raw.path)
