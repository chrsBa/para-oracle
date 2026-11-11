/**
 * The workspace's three side-by-side panes: which are collapsed and how wide the fixed ones are.
 * The rightmost open pane takes the remaining width; the open panes left of it keep a set width.
 */

export type PaneId = 'chat' | 'trip' | 'map';

/** Left to right. */
export const PANES: readonly PaneId[] = ['chat', 'trip', 'map'];

export const PANE_LABELS: Record<PaneId, string> = { chat: 'Chat', trip: 'Trip', map: 'Map' };

/** Narrowest a pane may be dragged (px). */
export const MIN_WIDTH: Record<PaneId, number> = { chat: 280, trip: 220, map: 280 };

export interface PaneLayout {
  /** Set width (px) of each pane, used while it is open and not the rightmost open one. */
  widths: Record<PaneId, number>;
  collapsed: PaneId[];
}

/** Below this viewport width the trip pane starts collapsed, so chat and map keep their room. */
const THREE_PANES_FROM = 1100;

const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);

export function defaultLayout(viewportWidth: number): PaneLayout {
  return {
    widths: {
      chat: Math.round(clamp(viewportWidth * 0.3, 320, 480)),
      trip: Math.round(clamp(viewportWidth * 0.2, 260, 320)),
      map: Math.round(clamp(viewportWidth * 0.4, 320, 800)),
    },
    collapsed: viewportWidth < THREE_PANES_FROM ? ['trip'] : [],
  };
}

/** The rightmost open pane, which fills the remaining width. */
export function fillerPane(collapsed: readonly PaneId[]): PaneId | undefined {
  return PANES.filter((id) => !collapsed.includes(id)).at(-1);
}

/** At least one pane always stays open. */
export function canCollapse(collapsed: readonly PaneId[], id: PaneId): boolean {
  return !collapsed.includes(id) && collapsed.length < PANES.length - 1;
}

export function toggleCollapsed(collapsed: readonly PaneId[], id: PaneId): PaneId[] {
  if (collapsed.includes(id)) return collapsed.filter((other) => other !== id);
  return canCollapse(collapsed, id)
    ? PANES.filter((p) => p === id || collapsed.includes(p))
    : [...collapsed];
}

/**
 * The panes to show collapsed: the stored ones, plus the trip pane while it would be empty
 * (`tripEmpty`), as long as another pane stays open.
 */
export function shownCollapsed(collapsed: readonly PaneId[], tripEmpty: boolean): PaneId[] {
  return tripEmpty && canCollapse(collapsed, 'trip')
    ? PANES.filter((id) => id === 'trip' || collapsed.includes(id))
    : [...collapsed];
}

/**
 * The new width of `id` after a drag: no narrower than its minimum, and no wider than leaves
 * the filler pane its minimum (`fillerWidth` is the filler's width when the drag started).
 */
export function dragWidth(
  id: PaneId,
  startWidth: number,
  delta: number,
  filler: PaneId,
  fillerWidth: number,
): number {
  const max = Math.max(startWidth + fillerWidth - MIN_WIDTH[filler], MIN_WIDTH[id]);
  return Math.round(clamp(startWidth + delta, MIN_WIDTH[id], max));
}

/** Reads a stored layout; anything missing or malformed falls back to the default. */
export function parseLayout(raw: string | null, viewportWidth: number): PaneLayout {
  const fallback = defaultLayout(viewportWidth);
  if (!raw) return fallback;
  try {
    const stored = JSON.parse(raw) as Partial<PaneLayout>;
    const widths = { ...fallback.widths };
    for (const id of PANES) {
      const width = stored.widths?.[id];
      if (typeof width === 'number' && Number.isFinite(width)) {
        widths[id] = Math.max(Math.round(width), MIN_WIDTH[id]);
      }
    }
    const collapsed = Array.isArray(stored.collapsed)
      ? PANES.filter((id) => stored.collapsed!.includes(id))
      : fallback.collapsed;
    return { widths, collapsed: collapsed.length < PANES.length ? collapsed : [] };
  } catch {
    return fallback;
  }
}
