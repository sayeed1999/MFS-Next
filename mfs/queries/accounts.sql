-- name: ListAccounts :many
SELECT id, type, name, number, balance_poisha, demo_pin
FROM accounts
ORDER BY name COLLATE NOCASE, id;

-- name: GetCustomer :one
SELECT id, name, number, balance_poisha
FROM accounts
WHERE id = ? AND type = 'customer';

-- name: GetAccountByNumber :one
SELECT id, type, name, number
FROM accounts
WHERE number = ?;

-- name: GetAccount :one
SELECT id, type, name, number, balance_poisha, demo_pin
FROM accounts
WHERE id = ?;

-- name: AddToBalance :exec
UPDATE accounts
SET balance_poisha = balance_poisha + sqlc.arg(delta_poisha),
    updated_at = sqlc.arg(updated_at)
WHERE id = sqlc.arg(id);
