WITH totals AS (
    SELECT customer_id, sum(amount_cents) AS revenue
    FROM orders
    WHERE customer_id BETWEEN 100 AND 199 AND status = 'paid'
    GROUP BY customer_id
)
SELECT c.region, c.id, t.revenue,
       dense_rank() OVER (PARTITION BY c.region ORDER BY t.revenue DESC) AS place
FROM totals t JOIN customers c ON c.id = t.customer_id
ORDER BY c.region, place, c.id
