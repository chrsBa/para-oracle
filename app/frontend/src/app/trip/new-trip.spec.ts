import { TestBed } from '@angular/core/testing';
import { CopilotChatConfiguration, CopilotKit } from '@copilotkit/angular';
import { vi } from 'vitest';
import { LaunchSites, type LaunchSitesResult } from '../map/launch-sites/launch-sites';
import { RouteLayer, type Route } from '../map/route/route';
import { PlanStore } from '../plan/plan-store';
import { NewTrip } from './new-trip';

describe('NewTrip', () => {
  beforeEach(() => localStorage.clear());

  function setup(agent: { messages: unknown[]; isRunning: boolean; abortRun: () => void }) {
    const chat = { startNewThread: vi.fn() };
    TestBed.configureTestingModule({
      providers: [
        {
          provide: CopilotKit,
          useValue: {
            core: { subscribe: () => ({ unsubscribe: () => undefined }) },
            getAgent: () => agent,
          },
        },
        { provide: CopilotChatConfiguration, useValue: chat },
      ],
    });
    return {
      chat,
      trip: TestBed.inject(NewTrip),
      launchSites: TestBed.inject(LaunchSites),
      routes: TestBed.inject(RouteLayer),
      plan: TestBed.inject(PlanStore),
    };
  }

  it('has nothing to lose before the first message', () => {
    const { trip } = setup({ messages: [], isRunning: false, abortRun: vi.fn() });
    expect(trip.hasTrip()).toBe(false);
  });

  it('counts a plan as something to lose', () => {
    const { trip, plan } = setup({ messages: [], isRunning: false, abortRun: vi.fn() });
    plan.setDay('2026-11-22');
    expect(trip.hasTrip()).toBe(true);
  });

  it('stops a running answer, starts a fresh thread and clears the map and the plan', () => {
    const agent = { messages: [{ role: 'user' }], isRunning: true, abortRun: vi.fn() };
    const { chat, trip, launchSites, routes, plan } = setup(agent);
    plan.setDay('2026-11-22');
    plan.open.set(true);
    launchSites.result.set({ date: '2026-11-12', sites: [{}] } as unknown as LaunchSitesResult);
    launchSites.selected.set(0);
    launchSites.visible.set(false);
    routes.route.set({ route_id: 'r1' } as Route);
    routes.visible.set(false);
    routes.trailsArea.set({} as never);
    expect(trip.hasTrip()).toBe(true);

    trip.start();

    expect(agent.abortRun).toHaveBeenCalled();
    expect(chat.startNewThread).toHaveBeenCalled();
    expect(launchSites.result()).toBeNull();
    expect(launchSites.selected()).toBeNull();
    expect(launchSites.visible()).toBe(true);
    expect(routes.route()).toBeNull();
    expect(plan.isEmpty()).toBe(true);
    expect(plan.open()).toBe(false);
    expect(routes.visible()).toBe(true);
    expect(routes.trailsArea()).toBeNull();
  });

  it('leaves a finished run alone', () => {
    const agent = { messages: [{ role: 'user' }], isRunning: false, abortRun: vi.fn() };
    const { trip } = setup(agent);
    trip.start();
    expect(agent.abortRun).not.toHaveBeenCalled();
  });
});
