"""Project state. Only the worker can advance an agent turn."""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from uuid import UUID

from agent import AgentError, run_turn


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
        return dict(project=self.project.name, version=version, draft=json.loads(tickets), runs=runs)

    def submit(self, action, body):
        with self.transaction() as db:
            if action in ("draft", "start"):
                version, saved = db.execute("SELECT * FROM draft").fetchone()
                if version != body["version"]:
                    raise Conflict("The draft changed elsewhere. Check the latest draft before saving.")
                tickets = strings(body["tickets"], empty=True) if action == "draft" else []
                db.execute("UPDATE draft SET version=version+1, tickets=?", (json.dumps(tickets),))
                if action == "draft":
                    return
            key = str(UUID(body["id"]))
            if action == "answer":
                row = db.execute("SELECT data FROM runs WHERE id=? AND phase='briefing'", (key,)).fetchone()
                if not row:
                    raise Conflict("This briefing is no longer awaiting answers.")
                run = json.loads(row[0])
                run["answers"] = strings(body["answers"])
                if len(run["answers"]) != len(run["questions"]):
                    raise ValueError
                db.execute("UPDATE runs SET phase='queued', data=? WHERE id=?", (json.dumps(run), key))
            elif action in ("start", "now"):
                tickets = strings(json.loads(saved) if action == "start" else [body["ticket"]])
                data = dict(batch=action == "start", tickets=tickets, created=int(time.time()))
                try:
                    db.execute("INSERT INTO runs VALUES (?, 'queued', ?)", (key, json.dumps(data)))
                except sqlite3.IntegrityError:
                    raise Conflict("This run was already submitted.") from None
            else:
                raise ValueError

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
                # Never count a missing implementation check as a pass just because review passed.
                run["verified"] = sum(a["status"] == b["status"] == "verified"
                                      for a, b in zip(result["outcomes"], review["outcomes"], strict=True))
                phase = "finished"
        except Exception as exc:
            # Keep the queue moving without exposing agent output or local paths to the page.
            phase = "failed"
            run["error"] = str(exc) if isinstance(exc, AgentError) else (
                f"Could not complete the agent turn ({type(exc).__name__}). Inspect the project before retrying.")
        save()
        return True
