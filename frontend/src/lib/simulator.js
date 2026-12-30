/** Simulated drive for demos. Every reading is tagged source: "simulated". */

const EARTH_M = 6371000;
const rad = (deg) => (deg * Math.PI) / 180;

export function distanceM([lat1, lng1], [lat2, lng2]) {
  const h =
    Math.sin(rad(lat2 - lat1) / 2) ** 2 +
    Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lng2 - lng1) / 2) ** 2;
  return 2 * EARTH_M * Math.asin(Math.sqrt(h));
}

/** The part of `path` that remains after travelling `metres` along it. */
export function advance(path, metres) {
  let left = metres;
  for (let i = 0; i < path.length - 1; i += 1) {
    const leg = distanceM(path[i], path[i + 1]);
    if (left < leg) {
      const f = left / leg;
      const [a, b] = [path[i], path[i + 1]];
      return [[a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f], ...path.slice(i + 1)];
    }
    left -= leg;
  }
  return path.slice(-1);
}

export function createSimulator({ origin, hospital, metresPerReading }) {
  const end = [hospital.lat, hospital.lng];
  let path = [[origin.lat, origin.lng], end];
  let onRoad = false;
  let first = true;
  return {
    /** Follow the real road once the server has returned a route. */
    followRoad(roadPath) {
      if (onRoad || !roadPath?.length) return;
      path = [...roadPath, end];
      onRoad = true;
    },
    read() {
      if (!first) path = advance(path, metresPerReading);
      first = false;
      const [lat, lng] = path[0];
      return { lat, lng, accuracy_m: 10, fix_age_s: 0, source: 'simulated' };
    },
  };
}
