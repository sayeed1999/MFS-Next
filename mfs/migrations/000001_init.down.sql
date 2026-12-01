DROP INDEX IF EXISTS auto_approve_settings_account_id_action_key;
DROP TABLE IF EXISTS auto_approve_settings;

DROP INDEX IF EXISTS transactions_counterparty_account_id_created_at_idx;
DROP INDEX IF EXISTS transactions_account_id_created_at_idx;
DROP INDEX IF EXISTS transactions_idempotency_key_key;
DROP INDEX IF EXISTS transactions_code_key;
DROP TABLE IF EXISTS transactions;

DROP INDEX IF EXISTS accounts_name_key;
DROP INDEX IF EXISTS accounts_number_key;
DROP TABLE IF EXISTS accounts;
