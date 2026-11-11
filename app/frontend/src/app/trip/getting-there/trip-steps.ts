import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { journey, type TripResult } from './trip-plan';

/**
 * A planned trip as a timeline: when to leave and when at the launch, then the start, the bottom
 * and the launch with the rides between them in the map's colours, and the plan's notes.
 */
@Component({
  selector: 'app-trip-steps',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './trip-steps.html',
  styleUrl: './trip-steps.css',
})
export class TripSteps {
  readonly trip = input.required<TripResult>();
  protected readonly journey = computed(() => journey(this.trip()));
}
