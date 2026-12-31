# Patient Live Tracking & Appointment Intelligence

Patients share their live location on the way to hospital. Doctors and hospital staff see each
patient's position, road distance, ETA and status. Doctors also get a rule-based suggestion about
whether to see the next patient first.

The screens follow `patient-tracker.pen` (pen.dev), which loads its map images from `design-assets/`.

All people and the hospital are fictional. **This is a demo MVP, not a certified medical system.**

## Quick start

Needs Docker, Python 3.11+, Node 22.12+ and internet access (for map tiles and routing).

```bash
./scripts/setup.sh        # once: .env, dependencies, database, demo data
./scripts/dev.sh --seed   # start everything; --seed resets appointments to "now"
```

| What | URL |
|---|---|
| Patient page | http://localhost:5173/patient |
| Doctor dashboard | http://localhost:5173/doctor |
| Staff dashboard (every doctor's patients) | http://localhost:5173/staff |
| API docs | http://127.0.0.1:8000/docs |

Sign-ins last per browser tab, so a patient and a doctor can be open side by side.

- Doctors: `dr.mehra` (main queue), `dr.iyer`, `dr.bansal`
- Staff: `reception`
- 20 patients: `vikram`, `rohan`, `ananya`, `farah`, `joseph`, `neha` (Dr. Mehra), `priya`, `aarav`
  (Dr. Iyer), `zoya`, `geeta`, `sunil`, `kabir`, `imran`, `devika`, `arjun`, `ritu`, `pooja`, `om`,
  `manoj`, `nisha` (Dr. Bansal)
- Password for all: `DEMO_PASSWORD` in `backend/.env` (`demo-care-2026` unless changed)

### Set your hospital's location

Sign in as staff, press **Hospital location**, click the hospital on the map (or drag the pin), fill in the
name and address, and save. Every distance is measured to that point. **Use my current location** works
best on a phone; a computer is often kilometres off, and then only the map moves there. You can also
paste `latitude, longitude`. Resetting demo data keeps the location.

### Ask a patient for their location

1. Open the patient on the staff or doctor dashboard and save their mobile number.
2. Press **Send on WhatsApp**. The patient's chat opens in WhatsApp Web with the message typed in; press
   send there. **Other ways** offers SMS and copying.
3. The patient opens the link and presses **Allow**. No sign-in is needed. Tracking starts only then.

If they press **Don't allow**, the dashboard says so. A link opens one appointment, stops working 4
hours after the appointment time, and is replaced when you create a new one. Phones can
only open links while the app is shared: see [Using a real phone](#using-a-real-phone).

### Mark an OPD visit completed

Press **Mark OPD completed** on the patient's row, or in their details. Doctors and staff can both do
it, and the bar above the list counts how many are done. This stops location sharing. **Undo** returns
the patient to the status they had before, but they must allow sharing again.

### Add your own patients with a location

Press **Add patient** on the staff or doctor dashboard and fill in the form. The private link is then
prepared by itself (while phone sharing is on): press **Send on WhatsApp**. These patients have no password; they use the link.

To add a demo patient who can also sign in: **Terminal > Run Task > Add patient** in VS Code, or
`cd backend && .venv/bin/python -m scripts.manage add-patient`. It asks for the name, mobile number, location (an area of Delhi,
or `latitude, longitude`), doctor and time. The location is where a *simulated* journey starts; a real
phone sends its own GPS position instead. For a later visit, use `add-appointment ... --location Saket`.

### Add your own doctors and staff

Any number of doctors and staff can have their own login. Resetting demo data keeps them.

```bash
cd backend      # add-user asks for a password (8+ characters)
.venv/bin/python -m scripts.manage add-user doctor dr.shah "Dr. Asha Shah"
.venv/bin/python -m scripts.manage add-user staff frontdesk "Front Desk"
.venv/bin/python -m scripts.manage add-user patient ravi "Ravi Kumar"
.venv/bin/python -m scripts.manage add-appointment ravi dr.shah --in-minutes 45
```

Staff see every patient at the hospital straight away. A doctor sees a patient once they have an
appointment together. Distance appears when the patient starts sharing.

### Demo in two minutes

1. Sign in as `dr.mehra` in one tab and `vikram` in another.
2. As Vikram, tick the consent box and press **Start sharing** (real device location), or
   **Simulate a journey** (an invented drive, labelled "Simulated" everywhere).
3. Do the same as `rohan`. The dashboard suggests seeing Rohan before Vikram.

### Who is in hospital

The dashboard opens as a **Table**. A patient who is checked in, or whose last position is within 50 m of the
hospital (`ARRIVAL_RADIUS_METERS` in `backend/.env`), is marked **In hospital**. For everyone else it shows the
distance in a straight line. **Timing** says **In time**, **Out of time** (more than 5 minutes late) or **Not due
yet**. For someone who is out of time and not here yet it has their number and a **WhatsApp** button. **Timeline** shows appointments against expected arrivals.

Resetting the demo gives 10 patients a simulated position for 2 hours: two are in hospital, one is 90 m away,
seven are around Delhi. They stand still until you run the simulation below. GPS can be off by more
than 50 m indoors, so check in patients at the desk.

### Queue numbers

- **Actual no.** is the place by appointment time for one doctor. It does not change as visits finish.
- **New no.** is the place by arrival, at 15 minutes per patient (`CONSULTATION_MINUTES` in `backend/.env`).
  On-time patients keep the place of their appointment, or move up when someone is late; late ones get the place of their arrival. Someone
  who is early goes first only if their visit fits before the next patient.
- Without any location the appointment time is used. Overdue without any news goes last.
- Use the filters to see who is late, on the way, here, in consultation, completed or a no-show.
- The demo has one doctor, Dr. Bansal, with every kind of patient. The rules are in `.claude/specs/live-queue.md`.

To drive in every demo patient who has a start point, from around Delhi at once: `cd backend && .venv/bin/python -m scripts.simulate`
(set `API_PORT` if the API is not on 8000), or in VS Code **Terminal > Run Task > Simulate patients around Delhi**.

## Commands

```bash
# Run parts separately
docker compose up -d --wait
cd backend  && .venv/bin/uvicorn app.main:create_app --factory --port 8000
cd frontend && npm run dev
cd backend  && .venv/bin/python -m scripts.seed      # reset demo data

# Tests: everything, against a temporary database (needs Google Chrome and internet)
./scripts/test.sh                 # --fast leaves out the browser tests

docker compose down               # stop MongoDB, keep data (add -v to erase it)
```

## Architecture

```
Browser (React, Leaflet)
  patient: reads GPS, POSTs every 10 s      doctor: polls every 5 s
                                            staff: same, all doctors
        |                                         |
        +------------- /api (Vite proxy) ---------+
                          |
  FastAPI  api/          HTTP contracts, authentication, roles
           services/     use cases: tracking, dashboard, auth, routing
           domain/       pure rules: no I/O, no clock
           repositories/ all MongoDB access, one class per collection
                |                    |
             MongoDB           OSRM (road distance, duration)
```

Each layer uses only the ones below it. Services do not know MongoDB: they depend on the interfaces in
`services/ports.py`, and `api/dependencies.py` hands them the repositories. `tests/test_architecture.py`
fails if a layer imports something it should not, or if a repository stops matching its interface.

```
backend/app/            API (layers above); app/demo/ holds the sample records
backend/scripts/        seed.py, manage.py (add people), simulate.py
backend/tests/          rules, routing, auth and tracking tests
frontend/src/pages/     LoginPage, PatientPage, ArrivalsPage (doctors and staff)
frontend/src/hooks/     location sharing lifecycle, polling
frontend/src/components/, lib/, api/, auth/
frontend/e2e/           browser tests of the full flow
scripts/                setup.sh, dev.sh, share.sh, test.sh
.claude/                agents, skills and feature specs for Claude Code
```

Polling was enough: positions change every few seconds, so WebSockets would add complexity without
a visible benefit at this scale.

### Appointment rules

`backend/app/domain/intelligence.py`; thresholds are in `backend/.env`. First match wins:

| Status | When |
|---|---|
| In hospital | Checked in, or live position within 50 m of the hospital |
| No live ETA | Not sharing, position older than 90 s, or no usable route |
| Arriving soon | ETA of 10 minutes or less |
| Delayed | Expected more than 5 minutes after the appointment |
| On time | Anything else |

A doctor is told to consider the next patient if waiting would leave 10+ idle minutes, or if the
patient is 5+ minutes overdue with no live data. The suggestion follows the new numbers. Someone else is
only suggested first if they are here or within 10 minutes.

### Privacy and access

- Sharing needs explicit consent (a tick, or **Allow** on a request link) **and** the browser's
  permission. The API enforces consent.
- Anyone holding a request link can open that one visit and share from it, so the link leaves out the
  medical reason and expires. It does show the patient's position while they share, so correcting a mobile number cancels
  the old link. Only a hash of it is stored.
- Only the latest position, the latest suggested route and the time of reaching the hospital are stored, never a trail. They are deleted
  on stop, on check-in, when the visit starts, is completed or is a no-show, or after 120 minutes (reads stop immediately; a MongoDB TTL index erases it about a minute later).
- Patients reach only their own appointments, doctors only their own patients, and staff only patients
  of their own hospital. The consent text names both the doctor and hospital staff.
- Staff and doctors can delete appointments they can see. This also erases the location, the request link
  and, if no appointment is left, the patient. Deleted demo patients return when demo data is reset.
- Staff can check patients in, mark a no-show and mark an OPD visit completed. Only doctors can start a
  consultation.
- The arrival estimate from a shared location decides the suggested queue order. Arrival, consultation and
  completion times are kept with the appointment, without coordinates, until it is deleted.
- Consent decisions are logged without coordinates. Coordinates are kept out of application logs.
- **Coordinates are sent to the public OSRM server**, without any patient identity, and the browser
  requests map tiles for the visible area from OpenStreetMap. Self-host both for real patients.
- WhatsApp or SMS carries the patient's number, first name, hospital, appointment time and private link.
  While phone sharing is on, everything patients and their phones send passes through Cloudflare.

## External services

No API keys are needed.

| Service | Cost | Limits |
|---|---|---|
| [OSRM demo server](https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server) | Free | 1 request/second (the API enforces this), no uptime guarantee, no live traffic |
| [OpenStreetMap tiles](https://operations.osmfoundation.org/policies/tiles/) | Free | Light use only, attribution required, no uptime guarantee |

## Using a real phone

Browsers only allow location over HTTPS or on `localhost`, so `http://192.168.x.x` will not work.
With the app running:

```bash
cd backend && .venv/bin/python -m scripts.manage set-password demo   # and your own accounts
API_PORT=8000 ./scripts/share.sh      # needs cloudflared; Ctrl+C takes it offline
```

In VS Code, **Ctrl+Shift+B** starts sharing together with the app, so **the app is public whenever it runs
that way**. Use the task **Run without phone sharing** to keep it on this computer. The commands above
are the tasks **Change password** and **Share with phones (public address)**. When it prints READY, request links made on any dashboard, `localhost` included, use the public address. That
address is public while it runs and changes every time, so older links stop working. If the
computer sleeps, the address dies; the script then gets a new one by itself, and links must be sent again.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Cannot reach MongoDB` | `docker compose up -d --wait`. This project uses port **27018**. |
| `JWT_SECRET` error | Run `./scripts/setup.sh` to create `backend/.env`. |
| No appointments listed | Demo times have passed. Run the seed script again. |
| "Location permission is blocked" | Allow location for the site in browser settings and reload. |
| Position is far off | Desktops estimate from Wi-Fi/IP. Use a phone, or simulate. |
| "Routing is unavailable" | OSRM is down or unreachable. It retries on the next update. |
| "Position is out of date" | The patient's page was closed, locked or offline. Reopen it and resume. |
| Port 5173 or 8000 in use | Stop the other program. For the API you can also pick a port: `API_PORT=8002 ./scripts/dev.sh`. |

## Assumptions

- "Today" is a rolling window from 6 hours ago to 18 hours ahead, which avoids midnight problems.
- One doctor works at one hospital. Times display in the viewer's own time zone.
- Device GPS is trusted. A modified client could send false coordinates.

## Before production

- Self-host OSRM and tiles, or use a contracted provider with traffic-aware ETAs.
- HTTPS, MongoDB authentication and encryption at rest, managed secrets, `DEMO_MODE=false`.
- Hospital single sign-on or one-time patient links, MFA for doctors, token revocation, shared rate
  limiting (login throttling is per process), and an access audit log.
- A native app for background location; web pages pause when the phone locks.
- Legal and clinical review (for example DPDP, GDPR or HIPAA) and a retention policy for appointments, visit times and consent logs.
