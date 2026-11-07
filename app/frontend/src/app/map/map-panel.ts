import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  linkedSignal,
  signal,
} from '@angular/core';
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
import type {
  AttributionControlOptions,
  LngLatBoundsLike,
  Map,
  MapGeoJSONFeature,
  MapMouseEvent,
} from 'maplibre-gl';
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
import {
  directionRange,
  failingText,
  launchSiteBounds,
  launchHour,
  launchHourIndex,
  launchIcons,
  launchSiteFeatures,
  LaunchSites,
  launchWindFrame,
} from './launch-sites/launch-sites';
import {
  LAUNCH_LABEL_FILTER,
  LAUNCH_LABEL_LAYOUT,
  LAUNCH_LABEL_PAINT,
  LAUNCH_SITE_LAYOUT,
  LAUNCH_WIND_LAYOUT,
} from './launch-sites/launch-site-layer';
import { LaunchSitesLegend } from './launch-sites/launch-sites-legend';
import { LAUNCH_ICON_OPTIONS } from './launch-sites/launch-site-icon';
import { TimeBar } from './wind/time-bar';

/** The launch sites' layers: a wind arrow clicked through a launch is left alone. */
const LAUNCH_LAYERS = ['launch-sites', 'launch-site-wind'];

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
    LaunchSitesLegend,
    TimeBar,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './map-panel.html',
  styleUrl: './map-panel.css',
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

  protected readonly launchSiteLayout = LAUNCH_SITE_LAYOUT;
  protected readonly launchWindLayout = LAUNCH_WIND_LAYOUT;
  protected readonly launchIconOptions = LAUNCH_ICON_OPTIONS;
  protected readonly launchLabelLayout = LAUNCH_LABEL_LAYOUT;
  protected readonly launchLabelPaint = LAUNCH_LABEL_PAINT;
  protected readonly launchLabelFilter = LAUNCH_LABEL_FILTER;

  private readonly wind = inject(WindData);
  private readonly detail = inject(WindDetail);
  private readonly time = inject(ForecastTime);
  private readonly launchSites = inject(LaunchSites);

  /** Coloured by the time bar's hour, like the arrows: green only when that hour fits. */
  protected readonly launchSiteData = computed(() => {
    const result = this.launchSites.result();
    return launchSiteFeatures(result, launchHourIndex(result, this.wind.hour()?.time));
  });
  protected readonly launchSiteIcons = computed(() => launchIcons(this.launchSites.result()));
  /** Each launch's forecast arrow for the time bar's hour, when the result has that hour. */
  protected readonly launchWindData = computed(() =>
    launchWindFrame(this.launchSites.result(), this.wind.hour()?.time),
  );
  /** The clicked launch's index in the result; a new result closes its popup. */
  protected readonly selectedSite = linkedSignal<unknown, number | null>({
    source: this.launchSites.result,
    computation: () => null,
  });
  protected readonly sitePopup = computed(() => {
    const index = this.selectedSite();
    const site = index === null ? undefined : this.launchSites.result()?.sites[index];
    if (!site) {
      return null;
    }
    const details = [site.altitude_m ? `${site.altitude_m} m` : null, site.difficulty].filter(
      Boolean,
    );
    const time = this.wind.hour()?.time;
    const hour = launchHour(site, launchHourIndex(this.launchSites.result(), time));
    return {
      lngLat: [site.longitude, site.latitude] as [number, number],
      name: site.name,
      area: [
        site.area,
        site.municipality && site.canton ? `${site.municipality} (${site.canton})` : site.canton,
        site.distance_km === undefined ? null : `${site.distance_km} km away`,
      ]
        .filter(Boolean)
        .join(' · '),
      details: details.join(' · '),
      fits: site.status === 'fits',
      kind: site.kind === 'hike_and_fly' ? 'Hike & fly route' : 'SHV/FSVL launch site',
      hike: site.hike
        ? {
            route: [
              site.hike.start ? `From ${site.hike.start}` : null,
              site.hike.hike_gain_m ? `${site.hike.hike_gain_m} m up on foot` : null,
              site.hike.landing ? `landing ${site.hike.landing}` : null,
            ]
              .filter(Boolean)
              .join(', '),
            url: site.hike.url,
            locatedAs: site.hike.located_as,
          }
        : null,
      hours: site.hours_that_fit?.join(', ') ?? null,
      wind:
        site.wind_kmh_max === undefined
          ? null
          : `Wind up to ${site.wind_kmh_max} km/h, gusts up to ${site.gust_kmh_max} km/h`,
      direction: directionRange(site.wind_from_deg),
      failing: failingText(site.hours_failing),
      poster: site.wind_on_poster,
      daylight: site.daylight,
      // The time bar's hour, if the result has it.
      now:
        hour && time
          ? {
              time: clockTime(time),
              wind: [
                `${Math.round(hour.speed)} km/h ${directionText(hour.direction)}`,
                hour.gusts === null ? 'gusts unknown' : `gusts ${Math.round(hour.gusts)} km/h`,
              ].join(', '),
              fits: hour.fits,
              why: hour.why.join(', '),
            }
          : null,
    };
  });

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

  constructor() {
    // A new result: frame its launches, and show the wind of its day if the map has that day.
    effect(() => {
      const result = this.launchSites.result();
      const bounds = launchSiteBounds(result);
      if (!result || !bounds || !this.mapLoaded()) {
        return;
      }
      this.map?.fitBounds(bounds, { padding: 64, maxZoom: 11 });
      if (this.wind.days().includes(result.date)) {
        this.time.date.set(result.date);
      }
    });
  }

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
    point?: MapMouseEvent['point'],
  ): void {
    // A launch drawn over the arrow takes the click.
    const layers = LAUNCH_LAYERS.filter((id) => this.map?.getLayer(id));
    if (point && layers.length && this.map?.queryRenderedFeatures(point, { layers }).length) {
      return;
    }
    const id = features?.[0]?.id;
    this.selected.set(typeof id === 'number' ? { source, index: id } : null);
  }

  protected selectSite(features: MapGeoJSONFeature[] | undefined): void {
    const id = features?.[0]?.id;
    this.selectedSite.set(typeof id === 'number' ? id : null);
    this.selected.set(null);
  }
}
