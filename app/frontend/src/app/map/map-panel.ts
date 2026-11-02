import { ChangeDetectionStrategy, Component, computed, inject, linkedSignal, signal } from '@angular/core';
import {
  ControlComponent,
  GeoJSONSourceComponent,
  ImageComponent,
  LayerComponent,
  MapComponent,
  NavigationControlDirective,
  PopupComponent,
  ScaleControlDirective,
} from '@maplibre/ngx-maplibre-gl';
import type { AttributionControlOptions, LngLatBoundsLike, Map, MapGeoJSONFeature } from 'maplibre-gl';
import { ForecastTime } from '../forecast/forecast-time';
import { clockTime, shortTime } from '../forecast/swiss-time';
import { ARROW_IMAGE_OPTIONS, drawArrow } from './wind/draw-arrow';
import { WindData, type WindDay } from './wind/wind-api';
import { WIND_CLASSES } from './wind/wind-classes';
import { WindDetail, type WindDetailDay } from './wind/wind-detail';
import {
  directionText,
  hourFrame,
  WIND_ATTRIBUTION,
  WIND_FILTER,
  WIND_LAYOUT,
} from './wind/wind-layer';
import { WindLegend } from './wind/wind-legend';
import { TimeBar } from './wind/time-bar';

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
 * Always expanded: MapLibre otherwise folds the credits behind an (i) after the first drag, and
 * Open-Meteo's licence needs its credit visible.
 */
const ATTRIBUTION: AttributionControlOptions = { compact: false };

/**
 * Keeps the map north-up and flat: no rotating or tilting by mouse, touch or keyboard. The finer
 * arrows are asked for by `getBounds()`, which for a rotated or tilted view is the box around it:
 * up to twice the points (most off screen) or more than the backend allows ("zoom in further").
 */
export function keepNorthUp(
  map: Pick<Map, 'dragRotate' | 'touchPitch' | 'touchZoomRotate' | 'keyboard' | 'setMaxPitch'>,
): void {
  map.dragRotate.disable();
  map.touchPitch.disable();
  map.touchZoomRotate.disableRotation();
  map.keyboard.disableRotation();
  map.setMaxPitch(0);
}

/** A clicked arrow: its layer's source and its index in that source's day. */
export interface WindSelection {
  source: 'base' | 'detail';
  index: number;
}

/** The grid point a selection points at, or undefined once it is gone. */
export function selectedPoint(
  selection: WindSelection | null,
  base: WindDay | undefined,
  detail: WindDetailDay | undefined,
): WindDay['points']['features'][number] | undefined {
  if (!selection) {
    return undefined;
  }
  const day = selection.source === 'detail' ? detail : base;
  return day?.points.features[selection.index];
}

/**
 * The selection once the detail day is replaced (another box, or none): a detail arrow stays
 * selected if the new detail has a point at the same coordinates, under its new index; otherwise
 * the popup closes. A base arrow is unaffected.
 */
export function followDetail(
  selection: WindSelection | null,
  previous: WindDetailDay | undefined,
  next: WindDetailDay | undefined,
): WindSelection | null {
  if (selection?.source !== 'detail' || previous === next) {
    return selection;
  }
  const [lng, lat] = previous?.points.features[selection.index]?.geometry.coordinates ?? [];
  const index =
    next?.points.features.findIndex(
      ({ geometry: { coordinates } }) => coordinates[0] === lng && coordinates[1] === lat,
    ) ?? -1;
  return index >= 0 ? { source: 'detail', index } : null;
}

/**
 * The map column: the swisstopo base map with the wind arrows, their legend, and the time bar
 * below the map (so it never covers the scale bar or the credits).
 */
@Component({
  selector: 'app-map-panel',
  imports: [
    MapComponent,
    ControlComponent,
    NavigationControlDirective,
    ScaleControlDirective,
    ImageComponent,
    GeoJSONSourceComponent,
    LayerComponent,
    PopupComponent,
    WindLegend,
    TimeBar,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <mgl-map
      [mapStyle]="style"
      [bounds]="switzerland"
      [fitBoundsOptions]="{ padding: 24 }"
      [maxBounds]="maxBounds"
      [attributionControl]="attribution"
      (mapLoad)="onMapLoad($event)"
      (moveEnd)="reportView()"
      (mapClick)="selected.set(null)"
    >
      <!-- No compass: the map can't be rotated (keepNorthUp). -->
      <mgl-control mglNavigation position="top-right" [showCompass]="false" />
      <mgl-control mglScale position="bottom-left" unit="metric" />
      <mgl-control position="top-left">
        <app-wind-legend />
      </mgl-control>

      @for (image of arrowImages; track image.id) {
        <mgl-image [id]="image.id" [data]="image.data" [options]="imageOptions" />
      }
      <mgl-geojson-source id="wind" [data]="frame()" [attribution]="windAttribution" />
      <mgl-geojson-source id="wind-detail" [data]="detailFrame()" [attribution]="windAttribution" />
      @if (mapLoaded()) {
        <mgl-layer
          id="wind-arrows"
          type="symbol"
          source="wind"
          [before]="firstSymbolLayerId()"
          [layout]="layout"
          [filter]="filter"
          (layerClick)="select('base', $event.features)"
          (layerMouseEnter)="setCursor('pointer')"
          (layerMouseLeave)="setCursor('')"
        />
        <!-- The finer arrows of the zoomed-in box; added second, so drawn above the base. -->
        <mgl-layer
          id="wind-arrows-detail"
          type="symbol"
          source="wind-detail"
          [before]="firstSymbolLayerId()"
          [layout]="layout"
          [filter]="filter"
          (layerClick)="select('detail', $event.features)"
          (layerMouseEnter)="setCursor('pointer')"
          (layerMouseLeave)="setCursor('')"
        />
      }

      @if (popup(); as info) {
        <!-- focusAfterOpen false: opening the popup must never move keyboard focus off the time bar. -->
        <mgl-popup
          [lngLat]="info.lngLat"
          [closeOnClick]="false"
          [focusAfterOpen]="false"
          [offset]="16"
          maxWidth="16rem"
          (popupClose)="selected.set(null)"
        >
          <div class="popup">
            <p class="when">{{ info.time }} · {{ info.model }}</p>
            @if (info.speed !== null && info.direction !== null) {
              <p>
                <strong>{{ info.speed }} km/h</strong>, gusts
                {{ info.gusts !== null ? info.gusts + ' km/h' : 'unknown' }}
              </p>
              <p>{{ info.direction }}</p>
            } @else {
              <p>No data for this hour.</p>
            }
            @if (info.elevation !== null) {
              <p class="cell">Model cell at {{ info.elevation }} m</p>
            }
            @if (info.earlierRun) {
              <p class="cell">From an earlier model run</p>
            }
            @if (info.fetched) {
              <p class="stale">Old data, fetched {{ info.fetched }}: Open-Meteo didn't answer</p>
            }
          </div>
        </mgl-popup>
      }
    </mgl-map>
    <app-time-bar />
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      width: 100%;
      height: 100%;
    }

    mgl-map {
      display: block;
      flex: 1 1 auto;
      min-height: 0;
    }

    .popup {
      font: 0.8125rem/1.4 var(--po-font);
      color: var(--po-text);
    }

    .popup p {
      margin: 0;
    }

    .when,
    .cell {
      color: var(--po-text-muted);
    }

    .stale {
      color: var(--po-danger-text);
    }
  `,
})
export class MapPanel {
  protected readonly style = BASEMAP_STYLE;
  protected readonly switzerland = SWITZERLAND;
  protected readonly maxBounds = MAX_BOUNDS;
  protected readonly attribution = ATTRIBUTION;

  protected readonly windAttribution = WIND_ATTRIBUTION;
  protected readonly layout = WIND_LAYOUT;
  protected readonly filter = WIND_FILTER;
  protected readonly imageOptions = ARROW_IMAGE_OPTIONS;
  /** Drawn once; ngx re-adds an image whenever its data changes. */
  protected readonly arrowImages = WIND_CLASSES.flatMap((windClass) => {
    const data = drawArrow(windClass);
    return data ? [{ id: windClass.id, data }] : [];
  });

  private readonly wind = inject(WindData);
  private readonly detail = inject(WindDetail);
  private readonly time = inject(ForecastTime);

  protected readonly frame = computed(() => hourFrame(this.wind.day(), this.time.hourIndex()));
  protected readonly detailFrame = computed(() =>
    hourFrame(this.detail.day(), this.time.hourIndex()),
  );

  protected readonly mapLoaded = signal(false);
  /** The base map's first label layer: arrows go under the labels so place names stay readable. */
  protected readonly firstSymbolLayerId = signal<string | undefined>(undefined);
  private map: Map | undefined;

  /**
   * The clicked arrow; the popup follows the selected hour. Base arrows keep their index across
   * days (the grid is the same); detail arrows are looked up again when the detail is replaced.
   */
  protected readonly selected = linkedSignal<WindDetailDay | undefined, WindSelection | null>({
    source: this.detail.day,
    computation: (detail, previous) =>
      previous ? followDetail(previous.value, previous.source, detail) : null,
  });
  protected readonly popup = computed(() => {
    const selection = this.selected();
    const day = this.wind.day();
    const point = selectedPoint(selection, day, this.detail.day());
    const hourIndex = this.time.hourIndex();
    // Detail hours are the base day's, so the hour's model and run come from the base day.
    const hour = day?.hours[hourIndex];
    if (!selection || !point || !day || !hour) {
      return null;
    }
    const { s, d, g, elev } = point.properties;
    const direction = d[hourIndex];
    return {
      lngLat: point.geometry.coordinates,
      time: clockTime(hour.time),
      model: hour.model,
      speed: s[hourIndex],
      gusts: g[hourIndex],
      direction: direction == null ? null : directionText(direction),
      elevation: elev,
      // Repeated here because on phones the legend, which also says this, starts closed.
      earlierRun: hour.earlier_run,
      // The stale note is about the base snapshot; detail points come from their own fetch.
      fetched:
        day.stale && selection.source === 'base' ? shortTime(day.fetched_at, new Date()) : null,
    };
  });

  protected onMapLoad(map: Map): void {
    this.map = map;
    keepNorthUp(map);
    this.firstSymbolLayerId.set(map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id);
    this.mapLoaded.set(true);
    this.reportView();
  }

  /** Hands the visible box and zoom to `WindDetail`, which loads finer arrows from zoom 9. */
  protected reportView(): void {
    if (!this.map) {
      return;
    }
    const bounds = this.map.getBounds();
    this.detail.setView({
      south: bounds.getSouth(),
      west: bounds.getWest(),
      north: bounds.getNorth(),
      east: bounds.getEast(),
      zoom: this.map.getZoom(),
    });
  }

  /** ngx applies its cursorStyle input only once, when the map is created, so set it directly. */
  protected setCursor(cursor: string): void {
    if (this.map) {
      this.map.getCanvas().style.cursor = cursor;
    }
  }

  /** Runs after the map's own click handler, which clears the selection first. */
  protected select(
    source: WindSelection['source'],
    features: MapGeoJSONFeature[] | undefined,
  ): void {
    const id = features?.[0]?.id;
    this.selected.set(typeof id === 'number' ? { source, index: id } : null);
  }
}
