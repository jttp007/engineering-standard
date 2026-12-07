-- Portable core schema used by the SQL guide's tests (SQLite dialect).
-- Constraints live in the database, so every writer is checked, not only the application.
CREATE TABLE account (
    id         INTEGER PRIMARY KEY,
    email      TEXT    NOT NULL UNIQUE CHECK (length(email) BETWEEN 3 AND 254),
    role       TEXT    NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'viewer')),
    manager_id INTEGER REFERENCES account (id) ON DELETE RESTRICT
) STRICT;

CREATE TABLE payment (
    id           INTEGER PRIMARY KEY,
    account_id   INTEGER NOT NULL REFERENCES account (id) ON DELETE CASCADE,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    paid_on      TEXT    NOT NULL CHECK (paid_on = date(paid_on))
) STRICT;

CREATE INDEX payment_account_paid_on ON payment (account_id, paid_on);
