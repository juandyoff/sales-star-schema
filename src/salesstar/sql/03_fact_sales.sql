-- Grain: one accepted ticket line. Returns carry negative quantity and amounts, so plain sums
-- are already net of returns.
CREATE TABLE fact_sales AS
WITH resolved AS (
    SELECT
        s.*,
        CAST(s.sold_at AS DATE) AS sale_date,
        CASE s.ticket_type WHEN 'RETURN' THEN -1 ELSE 1 END AS sign,
        coalesce(st.store_key, -1) AS store_key,
        coalesce(p.product_key, -1) AS product_key,
        -- An unknown product is taxed: assuming an exemption would overstate net sales.
        coalesce(p.igv_affected, true) AS igv_affected,
        CASE WHEN s.promotion_id IS NULL THEN 0 ELSE coalesce(pr.promotion_key, -1) END
            AS promotion_key,
        coalesce(pm.payment_method_key, -1) AS payment_method_key,
        c.unit_cost
    FROM stg_sales AS s
    LEFT JOIN dim_store AS st
        ON st.store_id = s.store_id AND st.store_key > 0
        AND CAST(s.sold_at AS DATE) BETWEEN st.valid_from AND st.valid_to
    LEFT JOIN dim_product AS p
        ON p.sku = s.sku AND p.product_key > 0
        AND CAST(s.sold_at AS DATE) BETWEEN p.valid_from AND p.valid_to
    LEFT JOIN dim_promotion AS pr
        ON pr.promotion_id = s.promotion_id AND pr.promotion_key > 0
    LEFT JOIN dim_payment_method AS pm
        ON pm.payment_method_code = s.payment_method AND pm.payment_method_key > 0
    -- Latest cost known at the month of the sale; stays NULL when there is none yet.
    ASOF LEFT JOIN stg_products AS c
        ON c.sku = s.sku AND s.extract_month >= c.extract_month
    WHERE s.reject_reason IS NULL
),
priced AS (
    SELECT
        *,
        CAST(list_amount - discount_amount AS DECIMAL(14, 2)) AS paid_amount,
        -- Paid amounts include IGV (18 %). In cents, paid / 1.18 = paid * 50 / 59, which can
        -- never end in exactly half a cent, so rounding the floating point quotient is safe.
        CAST(
            CASE WHEN igv_affected THEN round(paid_amount / 1.18, 2) ELSE paid_amount END
            AS DECIMAL(14, 2)
        ) AS net_amount
    FROM resolved
)
SELECT
    CAST(strftime(sale_date, '%Y%m%d') AS INTEGER) AS date_key,
    store_key,
    product_key,
    promotion_key,
    payment_method_key,
    CAST(dense_rank() OVER (ORDER BY store_id, ticket_number) AS INTEGER) AS ticket_key,
    ticket_number,
    line_number,
    CAST(hour(sold_at) AS TINYINT) AS sale_hour,
    ticket_type = 'RETURN' AS is_return,
    CAST(sign * quantity AS DECIMAL(12, 3)) AS quantity,
    CAST(sign * discount_amount AS DECIMAL(14, 2)) AS discount_amount,
    CAST(sign * net_amount AS DECIMAL(14, 2)) AS net_sales_amount,
    CAST(sign * (paid_amount - net_amount) AS DECIMAL(14, 2)) AS igv_amount,
    CAST(sign * round(quantity * unit_cost, 2) AS DECIMAL(14, 2)) AS cost_amount
FROM priced
ORDER BY date_key, ticket_key, line_number;
