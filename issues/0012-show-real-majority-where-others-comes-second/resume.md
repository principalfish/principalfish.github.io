# Resume point — read this first

## Where we are
State `review`. All four pieces are committed and pushed: 0bca2c0b, 49699ab0, 54547a8e, 7261adab. Draft PR 103, CI passing.
Review 01 (whole branch, 2027-01-02, on 7261adab) has run: five checks and the verifier. No defects.
Builder: `local_b3dd5a95-f44d-4aa0-9bfe-4c6b97433c86`, kept for the review's fixes.

## The pending decision (exact)
Phil has been shown the findings and asked which to fix (recommended: all).

Verified, all low:
- C1 · test · `data/export/export_elections.py:1648` · untested: returning None or raising there fails no export or
  runner-up test. Fix: in `test_runner_up.py`, export a "2029 General Election" with two Others rows, assert `m`/`ru`.
  The reason offered for leaving it was wrong: a full export drops the 2019 changed-boundaries election first (:1208).
- M1 · test · `data/tests/test_runner_up.py:213` · parametrized over the importer's `ELECTION_SPECS`, so a removed spec
  silently drops that year. Fix: parametrize over literal years and look up each spec. Do this before the C2 removals.
- D1 · docs · `data/README.md:24` · `inputs/` is "read by the importers"; say "read by the importers and the export".
- M2 · cleanup · `data/tests/runner_up_seats.py:9` · shared mutable dict; wrap in `MappingProxyType`, annotate `Mapping`.
- C2 · cleanup · ten removable tests, about 81 lines (protection kept by the test in brackets, lines at 7261adab):
  `test_runner_up.py` :93 (:191), :97 (committed sources 1997), :102 (committed sources), :109 and the Middlesbrough
  constants (committed sources 2010), :152 (:384), :248 (committed sources, committed results);
  `vote-totals-view.test.js` :500 (:516), :505 (other null-comparison tests), :532 (:236); `seat.test.js` :317 (:308).

Dropped (keep these tests; each alone caught a fault the verifier put in):
- `test_export_manifest.py:1199` · only test of the source check in single-election mode
- `vote-totals-view.test.js:553` · only table-level check that the region filter applies to a same-map comparison
- `vote-totals-view.test.js:578` · only test that a party whose comparison seat is uncalled does not keep it

Models: correctness, security, verify on claude-opus-5-6; coverage, docs, common-mistakes on claude-sonnet-5-6.
Correctness and security were clean; both bundles rebuilt byte-identical.

## What the next session does
On Phil's choice: write `reviews/01`, its `review.md` line and the `findings.md` section, hand the chosen fixes to the
builder, relay its review request, then `/publish`. Once PR 103 is merged, tell the US majorities chat
(`local_58a1e3dd-4751-4c59-8b2a-38239b6e5a0f`): its build follows.

## Don't
- Apply review fixes, trim tests or mark the PR ready without Phil's words. Merging is Phil's.
- Touch issue 0011 or the US majorities issue: other chats own them.
