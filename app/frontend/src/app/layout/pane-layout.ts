/**
 * The workspace: the chat on the left at a width the pilot can drag, the map filling the rest.
 * Both are always shown; the plan opens as a window over the map (plan/plan-overlay.ts).
 */

/** Narrowest the chat and the map may be (px). */
export const MIN_CHAT = 300;
export const MIN_MAP = 320;

const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);

export function defaultChatWidth(viewportWidth: number): number {
  return Math.round(clamp(viewportWidth * 0.34, 340, 520));
}

/** The chat's width after a drag: no narrower than its minimum, leaving the map its own. */
export function dragChatWidth(startWidth: number, delta: number, totalWidth: number): number {
  const max = Math.max(totalWidth - MIN_MAP, MIN_CHAT);
  return Math.round(clamp(startWidth + delta, MIN_CHAT, max));
}

/** A stored width; anything missing or malformed falls back to the default. */
export function parseChatWidth(raw: string | null, viewportWidth: number): number {
  try {
    const stored = raw ? (JSON.parse(raw) as { chat?: unknown }) : null;
    const width = stored?.chat;
    return typeof width === 'number' && Number.isFinite(width)
      ? dragChatWidth(width, 0, viewportWidth)
      : defaultChatWidth(viewportWidth);
  } catch {
    return defaultChatWidth(viewportWidth);
  }
}
