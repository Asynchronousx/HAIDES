// How a drag in the session list moves: every time and the one curve, in one table (the person: «the animation should be
// smoother and nicer»). The sheet reads them as `--drag-…` (order.css), the scripts from here: nothing else in a drag
// names a time. The curve starts quickly and slows down softly, with no bounce. Nothing is measured here.

export const TIMES = {
  gap: 160,                                                          // the rows make way, or close up; the step to the right
  lit: 100,                                                          // a target comes up; the held row is lifted
  unlit: 120,                                                        // back, once it is left; a ground that goes
  join: 220,                                                         // let go on a session: both glide into the new group
  home: 180,                                                         // let go at a gap, or where nothing takes it
};
export const CURVE = "cubic-bezier(0.22, 0.7, 0.25, 1)";             // for all of them
const GROWS = 0.07;                                                  // of a row's height: how far a box opens, on each side

/**
 * The table given to the sheet, once.
 * @param {HTMLElement} root the element whose rows are dragged (`#sessions`)
 */
export function toSheet(root) {
  for (const [name, ms] of Object.entries(TIMES)) root.style.setProperty(`--drag-${name}`, `${ms}ms`);  // each time
  root.style.setProperty("--drag-curve", CURVE);                     // the curve
}

/**
 * How far a box opens beyond its row, given to the sheet: whole pixels, so that its edge stays sharp.
 * @param {HTMLElement} root as above
 * @param {number} tall a row's height, px
 * @returns {number} px on each side
 */
export function opens(root, tall) {
  const by = Math.max(2, Math.round(tall * GROWS));                  // about 4 at 100 %
  root.style.setProperty("--drag-opens", `${by}px`);                 // order.css
  return by;
}

/**
 * How small an opened box is when it is no larger than its row, and when it is taken in: the sheet's `scale`, on that row.
 * @param {HTMLElement} el the row, or a group's line
 * @param {number} wide its width, px
 * @param {number} tall its height, px
 * @param {number} by `opens`' answer
 */
export function own(el, wide, tall, by) {
  const [across, down] = [wide + 2 * by, tall + 2 * by];             // the box, open
  el.style.setProperty("--drag-own", `${wide / across} ${tall / down}`);  // as large as the row
  el.style.setProperty("--drag-in", `${(wide - 2 * by) / across} ${(tall - 2 * by) / down}`);  // as far inside it
}

/**
 * Whether the person asked for less motion: colours only then.
 * @returns {boolean} true: nothing moves
 */
export function calm() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;  // the system's setting
}
