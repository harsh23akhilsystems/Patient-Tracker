import { expect, test } from '@playwright/test';

// Chrome's geolocation is overridden here, so these tests exercise the real
// Geolocation API code path but not physical GPS hardware. OSRM is the live server.
const SHOTS = process.env.SCREENSHOT_DIR;
async function shot(page, name) {
  if (!SHOTS) return;
  await page.waitForTimeout(2500); // let map tiles arrive
  await page.screenshot({ path: `${SHOTS}/${name}.png` });
}

// Any uncaught exception in any page fails the test that caused it.
let pageErrors;
test.beforeEach(() => { pageErrors = []; });
test.afterEach(async ({ browser }) => {
  // Otherwise every page stays open, polling and drawing maps, until the last test.
  await Promise.all(browser.contexts().map((context) => context.close()));
  expect(pageErrors).toEqual([]);
});

async function signIn(browser, username, { keepTable, ...options } = {}) {
  const context = await browser.newContext(options);
  const page = await context.newPage();
  page.on('pageerror', (error) => pageErrors.push(error.message));
  await page.goto('/login');
  await shot(page, `login-${options.viewport?.width ?? 'default'}`);
  await page.getByLabel('Username').fill(username);
  await page.getByLabel('Password').fill('e2e-password');
  await page.getByRole('button', { name: 'Sign in' }).click();
  // Most journeys follow the timeline; the table is what opens first.
  if (!keepTable && /^(dr\.|reception)/.test(username)) {
    await page.getByRole('button', { name: 'Timeline' }).click();
  }
  return page;
}

test('table shows who is in hospital and how far away the others are', async ({ browser }) => {
  const patient = await signIn(browser, 'farah', {
    permissions: ['geolocation'],
    geolocation: { latitude: 28.63115, longitude: 77.2177, accuracy: 10 }, // 83 m away
  });
  const staff = await signIn(browser, 'reception', { keepTable: true, viewport: { width: 1440, height: 900 } });
  const row = staff.getByRole('row', { name: /Farah Khan/ });
  await expect(row).toContainText('Not sharing location');
  await patient.getByRole('checkbox').check();
  await patient.getByRole('button', { name: 'Start sharing' }).click();
  await expect(row).toContainText('Not in hospital');
  await expect(row).toContainText('84 m away');
  await patient.context().setGeolocation({ latitude: 28.6306, longitude: 77.2177, accuracy: 10 });
  await expect(row.getByText('In hospital', { exact: true })).toBeVisible({ timeout: 30000 });
  await expect(row).not.toContainText('away');
  await expect(staff.getByRole('row', { name: /Om Prakash/ })).toContainText('In hospital');
  await shot(staff, 'where-table');

  await staff.setViewportSize({ width: 390, height: 844 });
  expect(await staff.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  await shot(staff, 'where-phone');
  await staff.getByRole('button', { name: 'Farah Khan', exact: true }).click();
  await expect(staff.getByLabel('Details for Farah Khan')).toBeVisible();
  await patient.getByRole('button', { name: 'Stop sharing' }).click();
});

test('patient shares, doctor sees movement, patient stops', async ({ browser }) => {
  const patient = await signIn(browser, 'priya', {
    permissions: ['geolocation'],
    geolocation: { latitude: 28.4089, longitude: 77.3178, accuracy: 15 },
    viewport: { width: 390, height: 844 },
  });
  const doctor = await signIn(browser, 'dr.iyer', { viewport: { width: 1440, height: 900 } });
  const row = doctor.getByRole('button', { name: /Priya Nair/ }).first();
  await expect(row).toContainText('Not sharing location');

  const startButton = patient.getByRole('button', { name: 'Start sharing' });
  await expect(startButton).toBeDisabled();
  await shot(patient, 'patient-consent');
  await patient.getByRole('checkbox').check();
  await startButton.click();
  await expect(patient.getByRole('status')).toContainText('Your doctor and hospital staff can see where you are');
  await expect(patient.getByText(/\d+\.\d km by road/)).toBeVisible();
  await shot(patient, 'patient-sharing');

  await expect(row).toContainText(/\d+\.\d km, \d+ min away/);
  await expect(row).toContainText('Late');
  await expect(row).not.toContainText('Simulated');
  await row.click();
  await expect(doctor.getByAltText('Priya Nair').or(doctor.getByTitle('Priya Nair'))).toBeVisible();
  const details = doctor.getByLabel('Details for Priya Nair');
  const before = parseFloat(await details.getByText(/^\d+\.\d km$/).textContent());
  await shot(doctor, 'doctor-delayed');

  // The device moves to a point much nearer the hospital.
  await patient.context().setGeolocation({ latitude: 28.6139, longitude: 77.2295, accuracy: 15 });
  await expect
    .poll(async () => parseFloat(await details.getByText(/^\d+\.\d km$/).textContent()), { timeout: 30000 })
    .toBeLessThan(before / 2);
  await expect(row).toContainText('Arriving soon');

  await patient.getByRole('button', { name: 'Stop sharing' }).click();
  await expect(patient.getByRole('heading', { name: 'Share your journey' })).toBeVisible();
  await expect(row).toContainText('Not sharing location');
});

test('refused permission creates no session', async ({ browser }) => {
  const patient = await signIn(browser, 'joseph', { permissions: [] });
  const cdp = await patient.context().newCDPSession(patient);
  await cdp.send('Browser.setPermission', {
    permission: { name: 'geolocation' }, setting: 'denied', origin: 'http://localhost:5180',
  });
  await patient.getByRole('checkbox').check();
  await patient.getByRole('button', { name: 'Start sharing' }).click();
  await expect(patient.getByRole('alert')).toContainText('Location permission is blocked');
  await expect(patient.getByRole('button', { name: 'Start sharing' })).toBeVisible();
});

test('simulated journeys are labelled and drive the queue suggestion', async ({ browser }) => {
  const doctor = await signIn(browser, 'dr.mehra', { viewport: { width: 1440, height: 900 } });
  for (const name of ['vikram', 'rohan']) {
    const page = await signIn(browser, name);
    await page.getByRole('checkbox').check();
    await page.getByRole('button', { name: 'Simulate a journey' }).click();
    await expect(page.getByText('This is not real GPS')).toBeVisible();
  }
  const rohan = doctor.getByRole('button', { name: /Rohan Das/ }).first();
  await expect(rohan).toContainText('Simulated');
  await expect(doctor.getByLabel('Queue suggestion')).toContainText('Consider seeing Rohan Das before Vikram Singh');
  await shot(doctor, 'doctor-suggestion');

  await rohan.click();
  const details = doctor.getByLabel('Details for Rohan Das');
  await details.getByRole('button', { name: 'Check in' }).click();
  await expect(rohan).toContainText('Checked in');
  await expect(details.getByRole('button', { name: 'Start consultation' })).toBeVisible();
});

test('doctor dashboard fits a phone', async ({ browser }) => {
  const doctor = await signIn(browser, 'dr.mehra', { viewport: { width: 390, height: 844 } });
  await expect(doctor.getByRole('button', { name: /Vikram Singh/ }).first()).toBeVisible();
  const overflow = await doctor.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await shot(doctor, 'doctor-phone');
  await doctor.getByRole('button', { name: /Farah Khan/ }).click();
  await expect(doctor.getByLabel('Details for Farah Khan')).toBeInViewport();
  await doctor.getByRole('button', { name: 'Sign out' }).click();
  await expect(doctor.getByLabel('Username')).toBeVisible();
});

test('staff track patients of every doctor and check them in', async ({ browser }) => {
  const patient = await signIn(browser, 'ananya', { viewport: { width: 390, height: 844 } });
  await expect(patient.getByText(/agree to share my live location with .* and hospital staff/)).toBeVisible();
  await patient.getByRole('checkbox').check();
  await patient.getByRole('button', { name: 'Simulate a journey' }).click();
  await expect(patient.getByText(/\d+\.\d km by road/)).toBeVisible();

  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  await expect(staff).toHaveURL(/\/staff$/);
  const ananya = staff.getByRole('button', { name: /Ananya Rao/ }).first();
  await expect(ananya).toContainText(/\d+\.\d km, \d+ min away/);
  await expect(staff.getByRole('button', { name: /Priya Nair/ }).first()).toContainText('Dr. Arjun Iyer');
  await shot(staff, 'staff-board');

  await staff.getByLabel('Doctor', { exact: true }).selectOption('Dr. Kavita Mehra');
  await expect(staff.getByRole('button', { name: /Priya Nair/ })).toHaveCount(0);

  await ananya.click();
  const details = staff.getByLabel('Details for Ananya Rao');
  await expect(details.getByRole('button', { name: 'Start consultation' })).toHaveCount(0);
  await shot(staff, 'staff-detail');
  await details.getByRole('button', { name: 'Check in' }).click();
  await expect(ananya).toContainText('Checked in');
  await expect(patient.getByText('Location sharing is off.')).toBeVisible();
  await details.getByRole('button', { name: 'Back to all arrivals' }).click();
  await expect(details).toHaveCount(0);
});

test('staff request a location by phone number and the patient allows it', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  await staff.getByRole('button', { name: /Zoya Ansari/ }).first().click();
  const details = staff.getByLabel('Details for Zoya Ansari');
  // A number saved by an earlier run is kept.
  const change = details.getByRole('button', { name: 'Change' });
  await expect(change.or(details.getByLabel(/mobile number/))).toBeVisible();
  if (await change.isVisible()) await change.click();
  await details.getByLabel(/mobile number/).fill('12345');
  await details.getByRole('button', { name: 'Save number' }).click();
  await expect(details.getByRole('alert')).toContainText('10-digit Indian mobile number');
  await details.getByLabel(/mobile number/).fill('98765 43210');
  await details.getByRole('button', { name: 'Save number' }).click();
  await expect(details.getByText('+919876543210')).toBeVisible();

  // On localhost there is nothing a phone could open, so sending is not offered.
  await expect(details.getByText(/Phone sharing is off/)).toBeVisible();
  await details.getByRole('button', { name: 'Create a test link' }).click();
  await expect(details.getByRole('button', { name: 'Send on WhatsApp' })).toHaveCount(0);
  const link = await details.getByRole('link', { name: 'Try it on this computer' }).getAttribute('href');
  await shot(staff, 'staff-request');

  // The patient's phone: not signed in.
  const context = await browser.newContext({
    permissions: ['geolocation'],
    geolocation: { latitude: 28.5677, longitude: 77.2433, accuracy: 15 },
    viewport: { width: 390, height: 844 },
  });
  const phone = await context.newPage();
  phone.on('pageerror', (error) => pageErrors.push(error.message));
  await phone.goto(link);
  await expect(phone.getByRole('button', { name: 'Allow', exact: true })).toBeVisible();
  await expect(phone.getByText('Migraine')).toHaveCount(0);
  await shot(phone, 'phone-request');

  await phone.getByRole('button', { name: "Don't allow" }).click();
  await expect(details.getByText('The patient chose not to share their location.')).toBeVisible();
  await phone.getByRole('button', { name: 'I changed my mind' }).click();
  await phone.getByRole('button', { name: 'Allow', exact: true }).click();
  await expect(phone.getByText(/\d+\.\d km by road/)).toBeVisible();
  await expect(details.getByText(/^\d+\.\d km$/)).toBeVisible();
  await expect(details.getByText(/The patient allowed tracking at/)).toBeVisible();
  await phone.getByRole('button', { name: 'Stop sharing' }).click();
  await expect(staff.getByRole('button', { name: /Zoya Ansari/ }).first()).toContainText('Not sharing location');
});

test('staff add a patient and can ask for their location at once', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  await staff.getByRole('button', { name: 'Add patient' }).click();
  const form = staff.getByRole('form', { name: 'Add patient' });
  await form.getByLabel(/full name/).fill('Tara Sen');
  await form.getByLabel('Mobile number').fill('123');
  await form.getByLabel('Doctor').selectOption('Dr. Arjun Iyer');
  await form.getByLabel(/Demo start area/).selectOption('Saket');
  await form.getByRole('button', { name: 'Add patient' }).click();
  await expect(form.getByRole('alert')).toContainText('10-digit Indian mobile number');
  await form.getByLabel('Mobile number').fill('9876543211');
  await shot(staff, 'staff-add');
  await form.getByRole('button', { name: 'Add patient' }).click();

  const details = staff.getByLabel('Details for Tara Sen');
  await expect(details.getByText('+919876543211')).toBeVisible();
  await expect(form).toHaveCount(0);
  await details.getByRole('button', { name: 'Create a test link' }).click();
  await expect(details.getByRole('link', { name: 'Try it on this computer' })).toBeVisible();

  // An appointment beyond the dashboard's window is saved, and says so.
  await staff.getByRole('button', { name: 'Add patient' }).click();
  await form.getByLabel(/full name/).fill('Ravi Later');
  await form.getByLabel('Mobile number').fill('9876543212');
  await form.getByLabel('Doctor').selectOption('Dr. Arjun Iyer');
  const later = new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 16);
  await form.getByLabel('Appointment time').fill(later);
  await form.getByRole('button', { name: 'Add patient' }).click();
  await expect(staff.getByText(/Ravi Later was added/)).toBeVisible();
});

test('staff select patients and delete them after confirming', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  // Own patients, so that scenarios running alongside keep theirs.
  const names = ['Delete One', 'Delete Two', 'Delete Three'];
  for (const [i, name] of names.entries()) {
    await staff.getByRole('button', { name: 'Add patient' }).click();
    const form = staff.getByRole('form', { name: 'Add patient' });
    await form.getByLabel(/full name/).fill(name);
    await form.getByLabel('Mobile number').fill(`987654330${i}`);
    await form.getByLabel('Doctor').selectOption('Dr. Arjun Iyer');
    await form.getByRole('button', { name: 'Add patient' }).click();
    await expect(staff.getByLabel(`Details for ${name}`)).toBeVisible();
  }
  const ask = staff.getByRole('alertdialog', { name: 'Confirm delete' });
  await staff.getByRole('button', { name: 'Delete patient' }).click();
  await expect(ask).toContainText('Delete Delete Three?');
  await ask.getByRole('button', { name: 'Yes, delete' }).click();
  await expect(staff.getByRole('button', { name: /Delete Three/ })).toHaveCount(0);

  await staff.getByLabel('Select Delete One').check();
  await staff.getByLabel('Select Delete Two').check();
  await expect(staff.getByText('2 selected')).toBeVisible();
  await shot(staff, 'staff-select');
  await staff.getByRole('button', { name: 'Delete selected' }).click();
  await shot(staff, 'staff-confirm');
  await ask.getByRole('button', { name: 'Keep' }).click();
  await expect(staff.getByRole('button', { name: /Delete One/ })).toBeVisible();
  await staff.getByRole('button', { name: 'Delete selected' }).click();
  await ask.getByRole('button', { name: 'Yes, delete' }).click();
  await expect(staff.getByRole('button', { name: /Delete (One|Two)/ })).toHaveCount(0);
  await expect(staff.getByRole('button', { name: /Zoya Ansari/ })).toBeVisible();
});

test('one click opens the WhatsApp chat with the link typed in', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  // As if sharing were on. WhatsApp itself is replaced, so nothing leaves this computer.
  await staff.route('**/api/staff/dashboard', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...(await response.json()), public_url: 'https://a-b.trycloudflare.com' } });
  });
  await staff.context().route('https://web.whatsapp.com/**', (route) =>
    route.fulfill({ contentType: 'text/html', body: 'chat' }));

  await staff.getByRole('button', { name: /Imran Qureshi/ }).first().click();
  const details = staff.getByLabel('Details for Imran Qureshi');
  const change = details.getByRole('button', { name: 'Change' });
  const number = details.getByLabel(/mobile number/);
  await expect(change.or(number)).toBeVisible();
  if (await number.isVisible()) {
    await number.fill('9876543213');
    await details.getByRole('button', { name: 'Save number' }).click();
  }
  const send = details.getByRole('button', { name: 'Send on WhatsApp' });
  await expect(send).toBeVisible();
  await shot(staff, 'staff-whatsapp');
  const [chat] = await Promise.all([staff.context().waitForEvent('page'), send.click()]);
  await chat.waitForURL(/web\.whatsapp\.com/);
  const url = new URL(chat.url());
  expect(url.searchParams.get('phone')).toBe('919876543213');
  expect(url.searchParams.get('text')).toMatch(/\n\nhttps:\/\/a-b\.trycloudflare\.com\/track#\S+$/);
  await expect(details.getByRole('link', { name: 'Open WhatsApp' })).toBeVisible();
});

test('adding a patient prepares the link and the WhatsApp button by itself', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  const publicUrl = 'https://a-b.trycloudflare.com';
  await staff.route('**/api/staff/dashboard', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...(await response.json()), public_url: publicUrl } });
  });
  // The answer to adding a patient carries a dashboard too.
  await staff.route('**/api/staff/patients', async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    if (body.dashboard) body.dashboard.public_url = publicUrl;
    await route.fulfill({ response, json: body });
  });
  let created = 0;
  staff.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith('/invite')) created += 1;
  });

  await staff.getByRole('button', { name: 'Add patient' }).click();
  const form = staff.getByRole('form', { name: 'Add patient' });
  await form.getByLabel(/full name/).fill('Link Ready');
  await form.getByLabel('Mobile number').fill('9876543219');
  await form.getByLabel('Doctor').selectOption('Dr. Arjun Iyer');
  await form.getByRole('button', { name: 'Add patient' }).click();

  const details = staff.getByLabel('Details for Link Ready');
  await expect(details.getByText(/^https:\/\/a-b\.trycloudflare\.com\/track#\S+$/)).toBeVisible();
  const send = details.getByRole('link', { name: 'Send on WhatsApp' });
  const url = new URL(await send.getAttribute('href'));
  expect(url.searchParams.get('phone')).toBe('919876543219');
  expect(url.searchParams.get('text')).toContain(`${publicUrl}/track#`);
  await shot(staff, 'staff-added-link');

  // Coming back must not replace a link that may have been sent.
  await details.getByRole('button', { name: 'Back to all arrivals' }).click();
  await staff.getByRole('button', { name: /Link Ready/ }).first().click();
  await expect(details.getByRole('button', { name: 'Send on WhatsApp' })).toBeVisible();
  expect(created).toBe(1);
});

test('staff set the hospital to where they are', async ({ browser }) => {
  // The same point as the demo hospital, so scenarios running alongside are unaffected.
  const staff = await signIn(browser, 'reception', {
    permissions: ['geolocation'],
    geolocation: { latitude: 28.6304, longitude: 77.2177, accuracy: 15 },
    viewport: { width: 1440, height: 900 },
  });
  await staff.getByRole('button', { name: 'Hospital location' }).click();
  const form = staff.getByRole('form', { name: 'Hospital location' });
  await form.getByLabel(/Position/).fill('somewhere');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(form.getByRole('alert')).toContainText('latitude, longitude');
  await form.getByRole('button', { name: 'Use my current location' }).click();
  await expect(form.getByLabel(/Position/)).toHaveValue('28.630400, 77.217700');
  await expect(form.getByText('within about 15 m')).toBeVisible();
  await shot(staff, 'staff-hospital');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(form).toHaveCount(0);
});

test('table says who is out of time and offers to contact them', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { keepTable: true, viewport: { width: 1440, height: 900 } });
  const pooja = staff.getByRole('row', { name: /Pooja Reddy/ });
  await expect(pooja).toContainText('Out of time');
  await expect(pooja).toContainText(/\d+ min late/);
  // Late, but already here: nobody needs to call.
  const om = staff.getByRole('row', { name: /Om Prakash/ });
  await expect(om).toContainText('Out of time');
  await expect(om.getByRole('button', { name: /Add a number/ })).toHaveCount(0);
  await expect(staff.getByRole('row', { name: /Nisha Verma/ })).toContainText('In time');

  await pooja.getByRole('button', { name: /Add a number/ }).click();
  const details = staff.getByLabel('Details for Pooja Reddy');
  await details.getByLabel(/mobile number/).fill('9876543217');
  await details.getByRole('button', { name: 'Save number' }).click();
  await expect(details.getByText('+919876543217')).toBeVisible();
  await details.getByRole('button', { name: 'Back to all arrivals' }).click();
  await expect(pooja.getByRole('link', { name: 'Call Pooja Reddy' })).toHaveAttribute('href', 'tel:+919876543217');
  const chat = pooja.getByRole('link', { name: 'Contact Pooja Reddy on WhatsApp' });
  const url = new URL(await chat.getAttribute('href'));
  expect(url.searchParams.get('phone')).toBe('919876543217');
  expect(url.searchParams.get('text')).toMatch(/^Hello Pooja, .*Are you on your way\?/);
  await pooja.scrollIntoViewIfNeeded();
  await shot(staff, 'timing-table');
  await staff.setViewportSize({ width: 390, height: 844 });
  expect(await staff.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  await pooja.scrollIntoViewIfNeeded();
  await expect(chat).toBeVisible();
  await shot(staff, 'timing-phone');
});

test('a computer without GPS picks the hospital on the map', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', {
    permissions: ['geolocation'],
    geolocation: { latitude: 28.5, longitude: 77.1, accuracy: 11956 },
    viewport: { width: 1440, height: 900 },
  });
  // Not saved for real: scenarios running alongside need the hospital where it is.
  let saved;
  await staff.route('**/api/staff/hospital', async (route) => {
    saved = route.request().postDataJSON();
    await route.abort();
  });
  await staff.getByRole('button', { name: 'Hospital location' }).click();
  const form = staff.getByRole('form', { name: 'Hospital location' });
  const position = form.getByLabel(/Position/);
  const before = await position.inputValue();
  await form.getByRole('button', { name: 'Use my current location' }).click();
  await expect(form.getByRole('status')).toContainText('within about 12 km');
  await expect(position).toHaveValue(before);

  await form.locator('.pick-map').click({ position: { x: 200, y: 100 } });
  await expect(position).toHaveValue(/^28\.5\d+, 7[67]\.\d+$/);
  await expect(form.getByTitle('Chosen position')).toBeVisible();
  await expect(form.getByRole('status')).toHaveCount(0);
  await shot(staff, 'hospital-pick');
  const [lat, lng] = (await position.inputValue()).split(', ').map(Number);
  await form.getByRole('button', { name: 'Save' }).click();
  await expect.poll(() => saved).toMatchObject({ lat, lng });

  await staff.setViewportSize({ width: 390, height: 844 });
  expect(await staff.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  await form.locator('.pick-map').scrollIntoViewIfNeeded();
  await shot(staff, 'hospital-pick-phone');
});

test('staff mark an OPD visit completed and undo it', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  await staff.getByRole('button', { name: 'Add patient' }).click();
  const form = staff.getByRole('form', { name: 'Add patient' });
  await form.getByLabel(/full name/).fill('Opd Patient');
  await form.getByLabel('Mobile number').fill('9876543399');
  await form.getByLabel('Doctor').selectOption('Dr. Arjun Iyer');
  await form.getByRole('button', { name: 'Add patient' }).click();
  await staff.getByRole('button', { name: 'Back to all arrivals' }).click();

  const row = staff.getByRole('button', { name: /Opd Patient/ });
  const opd = staff.getByRole('group', { name: 'OPD visit of Opd Patient' });
  await opd.getByRole('button', { name: 'Mark OPD completed' }).click();
  await expect(opd).toContainText(/Completed \d/);
  await expect(row).toContainText('OPD completed');
  await expect(staff.getByText(/OPD completed: \d+ of \d+/)).toBeVisible();
  await shot(staff, 'staff-opd');
  await staff.setViewportSize({ width: 390, height: 844 });
  expect(await staff.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  await shot(staff, 'staff-opd-phone');

  await opd.getByRole('button', { name: 'Undo' }).click();
  await expect(row).toContainText('Not sharing location');
  await row.click();
  const details = staff.getByLabel('Details for Opd Patient', { exact: true });
  await details.getByRole('button', { name: 'Mark OPD completed' }).click();
  await expect(details.getByRole('button', { name: 'Undo' })).toBeFocused();

  // A failure is visible even from the bottom of the list on a phone.
  await details.getByRole('button', { name: 'Back to all arrivals' }).click();
  await staff.route('**/reopen', (route) => route.abort());
  const last = staff.locator('.opd button').last();
  await staff.locator('.board-row').last().scrollIntoViewIfNeeded();
  await opd.getByRole('button', { name: 'Undo' }).click();
  await staff.evaluate(() => scrollTo(0, document.body.scrollHeight));
  await expect(last).toBeInViewport();
  await expect(staff.getByRole('alert')).toBeInViewport();
  await shot(staff, 'staff-opd-error');
  await staff.getByRole('button', { name: 'Dismiss' }).click();
  await expect(staff.getByRole('alert')).toHaveCount(0);
});

test('completing the OPD of a patient who is sharing asks first', async ({ browser }) => {
  const patient = await signIn(browser, 'kabir', { viewport: { width: 390, height: 844 } });
  await patient.getByRole('checkbox').check();
  await patient.getByRole('button', { name: 'Simulate a journey' }).click();
  await expect(patient.getByText('This is not real GPS')).toBeVisible();

  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  const row = staff.getByRole('button', { name: /Kabir/ }).first();
  await expect(row).toContainText('Simulated');
  const mark = staff.getByRole('group', { name: /OPD visit of Kabir/ }).getByRole('button');
  staff.once('dialog', (dialog) => dialog.dismiss());
  await mark.click();
  await expect(mark).toHaveText('Mark OPD completed');
  staff.once('dialog', (dialog) => {
    expect(dialog.message()).toContain('must allow sharing again');
    dialog.accept();
  });
  await mark.click();
  await expect(row).toContainText('OPD completed');
  await expect(patient.getByText('Location sharing is off.')).toBeVisible();
});

test('queue shows actual and new numbers, and filters by status', async ({ browser }) => {
  const staff = await signIn(browser, 'reception', { viewport: { width: 1440, height: 900 } });
  await staff.getByLabel('Doctor', { exact: true }).selectOption('Dr. Sunita Bansal');
  const om = staff.getByRole('button', { name: /Om Prakash/ }).first();
  await expect(om).toContainText('Actual 4');
  await expect(om).toContainText('New 5');
  await expect(om).toContainText(/Arrived .*27 min late/);
  await expect(om).toContainText(/Turn about .*, 1 ahead/);
  await expect(staff.locator('.board-row').first()).toContainText('Manoj Tiwari');
  await shot(staff, 'queue-board');

  const show = staff.getByRole('group', { name: 'Show patients' });
  await show.getByRole('button', { name: /^Late/ }).click();
  await expect(om).toBeVisible();
  await expect(staff.getByRole('button', { name: /Pooja Reddy/ })).toContainText('placed last');
  await expect(staff.getByLabel('Select Pooja Reddy')).not.toBeChecked();
  await expect(staff.getByRole('button', { name: /Nisha Verma/ })).toHaveCount(0);
  await shot(staff, 'queue-late');
  await show.getByRole('button', { name: /^No-show/ }).click();
  await expect(staff.locator('.board-row')).toHaveCount(1);
  await expect(staff.locator('.board-row')).toContainText('Ritu Sharma');
  await show.getByRole('button', { name: /^All/ }).click();

  await staff.getByLabel('Order').selectOption('actual');
  await expect(staff.locator('.board-row').first()).toContainText('Devika Pillai');
  await om.click();
  const details = staff.getByLabel('Details for Om Prakash');
  await expect(details.getByText('New no.')).toBeVisible();
  await expect(details.getByRole('heading')).toBeFocused();
  // Undoing a check-in would lose the arrival time, so it asks.
  staff.once('dialog', (dialog) => dialog.dismiss());
  await details.getByRole('button', { name: 'Undo check-in' }).click();
  await expect(details).toContainText('27 min late');
  await shot(staff, 'queue-detail');
  await staff.setViewportSize({ width: 390, height: 844 });
  await details.getByRole('button', { name: 'Back to all arrivals' }).click();
  expect(await staff.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  await staff.evaluate(() => scrollTo(0, 0));
  await shot(staff, 'queue-phone');
});
