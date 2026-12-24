-- Type the raw text. Master data keeps failed casts as NULL so the source checks can name them;
-- sales lines get a reject_reason instead.

CREATE TABLE stg_stores AS
SELECT
    extract_month,
    file_line,
    store_id,
    name,
    format,
    district,
    region,
    TRY_CAST(area_m2 AS INTEGER) AS area_m2,
    TRY_CAST(opened_on AS DATE) AS opened_on
FROM raw_stores;

CREATE TABLE stg_products AS
SELECT
    extract_month,
    file_line,
    sku,
    description,
    category,
    subcategory,
    brand,
    CASE upper(igv_affected) WHEN 'S' THEN true WHEN 'N' THEN false END AS igv_affected,
    TRY_CAST(unit_cost AS DECIMAL(12, 4)) AS unit_cost
FROM raw_products;

CREATE TABLE stg_promotions AS
SELECT extract_month, file_line, promotion_id, name, mechanic
FROM raw_promotions;

CREATE TABLE stg_sales AS
WITH typed AS (
    SELECT
        extract_month,
        file_line,
        store_id,
        ticket_number,
        TRY_CAST(line AS INTEGER) AS line_number,
        TRY_CAST(sold_at AS TIMESTAMP) AS sold_at,
        upper(ticket_type) AS ticket_type,
        sku,
        TRY_CAST(quantity AS DECIMAL(12, 3)) AS quantity,
        TRY_CAST(unit_price AS DECIMAL(12, 4)) AS unit_price,
        TRY_CAST(coalesce(discount_amount, '0') AS DECIMAL(12, 2)) AS discount_amount,
        promotion_id,
        upper(payment_method) AS payment_method
    FROM raw_sales
),
validated AS (
    SELECT
        *,
        CAST(round(quantity * unit_price, 2) AS DECIMAL(14, 2)) AS list_amount,
        CASE
            WHEN store_id IS NULL OR ticket_number IS NULL OR line_number IS NULL
                THEN 'missing ticket identifier'
            WHEN sold_at IS NULL THEN 'invalid date'
            WHEN date_trunc('month', sold_at) <> extract_month THEN 'date outside extract month'
            WHEN ticket_type IS NULL OR ticket_type NOT IN ('SALE', 'RETURN')
                THEN 'unknown ticket type'
            WHEN quantity IS NULL OR quantity <= 0 THEN 'invalid quantity'
            WHEN unit_price IS NULL OR unit_price < 0 THEN 'invalid price'
            WHEN discount_amount IS NULL OR discount_amount < 0
                OR discount_amount > round(quantity * unit_price, 2)
                THEN 'invalid discount'
        END AS invalid_reason
    FROM typed
)
SELECT
    * EXCLUDE (invalid_reason),
    CASE
        WHEN invalid_reason IS NOT NULL THEN invalid_reason
        WHEN row_number() OVER (
            PARTITION BY store_id, ticket_number, line_number, invalid_reason IS NULL
            ORDER BY extract_month, file_line
        ) > 1 THEN 'duplicate line'
    END AS reject_reason
FROM validated;
