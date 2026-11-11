import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  linkedSignal,
  signal,
  untracked,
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
  PaddingOptions,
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
  ceilingText,
  directionRange,
  failingText,
  launchSiteBounds,
  firstFitTime,
  launchHour,
  launchHourIndex,
  landingFeatures,
  landingLinks,
  landingLines,
  launchWithLandings,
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
  LANDING_HALO_PAINT,
  LANDING_LABEL_LAYOUT,
  LANDING_LABEL_PAINT,
  LANDING_NAME_LAYOUT,
  LANDING_LINK_CASING_PAINT,
  LANDING_LINK_LAYOUT,
  LANDING_LINK_PAINT,
  LANDING_NAME_PAINT,
  LANDING_PAINT,
} from './launch-sites/launch-site-layer';
import { LaunchSitesLegend } from './launch-sites/launch-sites-legend';
import { LAUNCH_ICON_OPTIONS } from './launch-sites/launch-site-icon';
import { TimeBar } from './wind/time-bar';
import { AirspaceLayer, airspaceFrame, airspaceRows } from './airspace/airspace';
import {
  AIRSPACE_ATTRIBUTION,
  AIRSPACE_CLICK_LAYERS,
  AIRSPACE_DASHED_FILTER,
  AIRSPACE_DASHED_PAINT,
  AIRSPACE_FILL_PAINT,
  AIRSPACE_LABEL_FILTER,
  AIRSPACE_LABEL_LAYOUT,
  AIRSPACE_LABEL_PAINT,
  AIRSPACE_LINE_PAINT,
  AIRSPACE_SOLID_FILTER,
} from './airspace/airspace-layer';
import { AirspaceLegend } from './airspace/airspace-legend';
import {
  CloudLayer,
  cloudFrame,
  cloudHourIndex,
  cloudLabels,
  cloudsAtPoint,
} from './clouds/clouds';
import {
  BASE_LABEL_LAYOUT,
  BASE_LABEL_PAINT,
  BASE_PAINT,
  CLOUD_ATTRIBUTION,
  COVER_PAINTS,
} from './clouds/clouds-layer';
import { CloudsLegend } from './clouds/clouds-legend';
import { RouteLayer, routeBounds, routeEndFeatures, routeLegFeatures } from './route/route';
import {
  ROUTE_CASING_PAINT,
  ROUTE_DASHED_FILTER,
  ROUTE_DASHED_LAYOUT,
  ROUTE_DASHED_PAINT,
  ROUTE_END_LABEL_LAYOUT,
  ROUTE_END_LABEL_PAINT,
  ROUTE_END_PAINT,
  ROUTE_LINE_LAYOUT,
  ROUTE_LINE_PAINT,
  ROUTE_SOLID_FILTER,
  TRAIL_PAINT,
  HIKE_FILTER,
  HIKE_GLOW_PAINT,
  HIKE_LABEL_LAYOUT,
  HIKE_LABEL_PAINT,
} from './route/route-layer';
import { RouteLegend } from './route/route-legend';

/** The launch sites' layers: a wind arrow clicked through a launch is left alone. */
const LAUNCH_LAYERS = ['launch-sites', 'launch-site-wind'];
/** Below this zoom a selected launch's landings sit too close to it: the map zooms in. */
const LANDING_ZOOM = 10;
/** The selected launch's landings: a click on one keeps the launch selected. */
const LANDING_LAYERS = ['landings', 'landing-labels'];

/**
 * The wind arrows cover much of the map, so with the airspace on, only a click this close to an
 * arrow's centre (in pixels) opens the arrow's popup; anywhere else opens the airspace popup.
 */
const ARROW_CLICK_PX = 10;
const ARROW_LAYERS = ['wind-arrows', 'wind-arrows-detail'];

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
    AirspaceLegend,
    CloudsLegend,
    RouteLegend,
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
  protected readonly landingPaint = LANDING_PAINT;
  protected readonly landingHaloPaint = LANDING_HALO_PAINT;
  protected readonly landingLinkLayout = LANDING_LINK_LAYOUT;
  protected readonly landingLinkPaint = LANDING_LINK_PAINT;
  protected readonly landingLinkCasingPaint = LANDING_LINK_CASING_PAINT;
  protected readonly landingLabelLayout = LANDING_LABEL_LAYOUT;
  protected readonly landingLabelPaint = LANDING_LABEL_PAINT;
  protected readonly landingNameLayout = LANDING_NAME_LAYOUT;
  protected readonly landingNamePaint = LANDING_NAME_PAINT;

  private readonly wind = inject(WindData);
  private readonly detail = inject(WindDetail);
  private readonly time = inject(ForecastTime);
  private readonly launchSites = inject(LaunchSites);
  protected readonly airspace = inject(AirspaceLayer);

  protected readonly airspaceAttribution = AIRSPACE_ATTRIBUTION;
  protected readonly airspaceFillPaint = AIRSPACE_FILL_PAINT;
  protected readonly airspaceLinePaint = AIRSPACE_LINE_PAINT;
  protected readonly airspaceDashedPaint = AIRSPACE_DASHED_PAINT;
  protected readonly airspaceSolidFilter = AIRSPACE_SOLID_FILTER;
  protected readonly airspaceDashedFilter = AIRSPACE_DASHED_FILTER;
  protected readonly airspaceLabelLayout = AIRSPACE_LABEL_LAYOUT;
  protected readonly airspaceLabelPaint = AIRSPACE_LABEL_PAINT;
  protected readonly airspaceLabelFilter = AIRSPACE_LABEL_FILTER;

  protected readonly clouds = inject(CloudLayer);
  protected readonly cloudAttribution = CLOUD_ATTRIBUTION;
  protected readonly coverPaints = COVER_PAINTS;
  protected readonly basePaint = BASE_PAINT;
  protected readonly baseLabelLayout = BASE_LABEL_LAYOUT;
  protected readonly baseLabelPaint = BASE_LABEL_PAINT;
  /** The cloud day's hour that matches the time bar's (looked up by time, not by index). */
  private readonly cloudHour = computed(() =>
    cloudHourIndex(this.clouds.day(), this.wind.hour()?.time),
  );
  protected readonly cloudData = computed(() => cloudFrame(this.clouds.day(), this.cloudHour()));
  protected readonly cloudLabelData = computed(() => cloudLabels(this.cloudData()));
  /** Under the airspace when it is on, else under the arrows. */
  protected readonly cloudsBefore = computed(() =>
    this.airspace.visible() ? 'airspace-fill' : 'wind-arrows',
  );

  private readonly routes = inject(RouteLayer);
  protected readonly trailPaint = TRAIL_PAINT;
  protected readonly hikeFilter = HIKE_FILTER;
  protected readonly hikeGlowPaint = HIKE_GLOW_PAINT;
  protected readonly hikeLabelLayout = HIKE_LABEL_LAYOUT;
  protected readonly hikeLabelPaint = HIKE_LABEL_PAINT;
  /** The official trails along the hike and around an asked-for point, never all of them. */
  protected readonly trailData = computed(() => this.routes.shownTrails());
  protected readonly routeLineLayout = ROUTE_LINE_LAYOUT;
  protected readonly routeCasingPaint = ROUTE_CASING_PAINT;
  protected readonly routeLinePaint = ROUTE_LINE_PAINT;
  protected readonly routeDashedLayout = ROUTE_DASHED_LAYOUT;
  protected readonly routeDashedPaint = ROUTE_DASHED_PAINT;
  protected readonly routeSolidFilter = ROUTE_SOLID_FILTER;
  protected readonly routeDashedFilter = ROUTE_DASHED_FILTER;
  protected readonly routeEndPaint = ROUTE_END_PAINT;
  protected readonly routeEndLabelLayout = ROUTE_END_LABEL_LAYOUT;
  protected readonly routeEndLabelPaint = ROUTE_END_LABEL_PAINT;

  /**
   * The agent's route as a list of none or one, tracked by its id: a new route re-creates its
   * sources and layers, as ngx drops a source's layers when its attribution changes.
   */
  protected readonly shownRoute = computed(() => {
    const route = this.routes.shown();
    return route
      ? [
          {
            id: route.route_id,
            legs: routeLegFeatures(route),
            ends: routeEndFeatures(route),
            source: route.source,
          },
        ]
      : [];
  });

  /** DABS areas follow the time bar's hour: solid red while active, dashed at other hours. */
  protected readonly airspaceData = computed(() =>
    airspaceFrame(this.airspace.day(), this.wind.hour()?.time),
  );
  /** The clicked spot and the airspaces there (ids into the day); another day closes it. */
  protected readonly airspaceSelection = linkedSignal<
    unknown,
    { lngLat: [number, number]; ids: number[] } | null
  >({
    source: this.airspace.day,
    computation: () => null,
  });
  protected readonly airspacePopup = computed(() => {
    const selection = this.airspaceSelection();
    if (!selection) {
      return null;
    }
    const rows = airspaceRows(this.airspace.day(), selection.ids, this.wind.hour()?.time);
    return rows.length ? { lngLat: selection.lngLat, rows } : null;
  });

  /** Coloured by the time bar's hour, like the arrows: green only when that hour fits. */
  protected readonly launchSiteData = computed(() => {
    const result = this.launchSites.shown();
    return launchSiteFeatures(result, launchHourIndex(result, this.wind.hour()?.time));
  });
  protected readonly launchSiteIcons = computed(() => launchIcons(this.launchSites.shown()));
  /** Each launch's forecast arrow for the time bar's hour, when the result has that hour. */
  protected readonly launchWindData = computed(() =>
    launchWindFrame(this.launchSites.shown(), this.wind.hour()?.time),
  );
  /** The selected launch (clicked on the map or in the trip panel); a new result closes its popup. */
  protected readonly selectedSite = this.launchSites.selected;
  /** The landings on the selected launch's poster, drawn only while it is selected. */
  private readonly landingSite = computed(() => {
    const index = this.selectedSite();
    return index === null ? undefined : this.launchSites.shown()?.sites[index];
  });
  protected readonly landingData = computed(() => landingFeatures(this.landingSite()));
  protected readonly landingLinkData = computed(() => landingLinks(this.landingSite()));
  /**
   * Set by the popup's close button: it hides the popup only, so the launch stays selected (trip
   * panel) and its landings stay on the map. Selecting a launch opens the popup again.
   */
  protected readonly sitePopupClosed = linkedSignal({
    source: this.selectedSite,
    computation: () => false,
  });
  protected readonly sitePopup = computed(() => {
    const index = this.selectedSite();
    if (this.sitePopupClosed()) {
      return null;
    }
    const site = index === null ? undefined : this.launchSites.shown()?.sites[index];
    if (!site) {
      return null;
    }
    const details = [site.altitude_m ? `${site.altitude_m} m` : null, site.difficulty].filter(
      Boolean,
    );
    const time = this.wind.hour()?.time;
    const hour = launchHour(site, launchHourIndex(this.launchSites.shown(), time));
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
      airspace: site.airspace
        ? { ceiling: ceilingText(site.airspace), warnings: site.airspace.warnings }
        : null,
      daylight: site.daylight,
      landings: landingLines(site),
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

  /** Set by onMapClick when the airspace popup takes the click, so the arrow below it doesn't. */
  private airspaceTookClick = false;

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
      // Only base arrows share the cloud grid; only while the cloud layer is on.
      clouds:
        selection.source === 'base' && this.clouds.day()
          ? cloudsAtPoint(this.clouds.day(), selection.index, this.cloudHour())
          : null,
    };
  });

  constructor() {
    // The agent's show_airspace_on_map: zoom to its point, and show its day if the map has it.
    effect(() => {
      const focus = this.airspace.focus();
      if (!focus || !this.mapLoaded()) {
        return;
      }
      this.map?.flyTo({ center: [focus.longitude, focus.latitude], zoom: 10 });
      this.airspace.focus.set(null);
    });
    effect(() => {
      const date = this.airspace.requestedDate();
      if (date && this.wind.days().includes(date)) {
        this.time.date.set(date);
        this.airspace.requestedDate.set(null);
      }
    });
    // A selected launch: bring it and its landings into view if one is off screen, or zoom in
    // enough that the landings no longer sit on the launch.
    effect(() => {
      const index = this.launchSites.selected();
      const site = index === null ? undefined : untracked(this.launchSites.result)?.sites[index];
      if (!site || !this.mapLoaded() || !this.map) {
        return;
      }
      const points = launchWithLandings(site);
      const view = this.map.getBounds();
      if (points.length === 1) {
        if (!view.contains(points[0])) {
          this.map.easeTo({ center: points[0] });
        }
        return;
      }
      if (points.some((point) => !view.contains(point)) || this.map.getZoom() < LANDING_ZOOM) {
        const lngs = points.map(([lng]) => lng);
        const lats = points.map(([, lat]) => lat);
        this.map.fitBounds(
          [
            [Math.min(...lngs), Math.min(...lats)],
            [Math.max(...lngs), Math.max(...lats)],
          ],
          { padding: this.paddingBesideLegend(96), maxZoom: 13 },
        );
      }
    });
    // A new result: frame its launches, and show the wind of its day if the map has that day, at
    // the hour its flyable window starts.
    effect(() => {
      const result = this.launchSites.result();
      const bounds = launchSiteBounds(result);
      if (!result || !bounds || !this.mapLoaded()) {
        return;
      }
      this.map?.fitBounds(bounds, { padding: 64, maxZoom: 11 });
      if (untracked(this.wind.days).includes(result.date)) {
        this.time.date.set(result.date);
        this.time.requestedTime.set(firstFitTime(result));
      }
    });
    // A new route, or one shown again: frame it, start and launch included.
    effect(() => {
      const bounds = routeBounds(this.routes.shown());
      if (!bounds || !this.mapLoaded()) {
        return;
      }
      this.map?.fitBounds(bounds, { padding: 64, maxZoom: 13 });
    });
  }

  protected onMapLoad(map: Map): void {
    this.map = map;
    keepNorthUp(map);
    this.firstSymbolLayerId.set(map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id);
    this.mapLoaded.set(true);
    this.reportView();
  }

  /**
   * `padding` on every side, and on the left also the legend cards' width, so nothing framed
   * lands under them; at most half the map's width, or MapLibre refuses the fit.
   */
  private paddingBesideLegend(padding: number): PaddingOptions {
    const map = this.map;
    const legend = map?.getContainer().querySelector('.maplibregl-ctrl-top-left');
    const width = map?.getContainer().clientWidth ?? 0;
    const left = (legend?.getBoundingClientRect().width ?? 0) + padding / 2;
    return {
      top: padding,
      bottom: padding,
      right: padding,
      left: Math.min(Math.max(left, padding), width / 2),
    };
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

  /**
   * The map's own click handler, which runs before the layers' handlers: unless the click hit a
   * landing, it clears the selections, then opens the airspace popup when it hit no arrow or launch.
   */
  protected onMapClick(event: MapMouseEvent): void {
    const landings = LANDING_LAYERS.filter((id) => this.map?.getLayer(id));
    if (
      landings.length &&
      this.map?.queryRenderedFeatures(event.point, { layers: landings }).length
    ) {
      return; // a landing belongs to the selected launch: keep its popup open
    }
    this.selected.set(null);
    this.selectedSite.set(null);
    this.airspaceSelection.set(null);
    this.airspaceTookClick = false;
    const map = this.map;
    if (!map || !this.airspace.visible() || !map.getLayer(AIRSPACE_CLICK_LAYERS[0])) {
      return;
    }
    const hits = (layers: string[]) => {
      const present = layers.filter((id) => map.getLayer(id));
      return present.length ? map.queryRenderedFeatures(event.point, { layers: present }) : [];
    };
    if (hits(LAUNCH_LAYERS).length) {
      return;
    }
    const nearArrow = hits(ARROW_LAYERS).some((arrow) => {
      if (arrow.geometry.type !== 'Point') {
        return false;
      }
      const centre = map.project(arrow.geometry.coordinates as [number, number]);
      return Math.hypot(centre.x - event.point.x, centre.y - event.point.y) <= ARROW_CLICK_PX;
    });
    if (nearArrow) {
      return;
    }
    const ids = map
      .queryRenderedFeatures(event.point, { layers: AIRSPACE_CLICK_LAYERS })
      .map((feature) => feature.id)
      .filter((id): id is number => typeof id === 'number');
    if (ids.length) {
      this.airspaceSelection.set({ lngLat: [event.lngLat.lng, event.lngLat.lat], ids });
      this.airspaceTookClick = true;
    }
  }

  /** Runs after the map's own click handler, which clears the selection first. */
  protected select(
    source: WindSelection['source'],
    features: MapGeoJSONFeature[] | undefined,
    point?: MapMouseEvent['point'],
  ): void {
    if (this.airspaceTookClick) {
      return;
    }
    // A launch or landing drawn over the arrow takes the click.
    const layers = [...LAUNCH_LAYERS, ...LANDING_LAYERS].filter((id) => this.map?.getLayer(id));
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
