"""Run from the repository root with python3 -B -m unittest discover -s ui/tests."""

import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import FIRST, REPORT, SKILLS, AgentError, run_turn, validate
from server import Handler, ThreadingHTTPServer
from store import Conflict, Store
from verification import compare


def outcome(ticket=1, missing="", revision=""):
    return dict(ticket=ticket, status="incomplete" if missing else "verified",
                evidence="Checked the export.", missing=missing, revision=revision)


class Verification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)

        def git(*args):
            return subprocess.check_output(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org", *args],
                cwd=cls.folder, text=True, input="").strip()

        git("init", "--quiet")
        cls.tree = git("mktree")
        cls.a = git("commit-tree", cls.tree, "-m", "A")
        cls.b = git("commit-tree", cls.tree, "-m", "B")

    def test_mixed_batch_and_combined_check(self):
        store = Store(self.folder, self.folder / "test.db")
        store.submit("draft", dict(version=0, tickets=["A", "B", "C"]))
        store.submit("start", dict(id=str(uuid4()), version=1))

        def agent(project, run, remember):
            review = "work" in run
            rows = [outcome(1, revision=self.a), outcome(2, revision=self.b if review else self.a),
                    outcome(3, revision=self.b)]
            if review:
                rows.reverse()
            report = dict(outcomes=rows, combined_revision=self.a if review else self.b)
            return validate(report, 3, REPORT if review else FIRST)

        store.advance(agent)
        run = store.snapshot()["runs"][0]
        self.assertEqual(run["verified"], 2)
        self.assertEqual([v["verified"] for v in run["verdicts"]], [True, False, True])
        self.assertIn("different", run["verdicts"][1]["issues"][0])
        self.assertIn("different", run["combined_issue"])

    def test_revisions_and_evidence(self):
        for revision in ("", "HEAD", self.a[:12], self.tree, "f" * len(self.a)):
            with self.subTest(revision=revision):
                report = dict(outcomes=[outcome(revision=revision)])
                verdicts, _ = compare(self.folder, report, report)
                self.assertFalse(verdicts[0]["verified"])

        good = outcome(revision=self.a)
        rows = [dict(good, ticket=n) for n in range(1, 5)]
        work = dict(outcomes=rows, combined_revision=self.b)
        review = dict(outcomes=[dict(rows[0], evidence=" "), dict(rows[1], missing="Gap"),
                                outcome(3, "No check", self.a), dict(rows[3], revision=self.a.upper())],
                      combined_revision=self.b)
        verdicts, issue = compare(self.folder, work, review)
        self.assertIsNone(issue)
        self.assertEqual([v["verified"] for v in verdicts], [False, False, False, True])


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.store = Store(self.folder, self.folder / "runs.db")
        self.submit = self.store.submit
        self.snapshot = self.store.snapshot
        self.key = str(uuid4())

    def test_one_shared_draft_and_atomic_start(self):
        self.submit("draft", dict(version=0, tickets=["A", "B"]))
        with self.assertRaises(Conflict):
            self.submit("draft", dict(version=0, tickets=["stale"]))
        self.submit("now", dict(id=self.key, ticket="Separate"))
        self.assertEqual(self.snapshot()["draft"], ["A", "B"])

        def start(_):
            try:
                self.submit("start", dict(id=str(uuid4()), version=1))
                return True
            except Conflict:
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(start, range(2))), 1)
        state = self.snapshot()
        self.assertEqual(state["draft"], [])
        self.assertEqual([r["tickets"] for r in state["runs"]], [["A", "B"], ["Separate"]])

    def test_one_briefing_survives_restart_and_resumes_original_session(self):
        self.submit("now", dict(id=self.key, ticket="A"))
        self.submit("now", dict(id=str(uuid4()), ticket="B"))
        thread = str(uuid4())

        def ask(project, run, remember):
            remember("thread", thread)
            return {"questions": [{"question": "Which day?"}, {"question": "Which timezone?"}]}

        self.store.advance(ask)
        store = Store(self.folder, self.store.path)
        for invalid in (["Monday"], [" ", "UTC"]):
            with self.assertRaises(ValueError):
                store.submit("answer", dict(id=self.key, answers=invalid))
        answer = dict(id=self.key, answers=["Monday", "UTC"])
        store.submit("answer", answer)
        store.submit("answer", answer)
        with self.assertRaises(Conflict):
            store.submit("answer", dict(answer, answers=["Tuesday", "UTC"]))

        def finish(project, run, remember):
            self.assertEqual(run["thread"], thread)
            self.assertEqual(run["answers"], answer["answers"])
            return dict(outcomes=[outcome(missing="Empty export" if "work" in run else "")])

        store.advance(finish)
        other, original = store.snapshot()["runs"]
        self.assertEqual(other["phase"], "queued")
        self.assertEqual(original["phase"], "finished")
        self.assertEqual(original["verified"], 0)

    def test_no_questions_and_no_duplicate_run(self):
        request = dict(id=self.key, ticket="One")
        self.submit("now", request)
        self.submit("now", request)
        with self.assertRaises(Conflict):
            self.submit("now", dict(request, ticket="Another ticket"))
        self.store.advance(lambda *_: dict(outcomes=[outcome()]))
        self.submit("now", request)
        self.assertEqual(len(self.snapshot()["runs"]), 1)
        self.assertEqual(self.snapshot()["runs"][0]["verified"], 0)
        self.assertFalse(self.store.advance())
        self.submit("now", dict(id=str(uuid4()), ticket="One"))
        self.assertEqual(len(self.snapshot()["runs"]), 2)

    def test_lost_start_response_does_not_consume_the_next_draft(self):
        self.submit("draft", dict(version=0, tickets=["A"]))
        request = dict(id=self.key, version=1)
        self.submit("start", request)
        self.submit("draft", dict(version=2, tickets=["B"]))
        self.submit("start", request)
        with self.assertRaises(Conflict):
            self.submit("start", dict(request, version=3))
        self.assertEqual(self.snapshot()["draft"], ["B"])
        self.assertEqual([r["tickets"] for r in self.snapshot()["runs"]], [["A"]])

    def test_legacy_total_cannot_survive_without_verdicts(self):
        data = dict(tickets=["A"], verified=1, work=dict(outcomes=[outcome()]),
                    review=dict(outcomes=[outcome()]))
        with self.store.transaction() as db:
            db.execute("INSERT INTO runs VALUES (?, 'finished', ?)", (self.key, json.dumps(data)))
        run = self.snapshot()["runs"][0]
        self.assertEqual(run["verified"], 0)
        self.assertIn("predates", run["verdicts"][0]["issues"][0])

    def test_failed_review_keeps_work_and_does_not_stop_queue(self):
        self.submit("now", dict(id=self.key, ticket="A"))
        self.submit("now", dict(id=str(uuid4()), ticket="B"))

        def agent(project, run, remember):
            if run["tickets"] == ["A"] and "work" in run:
                raise AgentError("Review failed")
            return dict(outcomes=[outcome()])

        self.store.advance(agent)
        self.store.advance(agent)
        second, first = self.snapshot()["runs"]
        self.assertEqual(first["phase"], "failed")
        self.assertTrue(first["work"]["outcomes"])
        self.assertNotIn("verified", first)
        self.assertEqual(second["phase"], "finished")

    def test_waiting_run_frees_worker_and_missing_thread_cannot_start_over(self):
        self.submit("now", dict(id=self.key, ticket="Needs input"))
        self.submit("now", dict(id=str(uuid4()), ticket="Independent"))
        self.store.advance(lambda *_: dict(questions=[{"question": "Which day?"}]))
        self.store.advance(lambda *_: dict(outcomes=[outcome()]))
        self.assertEqual([r["phase"] for r in self.snapshot()["runs"]], ["finished", "briefing"])
        self.submit("answer", dict(id=self.key, answers=["Monday"]))
        with patch("agent.subprocess.Popen") as process:
            self.store.advance()
            process.assert_not_called()
        run = self.snapshot()["runs"][1]
        self.assertEqual(run["phase"], "failed")
        self.assertIn("Original session", run["error"])

    def test_interruption_never_replays_a_turn(self):
        self.submit("now", dict(id=self.key, ticket="One"))

        def crash(*_):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.store.advance(crash)
        store = Store(self.folder, self.store.path)
        self.assertEqual(store.snapshot()["runs"][0]["phase"], "interrupted")
        self.assertFalse(store.advance())

    @patch("agent.subprocess.Popen")
    def test_cli_handoff(self, popen):
        """Exercise the real adapter with three simulated Codex processes."""
        thread, review = str(uuid4()), str(uuid4())
        question = dict(question="Days?", context="Only one file.", tickets=[1],
                        example="An old entry.", suggestions=[])
        report = dict(outcomes=[outcome()], review_details="Checked")
        calls = []

        def process(args, stdin, **kwargs):
            i = len(calls)
            calls.append((args, stdin.read().decode()))
            output = [{"response": {"questions": [question]}}, report, report][i]
            Path(args[args.index("-o") + 1]).write_text(json.dumps(output))
            event = {"type": "thread.started", "thread_id": [thread, thread, review][i]}
            child = popen.return_value.__enter__.return_value
            child.stdout = io.StringIO(json.dumps(event))
            child.wait.return_value = 0
            return popen.return_value

        popen.side_effect = process
        self.submit("now", dict(id=self.key, ticket="Check the log"))
        self.store.advance()
        self.submit("answer", dict(id=self.key, answers=["90 days"]))
        self.store.advance()
        first, resume, last = calls
        self.assertTrue(first[1].startswith((SKILLS / "taskwheel/SKILL.md").read_text()))
        self.assertEqual(resume[0][resume[0].index("resume") + 1], thread)
        self.assertEqual(json.loads(resume[1]), [dict(question, answer="90 days")])
        self.assertNotIn("resume", last[0])
        self.assertIn("read-only", last[0])
        self.assertTrue(last[1].startswith((SKILLS / "taskwheel-review/SKILL.md").read_text()))
        self.assertIn("90 days", last[1])
        self.assertEqual(self.snapshot()["runs"][0]["review_thread"], review)

    @patch("agent.subprocess.Popen")
    def test_review_cannot_reuse_the_implementation_session(self, popen):
        thread = str(uuid4())
        child = popen.return_value.__enter__.return_value
        child.stdout = io.StringIO(json.dumps({"type": "thread.started", "thread_id": thread}))
        with self.assertRaisesRegex(AgentError, "fresh session"):
            run_turn(self.folder, dict(tickets=["A"], work={}, thread=thread), self.fail)

    def test_reject_inconsistent_agent_outputs(self):
        question = dict(question="When?", context="Two dates.", tickets=[1])
        for reply, schema in [
            (dict(questions=[question]), REPORT),
            (dict(questions=[dict(question, tickets=[3])]), FIRST),
            (dict(outcomes=[outcome(), outcome()]), REPORT),
            (dict(outcomes=[outcome()]), REPORT),
            (dict(questions=[question], outcomes=[]), FIRST)
        ]:
            with self.assertRaises(AgentError):
                validate(reply, 2, schema)

    def test_http_boundary(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.key = uuid4().hex.encode()
        server.store = self.store
        server.wake = threading.Event()
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        host = f"127.0.0.1:{server.server_port}"
        headers = {"Authorization": "Bearer " + server.key.decode(), "Origin": "http://" + host,
                   "Content-Type": "application/json"}

        def request(method, path, **changes):
            connection = HTTPConnection(host, timeout=3)
            try:
                connection.request(method, path, json.dumps(dict(id=self.key, ticket="Test")), headers | changes)
                return connection.getresponse().status
            finally:
                connection.close()

        self.assertEqual(request("GET", "/state", Authorization=""), 401)
        self.assertEqual(request("GET", "/state", Host="elsewhere"), 403)
        self.assertEqual(request("GET", "/../store.py"), 404)
        self.assertEqual(request("POST", "/now", Origin="https://elsewhere"), 403)
        self.assertFalse(self.snapshot()["runs"])
        self.assertEqual(request("POST", "/now"), 204)
        self.assertTrue(server.wake.is_set())
        self.assertEqual(request("GET", "/state"), 200)
