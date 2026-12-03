-- name: ListAutoApproveSettings :many
SELECT action, enabled
FROM auto_approve_settings
WHERE account_id = ?;

-- name: UpsertAutoApproveSetting :exec
INSERT INTO auto_approve_settings (id, account_id, action, enabled, created_at, updated_at)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (account_id, action) DO UPDATE
SET enabled = excluded.enabled,
    updated_at = excluded.updated_at;
