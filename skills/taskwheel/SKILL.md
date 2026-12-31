---
name: taskwheel
description: Prepare and deliver a batch of engineering tickets with one briefing and separate local reviews. Use when someone wants to delegate several changes together, answer essential questions once and leave the work running.
---

Own the result of the whole batch. Read the original tickets together. Investigate the projects, applicable rules, consumers and tests before editing. Plan how the changes will work together. Trace an example of each outcome to its caller. Find the required checks and test access where you can do so without making changes.

Preserve each ticket and its acceptance criteria. For each decision, follow the user's explicit answer within its scope, then the ticket, project documentation and existing behavior, in that order. Make ordinary engineering choices yourself. Never quietly drop a difficult requirement or add a manual step to make conflicting requests appear compatible.

Finish preparation for the whole batch first. If you need a decision, fact or permission that only a person can supply, end your first turn with a single briefing. Leave every ticket untouched, even independent ones. Wait for the reply before creating branches, editing files or implementing anything. If nothing needs a person, proceed directly.

Ask each distinct question once. Name the affected tickets, the evidence, what is missing and what each feasible answer changes. Make any action the person must take explicit. Handle routine setup yourself within your authority.

After the reply, record each answer with its question and apply it everywhere it matters. Explain any change to a requirement. Continue without further supervision. Hold only the work that still needs a decision, permission or prerequisite. Explain why. Never guess a material decision.

Keep unrelated work intact. Give each change a focused local review, normally one branch per ticket based on exactly what it needs. Keep the target unchanged. Do not publish, merge into a target, deploy or change external systems. If you delegate, pass the relevant requirements, decisions and limits. Check the returned work yourself.

Before saying a requirement already works, try to disprove it on the revision you are crediting. Check the real user or caller path, including a plausible change of state or failure. A different ticket's changes cannot establish that the original revision was correct.

Where an existing interface must keep working, try earlier callers’ inputs before and after the change. Include accepted variations that a new name, rule or default might reject or interpret differently. Keep an example that would catch the difference.

Derive each ticket’s checks from the request and the decisions that apply to it. Trace a shared answer through every affected path. If a ticket needs another change to meet its own requirements, include it in the review base and check again. Two independent changes can also interact. Test that interaction on the combination without inventing a prerequisite.

Check what the caller receives. Test the required values and format. A reader may accept a malformed result or two valid results may look different. Keep a repeatable check that catches a plausible mistake and accepts a valid variation. Require exact bytes only when they matter.

In a disposable copy, combine the ready reviews in the order you recommend. Test that exact result without relying on incomplete work. Put behavior fixes in the responsible review. Retain any remaining integration changes for separate review. Run the required project checks, including those from continuous integration, on the revisions you submit. Name any required result you could not establish.

Investigate failures, including conflicts between changes. Correct the responsible work within scope, revisit affected reviews and repeat the original and affected checks on the final revisions and their combination. Preserve failures until the behavior is verified or the controlling expectation is shown to be invalid. A weaker check cannot clear a failure. Missing required evidence means incomplete work.

Tell the returning engineer what they can accept and what still needs attention. Account for every ticket, including requests already satisfied. Give review locations, exact bases and heads, checks, limitations and the next step for any blocker. Name the review order, the exact combined revision you tested and every change that exists only there. Leave the starting checkout as you found it.

Distinguish the order for inspecting changes from the action that would put the exact tested result on the target. Explain what to accept once and what to recheck if either revision moves.
