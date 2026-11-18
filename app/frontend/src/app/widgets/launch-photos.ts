import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  input,
  signal,
  viewChild,
} from '@angular/core';
import type { SitePhoto } from '../map/launch-sites/launch-sites';

/** At most this many photos on a card; the rest open in the viewer. */
export const MAX_PHOTOS = 3;
/** A tile is never wider or narrower than this (width / height); the photo is cropped to fit. */
const WIDEST = 2.2;
const NARROWEST = 0.6;
/** The tile shape of a photo whose size is unknown. */
const UNKNOWN_ASPECT = 16 / 9;

/**
 * One photo as a tile shows it: a crop of an image (a whole photo, or one panel of a collage)
 * drawn as a CSS background. `aspect` is the tile's width / height; `size` and `position` place
 * the image so that only the panel shows, centred.
 */
export interface PhotoView {
  key: string;
  photo: SitePhoto;
  aspect: number;
  size: string;
  position: string;
  /** The panel's own aspect, for the viewer, which shows it uncropped. */
  fullAspect: number;
  fullPosition: string;
}

function pct(value: number): string {
  return `${Math.round(value * 10000) / 100}%`;
}

/** The photos of a list: each collage panel as its own photo; plain photos as they are. */
export function photoViews(photos: readonly SitePhoto[]): PhotoView[] {
  return photos.flatMap((photo) => {
    const whole = photo.aspect && photo.aspect > 0 ? photo.aspect : null;
    const panels = whole && photo.panels?.length ? photo.panels : null;
    if (!whole || !panels) {
      const aspect = whole ? Math.min(Math.max(whole, NARROWEST), WIDEST) : UNKNOWN_ASPECT;
      return [
        {
          key: photo.url,
          photo,
          aspect,
          size: 'cover',
          position: 'center',
          fullAspect: whole ?? UNKNOWN_ASPECT,
          fullPosition: 'center',
        },
      ];
    }
    return panels
      .filter(([left, right]) => right > left && left >= 0 && right <= 1)
      .map(([left, right], i) => {
        const width = right - left; // of the image
        const own = width * whole; // the panel's width / height
        const aspect = Math.min(Math.max(own, NARROWEST), WIDEST);
        // Background position p puts the image's point p at the tile's point p: for an image
        // `w` tile widths wide, its left edge sits at p * (1 - w) tile widths.
        const at = (imageWidth: number, panelOffset: number) =>
          imageWidth === 1 ? 'center' : `${pct(panelOffset / (imageWidth - 1))} 50%`;
        const full = 1 / width; // the image in tile widths when the panel fills the tile exactly
        const fullPosition = at(full, left * full);
        if (aspect <= own) {
          // Scaled to the tile's height; a too-wide panel is cropped at both sides.
          const imageWidth = whole / aspect;
          const offset = left * imageWidth + (width * imageWidth - 1) / 2;
          return {
            key: `${photo.url}#${i}`,
            photo,
            aspect,
            size: 'auto 100%',
            position: at(imageWidth, offset),
            fullAspect: own,
            fullPosition,
          };
        }
        // A too-narrow panel: scaled to the tile's width and cropped at the top and bottom.
        return {
          key: `${photo.url}#${i}`,
          photo,
          aspect,
          size: `${pct(full)} auto`,
          position: fullPosition,
          fullAspect: own,
          fullPosition,
        };
      });
  });
}

/** The photos worth showing: https only, without those that failed to load. */
export function shownPhotos(photos: readonly SitePhoto[] | undefined, failed: ReadonlySet<string>): SitePhoto[] {
  return (photos ?? []).filter((photo) => photo.url.startsWith('https://') && !failed.has(photo.url));
}

/** "📷 @pilot · hikeandfly.com": who took it and where it is from. */
export function photoCredit(photo: SitePhoto): string {
  return [photo.credit ? `📷 ${photo.credit}` : null, photo.source].filter(Boolean).join(' · ');
}

/**
 * A launch's photos on its card: up to three tiles in one row, with "+N" for the rest, credited.
 * A collage (hikeandfly.com puts several photos in one image) is shown photo by photo. A click
 * opens the photo large in a dialog (the browser's top layer, so no card or map clips it), with
 * the others a step away and a link to the source page. A photo that fails to load drops out.
 */
@Component({
  selector: 'app-launch-photos',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <!-- Probes: one per image, so a broken image drops out (backgrounds report no errors). -->
    @for (photo of photosShown(); track photo.url) {
      <img class="probe" [src]="photo.thumb ?? photo.url" alt="" referrerpolicy="no-referrer" (error)="drop(photo.url)" />
    }
    @if (tiles().length) {
      <div class="strip">
        @for (view of tiles(); track view.key; let i = $index) {
          <button
            type="button"
            class="tile"
            [style.flex-grow]="view.aspect"
            [style.aspect-ratio]="view.aspect"
            [style.background-image]="'url(&quot;' + (view.photo.thumb ?? view.photo.url) + '&quot;)'"
            [style.background-size]="view.size"
            [style.background-position]="view.position"
            (click)="openAt(i)"
            [attr.aria-label]="'Photo ' + (i + 1) + ' of ' + views().length + ' of ' + name() + ': show it large'"
          >
            @if (i === tiles().length - 1 && hidden() > 0) {
              <span class="more">+{{ hidden() }}</span>
            }
          </button>
        }
        <span class="credit">{{ credit() }}</span>
      </div>
    }

    <dialog #viewer class="viewer" (click)="onDialogClick($event)" (close)="current.set(null)" [attr.aria-label]="'Photos of ' + name()">
      @if (current(); as view) {
        <figure>
          <div
            class="large"
            role="img"
            [attr.aria-label]="'Photo of ' + name()"
            [style.aspect-ratio]="view.fullAspect"
            [style.width]="'min(92vw, 1100px, calc((90vh - 2.75rem) * ' + view.fullAspect + '))'"
            [style.background-image]="'url(&quot;' + (view.photo.large ?? view.photo.url) + '&quot;), url(&quot;' + (view.photo.thumb ?? view.photo.url) + '&quot;)'"
            [style.background-size]="view.fullPosition === 'center' ? 'cover' : 'auto 100%'"
            [style.background-position]="view.fullPosition"
          ></div>
          <figcaption>
            <span>{{ creditOf(view.photo) }}</span>
            @if (view.photo.page) {
              <a [href]="view.photo.page" target="_blank" rel="noopener noreferrer">Source page ↗</a>
            }
            @if (views().length > 1) {
              <span class="nav">
                <button type="button" (click)="step(-1)" aria-label="Previous photo">‹</button>
                {{ index() + 1 }} / {{ views().length }}
                <button type="button" (click)="step(1)" aria-label="Next photo">›</button>
              </span>
            }
          </figcaption>
        </figure>
        <button type="button" class="close" (click)="close()" aria-label="Close">×</button>
      }
    </dialog>
  `,
  styles: `
    :host {
      display: block;
    }
    .probe {
      display: none;
    }
    .strip {
      position: relative;
      display: flex;
      gap: 2px;
      overflow: hidden;
      border-radius: 0.5rem;
      background: var(--po-canvas);
    }
    .tile {
      position: relative;
      flex: 1 1 0;
      min-width: 0;
      padding: 0;
      border: 0;
      background-color: var(--po-border);
      background-repeat: no-repeat;
      cursor: zoom-in;
    }
    .tile:focus-visible {
      outline: 2px solid var(--po-accent);
      outline-offset: -2px;
    }
    .more {
      position: absolute;
      inset: 0;
      display: grid;
      place-items: center;
      font-weight: 600;
      color: #fff;
      background: rgb(0 0 0 / 0.45);
    }
    .credit {
      position: absolute;
      left: 0;
      bottom: 0;
      max-width: 100%;
      padding: 0.75rem 0.5rem 0.25rem;
      overflow: hidden;
      font-size: 0.625rem;
      white-space: nowrap;
      text-overflow: ellipsis;
      color: #fff;
      background: linear-gradient(transparent, rgb(0 0 0 / 0.55));
      pointer-events: none;
    }
    .viewer {
      max-width: 96vw;
      max-height: 96vh;
      padding: 0;
      border: 0;
      border-radius: 0.75rem;
      overflow: hidden;
      background: #111;
    }
    .viewer::backdrop {
      background: rgb(0 0 0 / 0.7);
    }
    figure {
      margin: 0;
    }
    .large {
      background-color: #222;
      background-repeat: no-repeat;
    }
    figcaption {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.25rem 1rem;
      padding: 0.5rem 0.75rem;
      font: 0.75rem/1.4 var(--po-font);
      color: #e5e7eb;
    }
    figcaption a {
      color: #93c5fd;
    }
    .nav {
      margin-left: auto;
    }
    .nav button,
    .close {
      border: 0;
      font: inherit;
      color: #fff;
      background: none;
      cursor: pointer;
    }
    .nav button {
      padding: 0 0.375rem;
      font-size: 1rem;
    }
    .close {
      position: absolute;
      top: 0.25rem;
      right: 0.5rem;
      font-size: 1.5rem;
      line-height: 1;
      text-shadow: 0 1px 3px rgb(0 0 0 / 0.8);
    }
  `,
})
export class LaunchPhotos {
  readonly photos = input<readonly SitePhoto[] | undefined>([]);
  /** The launch's name, for the labels. */
  readonly name = input.required<string>();

  private readonly viewer = viewChild.required<ElementRef<HTMLDialogElement>>('viewer');
  private readonly failed = signal<ReadonlySet<string>>(new Set());
  protected readonly photosShown = computed(() => shownPhotos(this.photos(), this.failed()));
  protected readonly views = computed(() => photoViews(this.photosShown()));
  protected readonly tiles = computed(() => this.views().slice(0, MAX_PHOTOS));
  protected readonly hidden = computed(() => this.views().length - this.tiles().length);
  /** The strip credits its first photo; the viewer credits each one. */
  protected readonly credit = computed(() => {
    const first = this.tiles()[0];
    return first ? photoCredit(first.photo) : '';
  });
  protected readonly index = signal(0);
  protected readonly current = signal<PhotoView | null>(null);
  protected readonly creditOf = photoCredit;

  protected openAt(i: number): void {
    this.index.set(i);
    this.current.set(this.views()[i] ?? null);
    const dialog = this.viewer().nativeElement;
    if (!dialog.open) {
      dialog.showModal();
    }
  }

  protected step(delta: number): void {
    const count = this.views().length;
    this.openAt((this.index() + delta + count) % count);
  }

  protected close(): void {
    this.viewer().nativeElement.close();
  }

  /** A click on the backdrop (the dialog itself, outside the figure) closes it. */
  protected onDialogClick(event: MouseEvent): void {
    if (event.target === this.viewer().nativeElement) {
      this.close();
    }
  }

  protected drop(url: string): void {
    this.failed.update((set) => new Set(set).add(url));
  }
}
