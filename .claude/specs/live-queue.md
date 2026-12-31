# Live queue numbers

**Why:** patients arrive early, late or not at all. The front desk and doctors need the order that
really applies now, and to find who is late, here or done.

## Rules
1. **Actual no.** is the place by appointment time in one doctor's session; equal times go by booking.
   It counts completed visits and no-shows, so finishing visits does not change it. Adding an earlier
   appointment or deleting one does.
2. A gap of more than 4 hours between appointments starts a new session, numbered from 1 again. All
   sessions share the doctor's time.
3. **New no.** follows arrival, at 15 minutes per patient (`CONSULTATION_MINUTES`). Whoever is on time
   keeps the place of their appointment. Whoever is more than 5 minutes late gets the place of the time
   they arrived or are expected.
4. Someone further back goes first only if their whole visit fits in a gap before the next patient.
5. Arrival is: the recorded time; else when the phone reached the hospital; else the live estimate; else
   the last estimate, until 5 minutes after it has passed; else the appointment time.
6. More than 5 minutes past the appointment with none of these: placed last, without a time.
7. Late means more than 5 minutes after the appointment (`DELAY_GRACE_MINUTES`), by the arrival in rule 5
   or by the clock when there is no news. It stays visible after the visit.
8. Check-in, or a doctor starting the consultation, records the arrival. **Undo check-in** asks, then
   erases it. A no-show marked by mistake can be checked in and keeps its arrival time.
9. Patients in consultation, completed or no-show have no new number.
10. The suggestion for doctors follows the same order. Rows hold still under a mouse pointer.

## Screen
- Each row: **Actual 2**, and **New 4** when it differs; "Turn about 10:57 AM, 2 ahead" or "next".
- **Order**: "New no. (by arrival)", the default, or "Actual no. (by appointment)".
- Filters with counts: All, Late, On the way, In hospital, In consultation, No live location, Completed, No-show.

## API and data
Each dashboard appointment has `queue`: `number`, `new_number`, `ahead`, `expected_start`,
`minutes_late`, `is_late`, `arrived_at`. Appointment fields `arrived_at`, `started_at` and `created_at`, and session field `reached_at`; older
records lack them.

## Not included
A different length per doctor or visit, telling patients their number, and moving someone by hand.

## Tests
`backend/tests/test_queue.py`, `frontend/src/lib/queue.test.js`, `frontend/e2e/tracking.spec.js`.
