# In hospital, or how far away

**Why:** the front desk and doctors want one list that says who is in the hospital and how far away the others are.

## Rules
1. In hospital: checked in, in consultation, or scheduled with the last known position at most 50 metres
   from the hospital in a straight line (`ARRIVAL_RADIUS_METERS`).
2. The last known position counts even when it is old, because phones are locked after arriving. The table
   shows its age. A position further away than 50 metres ends it.
3. Everyone else who shares a position gets the straight-line distance, in whole metres below 1 km,
   rounded up. Without a position the table says why.
4. Completed visits and no-shows are not in hospital.
5. It is only a mark. Check-in stays a decision of the desk, and still ends location sharing.

6. Timing: "Out of time" with the minutes when late by the live queue rules (more than 5 minutes), else "In
   time" once there is an arrival or a live estimate, else "Not due yet". No-shows have none.
7. Contact is offered only for patients who are out of time, still scheduled and not in hospital: call,
   or WhatsApp with a message typed in. Without a number, "Add number to contact" opens the details.

## Screen
**View**: "Table", which opens first, or "Timeline". Columns: Patient, Appointment, Status ("In hospital",
"Not in hospital", "Not known", "Visit finished", "No-show"), Distance ("84 m away", with its age), Timing.
On a phone the appointment time and the timing are under the name.

## API and data
Dashboard: `arrival_radius_m`, and `in_hospital` for each appointment. Nothing new is stored.

## Demo
20 patients. `scripts.seed` gives 10 of them a simulated position; `--without-positions` leaves that out.

## Not included
Checking patients in automatically, and allowing for GPS error.

## Tests
`backend/tests/test_in_hospital.py`, `frontend/src/lib/queue.test.js`, `frontend/e2e/tracking.spec.js`.
