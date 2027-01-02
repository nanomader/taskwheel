"""Project state. Only the worker can advance an agent turn."""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from uuid import UUID

from agent import AgentError, run_turn
from verification import compare


class Conflict(Exception):
    pass


def strings(items, *, empty=False):
    if (not isinstance(items, list) or not (items or empty) or
            not all(isinstance(item, str) and item.strip() for item in items)):
        raise ValueError
    return items


class Store:
    def __init__(self, project, path):
        self.project = project
        self.path = path
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS draft (version INTEGER PRIMARY KEY, tickets TEXT)")
            db.execute("INSERT INTO draft SELECT 0, '[]' WHERE NOT EXISTS (SELECT 1 FROM draft)")
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, phase TEXT, data TEXT)")
            # The last process may have made changes. Never replay a claimed turn.
            db.execute("UPDATE runs SET phase='interrupted' WHERE phase IN ('working','reviewing')")

    @contextmanager
    def transaction(self, write=True):
        with closing(sqlite3.connect(self.path)) as db, db:
            # Read, check and update as one operation even with multiple browser tabs.
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    def snapshot(self):
        with self.transaction(False) as db:
            version, tickets = db.execute("SELECT * FROM draft").fetchone()
            runs = [dict(json.loads(data), id=key, phase=phase)
                    for key, phase, data in db.execute("SELECT * FROM runs ORDER BY rowid DESC")]
        for run in runs:
            if run["phase"] == "finished":
                # Older totals only counted success flags. Never infer a historical Git check.
                if "verdicts" not in run:
                    run["verdicts"] = [dict(verified=False, issues=["This run predates commit checks."])
                                       for _ in run["tickets"]]
                    run["combined_issue"] = "No recorded commit check."
                run["verified"] = sum(v["verified"] for v in run["verdicts"])
        return dict(project=self.project.name, version=version, draft=json.loads(tickets), runs=runs)

    def submit(self, action, body):
        with self.transaction() as db:
            if action == "draft":
                self.replace_draft(db, body["version"], strings(body["tickets"], empty=True))
                return

            key = str(UUID(body["id"]))
            row = db.execute("SELECT phase, data FROM runs WHERE id=?", (key,)).fetchone()
            existing = json.loads(row[1]) if row else None
            if action == "answer":
                answers = strings(body["answers"])
                if existing and existing.get("answers") == answers:
                    return
                if not row or row[0] != "briefing":
                    raise Conflict("This briefing is no longer awaiting answers.")
                if len(answers) != len(existing["questions"]):
                    raise ValueError
                existing["answers"] = answers
                db.execute("UPDATE runs SET phase='queued', data=? WHERE id=?", (json.dumps(existing), key))
                return

            if action not in ("start", "now"):
                raise ValueError
            batch = action == "start"
            # The browser can lose the reply after commit. Match the original request before
            # touching the draft, which may already contain the next batch.
            if existing:
                same = (existing.get("draft_version") == body["version"] if batch
                        else existing["tickets"] == [body["ticket"]])
                if existing["batch"] == batch and same:
                    return
                raise Conflict("This run ID already belongs to a different request.")
            data = dict(batch=batch, created=int(time.time()))
            if batch:
                data["draft_version"] = body["version"]
                data["tickets"] = strings(self.replace_draft(db, body["version"], []))
            else:
                data["tickets"] = strings([body["ticket"]])
            db.execute("INSERT INTO runs VALUES (?, 'queued', ?)", (key, json.dumps(data)))

    @staticmethod
    def replace_draft(db, expected, tickets):
        version, saved = db.execute("SELECT * FROM draft").fetchone()
        if type(expected) is not int or expected != version:
            raise Conflict("The draft changed elsewhere. Check the latest draft before saving.")
        db.execute("UPDATE draft SET version=version+1, tickets=?", (json.dumps(tickets),))
        return json.loads(saved)

    def advance(self, agent=run_turn):
        with self.transaction() as db:
            row = db.execute("SELECT id, data FROM runs WHERE phase='queued' ORDER BY rowid LIMIT 1").fetchone()
            if not row:
                return False
            key, data = row
            db.execute("UPDATE runs SET phase='working' WHERE id=?", (key,))
        run = json.loads(data)
        phase = "working"

        def save():
            with self.transaction() as db:
                db.execute("UPDATE runs SET phase=?, data=? WHERE id=?", (phase, json.dumps(run), key))

        def remember(field, value):
            run[field] = value
            save()

        try:
            result = agent(self.project, run, remember)
            if result.get("questions"):
                phase = "briefing"
                run["questions"] = result["questions"]
            else:
                phase = "reviewing"
                remember("work", result)
                review = agent(self.project, run, remember)
                run["review"] = review
                run["verdicts"], run["combined_issue"] = compare(self.project, result, review)
                phase = "finished"
        except Exception as exc:
            # Keep the queue moving without exposing agent output or local paths to the page.
            phase = "failed"
            run["error"] = str(exc) if isinstance(exc, AgentError) else (
                f"Could not complete the agent turn ({type(exc).__name__}). Inspect the project before retrying.")
        save()
        return True
