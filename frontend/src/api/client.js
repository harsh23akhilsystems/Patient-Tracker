const STORAGE_KEY = 'patient-tracker-session';

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

// sessionStorage keeps sign-ins per tab, so a patient tab and a doctor tab can
// be open side by side, and the token is gone when the tab closes.
export const sessionStore = {
  load() {
    try {
      return JSON.parse(sessionStorage.getItem(STORAGE_KEY));
    } catch {
      return null;
    }
  },
  save: (session) => sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session)),
  clear: () => sessionStorage.removeItem(STORAGE_KEY),
};

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (handler) => {
  onUnauthorized = handler;
};

async function request(method, path, { body, signal, visitToken } = {}) {
  const token = visitToken ? null : sessionStore.load()?.token;
  const timeout = AbortSignal.timeout(15000);
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      headers: {
        ...(body && { 'Content-Type': 'application/json' }),
        ...(token && { Authorization: `Bearer ${token}` }),
        ...(visitToken && { 'X-Visit-Token': visitToken }),
      },
      body: body && JSON.stringify(body),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(0, 'network', 'Cannot reach the server. Check your connection.');
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && token) onUnauthorized();
    throw new ApiError(
      response.status,
      data?.error?.code ?? 'server_error',
      data?.error?.message ?? 'The server is not responding properly. Try again shortly.',
    );
  }
  return data;
}

const appointment = (id) => `/patient/appointments/${encodeURIComponent(id)}`;

export const api = {
  config: (signal) => request('GET', '/config', { signal }),
  login: (username, password) => request('POST', '/auth/login', { body: { username, password } }),
  myAppointments: (signal) => request('GET', '/patient/appointments', { signal }),
  startTracking: (id) =>
    request('POST', `${appointment(id)}/tracking`, { body: { consent: true } }),
  stopTracking: (id) => request('DELETE', `${appointment(id)}/tracking`),
  sendLocation: (id, location) =>
    request('POST', `${appointment(id)}/location`, { body: location }),
};

/** The same calls for a patient who opened a request link; the token selects the visit. */
export const visitApi = (visitToken) => ({
  config: api.config,
  visit: (signal) => request('GET', '/visit', { visitToken, signal }),
  startTracking: () => request('POST', '/visit/tracking', { visitToken, body: { consent: true } }),
  stopTracking: () => request('DELETE', '/visit/tracking', { visitToken }),
  sendLocation: (_, location) => request('POST', '/visit/location', { visitToken, body: location }),
  decline: () => request('POST', '/visit/decline', { visitToken }),
});

// Doctors and staff use the same queue; the server decides what each may see and do.
const queue = (role) => ({
  dashboard: (signal) => request('GET', `/${role}/dashboard`, { signal }),
  changeStatus: (id, status) =>
    request('PATCH', `/${role}/appointments/${encodeURIComponent(id)}/status`, { body: { status } }),
  reopen: (id) => request('POST', `/${role}/appointments/${encodeURIComponent(id)}/reopen`),
  setPhone: (id, phone) =>
    request('PUT', `/${role}/appointments/${encodeURIComponent(id)}/phone`, { body: { phone } }),
  deleteAppointments: (ids) =>
    request('POST', `/${role}/appointments/delete`, { body: { appointment_ids: ids } }),
  patientOptions: (signal) => request('GET', `/${role}/patients/options`, { signal }),
  addPatient: (details) => request('POST', `/${role}/patients`, { body: details }),
  requestLocation: (id) =>
    request('POST', `/${role}/appointments/${encodeURIComponent(id)}/invite`),
});
export const queueApi = { doctor: queue('doctor'), staff: queue('staff') };
export const setHospital = (details) => request('PUT', '/staff/hospital', { body: details });
