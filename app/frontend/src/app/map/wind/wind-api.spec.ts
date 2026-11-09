import { HttpErrorResponse } from '@angular/common/http';
import { describeWindError, hourIndexOf, startHourIndex, type WindHour } from './wind-api';

function hours(date: string, offset: string): WindHour[] {
  return Array.from({ length: 15 }, (_, i) => ({
    time: `${date}T${String(6 + i).padStart(2, '0')}:00:00${offset}`,
    model: 'ICON-CH1',
    earlier_run: false,
  }));
}

describe('startHourIndex', () => {
  const day = { date: '2026-11-02', hours: hours('2026-11-02', '+01:00') };

  it('starts at the current Swiss hour on the first load of today', () => {
    expect(startHourIndex(day, 0, new Date('2026-11-02T13:20:00Z'))).toBe(8); // 14:20 Swiss
  });

  it('starts at the nearer end when today is opened outside the listed hours', () => {
    expect(startHourIndex(day, 3, new Date('2026-11-02T20:30:00Z'))).toBe(14); // 21:30 Swiss
    expect(startHourIndex(day, 3, new Date('2026-11-02T22:30:00Z'))).toBe(14); // 23:30 Swiss
    expect(startHourIndex(day, 20, new Date('2026-11-02T03:00:00Z'))).toBe(0); // 04:00 Swiss
    expect(startHourIndex(day, 5, new Date('2026-11-01T23:30:00Z'))).toBe(0); // 00:30 Swiss
  });

  it('starts at the last hour when trailing hours are missing', () => {
    const short = { date: day.date, hours: day.hours.slice(0, 4) }; // 06:00-09:00
    expect(startHourIndex(short, 0, new Date('2026-11-02T13:00:00Z'))).toBe(3);
  });

  it('keeps the previous index on later loads and other days', () => {
    expect(startHourIndex(day, 5, null)).toBe(5);
    expect(startHourIndex(day, 5, new Date('2026-11-01T13:00:00Z'))).toBe(5);
    expect(startHourIndex({ date: day.date, hours: day.hours.slice(0, 4) }, 9, null)).toBe(3);
    expect(startHourIndex({ date: day.date, hours: [] }, 9, null)).toBe(0);
  });
});

describe('hourIndexOf', () => {
  const day = { hours: hours('2026-11-02', '+01:00') };

  it('finds the hour at the same instant, whatever the offset', () => {
    expect(hourIndexOf(day, '2026-11-02T10:00:00+01:00')).toBe(4);
    expect(hourIndexOf(day, '2026-11-02T09:00:00Z')).toBe(4);
  });

  it('is -1 for another day, no time or no day', () => {
    expect(hourIndexOf(day, '2026-11-03T10:00:00+01:00')).toBe(-1);
    expect(hourIndexOf(day, null)).toBe(-1);
    expect(hourIndexOf(undefined, '2026-11-02T10:00:00+01:00')).toBe(-1);
  });
});

describe('describeWindError', () => {
  it('points to the backend when nothing answered', () => {
    expect(describeWindError(new HttpErrorResponse({ status: 0 }))).toBe(
      "Wind data unavailable: can't reach the backend on 127.0.0.1:8000.",
    );
  });

  it("passes FastAPI's detail through", () => {
    const error = new HttpErrorResponse({
      status: 404,
      error: { detail: 'No wind forecast for 2026-12-01. Available days: 2026-11-02.' },
    });
    expect(describeWindError(error)).toBe(
      'Wind data unavailable: No wind forecast for 2026-12-01. Available days: 2026-11-02.',
    );
  });

  it("doesn't repeat the prefix when the detail already has it", () => {
    const error = new HttpErrorResponse({
      status: 503,
      error: {
        detail: "Wind data is unavailable: Open-Meteo didn't answer and nothing is cached.",
      },
    });
    expect(describeWindError(error)).toBe(
      "Wind data is unavailable: Open-Meteo didn't answer and nothing is cached.",
    );
  });

  it('reads well for a date-less request with no data (503)', () => {
    const error = new HttpErrorResponse({
      status: 503,
      error: { detail: 'No wind forecast from today onward: the cached forecast is too old.' },
    });
    expect(describeWindError(error)).toBe(
      'Wind data unavailable: No wind forecast from today onward: the cached forecast is too old.',
    );
  });

  it('falls back to the status code', () => {
    expect(describeWindError(new HttpErrorResponse({ status: 503, error: 'x' }))).toBe(
      'Wind data unavailable (HTTP 503).',
    );
    expect(describeWindError(new Error('boom'))).toBe('Wind data unavailable: boom');
  });
});
