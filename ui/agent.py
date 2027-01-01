"""One Codex thread for the work, a fresh read only thread for review."""

import json
import subprocess
import tempfile
from pathlib import Path
from uuid import UUID

SKILLS = Path(__file__).resolve().parents[1] / "skills"
TEXT = {"type": "string"}
NUMBER = {"type": "integer"}


def record(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def array(item):
    return dict(type="array", items=item)


QUESTION = record(tickets=array(NUMBER), context=TEXT, example=TEXT, question=TEXT,
                  suggestions=array(record(answer=TEXT, consequence=TEXT)))
OUTCOME = record(ticket=NUMBER, status={"type": "string", "enum": ["verified", "incomplete"]},
                 evidence=TEXT, missing=TEXT, revision=TEXT)
REPORT = record(outcomes=array(OUTCOME), review_details=TEXT)
# Only the first turn can surface questions. Both later turns must account for every ticket.
FIRST = record(response={"anyOf": [record(questions=array(QUESTION)), REPORT]})


class AgentError(Exception):
    pass


def validate(reply, count, schema):
    """The CLI constrains shape. Also check meaning before crediting any result."""
    numbers = set(range(1, count + 1))
    if "questions" in reply:
        if schema is not FIRST or not reply["questions"] or "outcomes" in reply:
            raise AgentError("Unexpected briefing. Inspect the agent session.")
        for question in reply["questions"]:
            if not (set(question["tickets"]) <= numbers and question["tickets"]
                    and question["question"].strip() and question["context"].strip()):
                raise AgentError("A question lacks context or references an unknown ticket.")
    else:
        rows = reply["outcomes"]
        if len(rows) != count or {row["ticket"] for row in rows} != numbers:
            raise AgentError("The agent did not account for every ticket exactly once.")
        for row in rows:
            if row["status"] == "verified":
                if not row["evidence"].strip() or row["missing"].strip():
                    raise AgentError("A verified outcome lacks evidence or still has gaps.")
            elif row["status"] != "incomplete" or not row["missing"].strip():
                raise AgentError("The agent did not explain an incomplete outcome.")
        rows.sort(key=lambda row: row["ticket"])
    return reply


def run_turn(project, run, remember):
    reviewing = "work" in run
    resume = run.get("thread") if not reviewing else None
    if "answers" in run and not reviewing and not resume:
        raise AgentError("Original session unavailable. Check the checkout before retrying.")
    tickets = [{"ticket": n, "request": text} for n, text in enumerate(run["tickets"], 1)]
    decisions = [dict(q, answer=a) for q, a in zip(run.get("questions", []), run.get("answers", []), strict=True)]
    if resume:
        message = json.dumps(decisions)
    else:
        skill = "taskwheel-review" if reviewing else "taskwheel"
        instructions = (SKILLS / skill / "SKILL.md").read_text(encoding="utf8")
        data = dict(tickets=tickets)
        if reviewing:
            data.update(decisions=decisions, work=run["work"])
        message = instructions + "\n\n" + json.dumps(data)
    schema = REPORT if reviewing or resume else FIRST
    sandbox = "read-only" if reviewing else "workspace-write"
    args = ["codex", "exec", "--sandbox", sandbox]
    if resume:
        args.extend(["resume", str(UUID(resume))])
    with tempfile.TemporaryDirectory() as directory:
        spec = Path(directory) / "response.json"
        result = Path(directory) / "result.json"
        spec.write_text(json.dumps(schema))
        args.extend(["--json", "--output-schema", str(spec), "-o", str(result), "-"])
        # Stream only session metadata. Tool output may contain private project data.
        # A file avoids a pipe deadlock if the CLI emits events while reading a large batch.
        request = Path(directory) / "request"
        request.write_text(message, encoding="utf8")
        with request.open("rb") as source, subprocess.Popen(
            args, cwd=project, stdin=source, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, encoding="utf8"
        ) as process:
            thread = None
            for line in process.stdout:
                event = json.loads(line)
                if event.get("type") == "thread.started":
                    if thread:
                        raise AgentError("More than one agent session started for this turn.")
                    thread = str(UUID(event["thread_id"]))
                    if reviewing and thread == run["thread"]:
                        raise AgentError("Review must use a fresh session.")
                    if not resume:
                        remember("review_thread" if reviewing else "thread", thread)
            if process.wait() or not thread or (resume and thread != resume):
                raise AgentError("Codex did not complete the expected session. Check the CLI and its login.")
        reply = json.loads(result.read_text(encoding="utf8"))
        return validate(reply["response"] if schema is FIRST else reply, len(tickets), schema)
