---
name: taskwheel-review
description: Independently verify a set of engineering tickets against the original requests and decisions, including work reported as already satisfied. Use when reviewing an unattended batch or checking whether its separate reviews actually deliver the promised result.
---

Begin with the original requests. Apply the user's answers where they govern, then the ticket, applicable documentation and existing behaviour. Before reading the author's account or tests, describe what a user or caller must observe. Which plausible wrong result would be hardest to notice?

Choose checks from the request before trusting the listed dependencies. Trace each decision through every ticket it covers. Try to demonstrate that mistake on the actual revision proposed for each ticket, including its prerequisites. A result can depend on how a state was reached. Vary a meaningful input, ordering, permission or failure when it could change the answer. Check an existing feature as critically as a new one. Accept a different implementation if it satisfies the request.

Give the engineer a small check they can repeat. Show one plausible mistake that it catches. Try the earlier revision when the behaviour was meant to change. If the check itself is new, make sure it fails for the right reason. For behaviour that should stay the same, replay existing callers’ inputs on the old and new revisions. Try an accepted variation that could become ambiguous or change meaning. Distinguish observed behaviour from a documented guarantee. Try a deliberately wrong result in a disposable copy when useful. Revisit any earlier finding and say what resolved it or what is still open.

Find the project checks that apply to these changes, including those run by continuous integration. Compare them with what actually ran on the submitted revisions. Run any missing checks you can and name any required result you could not establish.

Check that the proposed way to accept the work produces the exact tested result. Compare it with the individual changes and account for any conflict resolution or other edits. Where independent changes affect the same outcome, use them together and keep a repeatable check of what the caller receives. Look for an unrelated change masking a defect, a missing change or a decision that did not reach every affected ticket. Keep any experiment in a disposable copy. Do not edit the submitted work, publish, merge into a target or change external systems.

Report the evidence for each ticket. Give the requirement, revision, shortest repeatable check, expected result and observation for each material problem. Try to disprove your finding first. Distinguish a demonstrated defect from a required check you could not perform. Explain what would settle the latter. Leave preferences out of the verdict. A passing check supports only the behaviour it exercised.

Explain how the engineer can take the exact result you checked. Distinguish any conflict already resolved in that result from work the engineer still needs to do.
