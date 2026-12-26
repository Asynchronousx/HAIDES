// The start card's two drawings on one stage of 36 × 27 cells: the HAIDES mark (`js/mark`'s 36 units, 1.5 of them a
// cell), here, and the small dog with three heads, `js/start_dog`'s, handed on with the stage's numbers. A drawing is a
// Map from a cell (`cell(x, y)`) to its tone, one letter each. Pure: `js/start_mark` gives the tones their colours,
// `js/pixel_play` says which cell stands where at which moment.
import { cell } from "./start_dog.js";                               // a cell's key in a drawing's Map

export { HEADS, HIGH, MIDDLE, WIDE, cell, dog, placeOf } from "./start_dog.js";  // the stage and the dog, told there

/**
 * The mark on the stage's cells: the stem, the bar, the lit square, the quiet pane with its opening.
 * @returns {Map<number, string>} the drawing
 */
export function mark() {
  const drawing = new Map();                                         // nothing yet
  const box = (x, y, w, h, tone) => {                                // one shape
    for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) drawing.set(cell(i, j), tone);
  };
  box(6, 1, 6, 24, "b"); box(12, 10, 7, 6, "b");                     // the stem, the bar
  box(22, 1, 8, 9, "t"); box(22, 16, 8, 9, "b");                     // the lit square, the pane
  for (let j = 18; j < 23; j++) for (let i = 24; i < 28; i++) drawing.delete(cell(i, j));  // the pane's opening
  return drawing;
}
