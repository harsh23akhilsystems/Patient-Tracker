---
name: team-review
description: Have the 10 project agents check a feature or the whole app. Use when asked for a team review.
---

# Team review

1. State the scope: which feature, which files, which spec.
2. Start these together, for review only: product-owner, backend-engineer, frontend-engineer,
   database-guardian, security-reviewer, privacy-reviewer, ux-reviewer, operations-engineer.
3. Run `qa-tester` and `browser-tester` one after the other, not together: they load the computer.
4. Check each finding in the code yourself before acting. Agents can be wrong or repeat each other.
5. Fix what is confirmed and in scope, run the `run-checks` skill, then report: fixed, left, not tested.

Tell the engineers and the product owner explicitly not to edit during a review.
Ten agents use a lot of tokens. For a small change, pick the two or three that fit.
