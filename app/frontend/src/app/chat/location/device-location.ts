/**
 * The device's location as a start for a route, only with the pilot's consent.
 *
 * The agent calls the frontend tool `ask_device_location` (a human-in-the-loop tool: it runs in the
 * browser, not in the backend). The chat shows a prompt; only after "Use my location" does the
 * browser ask for its own permission and locate the device. The answer goes back to the agent as
 * the tool result, rounded to about 100 m: enough to find the nearest station or road, and less
 * precise than the device's position.
 */

export const LOCATION_TOOL = 'ask_device_location';

export const LOCATION_TOOL_DESCRIPTION =
  "Ask the pilot whether the app may use the device's location as the start of a route. The chat " +
  'shows a prompt with "Use my location" and "No"; only then does the browser locate the device. ' +
  'Returns `shared: true` with `latitude` and `longitude` (WGS84, rounded to about 100 m) and ' +
  '`accuracy_m`, or `shared: false` with `reason` ("declined", "denied", "unavailable", ' +
  '"timeout", "unsupported"). Use it only when the pilot wants a route and has not said where ' +
  'they start, or says "from here".';

/** Decimal places kept: 3 is about 110 m north-south and 75 m east-west in Switzerland. */
const DECIMALS = 3;
/** The device's own accuracy is never reported better than the rounding. */
const ROUNDING_M = 100;
const TIMEOUT_MS = 15_000;

export type LocationResult =
  | { shared: true; latitude: number; longitude: number; accuracy_m: number; note: string }
  | {
      shared: false;
      reason: 'declined' | 'denied' | 'unavailable' | 'timeout' | 'unsupported';
      note: string;
    };

export function roundCoordinate(value: number): number {
  const factor = 10 ** DECIMALS;
  return Math.round(value * factor) / factor;
}

export function sharedLocation(position: Pick<GeolocationPosition, 'coords'>): LocationResult {
  const { latitude, longitude, accuracy } = position.coords;
  return {
    shared: true,
    latitude: roundCoordinate(latitude),
    longitude: roundCoordinate(longitude),
    accuracy_m: Math.max(ROUNDING_M, Math.round(accuracy)),
    note: 'The device location, rounded to about 100 m. Pass it as from_latitude and from_longitude.',
  };
}

export function declined(): LocationResult {
  return {
    shared: false,
    reason: 'declined',
    note: 'The pilot chose not to share the location. Ask where they start instead.',
  };
}

/** A browser geolocation error as the tool's answer. */
export function failedLocation(
  error: Pick<GeolocationPositionError, 'code'> | null,
): LocationResult {
  // GeolocationPositionError codes: 1 permission denied, 2 position unavailable, 3 timeout.
  const reason =
    error === null
      ? 'unsupported'
      : error.code === 1
        ? 'denied'
        : error.code === 3
          ? 'timeout'
          : 'unavailable';
  const why = {
    unsupported: 'This browser cannot share a location.',
    denied: 'The browser did not allow access to the location.',
    timeout: 'The device could not find its location in time.',
    unavailable: 'The device could not find its location.',
  }[reason];
  return { shared: false, reason, note: `${why} Ask where the pilot starts instead.` };
}

/** Locates the device once; the browser shows its own permission prompt the first time. */
export function locateDevice(
  geolocation: Geolocation | undefined = globalThis.navigator?.geolocation,
): Promise<LocationResult> {
  if (!geolocation) {
    return Promise.resolve(failedLocation(null));
  }
  return new Promise((resolve) =>
    geolocation.getCurrentPosition(
      (position) => resolve(sharedLocation(position)),
      (error) => resolve(failedLocation(error)),
      // Coarse is enough for a start, and quicker and lighter on the battery than GPS.
      { enableHighAccuracy: false, timeout: TIMEOUT_MS, maximumAge: 5 * 60_000 },
    ),
  );
}
