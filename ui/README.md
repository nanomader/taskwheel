# TaskWheel UI · Run a ticket or start a batch

One local process serves one trusted Git checkout. It uses the two skills in this repository with Codex CLI. No separate skill installation is required.

## Start locally

Use macOS or Linux, Python 3.11 or newer, Git and a signed in Codex CLI with `exec`, `exec resume`, `--json` and `--output-schema`. From the TaskWheel repository run

```sh
python3 ui/server.py /absolute/path/to/your/project
```

Open the printed loopback address. Enter the key from the file named in the terminal. Keep it private. Anyone with the key and access to this port can start coding work. To connect from another computer, forward the same port over SSH and open `http://127.0.0.1:8765` there.

```sh
ssh -N -L 127.0.0.1:8765:127.0.0.1:8765 user@server
```

Use `--port` to choose another port. Keep the server running while you work. Closing the browser leaves it running. Use Ctrl+C in its terminal to stop it.

## Use the queue

* **Add ticket** opens a text editor. Choose **Run now** for one ticket or **Add to batch draft** to save it alongside other requests.
* **Batches** shows requests for input first, then the shared draft and previous runs. Open the draft to edit and reorder tickets. **Start batch** submits its current contents together and clears the draft. A stale tab cannot overwrite a newer draft.
* **Tickets** groups requests by batch or status. Open a ticket to see its evidence or return to the whole batch.
* **Briefing** appears only when the agent needs a decision. Read the context and example, then select a suggestion or write your own answer for each question. Suggestions are editable. Submit once. A later gap belongs in the result.
* **Results** show incomplete tickets first. For each ticket, both reports must give evidence of success and name the same full Git commit ID. TaskWheel checks that the commit exists locally when the run finishes. A branch name, an abbreviated ID or uncommitted changes alone cannot establish a match. The combined revision is shown separately.

[Walk through the five flows](flows.md) to see how retries, conflicting edits and different revisions affect what you can accept.

The amber count is the number of runs awaiting answers. A moving circle marks actual work. Appearance and motion follow browser preferences.

See the [batch list](images/batches.png), [ticket editor](images/ticket.png), [draft](images/draft.png), [briefing](images/briefing.png) and [result](images/result.png) with example data.

## What runs on your machine

Only one agent turn runs at a time. A briefing frees the worker for other runs. The first turn uses TaskWheel with the Codex `workspace-write` sandbox. The skill tells the agent to investigate before editing and wait if it needs a decision. That boundary depends on the agent following the skill. If it needs no answers it can work immediately. Answers resume the stored thread by ID. TaskWheel Review uses a fresh `read-only` session. Some repositories need permissions for Git metadata, builds or tests that the sandbox cannot grant. Inspect incomplete checks and local changes yourself.

The server binds to IPv4 loopback. Tickets and code context go to the configured Codex provider. Run it only on a trusted machine with trusted projects and agent configuration. The UI offers no merge or publication action.

The project path selects a private directory under `~/.taskwheel-ui/`. It contains the access key and a SQLite database with the draft, requests, answers, session IDs and reports. Codex keeps its own session history. The browser keeps the key and unsent briefing text for the tab session. Submit answers before closing the tab. After a server restart, queued work continues and open briefings remain available. An interrupted turn is marked for inspection and is never replayed automatically.

## Check the workflow

```sh
python3 -B -m unittest discover -s ui/tests -v
```

The tests use temporary storage, local Git commits and simulated agent replies. They do not call a model. For a manual check, open the same server in two tabs. Start a draft in one and verify it leaves the other. Submit a briefing once and check that both tabs clear the notification. Open a completed batch and compare the count with the evidence for each ticket.
