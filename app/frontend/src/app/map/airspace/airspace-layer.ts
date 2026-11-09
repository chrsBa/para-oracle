import type {
  ExpressionSpecification,
  FillLayerSpecification,
  LineLayerSpecification,
  SymbolLayerSpecification,
} from 'maplibre-gl';
import { DABS_COLOUR, FLOOR_BANDS, MUTED_COLOUR, RADIO_COLOUR, WILDLIFE_COLOUR } from './airspace';

/** The band colour of `floor` (airspaceFrame). */
const FLOOR_COLOUR = [
  'step',
  ['get', 'floor'],
  FLOOR_BANDS[0].colour,
  ...FLOOR_BANDS.slice(1).flatMap((band) => [band.min, band.colour]),
] as unknown as ExpressionSpecification; // a spread `step` is beyond the tuple type

/** Grey for what doesn't limit the height, brown for wildlife, red for DABS, else the band. */
const LINE_COLOUR: ExpressionSpecification = [
  'match',
  ['get', 'cat'],
  ['info', 'inactive'],
  MUTED_COLOUR,
  'wildlife',
  WILDLIFE_COLOUR,
  'radio',
  RADIO_COLOUR,
  ['dabs_now', 'dabs_later'],
  DABS_COLOUR,
  FLOOR_COLOUR,
];

/**
 * Every airspace gets a fill, so a click anywhere inside finds it, but only those that limit the
 * height are tinted; the lowest floors come last in the data and so are drawn on top.
 */
export const AIRSPACE_FILL_PAINT: FillLayerSpecification['paint'] = {
  'fill-color': [
    'match',
    ['get', 'cat'],
    'wildlife',
    WILDLIFE_COLOUR,
    'dabs_now',
    DABS_COLOUR,
    FLOOR_COLOUR,
  ],
  'fill-opacity': [
    'match',
    ['get', 'cat'],
    'always',
    0.16,
    'dabs_now',
    0.22,
    ['conditional', 'dabs_later'],
    0.05,
    'wildlife',
    0.1,
    0,
  ],
};

/** Solid outlines: always active, active per DABS at this hour, airfields and other information. */
export const AIRSPACE_SOLID_FILTER: FillLayerSpecification['filter'] = [
  'match',
  ['get', 'cat'],
  ['always', 'dabs_now', 'info'],
  true,
  false,
];

/** Dashed outlines: active only at times, or (grey) a DABS area that isn't active today. */
export const AIRSPACE_DASHED_FILTER: FillLayerSpecification['filter'] = [
  'match',
  ['get', 'cat'],
  ['conditional', 'dabs_later', 'radio', 'inactive', 'wildlife'],
  true,
  false,
];

export const AIRSPACE_LINE_PAINT: LineLayerSpecification['paint'] = {
  'line-color': LINE_COLOUR,
  'line-width': [
    'match',
    ['get', 'cat'],
    'dabs_now',
    2.5,
    'always',
    1.5,
    ['conditional', 'dabs_later', 'radio', 'wildlife'],
    1.25,
    0.75,
  ],
  'line-opacity': ['match', ['get', 'cat'], ['info', 'inactive'], 0.6, 0.9],
};

/** line-dasharray can't be data-driven, hence a second line layer. */
export const AIRSPACE_DASHED_PAINT: LineLayerSpecification['paint'] = {
  ...AIRSPACE_LINE_PAINT,
  'line-dasharray': [3, 2],
};

/** The floor of each limiting airspace, from zoom 9, in a font the swisstopo base map serves. */
export const AIRSPACE_LABEL_LAYOUT: SymbolLayerSpecification['layout'] = {
  'text-field': ['get', 'label'],
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': 11,
  'symbol-placement': 'point',
  'text-optional': true,
};

export const AIRSPACE_LABEL_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': LINE_COLOUR,
  'text-halo-color': '#ffffff',
  'text-halo-width': 1.5,
};

export const AIRSPACE_LABEL_FILTER: SymbolLayerSpecification['filter'] = ['has', 'label'];

/** The layers a click is looked up in. */
export const AIRSPACE_CLICK_LAYERS = ['airspace-fill'];

export const AIRSPACE_ATTRIBUTION = '© SHV-FSVL airspace data · DABS: skybriefing.com';
