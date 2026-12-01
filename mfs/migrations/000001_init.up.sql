-- T-01: ledger schema. See docs/schema.md.

CREATE TABLE accounts (
    id             TEXT    NOT NULL PRIMARY KEY,
    type           TEXT    NOT NULL,
    name           TEXT    NOT NULL COLLATE NOCASE,
    number         TEXT    NOT NULL,
    balance_poisha INTEGER NOT NULL DEFAULT 0,
    demo_pin       TEXT,
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT accounts_type_check CHECK (type IN ('customer', 'agent')),
    CONSTRAINT accounts_name_length_check CHECK (length(trim(name)) BETWEEN 1 AND 80),
    CONSTRAINT accounts_number_format_check CHECK (
        length(number) = 11 AND number GLOB '01[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'
    ),
    CONSTRAINT accounts_balance_poisha_check CHECK (balance_poisha >= 0),
    CONSTRAINT accounts_demo_pin_check CHECK (
        (type = 'customer' AND demo_pin IS NOT NULL AND length(demo_pin) = 5
            AND demo_pin GLOB '[0-9][0-9][0-9][0-9][0-9]')
        OR (type = 'agent' AND demo_pin IS NULL)
    )
);

CREATE UNIQUE INDEX accounts_number_key ON accounts (number);
CREATE UNIQUE INDEX accounts_name_key ON accounts (name COLLATE NOCASE);

CREATE TABLE transactions (
    id                      TEXT    NOT NULL PRIMARY KEY,
    code                    TEXT    NOT NULL,
    kind                    TEXT    NOT NULL,
    account_id              TEXT    NOT NULL REFERENCES accounts (id) ON DELETE RESTRICT,
    counterparty_account_id TEXT             REFERENCES accounts (id) ON DELETE RESTRICT,
    counterparty_number     TEXT    NOT NULL,
    operator                TEXT,
    amount_poisha           INTEGER NOT NULL,
    fee_poisha              INTEGER NOT NULL DEFAULT 0,
    balance_after_poisha    INTEGER NOT NULL,
    auto_approved           INTEGER NOT NULL DEFAULT 0,
    idempotency_key         TEXT    NOT NULL,
    created_at              TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at              TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT transactions_code_format_check CHECK (
        length(code) = 10 AND code GLOB 'TX[A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9]'
    ),
    CONSTRAINT transactions_kind_check CHECK (kind IN ('send_money', 'cash_out', 'mobile_recharge')),
    CONSTRAINT transactions_counterparty_check CHECK (
        (kind IN ('send_money', 'cash_out') AND counterparty_account_id IS NOT NULL
            AND counterparty_account_id <> account_id)
        OR (kind = 'mobile_recharge' AND counterparty_account_id IS NULL)
    ),
    CONSTRAINT transactions_counterparty_number_format_check CHECK (
        length(counterparty_number) = 11
        AND counterparty_number GLOB '01[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'
    ),
    CONSTRAINT transactions_operator_check CHECK (
        (kind = 'mobile_recharge' AND operator IN ('Grameenphone', 'Banglalink', 'Robi/Airtel', 'Teletalk'))
        OR (kind <> 'mobile_recharge' AND operator IS NULL)
    ),
    CONSTRAINT transactions_amount_poisha_check CHECK (
        amount_poisha % 100 = 0 AND (
            (kind = 'send_money' AND amount_poisha BETWEEN 1000 AND 2500000)
            OR (kind = 'cash_out' AND amount_poisha BETWEEN 5000 AND 2500000)
            OR (kind = 'mobile_recharge' AND amount_poisha BETWEEN 2000 AND 100000)
        )
    ),
    CONSTRAINT transactions_fee_poisha_check CHECK (
        (kind = 'cash_out' AND fee_poisha = (amount_poisha * 185 + 5000) / 10000)
        OR (kind <> 'cash_out' AND fee_poisha = 0)
    ),
    CONSTRAINT transactions_balance_after_poisha_check CHECK (balance_after_poisha >= 0),
    CONSTRAINT transactions_auto_approved_check CHECK (auto_approved IN (0, 1)),
    CONSTRAINT transactions_idempotency_key_length_check CHECK (length(idempotency_key) BETWEEN 1 AND 64)
);

CREATE UNIQUE INDEX transactions_code_key ON transactions (code);
CREATE UNIQUE INDEX transactions_idempotency_key_key ON transactions (idempotency_key);
CREATE INDEX transactions_account_id_created_at_idx ON transactions (account_id, created_at);
CREATE INDEX transactions_counterparty_account_id_created_at_idx
    ON transactions (counterparty_account_id, created_at);

CREATE TABLE auto_approve_settings (
    id         TEXT    NOT NULL PRIMARY KEY,
    account_id TEXT    NOT NULL REFERENCES accounts (id) ON DELETE CASCADE,
    action     TEXT    NOT NULL,
    enabled    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CONSTRAINT auto_approve_settings_action_check CHECK (action IN ('send_money', 'cash_out', 'mobile_recharge')),
    CONSTRAINT auto_approve_settings_enabled_check CHECK (enabled IN (0, 1))
);

CREATE UNIQUE INDEX auto_approve_settings_account_id_action_key ON auto_approve_settings (account_id, action);
