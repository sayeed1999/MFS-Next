-- name: ListTransactionsForAccount :many
SELECT
    t.id,
    t.code,
    t.kind,
    t.account_id,
    t.counterparty_number,
    t.operator,
    t.amount_poisha,
    t.fee_poisha,
    t.auto_approved,
    t.created_at,
    payer.name AS payer_name,
    payer.number AS payer_number,
    cp.name AS counterparty_name
FROM transactions t
JOIN accounts payer ON payer.id = t.account_id
LEFT JOIN accounts cp ON cp.id = t.counterparty_account_id
WHERE t.account_id = sqlc.arg(account_id) OR t.counterparty_account_id = sqlc.arg(account_id)
ORDER BY t.created_at DESC, t.id DESC
LIMIT sqlc.arg(row_limit);
