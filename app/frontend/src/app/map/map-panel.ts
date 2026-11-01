import { ChangeDetectionStrategy, Component } from '@angular/core';
import {
  ControlComponent,
  MapComponent,
  NavigationControlDirective,
  ScaleControlDirective,
} from '@maplibre/ngx-maplibre-gl';
import type { LngLatBoundsLike } from 'maplibre-gl';

/** swisstopo's keyless vector light base map. */
const BASEMAP_STYLE =
  'https://vectortiles.geo.admin.ch/styles/ch.swisstopo.lightbasemap.vt/style.json';

/** Switzerland, framed when the map loads. */
const SWITZERLAND: LngLatBoundsLike = [
  [5.95, 45.82],
  [10.49, 47.81],
];

/**
 * Panning stops well beyond the border. The box is tall enough that a narrow, tall map cell
 * can still zoom out to the whole country.
 */
const MAX_BOUNDS: LngLatBoundsLike = [
  [1.0, 42.0],
  [15.5, 51.0],
];

/**
 * The map column: only the base map for now; overlays come later.
 * MapLibre's default attribution control shows the tiles' own "© swisstopo" credit.
 */
@Component({
  selector: 'app-map-panel',
  imports: [MapComponent, ControlComponent, NavigationControlDirective, ScaleControlDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <mgl-map
      [mapStyle]="style"
      [bounds]="switzerland"
      [fitBoundsOptions]="{ padding: 24 }"
      [maxBounds]="maxBounds"
    >
      <mgl-control mglNavigation position="top-right" />
      <mgl-control mglScale position="bottom-left" unit="metric" />
    </mgl-map>
  `,
  styles: `
    :host,
    mgl-map {
      display: block;
      width: 100%;
      height: 100%;
    }
  `,
})
export class MapPanel {
  protected readonly style = BASEMAP_STYLE;
  protected readonly switzerland = SWITZERLAND;
  protected readonly maxBounds = MAX_BOUNDS;
}
