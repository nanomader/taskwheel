# TaskWheel prepares a batch of tickets for separate review and joint testing

![Three ticket paths cross a notebook of mechanical studies and pass through a precision wheel to a single checked result.](banner.png)

Use TaskWheel when several tickets share a decision but you want to review each change separately. Give the agent the original tickets, access to the projects and the limits of its authority. You can leave the work running after answering the questions that need your judgment.

* [`$taskwheel`](skills/taskwheel/SKILL.md) investigates the whole batch before editing. If it needs you, it stops with one briefing and leaves every ticket untouched. Otherwise it proceeds directly. After your reply it applies each answer wherever it matters, holds any work still blocked and tests the ready changes together in a disposable copy.
* [`$taskwheel-review`](skills/taskwheel-review/SKILL.md) gives a fresh agent an independent review task. It starts from what callers should observe, tries to expose mistakes on the submitted revisions and checks whether accepting the work as proposed would reproduce the tested result.

## Get the two skills

[TaskWheel v0.1.0](https://github.com/nanomader/taskwheel/releases/tag/v0.1.0) contains both skills and the MIT license. No TaskWheel app is required.

```sh
brew install nanomader/tap/taskwheel
```

Homebrew stores the files under `share/taskwheel`. Review them before enabling them. For Codex, link both folders once. If either destination already exists, inspect it first.

```sh
mkdir -p ~/.agents/skills
for skill in taskwheel taskwheel-review; do
  dest="$HOME/.agents/skills/$skill"
  if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    ln -s "$(brew --prefix)/opt/taskwheel/share/taskwheel/$skill" "$dest"
  fi
done
```

Start a fresh session in your project. The links follow `brew upgrade taskwheel`. Remove the links you created before running `brew uninstall taskwheel`.

### Verify the signed archive

The [release workflow](.github/workflows/release.yml) on GitHub Actions checks out the pinned v0.1.0 commit and signs build provenance for the archive with Sigstore. Homebrew checks the archive digest. To verify the signature separately, run these commands in an empty directory with the GitHub CLI.

```sh
repo=nanomader/taskwheel
file=taskwheel-0.1.0.tar.gz
gh release download v0.1.0 -R "$repo" -p "$file" -p "$file.sigstore.json"
gh attestation verify "$file" -R "$repo" --bundle "$file.sigstore.json" \
  --signer-workflow "$repo/.github/workflows/release.yml" \
  --source-ref refs/heads/main --deny-self-hosted-runners
```

For a manual installation, extract the verified archive and copy both folders under `skills/` into your agent’s skills directory. Keep each `agents/openai.yaml` in place.

## One decision across two tickets

Give the agent the original requests together. For example, in a reporting project you might write

> Use $taskwheel for these tickets. Keep all work local.
>
> 1. Add a date filter to the orders page. Show every order placed on the selected day.
> 2. Add a CSV download for the current filters. Include every matching order across all pages, once each.

Suppose the database stores UTC timestamps and each shop has a time zone. The agent finds no rule for which clock defines a day. Its briefing explains that an order placed just after midnight UTC can still belong to yesterday at the shop. Which day should the page and download use?

**Your answer** might be “Use the shop’s local calendar day for both.”

**What to expect back.** The agent gives you a local review for each ticket, normally on its own branch, with exact base and head revisions. If the export needs the date filter, its review starts from the filter change. The agent lists the review order, the exact combined revision it tested, any edits made only there and the project checks it ran or could not run.

Look for a check you can repeat. For a shop in New York, select January 1 and place orders at 04:59 and 05:00 UTC on January 2. Only the first belongs to January 1. With enough other orders to fill several pages, compare the full set of displayed order IDs with the CSV rows and check for duplicates. A successful download alone tells you little about the contents.

## Ask for an independent review

Start a fresh session with `$taskwheel-review`. Give it the original tickets and your answer, access to the project and its checks, and the review locations, bases, heads and combined revision. Include the proposed acceptance steps and the author’s report separately so the reviewer can derive expectations first. Include tickets the author says already worked.

Ask for the shortest repeatable check for each problem, the revision, and what the reviewer expected and observed. A missing check leaves a question open. A passing check supports only the behavior it exercised.

You decide what to accept. Inspecting two branches in order is different from putting the tested combination on the target, especially if someone resolved a conflict. Ask which revision to take once and what to recheck if the target or proposed result moves. Neither skill authorizes publishing, merging into the target or changing external systems. The reviewer leaves the submitted work untouched.

## How TaskWheel evolved

GoalCoder supplied the engineering workflow. The early routine took five prompts per ticket. Night Shift inspired the idea of preparing work before leaving it to run unattended. TaskWheel moved investigation ahead of the whole batch so one briefing could settle shared questions while each change remained open to review.

An early experiment and its replication covered 107 batches and 240 attempts at nine recurring requests across RQ, Spring Batch, linkding and rqlite. One practical question was whether applying the separate patches would reconstruct the files that had actually been checked.

| Instructions | Batches where the patches reproduced the checked files |
| --- | ---: |
| Requests with setup | 0 of 35 |
| Short workflow | 4 of 35 |
| Experimental TaskWheel | 20 of 35 |

These were 35 matched comparisons. Only experimental TaskWheel explicitly requested separate local comparisons. Once the checks followed deferred work through the background worker, both the short and experimental workflows passed all 78 request checks on disk.

The studies used earlier wording. They do not establish that the released skills improve quality, save human time or outperform other workflows.

[MIT License](LICENSE)
