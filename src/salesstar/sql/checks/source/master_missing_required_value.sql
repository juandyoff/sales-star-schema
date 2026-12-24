SELECT 'stores' AS source, extract_month, file_line
FROM stg_stores
WHERE store_id IS NULL OR name IS NULL OR format IS NULL OR district IS NULL OR region IS NULL
    OR area_m2 IS NULL OR area_m2 <= 0 OR opened_on IS NULL
UNION ALL
SELECT 'products', extract_month, file_line
FROM stg_products
WHERE sku IS NULL OR description IS NULL OR category IS NULL OR subcategory IS NULL
    OR brand IS NULL OR igv_affected IS NULL OR unit_cost IS NULL OR unit_cost < 0
UNION ALL
SELECT 'promotions', extract_month, file_line
FROM stg_promotions
WHERE promotion_id IS NULL OR name IS NULL OR mechanic IS NULL
