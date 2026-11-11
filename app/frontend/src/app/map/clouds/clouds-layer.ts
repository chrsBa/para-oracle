import type {
  ExpressionSpecification,
  FillLayerSpecification,
  SymbolLayerSpecification,
} from 'maplibre-gl';
import { WIND_ATTRIBUTION } from '../wind/wind-layer';
import { BASE_BANDS, COVER_LAYERS, GROUND_COLOUR } from './clouds';

/** One fill per cover layer, stacked high → low; opacity grows with the layer's cover. */
export const COVER_PAINTS: { id: string; paint: FillLayerSpecification['paint'] }[] =
  COVER_LAYERS.map((layer) => ({
    id: `clouds-${layer.key}`,
    paint: {
      'fill-color': layer.colour,
      'fill-opacity': ['*', ['/', ['get', layer.key], 100], layer.opacity],
      'fill-antialias': false,
    },
  }));

const BASE_COLOUR = [
  'step',
  ['get', 'base'],
  BASE_BANDS[0].colour,
  ...BASE_BANDS.slice(1).flatMap((band) => [band.min, band.colour]),
] as unknown as ExpressionSpecification; // a spread `step` is beyond the tuple type

/** The cloud base in bands; terrain in cloud dark grey; no base (clear or broken) left clear. */
export const BASE_PAINT: FillLayerSpecification['paint'] = {
  'fill-color': ['case', ['get', 'ground'], GROUND_COLOUR, BASE_COLOUR],
  'fill-opacity': ['case', ['<', ['get', 'base'], 0], 0, ['get', 'ground'], 0.5, 0.32],
  'fill-antialias': false,
};

/** The base in metres from zoom 9, in a font the swisstopo base map serves. */
export const BASE_LABEL_LAYOUT: SymbolLayerSpecification['layout'] = {
  'text-field': ['get', 'label'],
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': 11,
  'text-allow-overlap': false,
  'text-optional': true,
};

export const BASE_LABEL_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': ['case', ['get', 'ground'], GROUND_COLOUR, '#263238'],
  'text-halo-color': '#ffffff',
  'text-halo-width': 1.5,
};

/** The wind's own credit: the same request, so MapLibre shows it once. */
export const CLOUD_ATTRIBUTION = WIND_ATTRIBUTION;
