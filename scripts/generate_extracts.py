"""Generate synthetic monthly extracts of an invented supermarket chain.

The chain, its stores and its prices are made up. The data includes what the model has to
cope with: a remodeled store, a reclassified product, a store opened mid-period, a product
sold before it reaches the master, unknown codes and invalid lines.
"""

import argparse
import csv
import random
from calendar import monthrange
from datetime import datetime
from pathlib import Path

from salesstar.extracts import SOURCES

FIRST, LAST = (2025, 10), (2026, 11)

# store_id, name, format, district, region, area_m2, opened_on, tickets per day
STORES = [
    ("T01", "Andina Miraflores", "Supermercado", "Miraflores", "Lima", 1400, "2014-05-10", 9),
    ("T02", "Andina La Molina", "Hipermercado", "La Molina", "Lima", 6200, "2011-11-24", 14),
    ("T03", "Andina Los Olivos", "Hipermercado", "Los Olivos", "Lima", 5800, "2016-07-02", 13),
    ("T04", "Andina Barranco", "Express", "Barranco", "Lima", 280, "2019-03-15", 5),
    ("T05", "Andina Arequipa", "Supermercado", "Cayma", "Arequipa", 1900, "2017-09-08", 8),
    ("T06", "Andina Trujillo", "Supermercado", "Trujillo", "La Libertad", 1750, "2018-04-20", 7),
    ("T07", "Andina Piura", "Supermercado", "Piura", "Piura", 1600, "2020-12-04", 6),
    ("T08", "Andina Cusco", "Express", "Wanchaq", "Cusco", 320, "2026-07-01", 5),
]

# sku, description, category, subcategory, brand, igv_affected, price with IGV, sold by weight
PRODUCTS = [
    ("100101", "Arroz extra 5 kg", "Abarrotes", "Arroz", "Valle Norte", "S", 24.90, False),
    ("100102", "Azúcar rubia 1 kg", "Abarrotes", "Azúcar", "Valle Norte", "S", 4.50, False),
    ("100103", "Aceite vegetal 900 ml", "Abarrotes", "Aceites", "Doña Clara", "S", 9.80, False),
    ("100104", "Fideos spaghetti 500 g", "Abarrotes", "Pastas", "Doña Clara", "S", 3.60, False),
    ("100105", "Atún en aceite 170 g", "Abarrotes", "Conservas", "Mar Azul", "S", 6.90, False),
    ("100106", "Barra de quinua 30 g", "Abarrotes", "Snacks", "Altura", "S", 3.20, False),
    ("200101", "Leche evaporada 400 g", "Lácteos", "Leches", "Pradera", "S", 4.40, False),
    ("200102", "Yogurt fresa 1 kg", "Lácteos", "Yogures", "Pradera", "S", 7.90, False),
    ("200103", "Queso fresco kg", "Lácteos", "Quesos", "Pradera", "S", 27.90, True),
    ("300101", "Papa amarilla kg", "Frescos", "Verduras", "Granel", "N", 5.90, True),
    ("300102", "Palta fuerte kg", "Frescos", "Frutas", "Granel", "N", 9.90, True),
    ("300103", "Plátano de seda kg", "Frescos", "Frutas", "Granel", "N", 3.80, True),
    ("300104", "Pollo entero kg", "Frescos", "Carnes", "Granel", "S", 11.50, True),
    ("400101", "Gaseosa 3 L", "Bebidas", "Gaseosas", "Chispa", "S", 11.90, False),
    ("400102", "Agua sin gas 2.5 L", "Bebidas", "Aguas", "Manantial", "S", 3.90, False),
    ("400103", "Cerveza lata pack 6", "Bebidas", "Cervezas", "Tres Picos", "S", 24.50, False),
    ("500101", "Detergente 2 kg", "Limpieza", "Lavandería", "Brillo", "S", 22.90, False),
    ("500102", "Papel higiénico x12", "Limpieza", "Papeles", "Suavel", "S", 17.90, False),
    ("500103", "Lavavajilla 800 g", "Limpieza", "Cocina", "Brillo", "S", 8.50, False),
    ("600101", "Panetón caja 900 g", "Panadería", "Panetones", "Doña Clara", "S", 26.90, False),
    ("600102", "Pan de molde 500 g", "Panadería", "Panes", "Altura", "S", 8.20, False),
]

# promotion_id, name, mechanic, discount rate, months it runs, category
PROMOTIONS = [
    ("PR01", "Miércoles fresco", "Porcentaje", 0.15, range(1, 13), "Frescos"),
    ("PR02", "Campaña navideña", "Porcentaje", 0.20, (11, 12), "Panadería"),
    ("PR03", "Aniversario", "Porcentaje", 0.10, (7,), "Abarrotes"),
]

MONTH_WEIGHT = {7: 1.15, 11: 1.10, 12: 1.45, 1: 0.90, 2: 0.88}
WEEKDAY_WEIGHT = (0.85, 0.85, 1.0, 0.9, 1.05, 1.35, 1.3)
HOUR_WEIGHT = {8: 2, 9: 4, 10: 6, 11: 8, 12: 8, 13: 6, 14: 5, 15: 5, 16: 6, 17: 8, 18: 11}
HOUR_WEIGHT |= {19: 12, 20: 9, 21: 4}
PAYMENTS = {"CASH": 27, "DEBIT": 24, "CREDIT": 19, "YAPE": 22, "PLIN": 8}

REMODEL_MONTH = "2026-06"
RECLASSIFY_MONTH = "2026-03"
LATE_SKU, LATE_SKU_SOLD, LATE_SKU_LISTED = "600102", "2026-04", "2026-05"
MISSING_SKU = "999001"


def months() -> list[tuple[int, int]]:
    start, end = (year * 12 + month - 1 for year, month in (FIRST, LAST))
    return [(index // 12, index % 12 + 1) for index in range(start, end + 1)]


def store_rows(month: str) -> list[list]:
    rows = []
    for *attributes, _ in STORES:
        store_id, name, store_format, district, region, area, opened_on = attributes
        if opened_on[:7] > month:
            continue
        if store_id == "T04" and month >= REMODEL_MONTH:
            store_format, area = "Supermercado", 950
        rows.append([store_id, name, store_format, district, region, area, opened_on])
    return rows


def product_rows(month: str, cost_factor: dict[str, float]) -> list[list]:
    rows = []
    for sku, description, category, subcategory, brand, igv_affected, price, _ in PRODUCTS:
        if sku == LATE_SKU and month < LATE_SKU_LISTED:
            continue
        if sku == "100106" and month >= RECLASSIFY_MONTH:
            category, subcategory = "Saludables", "Snacks"
        net_price = price / 1.18 if igv_affected == "S" else price
        cost = f"{net_price * cost_factor[sku]:.4f}"
        rows.append([sku, description, category, subcategory, brand, igv_affected, cost])
    return rows


class TicketWriter:
    def __init__(self, rng: random.Random):
        self.rng = rng
        self.last_number: dict[str, int] = {}

    def number(self, series: str) -> str:
        self.last_number[series] = self.last_number.get(series, 0) + 1
        return f"{series}-{self.last_number[series]:08d}"

    def month(self, year: int, month: int) -> list[list]:
        rows = []
        label = f"{year}-{month:02d}"
        for day in range(1, monthrange(year, month)[1] + 1):
            weekday = datetime(year, month, day).weekday()
            for store in STORES:
                if store[6] > f"{label}-{day:02d}":
                    continue
                growth = 1.08 if (year, month) >= (2026, 10) else 1.0
                expected = store[7] * WEEKDAY_WEIGHT[weekday] * MONTH_WEIGHT.get(month, 1) * growth
                for _ in range(max(1, round(self.rng.gauss(expected, expected**0.5)))):
                    rows += self.ticket(store[0], datetime(year, month, day), label)
        return rows

    def ticket(self, store_id: str, day: datetime, label: str) -> list[list]:
        rng = self.rng
        hour = rng.choices(list(HOUR_WEIGHT), HOUR_WEIGHT.values())[0]
        sold_at = day.replace(hour=hour, minute=rng.randrange(60), second=rng.randrange(60))
        payment = rng.choices(list(PAYMENTS), PAYMENTS.values())[0]
        number = self.number(f"B{store_id[1:]}1")
        catalog = [p for p in PRODUCTS if p[0] != LATE_SKU or label >= LATE_SKU_SOLD]
        weights = [
            (8 if day.month == 12 else 3 if day.month == 11 else 0.1) if p[0] == "600101" else 2
            for p in catalog
        ]
        chosen = {
            p[0]: p for p in rng.choices(catalog, weights, k=rng.choice((1, 2, 2, 3, 3, 4, 6)))
        }
        rows = []
        for line, product in enumerate(chosen.values(), start=1):
            sku, _, category, *_, price, by_weight = product
            quantity = (
                f"{rng.uniform(0.3, 2.5):.3f}" if by_weight else str(rng.choice((1, 1, 1, 2, 3)))
            )
            promotion, discount = "", 0.0
            for code, _, _, rate, active_months, promoted in PROMOTIONS:
                on_day = code != "PR01" or day.weekday() == 2
                if promoted == category and day.month in active_months and on_day:
                    promotion, discount = code, float(quantity) * price * rate
            rows.append(
                [store_id, number, line, sold_at, "SALE", sku, quantity, f"{price:.2f}"]
                + [f"{discount:.2f}", promotion, payment]
            )
        if rng.random() < 0.012:
            returned = list(rng.choice(rows))
            returned[1:5] = [self.number(f"N{store_id[1:]}1"), 1, sold_at, "RETURN"]
            rows.append(returned)
        return rows


def spoil(rows: list[list], rng: random.Random) -> None:
    """Damage a handful of lines the way a point-of-sale export does."""
    columns = SOURCES["sales"]
    damage = [
        ("quantity", "0"),
        ("unit_price", ""),
        ("sold_at", "00/00/0000"),
        ("discount_amount", "999.00"),
        ("sku", MISSING_SKU),
        ("payment_method", "VALE"),
    ]
    for row, (column, value) in zip(rng.sample(rows, len(damage)), damage, strict=True):
        row[columns.index(column)] = value
    # The same line sent twice.
    rows.append(list(rng.choice([row for row in rows if row[6] != "0" and row[7]])))


def write(folder: Path, source: str, rows: list[list]) -> None:
    with (folder / f"{source}.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(SOURCES[source])
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", nargs="?", type=Path, default=Path("data/raw"))
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    tickets = TicketWriter(rng)
    cost_factor = {product[0]: rng.uniform(0.66, 0.82) for product in PRODUCTS}
    promotions = [promotion[:3] for promotion in PROMOTIONS]
    for year, month in months():
        label = f"{year}-{month:02d}"
        folder = args.output / label
        folder.mkdir(parents=True, exist_ok=True)
        cost_factor = {sku: f * rng.uniform(0.99, 1.012) for sku, f in cost_factor.items()}
        sales = tickets.month(year, month)
        spoil(sales, rng)
        write(folder, "stores", store_rows(label))
        write(folder, "products", product_rows(label, cost_factor))
        write(folder, "promotions", promotions)
        write(folder, "sales", sales)
    print(f"{len(months())} extracts written to {args.output}")


if __name__ == "__main__":
    main()
