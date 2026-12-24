SELECT 'stores' AS source, extract_month, store_id AS code
FROM stg_stores GROUP BY ALL HAVING count(*) > 1
UNION ALL
SELECT 'products', extract_month, sku
FROM stg_products GROUP BY ALL HAVING count(*) > 1
UNION ALL
SELECT 'promotions', extract_month, promotion_id
FROM stg_promotions GROUP BY ALL HAVING count(*) > 1
