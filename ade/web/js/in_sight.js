// Whether a line stands on the screen, in what scrolls it. Read from the page, nothing kept.

/**
 * @param {HTMLElement} one the line
 * @param {HTMLElement} within what scrolls it
 * @returns {boolean} the whole of it is seen
 */
export function inSight(one, within) {
  const { top, bottom } = one.getBoundingClientRect(), box = within.getBoundingClientRect();  // as drawn now
  return top >= box.top && bottom <= box.bottom;                     // between the two edges
}
