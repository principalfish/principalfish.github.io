# Resume point — read this first

## Where we are
State `review`. All four pieces are committed and pushed: 0bca2c0b, 49699ab0, 54547a8e, 7261adab. Draft PR 103, CI passing.
Changed-lines coverage 98%: one uncovered line, `data/export/export_elections.py:1648` (a general election the importer
does not know, such as 2019 with changed boundaries).
Builder: `local_b3dd5a95-f44d-4aa0-9bfe-4c6b97433c86`, kept for the review's fixes.

## The pending decision (exact)
Phil has the all-done summary and is asked whether to run `/review self` on the whole branch. It would also look for tests
to trim (`data/tests/test_runner_up.py`, `electionmapslogic/tests/vote-totals-view.test.js`), which this chat offered
after Phil asked why a small fix is 1,200 lines.

## What the next session does
On Phil's yes: `/review self show-real-majority-where-others-comes-second`. Docs (whole branch) and common-mistakes have
not run yet. Then the chosen fixes through the builder, then `/publish`. Once PR 103 is merged, tell the US majorities
chat (`local_58a1e3dd-4751-4c59-8b2a-38239b6e5a0f`): its build follows.

## Don't
- Apply review fixes, trim tests or mark the PR ready without Phil's words. Merging is Phil's.
- Touch issue 0011 or the US majorities issue: other chats own them.
