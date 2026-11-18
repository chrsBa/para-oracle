import { MIN_CHAT, defaultChatWidth, dragChatWidth, parseChatWidth } from './pane-layout';

describe('pane layout', () => {
  it('gives the chat about a third of the window, within bounds', () => {
    expect(defaultChatWidth(1200)).toBe(408);
    expect(defaultChatWidth(600)).toBe(340);
    expect(defaultChatWidth(3000)).toBe(520);
  });

  it('keeps the chat and the map at their minimum when dragged', () => {
    expect(dragChatWidth(400, -500, 1200)).toBe(MIN_CHAT);
    expect(dragChatWidth(400, 2000, 1200)).toBe(880);
    expect(dragChatWidth(400, 24, 1200)).toBe(424);
  });

  it('reads a stored width, else the default', () => {
    expect(parseChatWidth('{"chat":450}', 1200)).toBe(450);
    expect(parseChatWidth('{"chat":"x"}', 1200)).toBe(408);
    expect(parseChatWidth('not json', 1200)).toBe(408);
    expect(parseChatWidth(null, 1200)).toBe(408);
  });
});
