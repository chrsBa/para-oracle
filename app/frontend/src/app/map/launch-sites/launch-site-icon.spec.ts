import { launchIconId, wedgeOutline } from './launch-site-icon';

// "+ 0" turns -0 into 0, which toEqual tells apart.
const round = (points: [number, number][]) =>
  points.map(([x, y]) => [Math.round(x) + 0, Math.round(y) + 0]);

describe('launch site icons', () => {
  it('points a wedge to where the wind comes from, clockwise', () => {
    // East (67.5-112.5°): from the centre, round the arc through east (x > 0, y = 0).
    const east = wedgeOutline([67.5, 112.5], 10);
    expect(east[0]).toEqual([0, 0]);
    expect(round([east[1], east.at(-1)!])).toEqual([
      [9, -4],
      [9, 4],
    ]);
    expect(east.slice(1).every(([x]) => x > 0)).toBe(true);
  });

  it('wraps through north', () => {
    const north = wedgeOutline([292.5, 22.5], 10);
    expect(north.slice(1).every(([, y]) => y < 0)).toBe(true);
    // 90° in 5° steps: 18 steps, 19 arc points, plus the centre.
    expect(north).toHaveLength(20);
  });

  it('draws every direction as a full circle without a centre point', () => {
    const all = wedgeOutline([0, 360], 10);
    expect(all).toHaveLength(72);
    expect(round([all[0], all[18], all[36], all[54]])).toEqual([
      [0, -10],
      [10, 0],
      [0, 10],
      [-10, 0],
    ]);
  });

  it('shares an image between launches with the same sectors and status', () => {
    expect(launchIconId([[202.5, 292.5]], 'fits')).toBe('launch-fits-202.5-292.5');
    expect(launchIconId([[202.5, 292.5]], 'no_fit')).not.toBe(
      launchIconId([[202.5, 292.5]], 'fits'),
    );
    expect(
      launchIconId(
        [
          [22.5, 67.5],
          [157.5, 202.5],
        ],
        'fits',
      ),
    ).toBe('launch-fits-22.5-67.5_157.5-202.5');
    expect(launchIconId(undefined, 'fits')).toBe('launch-fits-none');
    // Hike & fly launches get their own images (a summit triangle instead of the dot).
    expect(launchIconId([[202.5, 292.5]], 'fits', 'hike_and_fly')).toBe('hike-fits-202.5-292.5');
    expect(launchIconId([[202.5, 292.5]], 'fits', 'launch_site')).toBe('launch-fits-202.5-292.5');
  });
});
