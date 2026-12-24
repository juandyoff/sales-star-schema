WITH versions AS (
    SELECT 'store' AS dimension, store_id AS code, valid_from, valid_to, is_current FROM dim_store
    UNION ALL
    SELECT 'product', sku, valid_from, valid_to, is_current FROM dim_product
),
ordered AS (
    SELECT
        *,
        lead(valid_from) OVER (PARTITION BY dimension, code ORDER BY valid_from) AS next_from
    FROM versions
)
SELECT dimension, code, valid_from, valid_to
FROM ordered
WHERE valid_to IS DISTINCT FROM coalesce(next_from - 1, DATE '9999-12-31')
    OR is_current <> (next_from IS NULL)
