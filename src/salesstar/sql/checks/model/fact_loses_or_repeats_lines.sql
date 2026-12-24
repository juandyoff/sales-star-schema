SELECT accepted, loaded
FROM (SELECT count(*) AS accepted FROM stg_sales WHERE reject_reason IS NULL)
CROSS JOIN (SELECT count(*) AS loaded FROM fact_sales)
WHERE accepted <> loaded
