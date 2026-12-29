import sys
from pathlib import Path
import tempfile
import subprocess
from datetime import datetime, timedelta, timezone
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import resumable_screen as rs


class TestResume(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "state.json"
        self.now = datetime(2026, 12, 26, tzinfo=timezone.utc)
        self.calls = []
        self.fail = set()

    def screen(self, doi):
        self.calls.append(doi)
        return {"doi": doi,
                "metadata": {"status": "lookup_incomplete" if doi in self.fail else "retrieved"},
                "reverse": {"status": "complete_page", "unmatched": 0, "notice_candidates": []}}

    def run_batch(self, limit=50):
        return rs.run(["10.1000/a", "10.1000/b", "10.1000/a"], rs.load_state(self.path),
                      self.path, limit, now=lambda: self.now, screen=self.screen, sleep=lambda _: None)

    def test_resume_success(self):
        self.run_batch(1)
        m = self.run_batch(1)["metrics"]
        self.assertEqual(self.calls, ["10.1000/a", "10.1000/b"])
        self.assertEqual(m["previously_complete"], 1)
        self.assertEqual(m["newly_complete"], 1)

    def test_failure_cooldown_and_later_retry(self):
        self.fail.add("10.1000/a")
        m = self.run_batch()["metrics"]
        self.assertEqual(m["incomplete"], 1)
        self.assertEqual(m["stopped_after_lookup_failure"], 1)
        self.assertEqual(m["unvisited_after_stop"], 1)
        m = self.run_batch()["metrics"]
        self.assertEqual(m["deferred"], 1)
        self.assertEqual(m["newly_complete"], 1)
        self.now += timedelta(minutes=30)
        self.fail.clear()
        m = self.run_batch()["metrics"]
        self.assertEqual(m["newly_complete"], 1)
        self.assertEqual(rs.load_state(self.path)["records"]["10.1000/a"]["attempts"], 2)

    def test_global_429_cooldown_persists_and_honors_longer_header(self):
        def rate(doi):
            self.calls.append(doi)
            return {"doi":doi,"metadata":{"status":"lookup_incomplete","http_status":429,
                         "retry_after_seconds":7200},"reverse":{"status":"not_attempted_after_metadata_failure"}}
        original=self.screen
        self.screen=rate
        m=self.run_batch()["metrics"]
        self.assertEqual(m["attempted"],1)
        self.screen=original
        self.now+=timedelta(minutes=31)
        m=self.run_batch()["metrics"]
        self.assertEqual(m["provider_cooldown_active"],1)
        self.assertEqual(self.calls,["10.1000/a"])
        self.now+=timedelta(minutes=89)
        m=self.run_batch()["metrics"]
        self.assertEqual(m["newly_complete"],2)

    def test_partial_reverse_not_complete(self):
        self.assertFalse(rs.complete({"metadata": {"status": "retrieved"},
                         "reverse": {"status": "incomplete_page", "unmatched": 0}}))
        self.assertFalse(rs.complete({"metadata": {"status": "retrieved"},
                         "reverse": {"status": "complete_page", "unmatched": 1}}))

    def test_lock_excludes_another_process_and_releases(self):
        code = "import sys;sys.path.insert(0,sys.argv[1]);from resumable_screen import checkpoint_lock;from pathlib import Path;with_lock=checkpoint_lock(Path(sys.argv[2]));with_lock.__enter__();with_lock.__exit__(None,None,None)"
        args = [sys.executable, "-c", code, str(Path(rs.__file__).parent), str(self.path)]
        with rs.checkpoint_lock(self.path):
            proc = subprocess.run(args, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("already in use", proc.stderr)
        proc = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_cooldown_not_discarded_on_lock_contention(self):
        st = {"version":rs.VERSION,"records":{},"provider_retry_after":(self.now+timedelta(hours=2)).isoformat()}
        with rs.checkpoint_lock(self.path):
            rs.save_state(self.path,st)
            with self.assertRaises(RuntimeError):
                with rs.checkpoint_lock(self.path):
                    self.fail("another writer entered")
        self.assertEqual(rs.load_state(self.path),st)
        with rs.checkpoint_lock(self.path):
            out=rs.run(["10.1000/a"],rs.load_state(self.path),self.path,1,now=lambda:self.now,screen=self.screen)
        self.assertEqual(out["metrics"]["provider_cooldown_active"],1)
        self.assertEqual(self.calls,[])

    def test_missing_checkpoint_requires_explicit_initialization(self):
        with self.assertRaisesRegex(ValueError, "recover it"):
            rs.load_state(self.path, allow_new=False)
        self.assertEqual(self.calls, [])
        self.assertEqual(rs.load_state(self.path, allow_new=True)["records"], {})

    def test_complete_claim_cannot_skip_incomplete_metadata(self):
        rs.save_state(self.path, {"version": 1, "records": {
            "10.1000/a": {"status": "metadata_complete",
                "latest_result": {"doi": "10.1000/a", "metadata": {"status": "retrieved"},
                    "reverse": {"status": "incomplete_page", "unmatched": 0}}}}})
        with self.assertRaisesRegex(ValueError, "incomplete provider"):
            rs.load_state(self.path, allow_new=False)

    def test_checkpoint_record_identity(self):
        rs.save_state(self.path, {"version": 1, "records": {
            "10.1000/a": {"status": "metadata_incomplete",
                "latest_result": {"doi": "10.1000/b"}}}})
        with self.assertRaisesRegex(ValueError, "DOI/result mismatch"):
            rs.load_state(self.path, allow_new=False)

    def test_naive_provider_cooldown_rejected(self):
        rs.save_state(self.path, {"version": 1, "records": {},
                                 "provider_retry_after": "2026-12-29T12:00:00"})
        with self.assertRaisesRegex(ValueError, "timezone"):
            rs.load_state(self.path, allow_new=False)

    def test_invalid_limit(self):
        with self.assertRaises(ValueError):
            self.run_batch(51)


if __name__ == "__main__":
    unittest.main()
