# fix: show the real majority where Others comes second

34 Westminster seats show the wrong majority. Small parties and independents are added together into one "Others" row, and the site counts that row as a single candidate. Where the row comes second, the majority is measured against the combined total, not the real runner-up, so it comes out too small. Slough in 2024 shows 1,198 and should show 3,647.

The export adds the real majority and the runner-up's party to those seats, checked against the votes before it is used. The page then uses them in the seat popup, the majority filter and the second-place filter, and the popup says that "Others" is several candidates. When a by-election replaces a seat's result, the old majority goes with it.

It also adds a row to the vote totals table for a party that won seats last time and has none now, so its losses show in the seat changes.

The issue has the full list of seats, and what is left as it is.

Closes #100

Progress: the plan checklist on #100
