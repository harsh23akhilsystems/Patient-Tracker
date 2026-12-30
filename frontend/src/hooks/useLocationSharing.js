import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api/client.js';
import { GpsError, readDevicePosition } from '../lib/geolocation.js';
import { createSimulator } from '../lib/simulator.js';

export const SEND_INTERVAL_MS = { device: 10000, simulated: 3000 };
const SIMULATED_METRES_PER_READING = 400;

// Errors after which continuing to send is pointless.
const FATAL_GPS = ['denied', 'unsupported', 'insecure'];

/** Owns the sharing lifecycle: read position -> start session -> send repeatedly.
 *  `client` is the signed-in API, or the one for a request link. `onUpdate` receives the
 *  appointment returned by the server after each step. */
export function useLocationSharing(appointment, onUpdate, client = api) {
  const [phase, setPhase] = useState('idle'); // idle | starting | sharing
  const [mode, setMode] = useState(null);
  const [problem, setProblem] = useState(null);
  const run = useRef(0); // incremented to cancel the current loop
  const timer = useRef();
  const wakeLock = useRef();

  const halt = useCallback(() => {
    run.current += 1;
    clearTimeout(timer.current);
    wakeLock.current?.release().catch(() => {});
    wakeLock.current = null;
    setPhase('idle');
    setMode(null);
  }, []);

  useEffect(() => halt, [halt]);

  const start = useCallback(
    async (nextMode) => {
      halt();
      const id = appointment.id;
      const thisRun = run.current;
      const cancelled = () => run.current !== thisRun;
      setProblem(null);
      setPhase('starting');
      setMode(nextMode);

      const simulator =
        nextMode === 'simulated' &&
        createSimulator({
          origin: appointment.demo_origin,
          hospital: appointment.hospital,
          metresPerReading: SIMULATED_METRES_PER_READING,
        });
      const read = simulator ? async () => simulator.read() : readDevicePosition;

      async function send(position) {
        const updated = await client.sendLocation(id, position);
        if (cancelled()) return;
        simulator?.followRoad?.(updated.tracking.route?.path);
        onUpdate(updated);
        setProblem(null);
      }

      async function loop() {
        try {
          const position = await read();
          if (cancelled()) return;
          await send(position);
        } catch (error) {
          if (cancelled()) return;
          setProblem(error.message);
          if (error instanceof GpsError && FATAL_GPS.includes(error.code)) {
            halt();
            // Permission was withdrawn: end the session on the server as well.
            client.stopTracking(id).then(onUpdate, () => {});
            return;
          }
          if (['tracking_inactive', 'not_authenticated', 'link_expired', 'not_found'].includes(error.code)) {
            halt();
            return;
          }
          // Anything else (weak signal, brief network loss) is retried.
        }
        if (!cancelled()) timer.current = setTimeout(loop, SEND_INTERVAL_MS[nextMode]);
      }

      try {
        // Read first: if permission is refused, no session is ever created.
        const position = await read();
        if (cancelled()) return;
        const started = await client.startTracking(id);
        if (cancelled()) {
          // Stopped while the request was in flight: undo it.
          client.stopTracking(id).then(onUpdate, () => {});
          return;
        }
        onUpdate(started);
        setPhase('sharing');
        // Keeps the phone awake where supported; sharing works without it.
        navigator.wakeLock?.request('screen').then(
          (lock) => (cancelled() ? lock.release() : (wakeLock.current = lock)),
          () => {},
        );
        await send(position).catch((error) => !cancelled() && setProblem(error.message));
        if (!cancelled()) timer.current = setTimeout(loop, SEND_INTERVAL_MS[nextMode]);
      } catch (error) {
        if (cancelled()) return;
        halt();
        setProblem(error.message);
      }
    },
    [appointment, client, halt, onUpdate],
  );

  const stop = useCallback(async () => {
    halt();
    try {
      onUpdate(await client.stopTracking(appointment.id));
      setProblem(null);
    } catch (error) {
      setProblem(
        `Your device has stopped sending, but the server was not told: ${error.message} Press Stop again.`,
      );
    }
  }, [appointment, client, halt, onUpdate]);

  return { phase, mode, problem, start, stop };
}
