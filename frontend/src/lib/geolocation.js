export class GpsError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code; // unsupported | insecure | denied | unavailable | timeout
  }
}

const REASONS = {
  1: ['denied', 'Location permission is blocked. Allow it in your browser settings, then try again.'],
  2: ['unavailable', 'Your device cannot find its position. Turn on location services or move outdoors.'],
  3: ['timeout', 'Finding your position took too long. Move to a spot with a clearer view of the sky.'],
};

/** One real reading from the device, in the shape the API expects. */
export function readDevicePosition() {
  return new Promise((resolve, reject) => {
    if (!window.isSecureContext) {
      reject(new GpsError('insecure', 'Browsers only share location over HTTPS or on localhost.'));
      return;
    }
    if (!navigator.geolocation) {
      reject(new GpsError('unsupported', 'This browser does not support location sharing.'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords, timestamp }) =>
        resolve({
          lat: coords.latitude,
          lng: coords.longitude,
          accuracy_m: Math.min(coords.accuracy, 100000),
          fix_age_s: Math.min(Math.max((Date.now() - timestamp) / 1000, 0), 600),
          source: 'device',
        }),
      ({ code }) => reject(new GpsError(...(REASONS[code] ?? REASONS[2]))),
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 5000 },
    );
  });
}
