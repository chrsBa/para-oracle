import type { ExpressionSpecification, SymbolLayerSpecification } from 'maplibre-gl';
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
