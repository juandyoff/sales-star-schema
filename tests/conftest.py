from pathlib import Path

import pytest

from salesstar.extracts import SOURCES

STORES = ["T01,Lima Centro,Express,Lima,Lima,300,2020-01-15"]
PRODUCTS = [
    "A1,Arroz 5 kg,Abarrotes,Arroz,Costeño,S,15.00",
    "F1,Palta fuerte kg,Frescos,Frutas,Granel,N,6.00",
]
PROMOTIONS = ["P1,Cyber Days,Percentage"]


def sale(
    ticket="B001-1",
    line=1,
    sold_at="2026-10-05 10:30:00",
    kind="SALE",
    sku="A1",
    quantity="1",
    price="23.60",
    discount="0",
    promotion="",
    payment="CASH",
    store="T01",
) -> str:
    return (
        f"{store},{ticket},{line},{sold_at},{kind},{sku},{quantity},{price},"
        f"{discount},{promotion},{payment}"
    )


class RawFolder:
    def __init__(self, path: Path):
        self.path = path

    def month(
        self, month="2026-10", sales=(), stores=STORES, products=PRODUCTS, promotions=PROMOTIONS
    ) -> "RawFolder":
        folder = self.path / month
        folder.mkdir(parents=True, exist_ok=True)
        rows = {"stores": stores, "products": products, "promotions": promotions, "sales": sales}
        for source, columns in SOURCES.items():
            lines = [",".join(columns), *rows[source]]
            (folder / f"{source}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return self


@pytest.fixture
def raw(tmp_path) -> RawFolder:
    return RawFolder(tmp_path / "raw")
