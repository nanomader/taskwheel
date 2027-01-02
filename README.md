# TaskWheel · A senior engineer’s workflow

![Three ticket paths cross a notebook of mechanical studies and pass through a precision wheel to a single checked result.](banner.png)

Give your coding agent one ticket or five. Answer its questions while you’re still at your desk, then leave it working overnight.

**Before you leave**, [TaskWheel](skills/taskwheel/SKILL.md) reads the tickets, traces the code and plans how to test each change. If it needs you, it asks all its questions together and waits before editing.

**While you’re away**, the agent builds what it can, tests the changes together and fixes problems it finds. Leave the session running on your computer or a server.

**When you return**, review each change separately. See what passed, what’s still blocked and how to try the exact version the agent tested. You decide what to merge.

## Get the two skills

Paste this into your coding agent. It may ask you to confirm.

```text
Review the two skills in https://github.com/nanomader/taskwheel.
Explain what they do, then install them for this agent.
```

Or use the [skills CLI](https://github.com/vercel-labs/skills) with Node.js. Choose your agent and both skills when prompted.

```sh
npx skills add nanomader/taskwheel --global --copy
```

<details>
<summary>Other ways to install the skills</summary>

* Ask the [Codex skill installer](https://learn.chatgpt.com/docs/build-skills) for `skills/taskwheel` and `skills/taskwheel-review` from this repository.
* Copy both complete [skill folders](skills/) into `~/.claude/skills/` for [Claude Code](https://code.claude.com/docs/en/skills) or `~/.agents/skills/` for Codex.

</details>

<details>
<summary><a name="verify-the-signed-archive"></a>Install with Homebrew or verify the signed archive</summary>

[TaskWheel v0.1.0](https://github.com/nanomader/taskwheel/releases/tag/v0.1.0) includes both skills and the MIT license.

```sh
brew install nanomader/tap/taskwheel
```

Homebrew keeps the files in its own directory. Link them once so your agent sees upgrades. Review the files first. This skips existing entries.

```sh
dir="$HOME/.agents/skills"  # For Claude Code use "$HOME/.claude/skills"
mkdir -p "$dir"
for skill in taskwheel taskwheel-review; do
  dest="$dir/$skill"
  if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    ln -s "$(brew --prefix)/opt/taskwheel/share/taskwheel/$skill" "$dest"
  fi
done
```

Remove only the links you created before running `brew uninstall taskwheel`.

**Verify the signed archive**

Homebrew checks the archive checksum. To verify the Sigstore attestation from our [release workflow](.github/workflows/release.yml), run these commands in an empty directory with the GitHub CLI.

```sh
repo=nanomader/taskwheel
file=taskwheel-0.1.0.tar.gz
gh release download v0.1.0 -R "$repo" -p "$file" -p "$file.sigstore.json"
gh attestation verify "$file" -R "$repo" --bundle "$file.sigstore.json" \
  --signer-workflow "$repo/.github/workflows/release.yml" \
  --source-ref refs/heads/main --deny-self-hosted-runners
```

For a manual installation, extract the verified archive and copy both folders under `skills/` into your agent’s skills directory. Keep each `agents/openai.yaml` in place.

</details>

## Try it

For a local queue with a shared batch draft, one briefing and independent review, [run the optional browser UI with Codex CLI](ui/README.md).

Open a new chat in your project. Paste or attach your tickets.

> Use TaskWheel for this ticket. The CSV export stops at the first page. Include every matching order.

> Use TaskWheel for these five tickets. I’ll answer your questions before I leave. Keep the changes local.

For a second opinion, start a fresh chat with [TaskWheel Review](skills/taskwheel-review/SKILL.md). Share the tickets, your answers, the proposed changes and the exact version the first agent tested.

> Use TaskWheel Review to check these changes. Show me how to reproduce anything that’s wrong.

If your agent misses the name, select the skill explicitly.

<details>
<summary>One decision across two tickets</summary>

One ticket adds a date filter. Another exports the filtered orders to CSV. An order placed at 11:59 pm in New York can fall on the next day in UTC. Which day should it appear under?

You answer, “Use the shop’s local day everywhere.” The agent can now check both features with orders a minute apart, just before and at midnight. The page and the download should agree, even when matching orders span several pages.

Keep the changes separate for review. If the export needs the filter, review the filter first. Ask the reviewer to check that accepting both changes reproduces the tested result, including any fixes made when combining them.

</details>

[Read the Night Shift guide](https://nanomader.github.io/night-shift-field-guide/#taskwheel) · [MIT license](LICENSE)

## How TaskWheel evolved

<details>
<summary>From five GoalCoder prompts to two skills</summary>

In GoalCoder I asked an agent to investigate a ticket, plan the change, build and test it, then review its own work. An optional fifth prompt turned the result into a walkthrough.

[Working overnight](https://nanomader.github.io/night-shift-field-guide/) changed when I wanted the questions. Why wait until the agent finishes one ticket to find out what it needs from me on the next? TaskWheel brings those questions together. TaskWheel Review lets a fresh agent check the result.

</details>

<details>
<summary>What we learned from 107 batches</summary>

An early study and its replication covered 240 attempts at nine requests across RQ, Spring Batch, linkding and rqlite. In 35 matched comparisons we asked whether applying the separate patches reproduced the files the agent tested.

| Instructions | Batches where the patches reproduced the checked files |
| --- | ---: |
| Requests with setup | 0 of 35 |
| Short workflow | 4 of 35 |
| Experimental TaskWheel | 20 of 35 |

Only experimental TaskWheel explicitly requested separate local comparisons. Once we followed deferred work through the background worker, the short workflow and experimental TaskWheel both passed all 78 original request checks on disk.

We tested earlier prompts. These results don’t tell us whether the released skills improve quality or save review time.

</details>
