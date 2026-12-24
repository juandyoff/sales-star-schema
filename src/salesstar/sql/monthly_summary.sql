SELECT
    d.year_month AS month,
    sum(f.net_sales_amount) AS net_sales,
    -- Lines without a known cost are left out of the margin instead of counting as pure profit.
    round(
        100 * sum(f.net_sales_amount - f.cost_amount)
        / nullif(sum(f.net_sales_amount) FILTER (WHERE f.cost_amount IS NOT NULL), 0),
        1
    ) AS margin_pct,
    count(DISTINCT f.ticket_key) FILTER (WHERE NOT f.is_return) AS tickets,
    round(
        sum(f.net_sales_amount) FILTER (WHERE NOT f.is_return)
        / nullif(count(DISTINCT f.ticket_key) FILTER (WHERE NOT f.is_return), 0),
        2
    ) AS average_ticket,
    coalesce(-sum(f.net_sales_amount) FILTER (WHERE f.is_return), 0) AS returns
FROM fact_sales AS f
JOIN dim_date AS d USING (date_key)
GROUP BY d.year_month
ORDER BY d.year_month
