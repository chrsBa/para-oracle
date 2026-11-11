/**
 * Launch site icons: wedges that point to the directions the wind may blow from (the poster's
 * sectors), and nothing for the other directions; green for a launch that fits, grey otherwise.
 * A dot marks the launch itself.
 * One image per distinct set of sectors and status; MapLibre takes no SVG icons, hence the canvas.
 */

/** Canvas box per icon, in CSS pixels; drawn at twice the resolution for sharp edges. */
const BOX = 30;
const PIXEL_RATIO = 2;
/** Wedge radius. */
export const ROSE_RADIUS = 12;
/** Arc steps of at most this many degrees: smooth enough at 24 px. */
const ARC_STEP = 5;

/** Image options for `<mgl-image>`. Keep the object constant: ngx re-adds the image when it changes. */
export const LAUNCH_ICON_OPTIONS = { pixelRatio: PIXEL_RATIO, sdf: false };

export type LaunchStatus = 'fits' | 'no_fit';
/** An SHV/FSVL launch site, or a hike & fly route's launch reached on foot. */
export type LaunchKind = 'launch_site' | 'hike_and_fly';

/** The hike & fly marker: a small summit triangle, centred on the launch, y pointing down. */
export const SUMMIT_TRIANGLE: [number, number][] = [
  [0, -4.5],
  [4.5, 3],
  [-4.5, 3],
];
/** Clockwise [from, to] in degrees the wind blows from; [0, 360] is every direction. */
export type Sector = [number, number];

export const LAUNCH_COLOURS: Record<LaunchStatus, { wedge: string; edge: string }> = {
  fits: { wedge: '#1f9d55', edge: '#14532d' },
  no_fit: { wedge: '#8a94a3', edge: '#5b6776' },
};

/** A point `radius` px from the centre towards compass direction `deg` (0 = north), y pointing down. */
function towards(deg: number, radius: number): [number, number] {
  const rad = (deg * Math.PI) / 180;
  return [Math.sin(rad) * radius, -Math.cos(rad) * radius];
}

/**
 * Outline of one sector's wedge, centred on (0, 0) with y pointing down: the centre, then the
 * arc clockwise from `from` to `to`. A full circle has no centre point.
 */
export function wedgeOutline([from, to]: Sector, radius = ROSE_RADIUS): [number, number][] {
  const span = (((to - from) % 360) + 360) % 360 || 360;
  const steps = Math.max(1, Math.ceil(span / ARC_STEP));
  const arc = Array.from({ length: steps + 1 }, (_, i) =>
    towards(from + (span * i) / steps, radius),
  );
  return span >= 360 ? arc.slice(0, -1) : [[0, 0], ...arc];
}

/** The image id for sectors, status and kind; launches with the same ones share it. */
export function launchIconId(
  sectors: Sector[] | undefined,
  status: LaunchStatus,
  kind: LaunchKind = 'launch_site',
): string {
  const key = (sectors ?? []).map(([from, to]) => `${from}-${to}`).join('_') || 'none';
  return `${kind === 'hike_and_fly' ? 'hike' : 'launch'}-${status}-${key}`;
}

/** Draws one icon; undefined without a 2D context (jsdom in tests). */
export function drawLaunchIcon(
  sectors: Sector[] | undefined,
  status: LaunchStatus,
  kind: LaunchKind = 'launch_site',
): ImageData | undefined {
  if (typeof document === 'undefined') {
    return undefined;
  }
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = BOX * PIXEL_RATIO;
  let context: CanvasRenderingContext2D | null = null;
  try {
    context = canvas.getContext('2d');
  } catch {
    return undefined;
  }
  if (!context) {
    return undefined;
  }
  const colours = LAUNCH_COLOURS[status];
  context.scale(PIXEL_RATIO, PIXEL_RATIO);
  context.translate(BOX / 2, BOX / 2);

  context.lineJoin = 'round';
  for (const sector of sectors ?? []) {
    context.beginPath();
    for (const [x, y] of wedgeOutline(sector)) {
      context.lineTo(x, y);
    }
    context.closePath();
    // A white rim keeps the wedge visible on any base map; the fill hides its inner half.
    context.strokeStyle = '#ffffff';
    context.lineWidth = 3;
    context.stroke();
    context.strokeStyle = colours.edge;
    context.lineWidth = 1;
    context.stroke();
    context.fillStyle = colours.wedge;
    context.globalAlpha = 0.85;
    context.fill();
    context.globalAlpha = 1;
  }

  // The launch itself: a dot, or a summit triangle for hike & fly.
  context.beginPath();
  if (kind === 'hike_and_fly') {
    for (const [x, y] of SUMMIT_TRIANGLE) {
      context.lineTo(x, y);
    }
    context.closePath();
  } else {
    context.arc(0, 0, 2.5, 0, 2 * Math.PI);
  }
  context.fillStyle = colours.edge;
  context.strokeStyle = '#ffffff';
  context.lineWidth = 1.5;
  context.stroke();
  context.fill();

  return context.getImageData(0, 0, canvas.width, canvas.height);
}

/** SVG `points` for the legend: the same outline as the map icon. */
export function wedgePoints(sector: Sector, radius = ROSE_RADIUS): string {
  return wedgeOutline(sector, radius)
    .map(([x, y]) => `${x.toFixed(2)},${y.toFixed(2)}`)
    .join(' ');
}
