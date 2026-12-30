# OPD completed

**Why:** the front desk and doctors need to see at a glance whose OPD visit is finished.

## Rules
1. Doctors can mark their own patients; staff can mark any patient of their hospital.
2. A visit can be completed when it is scheduled, checked in or in consultation.
3. A no-show cannot be completed. It must go back to scheduled first.
4. Completing records the time and ends location sharing.
5. If the patient is still sharing, the screen asks before completing.
6. Undo restores the status from before. It does not restart sharing; the patient must allow it again.
7. A visit completed before this feature existed has no saved status, so Undo makes it checked in.
8. If two people mark the same visit, the second is told that it is already completed, or
   to refresh if both pressed at the same instant.
9. A visit that is not scheduled accepts no location, even if the patient pressed Allow at that moment.

## Screen
- Each row on the arrivals board, and the patient's details: **Mark OPD completed**, or
  "Completed 10:42 AM" with **Undo**.
- Badge: "OPD completed". The bar above the list shows "OPD completed: 3 of 19".

## API and data
- `PATCH /api/{doctor|staff}/appointments/{id}/status` with `completed`; 409 `invalid_transition`.
- `POST /api/{doctor|staff}/appointments/{id}/reopen`; 409 `not_completed`, 404 if not theirs.
- Appointment fields `completed_at` and `completed_from`; the dashboard returns `completed_at`.

## Not included
Prescriptions, billing, reports by day, and a record of who marked the visit.

## Tests
`backend/tests/test_opd.py` for rules 1 to 4 and 6 to 9; `frontend/e2e/tracking.spec.js` for rule 5
and the screen.
