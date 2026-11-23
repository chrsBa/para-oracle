import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TestData } from './test-data';

/**
 * The top bar's "Test data" switch (development only; remove it with test-data.ts before real
 * users see the app). The bar itself turns red while it is on (app.css).
 */
@Component({
  selector: 'app-test-data-toggle',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label
      class="test-toggle"
      title="Answer from made-up data instead of the live weather, airspace and timetable services"
    >
      <input
        type="checkbox"
        role="switch"
        [checked]="testData.on()"
        (change)="testData.on.set($any($event.target).checked)"
      />
      <span class="track" aria-hidden="true"><span class="thumb"></span></span>
      Test data
    </label>
  `,
  styleUrl: './test-data-toggle.css',
})
export class TestDataToggle {
  protected readonly testData = inject(TestData);
}
