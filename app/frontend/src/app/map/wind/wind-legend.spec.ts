import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { WindData, type WindDay } from './wind-api';
import { WindDetail, type WindDetailDay } from './wind-detail';
import { detailRunLine, runLine, WindLegend } from './wind-legend';

describe('runLine', () => {
  const runs = { 'ICON-CH1': '2026-11-02T06:00:00Z', 'ICON-CH2': '2026-11-01T18:00:00Z' };
  const now = new Date('2026-11-02T08:00:00Z');
  const hour = (model: string, earlier_run = false) => ({
    time: '2026-11-02T12:00:00+01:00',
    model,
    earlier_run,
  });

  it('names the run of the hour in Swiss time', () => {
    expect(runLine(hour('ICON-CH1'), runs, now)).toBe('ICON-CH1 · run 07:00 (Swiss time)');
    expect(runLine(hour('ICON-CH2'), runs, now)).toBe('ICON-CH2 · run Sun 19:00 (Swiss time)');
  });

  it('names both runs during the blend', () => {
    expect(runLine(hour('ICON-CH1 + ICON-CH2'), runs, now)).toBe(
      'ICON-CH1 + ICON-CH2 blend · runs 07:00 and Sun 19:00 (Swiss time)',
    );
  });

  it('says when values come from earlier runs', () => {
    expect(runLine(hour('ICON-CH1', true), runs, now)).toBe(
      'ICON-CH1 · earlier run, before 07:00 (Swiss time)',
    );
  });

  it("doesn't guess unknown runs", () => {
    expect(runLine(hour('ICON-CH'), { 'ICON-CH1': null, 'ICON-CH2': null }, now)).toBe('ICON-CH');
    expect(runLine(hour('ICON-CH2'), { ...runs, 'ICON-CH2': null }, now)).toBe('ICON-CH2');
  });
});

describe('detailRunLine', () => {
  const base = { 'ICON-CH1': '2026-11-02T06:00:00Z', 'ICON-CH2': '2026-11-02T00:00:00Z' };
  const now = new Date('2026-11-02T08:00:00Z');

  it('names only the models whose runs differ', () => {
    expect(detailRunLine({ ...base, 'ICON-CH2': '2026-11-02T06:00:00Z' }, base, now)).toBe(
      'Finer arrows: ICON-CH2 run 07:00 (Swiss time)',
    );
    expect(
      detailRunLine(
        { 'ICON-CH1': '2026-11-02T03:00:00Z', 'ICON-CH2': '2026-11-01T18:00:00Z' },
        base,
        now,
      ),
    ).toBe('Finer arrows: ICON-CH1 run 04:00, ICON-CH2 run Sun 19:00 (Swiss time)');
  });

  it('says nothing when the runs agree, known or not', () => {
    expect(
      detailRunLine({ ...base, 'ICON-CH1': '2026-11-02T06:00:00.000Z' }, base, now),
    ).toBeNull();
    const unknown = { 'ICON-CH1': null, 'ICON-CH2': null };
    expect(detailRunLine(unknown, unknown, now)).toBeNull();
  });

  it("says so when the base names a run and the finer arrows can't", () => {
    // The base label must not cover finer arrows that may come from a newer run.
    expect(detailRunLine({ ...base, 'ICON-CH2': null }, base, now)).toBe(
      'Finer arrows: ICON-CH2 run unknown',
    );
    expect(detailRunLine({ 'ICON-CH1': null, 'ICON-CH2': '2026-11-02T06:00:00Z' }, base, now)).toBe(
      'Finer arrows: ICON-CH1 run unknown, ICON-CH2 run 07:00 (Swiss time)',
    );
  });
});

describe('WindLegend', () => {
  const day = signal<Partial<WindDay> | undefined>(undefined);
  const detail = signal<Partial<WindDetailDay> | undefined>(undefined);

  function render(stale: boolean): HTMLDetailsElement {
    day.set({
      stale,
      fetched_at: '2026-11-02T05:41:12Z',
      runs: { 'ICON-CH1': null, 'ICON-CH2': null },
    });
    TestBed.configureTestingModule({
      providers: [
        { provide: WindData, useValue: { day, hour: signal(undefined) } },
        { provide: WindDetail, useValue: { day: detail } },
      ],
    });
    const fixture = TestBed.createComponent(WindLegend);
    fixture.detectChanges();
    return fixture.nativeElement.querySelector('details');
  }

  beforeEach(() => {
    // A phone: the legend starts closed.
    vi.stubGlobal(
      'matchMedia',
      vi.fn(() => ({ matches: false })),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says that zooming in shows denser arrows', () => {
    detail.set(undefined);
    expect(render(false).textContent).toContain('Zoom in for denser arrows, down to ~2.5 km.');
  });

  it("names the finer arrows' run while they are shown and differ from the base runs", () => {
    const point = {
      type: 'Feature' as const,
      geometry: { type: 'Point' as const, coordinates: [7.95, 46.65] },
      properties: { lvl: 3, elev: 1200, s: [5], d: [180], g: [null] },
    };
    detail.set({
      runs: { 'ICON-CH1': null, 'ICON-CH2': '2026-11-02T06:00:00Z' },
      points: { type: 'FeatureCollection', features: [point] },
    });
    const details = render(false);
    expect(details.textContent).toMatch(/Finer arrows: ICON-CH2 run (\w{3} )?07:00 \(Swiss time\)/);

    detail.set(undefined);
    TestBed.tick();
    expect(details.textContent).not.toContain('Finer arrows:');
  });

  it('starts closed on phones when the data is fresh', () => {
    const details = render(false);
    expect(details.open).toBe(false);
    expect(details.querySelector('summary')?.textContent).not.toContain('old data');
  });

  it('opens on phones and marks the summary when the data is stale', () => {
    const details = render(true);
    expect(details.open).toBe(true);
    expect(details.querySelector('summary')?.textContent).toContain('old data');
    expect(details.textContent).toContain("Open-Meteo didn't answer; showing data fetched");
  });
});
