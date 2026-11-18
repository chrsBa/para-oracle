import { TestBed } from '@angular/core/testing';
import { CopilotKit } from '@copilotkit/angular';
import { LaunchSites, type LaunchSite, type LaunchSitesResult } from '../map/launch-sites/launch-sites';
import { PlanStore } from '../plan/plan-store';
import { ProposalCard } from './chat-cards';

function site(name: string): LaunchSite {
  return {
    site_id: `x/${name.toLowerCase()}`,
    name,
    area: 'Berner Oberland',
    latitude: 46.71,
    longitude: 7.77,
    altitude_m: 1950,
    difficulty: null,
    wind_on_poster: 'S',
    daylight: '07:30-17:00',
    status: 'fits',
    hours_that_fit: ['10:00-14:00'],
    wind_kmh_max: 22,
    gust_kmh_max: 30,
  };
}

const RESULT: LaunchSitesResult = {
  result_id: 'abc',
  date: '2026-11-22',
  hours_local: '09:00-18:00 Europe/Zurich',
  limits: { wind_kmh_below: 30, gusts_kmh_below: 35 },
  fetched_at: '2026-11-20T08:00:00Z',
  source: 'test',
  sites: [site('Niederhorn'), site('Niesen')],
};

function setUp() {
  localStorage.clear();
  TestBed.configureTestingModule({
    providers: [
      { provide: CopilotKit, useValue: { core: { subscribe: () => ({ unsubscribe: () => undefined }) } } },
    ],
  });
  TestBed.inject(LaunchSites).remember(RESULT);
  return TestBed.inject(PlanStore);
}

function card(result: Record<string, unknown>) {
  const fixture = TestBed.createComponent(ProposalCard);
  fixture.componentRef.setInput('toolCall', { name: 'x', args: {}, status: 'complete', result: JSON.stringify(result) });
  fixture.detectChanges();
  TestBed.tick();
  fixture.detectChanges();
  return { fixture, el: fixture.nativeElement as HTMLElement };
}

function button(el: HTMLElement, label: string): HTMLButtonElement | undefined {
  return [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === label);
}

describe('ProposalCard', () => {
  it('a proposal changes the plan only on the click', () => {
    const plan = setUp();
    const { fixture, el } = card({
      proposal: { change: 'launch', result_id: 'abc', site_id: 'x/niesen', name: 'Niesen', date: '2026-11-22' },
    });
    expect(plan.plan().launch).toBeNull();
    button(el, 'Add to plan')!.click();
    fixture.detectChanges();
    expect(plan.plan().launch?.site.name).toBe('Niesen');
    expect(el.textContent).toContain('In your plan');
  });

  it('add_to_plan applies once, says what it replaced, and undoes', () => {
    const plan = setUp();
    plan.setLaunch(RESULT, RESULT.sites[0]);
    const before = plan.plan();
    const applied = {
      applied: { change: 'launch', result_id: 'abc', site_id: 'x/niesen', name: 'Niesen', date: '2026-11-22', replaces: 'Niederhorn' },
      change_id: 'c1',
    };
    const { fixture, el } = card(applied);
    expect(plan.plan().launch?.site.name).toBe('Niesen');
    expect(el.textContent).toContain('Replaced in your plan');
    expect(el.textContent).toContain('Instead of Niederhorn');

    // Drawn again (the chat re-renders): not applied twice.
    const changes = plan.changes();
    card(applied);
    expect(plan.changes()).toBe(changes);

    button(el, 'Undo')!.click();
    fixture.detectChanges();
    expect(plan.plan()).toBe(before);
    expect(el.textContent).toContain('Undone');
    expect(button(el, 'Undo')).toBeUndefined();
  });

  it('offers no Undo once the plan changed again, and says when the data is gone', () => {
    const plan = setUp();
    const { fixture, el } = card({ applied: { change: 'checklist', items: ['Pack the reserve'] }, change_id: 'c2' });
    expect(plan.plan().checklist.map((item) => item.text)).toEqual(['Pack the reserve']);
    plan.addChecks(['Webcams'], 'pilot');
    fixture.detectChanges();
    expect(button(el, 'Undo')).toBeUndefined();

    const gone = card({ applied: { change: 'route', route_id: 'deadbeef' }, change_id: 'c3' });
    expect(gone.el.textContent).toContain("Couldn't add");
    expect(plan.plan().route).toBeNull();
  });
});
