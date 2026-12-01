-- name: ListAutoApproveSettings :many
SELECT action, enabled
FROM auto_approve_settings
WHERE account_id = ?;
