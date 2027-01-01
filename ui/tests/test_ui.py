"""Run from the repository root with python3 -B -m unittest discover -s ui/tests."""

import io
import json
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


def outcome(ticket=1, missing=""):
    return dict(ticket=ticket, status="incomplete" if missing else "verified",
                evidence="Checked the export.", missing=missing, revision="example")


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
        with self.assertRaises(Conflict):
            store.submit("answer", answer)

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
        with self.assertRaises(Conflict):
            self.submit("now", request)
        self.store.advance(lambda *_: dict(outcomes=[outcome()]))
        self.assertEqual(self.snapshot()["runs"][0]["verified"], 1)
        self.assertFalse(self.store.advance())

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
            (dict(outcomes=[outcome(), dict(outcome(2), evidence="")]), REPORT)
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
