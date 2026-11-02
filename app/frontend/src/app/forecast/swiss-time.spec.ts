import { addDays, clockTime, dayLabel, hourValueText, shortTime, swissDate, swissHour } from './swiss-time';

describe('swiss-time', () => {
  it('takes the calendar date in Switzerland, not UTC', () => {
    expect(swissDate(new Date('2026-11-02T23:30:00Z'))).toBe('2026-11-03');
    expect(swissDate(new Date('2026-07-01T22:30:00Z'))).toBe('2026-07-02');
    expect(swissDate(new Date('2026-07-01T21:30:00Z'))).toBe('2026-07-01');
  });

  it('adds days across month ends and DST changes', () => {
    expect(addDays('2026-10-31', 1)).toBe('2026-11-01');
    expect(addDays('2026-03-28', 1)).toBe('2026-03-29');
    expect(addDays('2026-10-25', 1)).toBe('2026-10-26');
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
  });

  it('labels days as Today, Tomorrow, then weekday and date', () => {
    expect(dayLabel('2026-11-02', '2026-11-02')).toBe('Today');
    expect(dayLabel('2026-11-03', '2026-11-02')).toBe('Tomorrow');
    expect(dayLabel('2026-11-05', '2026-11-02')).toBe('Thu 5 Nov');
    // DST starts on this day; the label must still name the same calendar day.
    expect(dayLabel('2026-03-29', '2026-03-27')).toBe('Sun 29 Mar');
    expect(dayLabel('2026-10-25', '2026-10-23')).toBe('Sun 25 Oct');
  });

  it('formats the clock time in Swiss time', () => {
    expect(clockTime('2026-11-02T14:00:00+01:00')).toBe('14:00');
    expect(clockTime('2026-11-02T03:00:00Z')).toBe('04:00');
    expect(clockTime('2026-07-02T03:00:00Z')).toBe('05:00');
    expect(swissHour(new Date('2026-03-29T06:00:00Z'))).toBe(8);
  });

  it('builds the slider value text', () => {
    expect(hourValueText('2026-11-02T14:00:00+01:00')).toBe('Monday 2 November, 14:00');
    expect(hourValueText('2026-03-29T06:00:00+02:00')).toBe('Sunday 29 March, 06:00');
  });

  it('adds the weekday to times on another day', () => {
    const now = new Date('2026-11-02T10:00:00Z');
    expect(shortTime('2026-11-02T03:00:00Z', now)).toBe('04:00');
    expect(shortTime('2026-11-01T18:00:00Z', now)).toBe('Sun 19:00');
  });
});
