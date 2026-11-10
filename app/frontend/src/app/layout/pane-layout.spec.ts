import {
  MIN_WIDTH,
  canCollapse,
  defaultLayout,
  dragWidth,
  fillerPane,
  parseLayout,
  shownCollapsed,
  toggleCollapsed,
} from './pane-layout';

describe('pane layout', () => {
  it('starts with all three panes on a wide screen and hides the trip pane on a narrow one', () => {
    expect(defaultLayout(1600).collapsed).toEqual([]);
    expect(defaultLayout(1000).collapsed).toEqual(['trip']);
  });

  it('lets the rightmost open pane fill the rest', () => {
    expect(fillerPane([])).toBe('map');
    expect(fillerPane(['map'])).toBe('trip');
    expect(fillerPane(['trip', 'map'])).toBe('chat');
  });

  it('keeps at least one pane open', () => {
    expect(canCollapse(['trip'], 'map')).toBe(true);
    expect(canCollapse(['trip', 'map'], 'chat')).toBe(false);
    expect(toggleCollapsed(['trip', 'map'], 'chat')).toEqual(['trip', 'map']);
  });

  it('collapses and reopens in pane order', () => {
    expect(toggleCollapsed(['map'], 'chat')).toEqual(['chat', 'map']);
    expect(toggleCollapsed(['chat', 'map'], 'chat')).toEqual(['map']);
  });

  it('hides the empty trip pane, unless it is the last one open', () => {
    expect(shownCollapsed(['map'], true)).toEqual(['trip', 'map']);
    expect(shownCollapsed(['map'], false)).toEqual(['map']);
    expect(shownCollapsed(['chat', 'map'], true)).toEqual(['chat', 'map']);
  });

  it('clamps a drag between the pane minimum and the filler minimum', () => {
    expect(dragWidth('chat', 400, -500, 'map', 600)).toBe(MIN_WIDTH.chat);
    expect(dragWidth('chat', 400, 1000, 'map', 600)).toBe(400 + 600 - MIN_WIDTH.map);
    expect(dragWidth('chat', 400, 50, 'map', 600)).toBe(450);
  });

  it('falls back to the default on malformed storage', () => {
    expect(parseLayout('{not json', 1600)).toEqual(defaultLayout(1600));
    expect(parseLayout(null, 1600)).toEqual(defaultLayout(1600));
  });

  it('reads stored widths and drops unknown or all-collapsed panes', () => {
    const layout = parseLayout(
      JSON.stringify({ widths: { chat: 100, trip: 300 }, collapsed: ['x', 'chat'] }),
      1600,
    );
    expect(layout.widths.chat).toBe(MIN_WIDTH.chat);
    expect(layout.widths.trip).toBe(300);
    expect(layout.collapsed).toEqual(['chat']);
    expect(
      parseLayout(JSON.stringify({ collapsed: ['chat', 'trip', 'map'] }), 1600).collapsed,
    ).toEqual([]);
  });
});
