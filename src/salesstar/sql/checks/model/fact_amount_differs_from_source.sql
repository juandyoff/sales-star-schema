SELECT source_amount, fact_amount
FROM (
    SELECT coalesce(sum(CASE ticket_type WHEN 'RETURN' THEN -1 ELSE 1 END
        * (list_amount - discount_amount)), 0) AS source_amount
    FROM stg_sales
    WHERE reject_reason IS NULL
)
CROSS JOIN (
    SELECT coalesce(sum(net_sales_amount + igv_amount), 0) AS fact_amount FROM fact_sales
)
WHERE source_amount <> fact_amount
