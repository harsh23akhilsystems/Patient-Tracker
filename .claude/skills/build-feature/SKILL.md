---
name: build-feature
description: Add a feature to Patient Tracker from spec to tested screen.
---

# Build a feature

1. Write the spec with the `write-spec` skill. Ask the user only about choices that are theirs to make.
2. Backend: rule in `domain/`, query in `repositories/` (and its signature in `services/ports.py`), use case in `services/`, route in
   `api/routes/queue.py`, which serves doctors and staff, field in `schemas.py`. Then a test in `backend/tests/`.
3. Frontend: call in `api/client.js`, component, styles from `src/styles/`. Then a journey in `frontend/e2e/`.
4. Records saved before the change lack the new fields. Read them with a default.
5. Run the `run-checks` skill, look at screenshots at 1440px and 390px, and update the README.

The user's app reloads by itself when files are saved, so keep the code working between edits.
