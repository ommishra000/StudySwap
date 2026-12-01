from pathlib import Path
import sqlite3
from contextlib import contextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "studyswap.db"
SEED_PATH = BASE_DIR / "seed.sql"

app = FastAPI(title="StudySwap API", version="1.0.0",
              description="Peer study session booking with persistent, capacity-safe bookings.")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def initialize_database(reset: bool = False):
    conn = connect()
    try:
        if reset:
            conn.execute("DROP TABLE IF EXISTS bookings")
            conn.execute("DROP TABLE IF EXISTS sessions")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            project_day INTEGER NOT NULL,
            start_time TEXT NOT NULL,
            capacity INTEGER NOT NULL CHECK (capacity > 0)
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL REFERENCES sessions(id),
            alias TEXT NOT NULL CHECK (length(trim(alias)) > 0),
            status TEXT NOT NULL DEFAULT 'confirmed'
                CHECK (status IN ('confirmed', 'cancelled')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_bookings_session_status
            ON bookings(session_id, status);
        CREATE UNIQUE INDEX IF NOT EXISTS uq_active_alias_per_session
            ON bookings(session_id, lower(alias))
            WHERE status = 'confirmed';
        """)
        if reset or conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0:
            conn.executescript(SEED_PATH.read_text(encoding="utf-8"))
    finally:
        conn.close()


@contextmanager
def transaction():
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.on_event("startup")
def startup():
    initialize_database()


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/health")
def health():
    conn = connect()
    try:
        conn.execute("SELECT 1")
        return {"status": "ok", "database": "connected"}
    finally:
        conn.close()


@app.get("/sessions")
def list_sessions():
    conn = connect()
    try:
        rows = conn.execute("""
            SELECT s.id, s.title, s.project_day, s.start_time, s.capacity,
                   COUNT(b.id) AS booked,
                   s.capacity - COUNT(b.id) AS places_left
            FROM sessions s
            LEFT JOIN bookings b
              ON b.session_id = s.id AND b.status = 'confirmed'
            GROUP BY s.id
            ORDER BY s.project_day
        """).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


@app.get("/sessions/{session_id}")
def session_details(session_id: str):
    conn = connect()
    try:
        row = conn.execute("""
            SELECT s.id, s.title, s.project_day, s.start_time, s.capacity,
                   COUNT(b.id) AS booked,
                   s.capacity - COUNT(b.id) AS places_left
            FROM sessions s
            LEFT JOIN bookings b
              ON b.session_id = s.id AND b.status = 'confirmed'
            WHERE s.id = ?
            GROUP BY s.id
        """, (session_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"error": "session_not_found",
                                             "message": "The requested session does not exist."})
        bookings = conn.execute("""
            SELECT id, alias, status FROM bookings
            WHERE session_id = ? AND status = 'confirmed' ORDER BY id
        """, (session_id,)).fetchall()
        result = dict(row)
        result["confirmed_bookings"] = [dict(b) for b in bookings]
        return result
    finally:
        conn.close()


class BookingRequest(BaseModel):
    sessionId: str = Field(min_length=1, max_length=20)
    alias: str = Field(min_length=1, max_length=32)


@app.post("/bookings", status_code=201)
def create_booking(payload: BookingRequest):
    alias = payload.alias.strip()
    if not alias:
        raise HTTPException(400, detail={"error": "invalid_alias",
                                         "message": "Alias must contain at least one non-space character."})
    try:
        with transaction() as conn:
            session = conn.execute(
                "SELECT id, capacity FROM sessions WHERE id = ?", (payload.sessionId,)
            ).fetchone()
            if session is None:
                raise HTTPException(404, detail={"error": "session_not_found",
                                                 "message": "The requested session does not exist."})
            duplicate = conn.execute("""
                SELECT id FROM bookings
                WHERE session_id = ? AND lower(alias) = lower(?) AND status = 'confirmed'
            """, (payload.sessionId, alias)).fetchone()
            if duplicate:
                raise HTTPException(409, detail={"error": "duplicate_booking",
                                                 "message": "This alias already has an active booking for this session."})
            count = conn.execute("""
                SELECT COUNT(*) FROM bookings
                WHERE session_id = ? AND status = 'confirmed'
            """, (payload.sessionId,)).fetchone()[0]
            if count >= session["capacity"]:
                raise HTTPException(409, detail={"error": "session_full",
                                                 "message": "This session has no places left."})
            cur = conn.execute("""
                INSERT INTO bookings(session_id, alias, status)
                VALUES (?, ?, 'confirmed')
            """, (payload.sessionId, alias))
            booking_id = cur.lastrowid
        return {"id": booking_id, "sessionId": payload.sessionId,
                "alias": alias, "status": "confirmed"}
    except sqlite3.IntegrityError as exc:
        # The database remains the final authority for foreign keys and uniqueness.
        raise HTTPException(409, detail={"error": "booking_conflict",
                                         "message": "The booking conflicts with an existing active booking."}) from exc


@app.post("/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: int):
    with transaction() as conn:
        row = conn.execute("SELECT id, session_id, alias, status FROM bookings WHERE id = ?",
                           (booking_id,)).fetchone()
        if row is None:
            raise HTTPException(404, detail={"error": "booking_not_found",
                                             "message": "The requested booking does not exist."})
        if row["status"] == "cancelled":
            return {"id": row["id"], "sessionId": row["session_id"],
                    "alias": row["alias"], "status": "cancelled",
                    "message": "Booking was already cancelled; no additional place was released."}
        conn.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
        return {"id": row["id"], "sessionId": row["session_id"],
                "alias": row["alias"], "status": "cancelled"}


@app.post("/admin/reset")
def reset_demo_data():
    """Local-demo convenience endpoint. Do not expose this app to an untrusted network."""
    initialize_database(reset=True)
    return {"status": "reset", "message": "Seed sessions restored and bookings cleared."}
