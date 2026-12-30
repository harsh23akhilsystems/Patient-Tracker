const TAG_HEIGHT = 28;
const PIN = 19; // half a pin, in pixels
const ROWS = [0, -1, 1, -2, 2];

// Close enough for spacing; the browser draws the real width.
const widthOf = (text) => text.length * 8 + 20;
const overlaps = (a, b) =>
  a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

/** Finds a free spot for each name tag, beside its own pin. Earlier items choose first.
 *  A tag with no free spot is left out: the pin and the list still show that patient.
 *  `items`: [{ id, x, y, text }] in pixels. Returns { [id]: { side, dy } }. */
export function placeTags(items, taken = []) {
  const pins = items.map(({ id, x, y }) => ({
    id, left: x - PIN, right: x + PIN, top: y - PIN, bottom: y + PIN,
  }));
  const used = [...taken];
  const placed = {};
  for (const { id, x, y, text } of items) {
    if (!text) continue;
    const spots = ['right', 'left'].flatMap((side) => ROWS.map((row) => {
      const dy = row * TAG_HEIGHT;
      const left = side === 'right' ? x + PIN + 1 : x - PIN - 1 - widthOf(text);
      return {
        side, dy, left, right: left + widthOf(text),
        top: y + dy - TAG_HEIGHT / 2, bottom: y + dy + TAG_HEIGHT / 2,
      };
    }));
    const free = spots.find((spot) =>
      !used.some((box) => overlaps(spot, box))
      && !pins.some((pin) => pin.id !== id && overlaps(spot, pin)));
    if (!free) continue;
    used.push(free);
    placed[id] = { side: free.side, dy: free.dy };
  }
  return placed;
}

/** The space the hospital's own pin and tag take up. */
export const hospitalBoxes = ({ x, y }, name) => [
  { left: x - PIN, right: x + PIN, top: y - PIN, bottom: y + PIN },
  { left: x + PIN, right: x + PIN + widthOf(name), top: y - TAG_HEIGHT / 2, bottom: y + TAG_HEIGHT / 2 },
];
