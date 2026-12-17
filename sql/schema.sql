CREATE TABLE customers (
    id integer PRIMARY KEY,
    region integer NOT NULL
);
CREATE TABLE orders (
    id integer PRIMARY KEY,
    customer_id integer NOT NULL REFERENCES customers,
    created_at timestamp NOT NULL,
    status text NOT NULL CHECK (status IN ('pending','paid','cancelled')),
    amount_cents integer NOT NULL CHECK (amount_cents > 0)
);
INSERT INTO customers SELECT i, i % 50 FROM generate_series(1, 10000) AS i;
INSERT INTO orders
SELECT i, 1 + (i * 7919::bigint % 10000),
       timestamp '2025-01-01' + i * interval '30 seconds',
       CASE WHEN i % 101 = 0 THEN 'pending'
            WHEN i % 13 = 0 THEN 'cancelled' ELSE 'paid' END,
       100 + (i * 373::bigint % 500000)
FROM generate_series(1,1000000) AS i;
