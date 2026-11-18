import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import {
  ALPINE_TRAIL_COLOUR,
  HIKE_GLOW_COLOUR,
  isDashed,
  LEG_COLOURS,
  RouteLayer,
  TRAIL_COLOUR,
} from './route';

/**
 * The route's legend under the other legends, once the agent has put a route on the map. It
 * collapses to its title; "Hide" takes the route off the map and shrinks the card to one line
 * with "Show route". The asked-for trails get a card of their own that works the same way.
 */
@Component({
  selector: 'app-route-legend',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './route-legend.html',
  styleUrl: './route-legend.css',
})
export class RouteLegend {
  protected readonly routes = inject(RouteLayer);
  /** Kept here, not in the template, so a collapsed card stays collapsed for the next route. */
  protected readonly open = signal(false);
  protected readonly trailsOpen = signal(true);
  protected readonly trailColours = { trail: TRAIL_COLOUR, alpine: ALPINE_TRAIL_COLOUR };
  protected readonly glowColour = HIKE_GLOW_COLOUR;

  /** The trails around a point the pilot asked for, if any. */
  protected readonly area = computed(() => {
    const area = this.routes.trailsArea();
    if (!area) {
      return null;
    }
    return {
      visible: this.routes.trailsVisible(),
      title: `Hiking trails within ${area.radius_km} km of ${area.center.name}`,
      alpine: area.trails.features.some((feature) => feature.properties.alpine),
    };
  });

  protected readonly summary = computed(() => {
    const route = this.routes.route();
    if (!route) {
      return null;
    }
    return {
      visible: this.routes.visible(),
      to: route.to.name,
      from: route.from.name,
      summary: route.summary,
      legs: route.legs.map((leg) => ({
        label: leg.label,
        colour: LEG_COLOURS[leg.mode],
        width: leg.mode === 'walk' || leg.mode === 'gap' ? 2 : leg.mode === 'foot' ? 4 : 3,
        hike: leg.mode === 'foot',
        dashed: isDashed(leg),
      })),
      schematic: route.legs.some(isDashed),
      trails: (route.trails?.features.length ?? 0) > 0,
    };
  });
}
