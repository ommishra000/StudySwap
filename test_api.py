import os
import tempfile
import unittest
from pathlib import Path

# Use a separate database for tests, without modifying the demo database.
tmp = tempfile.TemporaryDirectory()
os.environ["STUDYSWAP_TEST_DB"] = str(Path(tmp.name) / "test.db")

import main
from fastapi.testclient import TestClient

# Redirect database path for this test process.
main.DB_PATH = Path(os.environ["STUDYSWAP_TEST_DB"])
main.initialize_database(reset=True)
client = TestClient(main.app)


class StudySwapTests(unittest.TestCase):
    def setUp(self):
        main.initialize_database(reset=True)

    def test_health_and_seed(self):
        self.assertEqual(client.get("/health").status_code, 200)
        sessions = client.get("/sessions").json()
        self.assertEqual([s["capacity"] for s in sessions], [3, 2, 4])

    def test_reject_unknown_session(self):
        r = client.post("/bookings", json={"sessionId":"NOPE","alias":"owl42"})
        self.assertEqual(r.status_code, 404)

    def test_reject_blank_alias(self):
        r = client.post("/bookings", json={"sessionId":"S1","alias":"   "})
        self.assertEqual(r.status_code, 400)

    def test_reject_duplicate_active_alias(self):
        self.assertEqual(client.post("/bookings", json={"sessionId":"S1","alias":"owl42"}).status_code, 201)
        r = client.post("/bookings", json={"sessionId":"S1","alias":"OWL42"})
        self.assertEqual(r.status_code, 409)

    def test_full_cancel_and_rebook(self):
        ids = []
        for alias in ["owl42", "fox21", "cat17"]:
            r = client.post("/bookings", json={"sessionId":"S1","alias":alias})
            self.assertEqual(r.status_code, 201)
            ids.append(r.json()["id"])
        full = client.post("/bookings", json={"sessionId":"S1","alias":"bear11"})
        self.assertEqual(full.status_code, 409)
        self.assertEqual(full.json()["detail"]["error"], "session_full")
        self.assertEqual(client.post(f"/bookings/{ids[0]}/cancel").status_code, 200)
        again = client.post("/bookings", json={"sessionId":"S1","alias":"bear11"})
        self.assertEqual(again.status_code, 201)

    def test_cancellation_is_idempotent(self):
        booking = client.post("/bookings", json={"sessionId":"S2","alias":"owl42"}).json()
        self.assertEqual(client.post(f"/bookings/{booking['id']}/cancel").status_code, 200)
        second = client.post(f"/bookings/{booking['id']}/cancel")
        self.assertEqual(second.status_code, 200)
        self.assertIn("already cancelled", second.json()["message"])


if __name__ == "__main__":
    unittest.main()
