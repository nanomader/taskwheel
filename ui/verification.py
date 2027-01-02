"""Decide what the two reports establish once, while their Git objects are local."""

import re
import subprocess


def local_commits(project, revisions):
    # Only full object IDs can enter Git. Reject refs, prefixes, tags and noncommit objects.
    ids = {rev for rev in revisions if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", rev)}
    if not ids:
        return set()
    result = subprocess.run(
        ["git", "--no-replace-objects", "-c", "protocol.allow=never", "cat-file",
         "--batch-check=%(objectname) %(objecttype)"],
        cwd=project, text=True, input="\n".join(ids) + "\n",
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        return set()
    return {line.split()[0] for line in result.stdout.splitlines() if line.endswith(" commit")}


def revision_issue(pair, commits):
    first, second = pair
    if not first or not second:
        return "A commit ID is missing."
    if first != second:
        return "The reports name different revisions. Check the same commit again."
    if first not in commits:
        return "Could not confirm a full commit ID in this project."
    return None


def compare(project, work, review):
    # The adapter orders both reports by ticket number and checks coverage.
    rows = list(zip(work["outcomes"], review["outcomes"], strict=True))
    pairs = [[row["revision"].strip().lower() for row in pair] for pair in rows]
    combined = [report.get("combined_revision", "").strip().lower() for report in (work, review)]
    commits = local_commits(project, [rev for pair in pairs for rev in pair] + combined)
    verdicts = []
    for pair, revisions in zip(rows, pairs):
        issues = []
        for source, row in zip(("Implementation", "Review"), pair):
            if row["status"] != "verified" or row["missing"].strip():
                issues.append(f"{source} · {row['missing'].strip() or 'Check incomplete.'}")
            elif not row["evidence"].strip():
                issues.append(f"{source} · Missing evidence.")
        issue = revision_issue(revisions, commits)
        if issue:
            issues.append(issue)
        verdicts.append(dict(verified=not issues, issues=issues))
    return verdicts, revision_issue(combined, commits)
