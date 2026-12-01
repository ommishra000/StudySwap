# StudySwap API contract

Base URL: `http://127.0.0.1:8000`

| Method | Path | Purpose | Success | Errors |
|---|---|---|---|---|
| GET | `/health` | Database/app health | 200 `{ "status":"ok","database":"connected" }` | 500 unexpected server error |
| GET | `/sessions` | List sessions and live capacity | 200 array | 500 unexpected server error |
| GET | `/sessions/{id}` | Session details and active aliases | 200 session object | 404 `session_not_found` |
| POST | `/bookings` | Create booking | 201 booking object | 400 `invalid_alias`; 404 `session_not_found`; 409 `duplicate_booking` or `session_full` |
| POST | `/bookings/{id}/cancel` | Cancel booking | 200 cancelled booking | 404 `booking_not_found` |
| POST | `/admin/reset` | Restore seed and clear bookings (local demo only) | 200 reset confirmation | 500 unexpected server error |

## Create booking

Request:
```json
{ "sessionId": "S1", "alias": "owl42" }
```
Success:
```json
{ "id": 1, "sessionId": "S1", "alias": "owl42", "status": "confirmed" }
```
Full session (HTTP 409):
```json
{ "detail": { "error": "session_full", "message": "This session has no places left." } }
```
Unknown session (HTTP 404):
```json
{ "detail": { "error": "session_not_found", "message": "The requested session does not exist." } }
```
Duplicate active alias (HTTP 409):
```json
{ "detail": { "error": "duplicate_booking", "message": "This alias already has an active booking for this session." } }
```

## Rules
- Fictional aliases only; 1–32 characters after trimming.
- Same alias may not hold two active bookings for the same session (case-insensitive).
- A cancelled alias may book again because only confirmed bookings count.
- Cancellation is idempotent: repeating it returns the cancelled state and does not release a second place.
- Project days 8, 9 and 10 are relative project-day labels, not calendar dates.
- Capacity is checked inside a SQLite `BEGIN IMMEDIATE` transaction. This serializes competing writers; the count and insert execute in the same write transaction. A partial unique index also enforces the active alias/session rule.
