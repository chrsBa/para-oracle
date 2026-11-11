import type {
  CircleLayerSpecification,
  ExpressionSpecification,
  LineLayerSpecification,
  SymbolLayerSpecification,
} from 'maplibre-gl';
import { WIND_CLASSES } from '../wind/wind-classes';
import { WIND_LAYOUT } from '../wind/wind-layer';

/**
 * The wind rose icons (launch-site-icon.ts): always drawn, so no launch hides another, the ones
 * that fit above the others.
 */
export const LAUNCH_SITE_LAYOUT: SymbolLayerSpecification['layout'] = {
  'icon-image': ['get', 'icon'],
  'icon-allow-overlap': true,
  'icon-ignore-placement': true,
  'symbol-sort-key': ['match', ['get', 'status'], 'fits', 1, 0],
};

/** Names of the launches that fit, from zoom 9, in a font the swisstopo base map serves. */
export const LAUNCH_LABEL_LAYOUT: SymbolLayerSpecification['layout'] = {
  'text-field': ['get', 'name'],
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': 12,
  'text-anchor': 'top',
  'text-offset': [0, 1.3],
  'text-optional': true,
};

export const LAUNCH_LABEL_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': '#14532d',
  'text-halo-color': '#ffffff',
  'text-halo-width': 1.5,
};

export const LAUNCH_LABEL_FILTER: SymbolLayerSpecification['filter'] = [
  '==',
  ['get', 'status'],
  'fits',
];

/**
 * The forecast arrow at a launch: the wind layer's arrow, moved forward by half its length so it
 * starts at the launch and points downwind. Wind that fits then leaves on the side opposite the
 * wedges; tailwind crosses them. MapLibre turns the offset with `icon-rotate`.
 */
export const LAUNCH_WIND_LAYOUT: SymbolLayerSpecification['layout'] = {
  ...WIND_LAYOUT,
  'icon-offset': [
    'match',
    ['get', 'cls'],
    ...WIND_CLASSES.flatMap((windClass) => [windClass.id, ['literal', [0, -windClass.length / 2]]]),
    ['literal', [0, 0]],
  ] as unknown as ExpressionSpecification, // a spread `match` is beyond the tuple type
};

/** The selected launch's landings: violet, apart from the launches' green and grey and the route. */
export const LANDING_COLOUR = '#5b21b6';

/**
 * A soft violet glow under each landing, so it stands out from the wind arrows and launch roses
 * around it at every zoom.
 */
export const LANDING_HALO_PAINT: CircleLayerSpecification['paint'] = {
  'circle-radius': ['interpolate', ['linear'], ['zoom'], 7, 14, 12, 20],
  'circle-color': LANDING_COLOUR,
  'circle-opacity': 0.25,
  'circle-blur': 0.4,
};

export const LANDING_PAINT: CircleLayerSpecification['paint'] = {
  'circle-radius': ['interpolate', ['linear'], ['zoom'], 7, 9, 12, 12],
  'circle-color': LANDING_COLOUR,
  'circle-stroke-color': '#ffffff',
  'circle-stroke-width': 3,
};

/** An "L" in the circle. */
export const LANDING_LABEL_LAYOUT: SymbolLayerSpecification['layout'] = {
  'text-field': 'L',
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': ['interpolate', ['linear'], ['zoom'], 7, 12, 12, 15],
  'text-allow-overlap': true,
  'text-ignore-placement': true,
};

export const LANDING_LABEL_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': '#ffffff',
};

/** The landing's name and distance beside it, always shown: only the selected launch's few are drawn. */
export const LANDING_NAME_LAYOUT: SymbolLayerSpecification['layout'] = {
  'text-field': ['get', 'label'],
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': 13,
  'text-anchor': 'left',
  'text-offset': [1.4, 0],
  'text-allow-overlap': true,
};

export const LANDING_NAME_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': LANDING_COLOUR,
  'text-halo-color': '#ffffff',
  'text-halo-width': 2,
};

/** A dashed line from the selected launch to each landing, on a white casing for contrast. */
export const LANDING_LINK_CASING_PAINT: LineLayerSpecification['paint'] = {
  'line-color': '#ffffff',
  'line-width': 5,
  'line-opacity': 0.9,
};

export const LANDING_LINK_PAINT: LineLayerSpecification['paint'] = {
  'line-color': LANDING_COLOUR,
  'line-width': 2.5,
  'line-dasharray': [2, 1.5],
};

export const LANDING_LINK_LAYOUT: LineLayerSpecification['layout'] = {
  'line-cap': 'round',
};
