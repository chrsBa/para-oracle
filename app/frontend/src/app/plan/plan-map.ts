import type { FeatureCollection, Point } from 'geojson';
import type { CircleLayerSpecification, SymbolLayerSpecification } from 'maplibre-gl';
import type { Plan } from './plan-store';

/** The plan's launch as one map point, so it stays visible whatever search the map shows. */
export function planLaunchFeatures(plan: Plan): FeatureCollection<Point, { label: string }> {
  const site = plan.launch?.site;
  return {
    type: 'FeatureCollection',
    features: site
      ? [
          {
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [site.longitude, site.latitude] },
            properties: { label: `Your plan: ${site.name}` },
          },
        ]
      : [],
  };
}

/** A ring in the accent colour around the launch's own icon. */
export const PLAN_LAUNCH_PAINT: CircleLayerSpecification['paint'] = {
  'circle-radius': 17,
  'circle-color': 'rgba(29, 95, 209, 0.08)',
  'circle-stroke-color': '#1d5fd1',
  'circle-stroke-width': 3,
};

export const PLAN_LAUNCH_LABEL_LAYOUT: SymbolLayerSpecification['layout'] = {
  'text-field': ['get', 'label'],
  'text-font': ['Frutiger Neue Condensed Bold'],
  'text-size': 12,
  'text-anchor': 'bottom',
  'text-offset': [0, -1.9],
  'text-allow-overlap': true,
};

export const PLAN_LAUNCH_LABEL_PAINT: SymbolLayerSpecification['paint'] = {
  'text-color': '#1d5fd1',
  'text-halo-color': '#ffffff',
  'text-halo-width': 1.5,
};
