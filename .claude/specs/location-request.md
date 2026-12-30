# Ask a patient for their location

**Why:** patients have no login, so they need one link that works by tapping it.

## Rules
1. Doctors and staff can ask only patients they can already see, and only with a saved mobile number.
2. Each appointment has one working link. Making a new one stops the old one.
3. A link stops working 4 hours after the appointment time, or 4 hours after it was made if that is later.
4. Tracking starts only after the patient presses Allow and the phone gives permission.
5. The patient can refuse, change their mind, and stop at any time.
6. The link page leaves out the medical reason, because links get forwarded.
7. Sending is offered only while the app has a public address, since phones cannot open `localhost`.
8. Adding a patient creates the link once by itself while there is a public address. Reopening the
   patient never replaces it; only pressing a button does.

## Screen
**Send on WhatsApp** opens the chat with the message typed in; the user presses send. **Other ways**
offers SMS and copying.

## API and data
`POST .../appointments/{id}/invite` returns the token once; only its SHA-256 hash is stored in
`tracking_invites`. The patient's page uses `/api/visit` with the token in the `X-Visit-Token` header.

## Not included
Sending without a person pressing send, which needs a paid WhatsApp Business account.

## Tests
`backend/tests/test_invites.py`, `frontend/src/lib/request.test.js`, `frontend/e2e/tracking.spec.js`.
