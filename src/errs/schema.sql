-- ERRS SCHEMA, 3NF (docs/03-DESIGN-MODELS.md SECTION 4)
-- TIMES ARE TEXT 'YYYY-MM-DD HH:MM', SO TEXT ORDER = TIME ORDER

CREATE TABLE IF NOT EXISTS users (
    user_id       TEXT PRIMARY KEY,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('STUDENT', 'STAFF', 'LAB_MANAGER')),
    pin_salt      TEXT NOT NULL,
    pin_hash      TEXT NOT NULL,
    failed_logins INTEGER NOT NULL DEFAULT 0 CHECK (failed_logins >= 0),
    locked_until  TEXT
);

CREATE TABLE IF NOT EXISTS resources (
    resource_id       TEXT PRIMARY KEY,
    name              TEXT NOT NULL,
    type              TEXT NOT NULL CHECK (type IN ('EQUIPMENT', 'ROOM')),
    category          TEXT NOT NULL,
    location          TEXT NOT NULL,
    requires_approval INTEGER NOT NULL CHECK (requires_approval IN (0, 1)),
    min_role          TEXT NOT NULL CHECK (min_role IN ('STUDENT', 'STAFF')),
    status            TEXT NOT NULL DEFAULT 'AVAILABLE'
                      CHECK (status IN ('AVAILABLE', 'MAINTENANCE', 'RETIRED'))
);

CREATE TABLE IF NOT EXISTS reservations (
    reservation_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          TEXT NOT NULL REFERENCES users (user_id),
    resource_id      TEXT NOT NULL REFERENCES resources (resource_id),
    start_at         TEXT NOT NULL,
    end_at           TEXT NOT NULL,
    status           TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED',
                         'EXPIRED', 'CHECKED_OUT', 'NO_SHOW', 'OVERDUE', 'RETURNED')),
    created_at       TEXT NOT NULL,
    decided_by       TEXT REFERENCES users (user_id),
    decided_at       TEXT,
    status_reason    TEXT,
    checked_out_at   TEXT,
    returned_at      TEXT,
    return_condition TEXT CHECK (return_condition IN ('OK', 'DAMAGED')),
    extended_at      TEXT,                                       -- FR-45 (CR-01)
    CHECK (end_at > start_at)
);

-- OVERLAP CHECK FR-10 MUST STAY FAST WITH 10 000 ROWS (NFR-01)
CREATE INDEX IF NOT EXISTS idx_reservations_resource_start ON reservations (resource_id, start_at);

CREATE TABLE IF NOT EXISTS damage_reports (
    report_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    reservation_id INTEGER NOT NULL UNIQUE REFERENCES reservations (reservation_id),
    reported_by    TEXT NOT NULL REFERENCES users (user_id),
    description    TEXT NOT NULL CHECK (length(trim(description)) > 0),
    reported_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    entry_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    at             TEXT NOT NULL,
    actor_id       TEXT REFERENCES users (user_id),            -- NULL = SYSTEM
    reservation_id INTEGER REFERENCES reservations (reservation_id),
    resource_id    TEXT REFERENCES resources (resource_id),
    old_status     TEXT,
    new_status     TEXT NOT NULL,
    note           TEXT,                                         -- FR-32 V1.2: EXTENSION OLD -> NEW END
    CHECK ((reservation_id IS NULL) <> (resource_id IS NULL))  -- ABOUT EXACTLY ONE THING
);

-- NFR-11: THE AUDIT LOG IS APPEND-ONLY, EVEN FOR SQL TYPED BY HAND
CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit log is append-only');
END;

CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit log is append-only');
END;
