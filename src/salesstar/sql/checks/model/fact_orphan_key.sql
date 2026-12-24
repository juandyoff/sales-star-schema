SELECT 'date' AS dimension, date_key AS key FROM fact_sales ANTI JOIN dim_date USING (date_key)
UNION ALL
SELECT 'store', store_key FROM fact_sales ANTI JOIN dim_store USING (store_key)
UNION ALL
SELECT 'product', product_key FROM fact_sales ANTI JOIN dim_product USING (product_key)
UNION ALL
SELECT 'promotion', promotion_key FROM fact_sales ANTI JOIN dim_promotion USING (promotion_key)
UNION ALL
SELECT 'payment_method', payment_method_key
FROM fact_sales ANTI JOIN dim_payment_method USING (payment_method_key)
