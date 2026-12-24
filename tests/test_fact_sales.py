from decimal import Decimal

import pytest

from salesstar.pipeline import build, run_checks
from tests.conftest import PRODUCTS, sale

D = Decimal


def fact(con, columns):
    return con.execute(f"SELECT {columns} FROM fact_sales ORDER BY ticket_key, line_number")


def test_amounts_exclude_igv(raw):
    raw.month(sales=[sale(quantity="2", price="23.60", discount="4.72")])
    row = fact(
        build(raw.path), "quantity, discount_amount, net_sales_amount, igv_amount, cost_amount"
    ).fetchone()
    assert row == (D("2.000"), D("4.72"), D("36.00"), D("6.48"), D("30.00"))


def test_exempt_product_sold_by_weight(raw):
    raw.month(sales=[sale(sku="F1", quantity="0.755", price="9.90")])
    row = fact(build(raw.path), "net_sales_amount, igv_amount, cost_amount").fetchone()
    # 0.755 kg x 9.90 = 7.4745 and 0.755 kg x 6.00 = 4.53
    assert row == (D("7.47"), D("0.00"), D("4.53"))


def test_half_cent_line_rounds_up(raw):
    raw.month(sales=[sale(sku="F1", quantity="0.5", price="0.25")])
    assert fact(build(raw.path), "net_sales_amount").fetchone() == (D("0.13"),)


def test_return_is_negative_in_every_measure(raw):
    raw.month(sales=[sale(), sale("NC01-1", kind="RETURN", price="11.80")])
    rows = fact(
        build(raw.path), "is_return, quantity, net_sales_amount, igv_amount, cost_amount"
    ).fetchall()
    assert rows == [
        (False, D("1.000"), D("20.00"), D("3.60"), D("15.00")),
        (True, D("-1.000"), D("-10.00"), D("-1.80"), D("-15.00")),
    ]


def test_unknown_codes_keep_the_amount(raw):
    raw.month(sales=[sale(store="T99", sku="ZZ", promotion="P9", payment="BITCOIN")])
    row = fact(
        build(raw.path),
        "store_key, product_key, promotion_key, payment_method_key, net_sales_amount, cost_amount",
    ).fetchone()
    assert row == (-1, -1, -1, -1, D("20.00"), None)


def test_literal_na_code_does_not_match_the_unknown_member_twice(raw):
    raw.month(sales=[sale(store="N/A", sku="N/A", promotion="NONE", payment="N/A")])
    row = fact(build(raw.path), "store_key, product_key, promotion_key, payment_method_key")
    assert row.fetchall() == [(-1, -1, -1, -1)]


def test_no_promotion_is_not_unknown(raw):
    raw.month(sales=[sale(), sale("B001-2", promotion="P1")])
    assert fact(build(raw.path), "promotion_key").fetchall() == [(0,), (1,)]


def test_product_sold_before_reaching_the_master_resolves_without_cost(raw):
    raw.month("2026-09", products=PRODUCTS[1:], sales=[sale(sold_at="2026-09-10 09:00:00")])
    raw.month("2026-10", sales=[sale("B001-2")])
    rows = (
        build(raw.path)
        .execute(
            "SELECT date_key, sku, cost_amount FROM fact_sales JOIN dim_product "
            "USING (product_key) ORDER BY date_key"
        )
        .fetchall()
    )
    assert rows == [(20260910, "A1", None), (20261005, "A1", D("15.00"))]


def test_cost_is_the_one_known_that_month(raw):
    dearer = PRODUCTS[0].replace("15.00", "16.50")
    raw.month("2026-08", sales=[sale(sold_at="2026-08-10 09:00:00")])
    raw.month("2026-09", products=[], sales=[sale("B001-2", sold_at="2026-09-10 09:00:00")])
    raw.month("2026-10", products=[dearer], sales=[sale("B001-3")])
    costs = fact(build(raw.path), "cost_amount").fetchall()
    assert costs == [(D("15.00"),), (D("15.00"),), (D("16.50"),)]


def test_rejected_lines_stay_out(raw):
    raw.month(sales=[sale(), sale(), sale("B001-2", quantity="0")])
    assert fact(build(raw.path), "ticket_number").fetchall() == [("B001-1",)]


def test_month_without_sales_builds_an_empty_fact(raw):
    assert fact(build(raw.month().path), "ticket_key").fetchall() == []


@pytest.mark.parametrize(
    ("damage", "check"),
    [
        ("DELETE FROM fact_sales WHERE line_number = 2", "fact_loses_or_repeats_lines"),
        ("UPDATE fact_sales SET igv_amount = igv_amount + 0.01", "fact_amount_differs_from_source"),
        ("UPDATE fact_sales SET store_key = 77", "fact_orphan_key"),
        ("INSERT INTO dim_product SELECT * FROM dim_product", "dimension_duplicate_key"),
        (
            "UPDATE dim_store SET valid_to = '2026-01-01' WHERE store_key = 1",
            "dimension_versions_not_contiguous",
        ),
    ],
)
def test_model_checks_detect_damage(raw, damage, check):
    con = build(raw.month(sales=[sale(), sale(line=2)]).path)
    assert run_checks(con, "model") == []
    con.execute(damage)
    assert any(check in failure for failure in run_checks(con, "model"))
