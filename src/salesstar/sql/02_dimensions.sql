-- Key -1 is the unknown member: a sale whose code is missing from the master data keeps its
-- amount and lands there instead of being dropped by the join.

-- Whole calendar years, which DAX time intelligence needs.
CREATE TABLE dim_date AS
WITH bounds AS (
    SELECT
        date_trunc('year', min(extract_month)) AS first_day,
        date_trunc('year', max(extract_month)) + INTERVAL 1 YEAR - INTERVAL 1 DAY AS last_day
    FROM raw_stores
),
days AS (
    SELECT CAST(unnest(generate_series(first_day, last_day, INTERVAL 1 DAY)) AS DATE) AS date
    FROM bounds
)
SELECT
    CAST(strftime(date, '%Y%m%d') AS INTEGER) AS date_key,
    date,
    CAST(year(date) AS SMALLINT) AS year,
    CAST(quarter(date) AS TINYINT) AS quarter,
    CAST(month(date) AS TINYINT) AS month,
    strftime(date, '%Y-%m') AS year_month,
    ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Set', 'Oct', 'Nov', 'Dic'][
        month(date)
    ] AS month_name,
    CAST(isodow(date) AS TINYINT) AS weekday,
    ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'][isodow(date)] AS weekday_name,
    isodow(date) >= 6 AS is_weekend,
    h.name IS NOT NULL AS is_holiday,
    h.name AS holiday_name
FROM days
LEFT JOIN holidays AS h USING (date)
ORDER BY date;

-- Type 2: a new version starts in the first extract where a tracked attribute changed.
-- The first version is open to the past so a sale that precedes its master record still resolves.
CREATE TABLE dim_store AS
WITH compared AS (
    SELECT
        *,
        hash(name, format, district, region, area_m2, opened_on) AS attributes,
        lag(attributes) OVER (PARTITION BY store_id ORDER BY extract_month) AS previous
    FROM stg_stores
),
versions AS (
    SELECT
        * EXCLUDE (attributes, previous),
        CASE WHEN previous IS NULL THEN DATE '1900-01-01' ELSE extract_month END AS valid_from
    FROM compared
    WHERE previous IS DISTINCT FROM attributes
),
ranged AS (
    SELECT
        *,
        lead(valid_from) OVER (PARTITION BY store_id ORDER BY valid_from) AS next_from
    FROM versions
)
SELECT
    CAST(row_number() OVER (ORDER BY store_id, valid_from) AS INTEGER) AS store_key,
    store_id,
    name,
    format,
    district,
    region,
    area_m2,
    opened_on,
    valid_from,
    coalesce(next_from - 1, DATE '9999-12-31') AS valid_to,
    next_from IS NULL AS is_current
FROM ranged
UNION ALL
SELECT -1, 'N/A', 'Unknown', 'Unknown', 'Unknown', 'Unknown', NULL, NULL,
    DATE '1900-01-01', DATE '9999-12-31', true
ORDER BY store_key;

-- unit_cost moves almost every month, so it goes to the fact table and does not open versions.
CREATE TABLE dim_product AS
WITH compared AS (
    SELECT
        *,
        hash(description, category, subcategory, brand, igv_affected) AS attributes,
        lag(attributes) OVER (PARTITION BY sku ORDER BY extract_month) AS previous
    FROM stg_products
),
versions AS (
    SELECT
        * EXCLUDE (attributes, previous),
        CASE WHEN previous IS NULL THEN DATE '1900-01-01' ELSE extract_month END AS valid_from
    FROM compared
    WHERE previous IS DISTINCT FROM attributes
),
ranged AS (
    SELECT
        *,
        lead(valid_from) OVER (PARTITION BY sku ORDER BY valid_from) AS next_from
    FROM versions
)
SELECT
    CAST(row_number() OVER (ORDER BY sku, valid_from) AS INTEGER) AS product_key,
    sku,
    description,
    category,
    subcategory,
    brand,
    igv_affected,
    valid_from,
    coalesce(next_from - 1, DATE '9999-12-31') AS valid_to,
    next_from IS NULL AS is_current
FROM ranged
UNION ALL
SELECT -1, 'N/A', 'Unknown', 'Unknown', 'Unknown', 'Unknown', true,
    DATE '1900-01-01', DATE '9999-12-31', true
ORDER BY product_key;

-- Type 1: a corrected promotion name should also show on past sales.
CREATE TABLE dim_promotion AS
WITH latest AS (
    SELECT promotion_id, name, mechanic
    FROM stg_promotions
    QUALIFY row_number() OVER (PARTITION BY promotion_id ORDER BY extract_month DESC) = 1
)
SELECT
    CAST(row_number() OVER (ORDER BY promotion_id) AS INTEGER) AS promotion_key,
    promotion_id,
    name,
    mechanic
FROM latest
UNION ALL
SELECT 0, 'NONE', 'No promotion', 'None'
UNION ALL
SELECT -1, 'N/A', 'Unknown', 'Unknown'
ORDER BY promotion_key;

CREATE TABLE dim_payment_method AS
SELECT * FROM (VALUES
    (-1, 'N/A', 'Unknown', 'Unknown'),
    (1, 'CASH', 'Cash', 'Cash'),
    (2, 'DEBIT', 'Debit card', 'Card'),
    (3, 'CREDIT', 'Credit card', 'Card'),
    (4, 'YAPE', 'Yape', 'Digital wallet'),
    (5, 'PLIN', 'Plin', 'Digital wallet')
) AS t (payment_method_key, payment_method_code, name, method_group);
