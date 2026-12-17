SELECT id, created_at, amount_cents
FROM orders WHERE customer_id = 42
ORDER BY created_at DESC LIMIT 20
