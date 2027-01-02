# TaskWheel UI · What should happen to my tickets?

The implementation says a refund appears on the receipt in commit A. The reviewer checks commit B. Both say the receipt is correct. Which version should I accept?

TaskWheel shows both commits and marks the ticket incomplete until the same version has evidence from both checks. The other tickets keep their own results.

These are the cases to try when reviewing the UI. Use a disposable project and two browser tabs.

| What I do | When it works | When something goes wrong | Edge case to try |
| --- | --- | --- | --- |
| Run a ticket now | I can find it in Tickets. My batch draft stays as it was. | If the reply gets lost, the browser retries once with the same request ID. I get one run. | Submit the same text again deliberately. A new request gets its own run. |
| Prepare a batch | I can add, edit and reorder tickets from either tab. Only Start batch sends the saved draft to the worker. | A stale edit keeps my text and leaves the newer draft alone. | Start from two tabs. Only one batch gets those tickets. A later draft survives a retry. |
| Answer the agent | If the agent has enough context it goes straight ahead. Otherwise I answer all questions together. One answer can apply to several tickets. | A blank answer leaves the briefing open. A conflicting reply cannot replace the first submission. | Close the tab, reopen the briefing and answer it while another run is queued. Only the original session gets the reply. |
| Come back later | Closing the browser leaves work running. A waiting briefing frees the worker for the next run. | If the server stops mid turn, inspect the interrupted run before starting again. TaskWheel never repeats that turn automatically. | If review fails, I can still inspect the implementation evidence. No ticket gets credit for the missing review. |
| Decide what to accept | Both sessions report success with evidence for the same full commit in this project. The list, count and ticket agree. | Different commits, missing evidence or an unknown revision leave that ticket incomplete. I see why without opening the checks. | Reverse the order of the review results. Match by ticket number. Different tickets can have different commits. A combined check has its own revision. |

## What I can trust

A verified ticket has two reports with evidence of success and the same full commit ID. TaskWheel confirms that the commit exists locally when the run finishes. It cannot prove which files the agents actually tested. I still need to compare their evidence with the change I plan to accept.

If both tickets pass separately but the agents checked different combinations, the list still counts the two tickets and says **Check combination**. I need to test the exact combination before accepting both. Older runs keep their reports and get no automatic credit because TaskWheel did not check commits at the time.
