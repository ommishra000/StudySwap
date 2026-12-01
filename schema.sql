CREATE TABLE sessions (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  project_day INTEGER NOT NULL,
  start_time TEXT NOT NULL,
  capacity INTEGER NOT NULL CHECK (capacity > 0)
);
CREATE TABLE bookings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL REFERENCES sessions(id),
  alias TEXT NOT NULL CHECK (length(trim(alias)) > 0),
  status TEXT NOT NULL DEFAULT 'confirmed'
    CHECK (status IN ('confirmed', 'cancelled')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_bookings_session_status ON bookings(session_id, status);
CREATE UNIQUE INDEX uq_active_alias_per_session
ON bookings(session_id, lower(alias)) WHERE status = 'confirmed';
