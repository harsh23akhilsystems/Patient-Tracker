import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError } from '../api/client.js';
import { SEND_INTERVAL_MS, useLocationSharing } from './useLocationSharing.js';

const appointment = {
  id: 'a1', demo_origin: { lat: 1, lng: 1 }, hospital: { lat: 2, lng: 2 },
};
const view = { id: 'a1', tracking: { state: 'live', route: null } };
let gps;

beforeEach(() => {
  vi.useFakeTimers();
  gps = vi.fn((ok) => ok({
    coords: { latitude: 28.6, longitude: 77.2, accuracy: 15 }, timestamp: Date.now() - 2000,
  }));
  vi.stubGlobal('isSecureContext', true);
  Object.defineProperty(navigator, 'geolocation', {
    configurable: true, value: { getCurrentPosition: gps },
  });
  vi.spyOn(api, 'startTracking').mockResolvedValue(view);
  vi.spyOn(api, 'stopTracking').mockResolvedValue(view);
  vi.spyOn(api, 'sendLocation').mockResolvedValue(view);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const setup = () => renderHook(() => useLocationSharing(appointment, vi.fn()));
const tick = () => act(() => vi.advanceTimersByTimeAsync(SEND_INTERVAL_MS.device));

describe('useLocationSharing', () => {
  it('sends real readings repeatedly until stopped', async () => {
    const { result } = setup();
    await act(() => result.current.start('device'));
    expect(result.current.phase).toBe('sharing');
    expect(api.sendLocation).toHaveBeenCalledWith('a1', {
      lat: 28.6, lng: 77.2, accuracy_m: 15, fix_age_s: 2, source: 'device',
    });
    await tick();
    expect(api.sendLocation).toHaveBeenCalledTimes(2);
    await act(() => result.current.stop());
    await tick();
    expect(api.sendLocation).toHaveBeenCalledTimes(2);
    expect(api.stopTracking).toHaveBeenCalledOnce();
  });

  it('creates no session when permission is denied', async () => {
    gps.mockImplementation((_, fail) => fail({ code: 1 }));
    const { result } = setup();
    await act(() => result.current.start('device'));
    expect(api.startTracking).not.toHaveBeenCalled();
    expect(result.current.phase).toBe('idle');
    expect(result.current.problem).toMatch(/permission is blocked/i);
  });

  it('retries after a GPS timeout or network error', async () => {
    const { result } = setup();
    await act(() => result.current.start('device'));
    gps.mockImplementationOnce((_, fail) => fail({ code: 3 }));
    await tick();
    expect(result.current.problem).toMatch(/too long/i);
    api.sendLocation.mockRejectedValueOnce(new ApiError(0, 'network', 'offline'));
    await tick();
    expect(result.current).toMatchObject({ phase: 'sharing', problem: 'offline' });
    await tick();
    expect(result.current).toMatchObject({ phase: 'sharing', problem: null });
  });

  it('stops when the server says the session expired', async () => {
    const { result } = setup();
    await act(() => result.current.start('device'));
    api.sendLocation.mockRejectedValueOnce(new ApiError(409, 'tracking_inactive', 'ended'));
    await tick();
    expect(result.current).toMatchObject({ phase: 'idle', problem: 'ended' });
  });

  it('ends the server session when permission is revoked midway', async () => {
    const { result } = setup();
    await act(() => result.current.start('device'));
    gps.mockImplementation((_, fail) => fail({ code: 1 }));
    await tick();
    expect(api.stopTracking).toHaveBeenCalledOnce();
    expect(result.current.phase).toBe('idle');
  });

  it('never touches device GPS while simulating', async () => {
    const { result } = setup();
    await act(() => result.current.start('simulated'));
    expect(gps).not.toHaveBeenCalled();
    expect(api.sendLocation.mock.calls[0][1].source).toBe('simulated');
  });
});
