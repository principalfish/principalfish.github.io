import re, sys, os
P = "/home/philiph/workspace/principalfish.github.io/.planner/issues/"
I1 = P + "0001-poll-errors-simulation/"
T = I1 + "threads/"
F = {
 "I1plan": I1 + "plan.md", "I1dec": I1 + "decisions.md", "I1issue": I1 + "issue.md", "I1resume": I1 + "resume.md",
 "I1meta": I1 + "meta.json", "I1review": I1 + "review.md", "I1rev03": I1 + "reviews/03-2026-11-08.md",
 "MR": T + "reviews/poll-errors-simulation-20261026-134d1fc4-uncertainty-methodology/review.md",
 "FR": T + "reviews/poll-errors-simulation-20261026-134d1fc4-full/review.md",
 "FXplan": T + "fix-poll-errors-simulation-review-findings/plan.md",
 "FXass": T + "fix-poll-errors-simulation-review-findings/assessment.md",
 "WMissue": T + "add-monte-carlo-uncertainty-to-westminster-projection/issue.md",
 "WMplan": T + "add-monte-carlo-uncertainty-to-westminster-projection/plan.md",
 "WMbriefs": T + "add-monte-carlo-uncertainty-to-westminster-projection/briefs.md",
 "WMnote": T + "add-monte-carlo-uncertainty-to-westminster-projection/independent-note.md",
 "USplan": T + "add-us-election-uncertainty-and-overall-poll-trackers/plan.md",
 "USbriefs": T + "add-us-election-uncertainty-and-overall-poll-trackers/briefs.md",
 "ANplan": T + "anchor-us-senate-swings-to-matching-house-national-baselines/plan.md",
 "ANass": T + "anchor-us-senate-swings-to-matching-house-national-baselines/assessment.md",
 "I3plan": P + "0003-refine-westminster-and-us-poll-error-models/plan.md",
 "I3dec": P + "0003-refine-westminster-and-us-poll-error-models/decisions.md",
 "I3resume": P + "0003-refine-westminster-and-us-poll-error-models/resume.md",
 "I3issue": P + "0003-refine-westminster-and-us-poll-error-models/issue.md",
 "I4plan": P + "0004-us-poll-errors-uncertainty/plan.md",
 "I4issue": P + "0004-us-poll-errors-uncertainty/issue.md",
}
cache = {}
def lines(k):
    if k not in cache:
        with open(F[k], encoding="utf-8") as fh:
            cache[k] = fh.read().split("\n")
    return cache[k]
for row in open(sys.argv[1], encoding="utf-8"):
    row = row.rstrip("\n")
    if not row or row.startswith("#"): continue
    k, cited, pat = row.split("\t", 2)
    hits = [i + 1 for i, l in enumerate(lines(k)) if re.search(pat, l)]
    print(f"{k}\tcited {cited}\tfound {hits[:8]}\t/{pat}/")
