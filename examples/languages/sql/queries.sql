-- name: payments_per_account
-- Accounts with no payments still appear (LEFT JOIN), and COUNT(p.id) counts only matched rows.
SELECT a.email, COUNT(p.id) AS payments, COALESCE(SUM(p.amount_cents), 0) AS total_cents
FROM account AS a
LEFT JOIN payment AS p ON p.account_id = a.id
GROUP BY a.id, a.email
ORDER BY a.email;

-- name: running_total
-- Window function: a running total per account, in a deterministic order.
SELECT account_id, paid_on, amount_cents,
       SUM(amount_cents) OVER (PARTITION BY account_id ORDER BY paid_on, id
                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_cents
FROM payment
ORDER BY account_id, paid_on, id;

-- name: accounts_without_manager_not_exists
-- NOT EXISTS is correct even when the subquery can produce NULL.
SELECT a.email
FROM account AS a
WHERE NOT EXISTS (SELECT 1 FROM account AS m WHERE m.manager_id = a.id)
ORDER BY a.email;

-- name: accounts_without_manager_not_in
-- The trap: NOT IN returns no rows at all if the subquery yields any NULL.
SELECT a.email
FROM account AS a
WHERE a.id NOT IN (SELECT m.manager_id FROM account AS m)
ORDER BY a.email;

-- name: page_after
-- Keyset pagination: stable under inserts, and uses the primary key index.
SELECT id, email FROM account WHERE id > :after_id ORDER BY id LIMIT :page_size;

-- name: upsert_role
-- Insert or update in one statement; no read-then-write race.
INSERT INTO account (email, role) VALUES (:email, :role)
ON CONFLICT (email) DO UPDATE SET role = excluded.role;
