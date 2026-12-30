import { expect, it } from 'vitest';
import { hospitalBoxes, placeTags } from './tags.js';

const at = (id, x, y) => ({ id, x, y, text: `${id}, 28 min` });

it('puts a lone tag to the right of its pin', () => {
  expect(placeTags([at('Vikram', 100, 100)])).toEqual({ Vikram: { side: 'right', dy: 0 } });
});
it('separates the tags of neighbours', () => {
  const placed = placeTags([at('Vikram', 100, 100), at('Priya', 102, 112)]);
  expect(Object.keys(placed)).toHaveLength(2);
  const [a, b] = [placed.Vikram, placed.Priya];
  expect(a.side !== b.side || Math.abs(100 + a.dy - (112 + b.dy)) >= 28).toBe(true);
});
it('keeps clear of the hospital', () => {
  const placed = placeTags([at('Rohan', 90, 100)], hospitalBoxes({ x: 130, y: 100 }, 'City Hospital'));
  expect(placed.Rohan).not.toEqual({ side: 'right', dy: 0 });
});
it('leaves tags out of a crowd, serving the first item first', () => {
  const crowd = Array.from({ length: 30 }, (_, i) => at(`P${i}`, 100, 100 + i / 10));
  const placed = placeTags([{ ...at('Alone', 400, 100) }, ...crowd]);
  expect(placed.Alone).toBeDefined();
  expect(Object.keys(placed).length).toBeLessThan(31);
});
