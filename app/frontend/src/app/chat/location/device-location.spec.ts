import { TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import type { HumanInTheLoopToolCall } from '@copilotkit/angular';
import { vi } from 'vitest';
import {
  declined,
  failedLocation,
  locateDevice,
  roundCoordinate,
  sharedLocation,
} from './device-location';
import { LocationPreference } from './location-preference';
import { LocationPrompt, type LocationArgs } from './location-prompt';

function position(latitude: number, longitude: number, accuracy: number) {
  return { coords: { latitude, longitude, accuracy } } as GeolocationPosition;
}

describe('device location', () => {
  it('rounds to about 100 m', () => {
    expect(roundCoordinate(47.378177)).toBe(47.378);
    expect(roundCoordinate(8.540192)).toBe(8.54);
  });

  it('never reports an accuracy better than the rounding', () => {
    expect(sharedLocation(position(47.378177, 8.540192, 12))).toEqual(
      expect.objectContaining({ shared: true, latitude: 47.378, longitude: 8.54, accuracy_m: 100 }),
    );
    expect(
      sharedLocation(position(47, 8, 2500)).shared && sharedLocation(position(47, 8, 2500)),
    ).toEqual(expect.objectContaining({ accuracy_m: 2500 }));
  });

  it('maps browser errors to reasons', () => {
    expect(failedLocation({ code: 1 })).toEqual(
      expect.objectContaining({ shared: false, reason: 'denied' }),
    );
    expect(failedLocation({ code: 2 })).toEqual(expect.objectContaining({ reason: 'unavailable' }));
    expect(failedLocation({ code: 3 })).toEqual(expect.objectContaining({ reason: 'timeout' }));
    expect(failedLocation(null)).toEqual(expect.objectContaining({ reason: 'unsupported' }));
    expect(declined()).toEqual(expect.objectContaining({ shared: false, reason: 'declined' }));
  });

  it('locates once, coarsely', async () => {
    const getCurrentPosition = vi.fn(
      (ok: PositionCallback, _err: unknown, options: PositionOptions) => {
        expect(options.enableHighAccuracy).toBe(false);
        ok(position(46.95512, 8.27719, 30));
      },
    );
    const result = await locateDevice({ getCurrentPosition } as unknown as Geolocation);
    expect(result).toEqual(
      expect.objectContaining({ shared: true, latitude: 46.955, longitude: 8.277 }),
    );
    expect(getCurrentPosition).toHaveBeenCalledTimes(1);
  });

  it('answers without a geolocation API', async () => {
    expect(await locateDevice(undefined)).toEqual(
      expect.objectContaining({ reason: 'unsupported' }),
    );
  });
});

describe('LocationPrompt', () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => vi.unstubAllGlobals());

  function render(status: 'executing' | 'complete', result?: unknown) {
    const respond = vi.fn();
    const call = {
      args: { reason: 'To find your nearest station.' },
      status,
      result: result === undefined ? undefined : JSON.stringify(result),
      respond,
    } as unknown as HumanInTheLoopToolCall<LocationArgs>;
    const fixture = TestBed.createComponent(LocationPrompt);
    fixture.componentRef.setInput('toolCall', call);
    fixture.detectChanges();
    return { fixture, respond, element: fixture.nativeElement as HTMLElement };
  }

  it('asks first and does not locate the device by itself', () => {
    const getCurrentPosition = vi.fn();
    vi.stubGlobal('navigator', { geolocation: { getCurrentPosition } });
    const { element } = render('executing');
    expect(element.textContent).toContain("Use this device's location as the starting point?");
    expect(element.textContent).toContain('To find your nearest station.');
    expect(getCurrentPosition).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it('declines without touching the location', () => {
    const getCurrentPosition = vi.fn();
    vi.stubGlobal('navigator', { geolocation: { getCurrentPosition } });
    const { element, respond } = render('executing');
    const no = [...element.querySelectorAll('button')].find((b) => b.textContent?.includes('No'));
    no!.click();
    expect(respond).toHaveBeenCalledWith(
      expect.objectContaining({ shared: false, reason: 'declined' }),
    );
    expect(getCurrentPosition).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it('shares the rounded location after "Use my location"', async () => {
    vi.stubGlobal('navigator', {
      geolocation: {
        getCurrentPosition: (ok: PositionCallback) => ok(position(47.378177, 8.540192, 20)),
      },
    });
    const { element, respond } = render('executing');
    element.querySelector<HTMLButtonElement>('button.primary')!.click();
    await vi.waitFor(() => expect(respond).toHaveBeenCalled());
    expect(respond).toHaveBeenCalledWith(
      expect.objectContaining({ shared: true, latitude: 47.378, longitude: 8.54 }),
    );
    vi.unstubAllGlobals();
  });

  it('shows what was answered', () => {
    const { element } = render('complete', declined());
    expect(element.textContent).toContain('Location not shared.');
    expect(element.querySelector('button')).toBeNull();
  });

  it('remembers "Always use my location" when the pilot ticks it', async () => {
    vi.stubGlobal('navigator', {
      geolocation: { getCurrentPosition: (ok: PositionCallback) => ok(position(47.378, 8.54, 20)) },
    });
    const { element, respond } = render('executing');
    element.querySelector<HTMLInputElement>('.always input')!.click();
    element.querySelector<HTMLButtonElement>('button.primary')!.click();
    await vi.waitFor(() => expect(respond).toHaveBeenCalled());
    expect(TestBed.inject(LocationPreference).auto()).toBe(true);
    expect(localStorage.getItem('para-oracle.location.auto')).toBe('1');
  });

  it('with "always" on, locates without asking and says so', async () => {
    localStorage.setItem('para-oracle.location.auto', '1');
    const getCurrentPosition = vi.fn((ok: PositionCallback) => ok(position(46.955, 8.277, 20)));
    vi.stubGlobal('navigator', { geolocation: { getCurrentPosition } });
    const { respond, element } = render('executing');
    await vi.waitFor(() => expect(respond).toHaveBeenCalled());
    expect(getCurrentPosition).toHaveBeenCalledTimes(1);
    const answer = respond.mock.calls[0][0];
    expect(answer).toMatchObject({ shared: true, latitude: 46.955 });
    expect(answer.note).toContain('automatically');
    expect(element.querySelector('button.primary')).toBeNull();
  });

  it('never locates for an answered call in the chat history', () => {
    localStorage.setItem('para-oracle.location.auto', '1');
    const getCurrentPosition = vi.fn();
    vi.stubGlobal('navigator', { geolocation: { getCurrentPosition } });
    const { element } = render('complete', {
      shared: true,
      latitude: 47,
      longitude: 8,
      accuracy_m: 100,
      note: '',
    });
    expect(getCurrentPosition).not.toHaveBeenCalled();
    // And offers to turn "always" off.
    const off = element.querySelector<HTMLButtonElement>('button.link')!;
    expect(off.textContent).toContain('Turn off');
    off.click();
    expect(TestBed.inject(LocationPreference).auto()).toBe(false);
    expect(localStorage.getItem('para-oracle.location.auto')).toBeNull();
  });

  it('turns "always" off when the browser blocks the location', async () => {
    localStorage.setItem('para-oracle.location.auto', '1');
    vi.stubGlobal('navigator', {
      geolocation: {
        getCurrentPosition: (_ok: PositionCallback, err: PositionErrorCallback) =>
          err({ code: 1 } as GeolocationPositionError),
      },
    });
    const { respond } = render('executing');
    await vi.waitFor(() => expect(respond).toHaveBeenCalled());
    expect(respond.mock.calls[0][0]).toMatchObject({ shared: false, reason: 'denied' });
    expect(TestBed.inject(LocationPreference).auto()).toBe(false);
  });
});
