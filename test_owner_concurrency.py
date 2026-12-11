"""Exercise the real PostgreSQL singleton claim in an isolated CI service."""
import os
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import patch
import psycopg
from owner_store import claim_owner, owner_subject


class OwnerConcurrencyTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("HOMEPILOT_TEST_DATABASE_URL"), "requires isolated CI PostgreSQL")
    def test_exactly_one_concurrent_owner_claim(self):
        url = os.environ["HOMEPILOT_TEST_DATABASE_URL"]
        parsed = urlsplit(url)
        self.assertEqual(parsed.scheme, "postgresql")
        self.assertEqual(parsed.hostname, "127.0.0.1")
        self.assertEqual(parsed.path, "/homepilot_test")
        self.assertEqual(parsed.username, "homepilot_test")
        self.assertEqual(parsed.query, "")
        self.assertEqual(parsed.fragment, "")
        # Only the local, disposable CI database is eligible for this test.
        with psycopg.connect(url) as conn:
            conn.execute(Path("migrations/001_owner.sql").read_text())
            self.assertEqual(conn.execute("SELECT count(*) FROM homepilot_owner").fetchone()[0], 0)
        token = "synthetic-ci-token-" + "x" * 40
        subjects = ["https://test.auth0.com/#google-oauth2|fixture-" + str(i) for i in range(8)]
        barrier = threading.Barrier(len(subjects))
        def attempt(subject):
            barrier.wait(timeout=15)
            return subject, claim_owner(subject, token)
        # The CI service does not use TLS; production connect() retains its TLS requirement.
        with patch.dict(os.environ, {"OWNER_BOOTSTRAP_TOKEN": token}), patch("owner_store.connect", side_effect=lambda: psycopg.connect(url, connect_timeout=5)):
            self.assertFalse(claim_owner(subjects[0], "wrong-token"))
            with ThreadPoolExecutor(max_workers=len(subjects)) as pool:
                results = list(pool.map(attempt, subjects))
            winners = [subject for subject, accepted in results if accepted]
            self.assertEqual(len(winners), 1)
            self.assertEqual(owner_subject(), winners[0])
            self.assertFalse(claim_owner("https://test.auth0.com/#google-oauth2|late-fixture", token))
        with psycopg.connect(url) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM homepilot_owner").fetchone()[0], 1)
