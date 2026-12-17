SELECT id, created_at FROM orders
WHERE status = 'pending'
ORDER BY created_at LIMIT 50
