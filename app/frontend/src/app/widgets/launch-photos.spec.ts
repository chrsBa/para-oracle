import { TestBed } from '@angular/core/testing';
import type { SitePhoto } from '../map/launch-sites/launch-sites';
import { LaunchPhotos, MAX_PHOTOS, photoCredit, photoViews, shownPhotos } from './launch-photos';

function photo(n: number, extra: Partial<SitePhoto> = {}): SitePhoto {
  return { url: `https://cdn.example/${n}.jpg`, credit: `@p${n}`, page: 'https://hikeandfly.com/x', source: 'hikeandfly.com', ...extra };
}

/** A hikeandfly.com collage: 10,000 × 2,000 px, four photos side by side. */
const COLLAGE = photo(1, {
  aspect: 5,
  panels: [
    [0, 0.259],
    [0.263, 0.513],
    [0.517, 0.817],
    [0.821, 1],
  ],
  thumb: 'https://cdn.example/1.jpg?width=2000',
});

describe('photoViews', () => {
  it('shows each photo of a collage on its own, cropped to its panel', () => {
    const views = photoViews([COLLAGE]);
    expect(views).toHaveLength(4);
    // The first panel is 0.259 × 5 = 1.295 times as wide as high: scaled to the tile's height, at the left.
    expect(views[0].aspect).toBeCloseTo(1.295);
    expect(views[0].size).toBe('auto 100%');
    expect(views[0].position).toBe('0% 50%');
    // The second starts at 0.263 of the image: the image is 5 / 1.25 = 4 tile widths wide, so
    // its left edge must sit 1.052 tile widths left of the tile: 1.052 / 3 = 35.07 %.
    expect(views[1].position).toBe('35.07% 50%');
    // The last ends at the right edge.
    expect(views[3].position).toBe('100% 50%');
  });

  it('crops a panorama panel to the widest tile, centred', () => {
    const [view] = photoViews([photo(2, { aspect: 5, panels: [[0, 0.6]] })]);
    expect(view.aspect).toBe(2.2);
    expect(view.fullAspect).toBe(3);
    // 5 / 2.2 = 2.273 tile widths; the panel is 1.364 wide, so 0.182 is cut on each side.
    expect(view.position).toBe('14.29% 50%');
  });

  it('shows a plain photo whole, covering its tile', () => {
    expect(photoViews([photo(3)])[0]).toMatchObject({ size: 'cover', position: 'center', aspect: 16 / 9 });
  });
});

describe('launch photos', () => {
  it('keeps https photos that loaded, and credits the photographer and the source', () => {
    const photos = [photo(1), photo(2, { url: 'http://insecure.example/2.jpg' }), photo(3)];
    expect(shownPhotos(photos, new Set(['https://cdn.example/3.jpg']))).toEqual([photos[0]]);
    expect(shownPhotos(undefined, new Set())).toEqual([]);
    expect(photoCredit(photo(1))).toBe('📷 @p1 · hikeandfly.com');
    expect(photoCredit(photo(1, { credit: null }))).toBe('hikeandfly.com');
  });

  it('shows at most three tiles of the smaller copy, with the rest counted on the last', () => {
    const fixture = TestBed.createComponent(LaunchPhotos);
    fixture.componentRef.setInput('name', 'Abgschütz');
    fixture.componentRef.setInput('photos', [COLLAGE, photo(5)]);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const tiles = el.querySelectorAll<HTMLElement>('.tile');
    expect(tiles).toHaveLength(MAX_PHOTOS);
    expect(tiles[0].style.backgroundImage).toContain('width=2000');
    expect(el.querySelector('.more')?.textContent?.trim()).toBe('+2');
    expect(el.querySelector('.credit')?.textContent).toContain('@p1');

    // An image that fails to load drops out with its photos.
    el.querySelector('img.probe')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(el.querySelectorAll('.tile')).toHaveLength(1);
    expect(el.querySelector('.more')).toBeNull();
  });

  it('shows nothing without photos', () => {
    const fixture = TestBed.createComponent(LaunchPhotos);
    fixture.componentRef.setInput('name', 'Niesen');
    fixture.componentRef.setInput('photos', undefined);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.strip')).toBeNull();
  });
});
