# Live tracking

**Why:** doctors and staff need to know how far away each patient is and whether they will be late.

## Rules
1. The phone sends its position about every 10 seconds; the dashboard asks for news every 5.
2. Only the latest position, the latest route and the time of reaching the hospital are stored. There is no travel history.
3. Sharing ends on Stop, check-in, consultation start, completion, no-show, deletion, or after 120 minutes.
4. A position older than 90 seconds is shown as out of date and gives no arrival time.
5. The road route is worked out again after 75 metres or 60 seconds.
6. Status, first match wins: arrived (checked in or within 150 m), no live ETA, arriving soon (10
   minutes or less), delayed (more than 5 minutes late), on time.
7. Doctors get a suggestion about who to see next. It is advice from fixed rules, never automatic.

## API and data
`/api/patient/...` for signed-in patients, `/api/visit` for links, collection `tracking_sessions`,
which MongoDB erases at `expires_at`. Limits are in `backend/.env`.

## Not included
Live traffic, and tracking with the page closed or the phone locked.

## Tests
`backend/tests/test_tracking_api.py`, `test_intelligence.py`, `test_routing.py`.
