# StudySwap — Peer Study Session Booking

A local full-stack peer-session booking app built for the CareerSwami Project 1 brief.

## Features
- List sessions and view live capacity.
- View session details through the API.
- Book with a fictional alias.
- Cancel a booking and return its place to the pool.
- Reject unknown sessions, blank aliases, duplicate active aliases and full sessions.
- Persist bookings in SQLite across server restarts.
- Capacity-safe booking using a SQLite `BEGIN IMMEDIATE` write transaction.
- Responsive browser UI and JSON REST API.

## Technology
- Python 3.10+
- FastAPI 0.115.6
- Uvicorn 0.34.0
- SQLite (included with Python)
- HTML, CSS and vanilla JavaScript

## Run locally
1. Install Python 3.10 or newer.
2. Extract the project folder and open a terminal inside it.
3. Create and activate a virtual environment:

   Linux/macOS:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   Windows PowerShell:
   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

4. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
5. Start the app:
   ```bash
   uvicorn main:app --reload
   ```
6. Open:
   - App: http://127.0.0.1:8000
   - Health: http://127.0.0.1:8000/health
   - Interactive API docs: http://127.0.0.1:8000/docs

The first startup creates `studyswap.db` and seeds S1, S2 and S3 from `seed.sql`.

## Reset demo data
Stop the app, then run:
```bash
python -c "from main import initialize_database; initialize_database(reset=True)"
```
This restores the three seed sessions and clears all bookings. The `/admin/reset` API route is also provided for local demo convenience; do not expose it to an untrusted network.

## API examples
List sessions:
```bash
curl http://127.0.0.1:8000/sessions
```
Book:
```bash
curl -X POST http://127.0.0.1:8000/bookings \
  -H "Content-Type: application/json" \
  -d '{"sessionId":"S1","alias":"owl42"}'
```
Cancel (replace `1` with the returned booking ID):
```bash
curl -X POST http://127.0.0.1:8000/bookings/1/cancel
```
Full API contract and response examples: [API_CONTRACT.md](API_CONTRACT.md).

## Data model
```mermaid
erDiagram
    SESSIONS ||--o{ BOOKINGS : has
    SESSIONS {
      string id PK
      string title
      int project_day
      string start_time
      int capacity
    }
    BOOKINGS {
      int id PK
      string session_id FK
      string alias
      string status
      datetime created_at
    }
```
Capacity is enforced in `main.py` inside a `BEGIN IMMEDIATE` SQLite transaction. The count of confirmed bookings and the insert occur within the same transaction. SQLite serializes competing write transactions, preventing two simultaneous writers from both taking the last place. The partial unique index in `schema.sql` prevents duplicate active aliases for a session.

## Booking rules
- Fictional aliases only; do not enter real names, emails or student numbers.
- One active booking per alias per session, case-insensitive.
- A cancelled booking no longer consumes capacity. The same alias can book again after cancellation.
- Cancelling an already-cancelled booking is safe and does not release another place.
- Times are shown as project-day labels from the supplied starter data, not live calendar dates.

## Manual verification checklist
- [ ] `/health` returns status `ok`.
- [ ] `/sessions` returns S1 capacity 3, S2 capacity 2, S3 capacity 4.
- [ ] Book S1 three times with different fictional aliases; fourth booking returns HTTP 409 `session_full`.
- [ ] Cancel one of the three S1 bookings; the same request can now book successfully.
- [ ] Booking a made-up session ID returns HTTP 404.
- [ ] Blank/whitespace alias is rejected.
- [ ] Same alias booking twice while active returns HTTP 409.
- [ ] Restart server; previous bookings remain.
- [ ] Cancel a booking twice; the second cancellation does not free another place.

## Evidence to capture before submission
Capture actual screenshots or terminal output for:
1. App running and `/health`.
2. Seeded sessions in the UI or `/sessions`.
3. Successful booking response.
4. Rejected fourth booking response (HTTP 409).
5. Cancellation response.
6. Successful booking after cancellation.
7. Restart persistence proof (booking still present after restarting server).

Do not mark a test as passed until you run it and save its actual result. A starter evidence-log template is included in the CareerSwami starter kit; fill it with your actual outputs.

## Limitations and safety
- This is a local learning/demo app, not a production service.
- There are no accounts, passwords or payments, as required by the brief.
- `/admin/reset` is intentionally for local demonstration only and must not be exposed publicly.
- No public hosting is required by CareerSwami.
- The app uses fictional data only.

## AI assistance disclosure
AI assistance was used to help draft the initial project structure, implementation and documentation. The student should run the app, inspect the code, execute the verification checklist, capture genuine evidence and be able to explain the transaction and database constraints before submitting.
