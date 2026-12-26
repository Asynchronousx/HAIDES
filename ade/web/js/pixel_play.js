// The play between the start card's two drawings (`js/pixel_art`): each pixel's way from the mark into the dog and
// back, and where it stands at a moment of it. How the dog stands from one look to the next is `js/start_dog`'s own,
// handed on. Pure: the clock, the pointer and the chance are given (`js/start_mark` has them).
import { placeOf } from "./pixel_art.js";                            // a cell's place

export { BEAT_MS, RESTING, next } from "./start_dog.js";             // eight looks a second; as it comes; one look on
export const WAY_MS = 620;                                           // from one drawing to the other
const LATE = 0.35;                                                   // how much later the last pixel leaves

/**
 * Each pixel's way: the lit square's go to the lit square's, the others keep their side; the shorter list is shared.
 * @param {Map<number, string>} from the drawing at the start
 * @param {Map<number, string>} to the drawing at the end
 * @returns {object[]} `{from, to, late}`: `{x, y, tone}` at each end, and how late it leaves (0 to 1)
 */
export function ways(from, to) {
  const pick = (drawing, lit) => [...drawing].filter(([, tone]) => tone !== "k" && (tone === "t") === lit)
    .map(([key, tone]) => { const [x, y] = placeOf(key); return { x, y, tone }; })
    .sort((p, q) => (p.x + p.y * 0.3) - (q.x + q.y * 0.3));          // from the left, the upper ones first
  return [true, false].flatMap((lit) => {                            // the lit ones under the others
    const p = pick(from, lit), q = pick(to, lit), n = Math.max(p.length, q.length);
    return Array.from({ length: n }, (_, i) => ({ from: p[Math.floor(i * p.length / n)],
      to: q[Math.floor(i * q.length / n)], late: (i % 7) / 7 }));    // each cell of both is somebody's
  });
}

/**
 * How far one pixel is.
 * @param {{late: number}} one of `ways`
 * @param {number} part how much of the whole way has passed, 0 to 1
 * @returns {{along: number, rise: number}} how much of its own way, slow at both ends; how many cells above it
 */
export function stand({ late }, part) {
  const own = Math.min(1, Math.max(0, part * (1 + LATE) - late * LATE));  // its own part of the time
  const along = own < 0.5 ? 4 * own ** 3 : 1 - (2 - 2 * own) ** 3 / 2;  // slow, fast, slow
  return { along, rise: along % 1 ? Math.sin(Math.PI * along) * (1 + 3 * late) : 0 };  // a small arc, none at the ends
}

/**
 * When a way that is turned round would have begun, so that it goes on from where it stands.
 * @param {number} began when it began, ms
 * @param {number} now the clock, ms
 * @returns {number} the new beginning
 */
export function turned(began, now) {
  return now - (WAY_MS - Math.min(WAY_MS, Math.max(0, now - began)));  // what was left is what has passed
}
