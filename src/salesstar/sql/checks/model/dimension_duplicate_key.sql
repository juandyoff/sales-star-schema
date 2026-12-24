SELECT 'date' AS dimension, date_key AS key FROM dim_date GROUP BY ALL HAVING count(*) > 1
UNION ALL
SELECT 'store', store_key FROM dim_store GROUP BY ALL HAVING count(*) > 1
UNION ALL
SELECT 'product', product_key FROM dim_product GROUP BY ALL HAVING count(*) > 1
UNION ALL
SELECT 'promotion', promotion_key FROM dim_promotion GROUP BY ALL HAVING count(*) > 1
UNION ALL
SELECT 'payment_method', payment_method_key
FROM dim_payment_method GROUP BY ALL HAVING count(*) > 1
