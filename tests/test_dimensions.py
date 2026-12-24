from datetime import date

import pytest

from salesstar.holidays import easter, holidays
from salesstar.pipeline import build
from tests.conftest import PRODUCTS, STORES, sale

REMODELED = STORES[0].replace("Express", "Supermercado").replace(",300,", ",900,")


def store_versions(con):
    return con.execute(
        "SELECT format, valid_from, valid_to, is_current FROM dim_store "
        "WHERE store_key > 0 ORDER BY valid_from"
    ).fetchall()


@pytest.mark.parametrize(
    ("year", "sunday"),
    [(2024, date(2024, 3, 31)), (2025, date(2025, 4, 20)), (2026, date(2026, 4, 5))],
)
def test_easter(year, sunday):
    assert easter(year) == sunday


def test_holy_week_and_fixed_holidays():
    days = holidays(2026)
    assert days[date(2026, 4, 2)] == "Jueves Santo"
    assert days[date(2026, 4, 3)] == "Viernes Santo"
    assert days[date(2026, 7, 28)] == "Fiestas Patrias"
    assert len(days) == 16


def test_calendar_covers_whole_years(raw):
    raw.month("2025-11").month("2026-02")
    con = build(raw.path)
    assert con.execute("SELECT min(date), max(date), count(*) FROM dim_date").fetchone() == (
        date(2025, 1, 1),
        date(2026, 12, 31),
        730,
    )
    assert con.execute(
        "SELECT date_key, month_name, weekday_name, is_weekend, holiday_name "
        "FROM dim_date WHERE date = '2025-11-01'"
    ).fetchone() == (20251101, "Nov", "Sáb", True, "Todos los Santos")


def test_changed_store_opens_a_new_version(raw):
    raw.month("2026-08").month("2026-09").month("2026-10", stores=[REMODELED])
    assert store_versions(build(raw.path)) == [
        ("Express", date(1900, 1, 1), date(2026, 9, 30), False),
        ("Supermercado", date(2026, 10, 1), date(9999, 12, 31), True),
    ]


def test_attribute_that_changes_back_gets_a_third_version(raw):
    raw.month("2026-08").month("2026-09", stores=[REMODELED]).month("2026-10")
    assert [row[0] for row in store_versions(build(raw.path))] == [
        "Express",
        "Supermercado",
        "Express",
    ]


def test_store_dropped_from_the_master_keeps_its_last_version(raw):
    raw.month("2026-09").month("2026-10", stores=[])
    assert store_versions(build(raw.path)) == [
        ("Express", date(1900, 1, 1), date(9999, 12, 31), True)
    ]


def test_cost_change_does_not_open_a_product_version(raw):
    cheaper = PRODUCTS[0].replace("15.00", "14.10")
    raw.month("2026-09").month("2026-10", products=[cheaper])
    con = build(raw.path)
    assert con.execute("SELECT count(*) FROM dim_product WHERE sku = 'A1'").fetchone() == (1,)


def test_promotion_rename_overwrites_the_past(raw):
    raw.month("2026-09").month("2026-10", promotions=["P1,Cyber Wow,Percentage"])
    con = build(raw.path)
    names = con.execute("SELECT name FROM dim_promotion WHERE promotion_key > 0").fetchall()
    assert names == [("Cyber Wow",)]


def test_sales_keep_the_store_format_of_their_date(raw):
    raw.month("2026-09", sales=[sale(sold_at="2026-09-30 23:59:59")])
    raw.month("2026-10", stores=[REMODELED], sales=[sale("B001-2", sold_at="2026-10-01 00:00:00")])
    rows = (
        build(raw.path)
        .execute("SELECT date_key, format FROM fact_sales JOIN dim_store USING (store_key)")
        .fetchall()
    )
    assert sorted(rows) == [(20260930, "Express"), (20261001, "Supermercado")]
