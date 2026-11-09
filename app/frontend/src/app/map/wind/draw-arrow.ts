import type { WindClass } from './wind-classes';

/** Canvas box per arrow, in CSS pixels; drawn at twice the resolution for sharp arrows. */
const BOX = 40;
const PIXEL_RATIO = 2;
const SHAFT_WIDTH = 2.5;
const HEAD_WIDTH = 9;
const HEAD_LENGTH = 8;
const EDGE = 'rgba(31, 41, 55, 0.9)';

/** Image options for `<mgl-image>`. Keep the object constant: ngx re-adds the image when it changes. */
export const ARROW_IMAGE_OPTIONS = { pixelRatio: PIXEL_RATIO, sdf: false };

/**
 * Outline of a north-pointing arrow of `length` px, centred on (0, 0) with y pointing down.
 * Shared by the map icons and the legend's SVG arrows, so both look the same.
 */
export function arrowOutline(length: number): [number, number][] {
  const tip = -length / 2;
  const tail = length / 2;
  const neck = tip + HEAD_LENGTH;
  const shaft = SHAFT_WIDTH / 2;
  const head = HEAD_WIDTH / 2;
  return [
    [0, tip],
    [head, neck],
    [shaft, neck],
    [shaft, tail],
    [-shaft, tail],
    [-shaft, neck],
    [-head, neck],
  ];
}

/**
 * Draws one class's arrow for the map. A white outer rim and a thin dark edge keep the light
 * fills (yellow above all) visible on lakes and shaded slopes. MapLibre takes no SVG icons,
 * hence the canvas.
 * Returns undefined without a 2D context (jsdom in tests).
 */
export function drawArrow(windClass: WindClass): ImageData | undefined {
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

  context.scale(PIXEL_RATIO, PIXEL_RATIO);
  context.translate(BOX / 2, BOX / 2);
  context.beginPath();
  for (const [x, y] of arrowOutline(windClass.length)) {
    context.lineTo(x, y);
  }
  context.closePath();
  context.lineJoin = 'round';

  // Strokes straddle the outline; the fill on top hides their inner halves.
  context.strokeStyle = '#ffffff';
  context.lineWidth = 4.5;
  context.stroke();
  context.strokeStyle = EDGE;
  context.lineWidth = 2;
  context.stroke();
  context.fillStyle = windClass.fill;
  context.fill();

  return context.getImageData(0, 0, canvas.width, canvas.height);
}
