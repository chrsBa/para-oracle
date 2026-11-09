import type {
  CircleLayerSpecification,
  ExpressionSpecification,
  LineLayerSpecification,
  SymbolLayerSpecification,
} from 'maplibre-gl';
import { ALPINE_TRAIL_COLOUR, HIKE_GLOW_COLOUR, LEG_COLOURS, TRAIL_COLOUR } from './route';

/** Each leg in its mode's colour. */
const LEG_COLOUR = [
  'match',
  ['get', 'mode'],
  ...Object.entries(LEG_COLOURS).flat(),
  LEG_COLOURS.gap,
] as unknown as ExpressionSpecification; // a spread `match` is beyond the tuple type

/**
 * A short walk (to a stop, between stations) is thinner than the legs that carry the trip; the
 * proposed hike is the widest, so it stands out from the official trails around it.
 */
const LEG_WIDTH: ExpressionSpecification = [
  'match',
  ['get', 'mode'],
  ['walk', 'gap'],
  3,
  'foot',
  6,
  4.5,
];

/** Only the proposed hike. */
export const HIKE_FILTER: LineLayerSpecification['filter'] = ['==', ['get', 'mode'], 'foot'];

/** A soft glow under the proposed hike, wider when zoomed in. */
export const HIKE_GLOW_PAINT: LineLayerSpecification['paint'] = {
  'line-color': HIKE_GLOW_COLOUR,
  'line-width': ['interpolate', ['linear'], ['zoom'], 9, 10, 15, 22],
  'line-blur': 6,
  'line-opacity': 0.55,
};

/** The hike's label ("Hike 3.2 km, +850 m / -40 m, about 2 h 30 min") along the path. */
export const HIKE_LABEL_LAYOUT: SymbolLayerSpecification['layout'] = {
  'symbol-placement': 'line',
  'symbol-spacing': 400,
  'text-field': ['get', 'label'],
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': 12,
  'text-offset': [0, -1.1],
  'text-keep-upright': true,
  'text-optional': true,
};

export const HIKE_LABEL_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': LEG_COLOURS.foot,
  'text-halo-color': '#ffffff',
  'text-halo-width': 2,
};

export const ROUTE_LINE_LAYOUT: LineLayerSpecification['layout'] = {
  'line-join': 'round',
  'line-cap': 'round',
};

/** A white edge under the legs, so the route stands out on the wind arrows and the airspace. */
export const ROUTE_CASING_PAINT: LineLayerSpecification['paint'] = {
  'line-color': '#ffffff',
  'line-width': ['+', LEG_WIDTH, 3],
  'line-opacity': 0.85,
};

export const ROUTE_LINE_PAINT: LineLayerSpecification['paint'] = {
  'line-color': LEG_COLOUR,
  'line-width': LEG_WIDTH,
};

/** line-dasharray can't be data-driven, hence a second line layer. */
export const ROUTE_DASHED_PAINT: LineLayerSpecification['paint'] = {
  ...ROUTE_LINE_PAINT,
  'line-dasharray': [1.5, 1.5],
};

export const ROUTE_SOLID_FILTER: LineLayerSpecification['filter'] = ['!=', ['get', 'dashed'], true];
export const ROUTE_DASHED_FILTER: LineLayerSpecification['filter'] = [
  '==',
  ['get', 'dashed'],
  true,
];

/** Butt caps for the dashes: round caps would join them into a solid line. */
export const ROUTE_DASHED_LAYOUT: LineLayerSpecification['layout'] = {
  'line-join': 'round',
  'line-cap': 'butt',
};

export const ROUTE_START_COLOUR = '#ffffff';
export const ROUTE_LAUNCH_COLOUR = '#14532d';

/** The start white with a dark ring, the launch filled dark green. */
export const ROUTE_END_PAINT: CircleLayerSpecification['paint'] = {
  'circle-radius': 6,
  'circle-color': ['match', ['get', 'end'], 'launch', ROUTE_LAUNCH_COLOUR, ROUTE_START_COLOUR],
  'circle-stroke-color': ['match', ['get', 'end'], 'launch', '#ffffff', '#263238'],
  'circle-stroke-width': 2,
};

/** The start's and the launch's names, in a font the swisstopo base map serves. */
export const ROUTE_END_LABEL_LAYOUT: SymbolLayerSpecification['layout'] = {
  'text-field': ['get', 'name'],
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': 12,
  'text-anchor': 'bottom',
  'text-offset': [0, -0.9],
  'text-optional': true,
};

export const ROUTE_END_LABEL_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': '#263238',
  'text-halo-color': '#ffffff',
  'text-halo-width': 1.5,
};

/**
 * The official trails: thin, dashed and faint under the route, so the proposed hike stands out;
 * alpine ones (blue-white) in blue.
 */
export const TRAIL_PAINT: LineLayerSpecification['paint'] = {
  'line-color': ['case', ['get', 'alpine'], ALPINE_TRAIL_COLOUR, TRAIL_COLOUR],
  'line-width': 1.5,
  'line-dasharray': [2, 1],
  'line-opacity': 0.6,
};
