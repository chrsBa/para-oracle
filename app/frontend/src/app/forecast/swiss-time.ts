/**
 * Date and clock labels in Swiss time. Forecasts are planned in Swiss local time wherever the
 * browser happens to be, so every formatter pins the zone instead of using the browser's.
 */
const ZONE = 'Europe/Zurich';

const isoDate = new Intl.DateTimeFormat('en-CA', {
  timeZone: ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});
const shortDay = new Intl.DateTimeFormat('en-GB', {
  timeZone: ZONE,
  weekday: 'short',
  day: 'numeric',
  month: 'short',
});
const longDay = new Intl.DateTimeFormat('en-GB', {
  timeZone: ZONE,
  weekday: 'long',
  day: 'numeric',
  month: 'long',
});
const weekday = new Intl.DateTimeFormat('en-GB', { timeZone: ZONE, weekday: 'short' });
const clock = new Intl.DateTimeFormat('en-GB', {
  timeZone: ZONE,
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

/** The Swiss calendar date (`YYYY-MM-DD`) of an instant. */
export function swissDate(instant: Date): string {
  const parts = Object.fromEntries(isoDate.formatToParts(instant).map((p) => [p.type, p.value]));
  return `${parts['year']}-${parts['month']}-${parts['day']}`;
}

/**
 * Noon UTC on a `YYYY-MM-DD` date. It falls on the same calendar day in Switzerland (UTC+1 or +2),
 * unlike `new Date('YYYY-MM-DD')`, which is UTC midnight and the day before in the Americas.
 */
function swissNoon(date: string): Date {
  const [year, month, day] = date.split('-').map(Number);
  return new Date(Date.UTC(year, month - 1, day, 12));
}

/** `date` plus `days` calendar days. */
export function addDays(date: string, days: number): string {
  const noon = swissNoon(date);
  noon.setUTCDate(noon.getUTCDate() + days);
  return noon.toISOString().slice(0, 10);
}

/** "Today", "Tomorrow", then e.g. "Thu 5 Nov". */
export function dayLabel(date: string, today: string): string {
  if (date === today) {
    return 'Today';
  }
  if (date === addDays(today, 1)) {
    return 'Tomorrow';
  }
  return shortDay.format(swissNoon(date));
}

/** "14:00" in Swiss time, from an ISO timestamp with offset or Z. */
export function clockTime(iso: string): string {
  return clock.format(new Date(iso));
}

/** The Swiss hour of day (0–23) of an instant. */
export function swissHour(instant: Date): number {
  return Number(clock.format(instant).slice(0, 2));
}

/** "Monday 2 November, 14:00": what a screen reader says for a slider position. */
export function hourValueText(iso: string): string {
  const instant = new Date(iso);
  return `${longDay.format(instant)}, ${clock.format(instant)}`;
}

/** "09:00" for an instant today, "Sun 21:00" for one on another day. */
export function shortTime(iso: string, now: Date): string {
  const instant = new Date(iso);
  const time = clock.format(instant);
  return swissDate(instant) === swissDate(now) ? time : `${weekday.format(instant)} ${time}`;
}
