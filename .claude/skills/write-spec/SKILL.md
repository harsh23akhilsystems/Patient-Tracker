---
name: write-spec
description: Write or update a feature spec in .claude/specs before building a feature.
---

# Write a spec

Save as `.claude/specs/<feature>.md`, at most one page:

1. **Why**: who needs it, in one or two sentences.
2. **Rules**: numbered and testable. Who may do it, when it is refused, what it changes, how it is undone.
3. **Screen**: where it appears and the exact wording.
4. **API and data**: routes, fields, error codes.
5. **Not included**: what was left out on purpose.
6. **Tests**: the file that proves each rule.

Check each statement against the code. When the code changes, update the spec in the same change.
