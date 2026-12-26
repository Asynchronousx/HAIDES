// Where the file pane is scrolled to, as a line of the open file, so that the switch between a Markdown file's two views
// keeps the place. Both views mark what they draw with the line of the file it starts on (`data-line`, in order down the
// pane): the formatted one its blocks and its end (`js/markdown`), the text one its numbers (`js/line_ref`). Between two
// marks the place is a share of the way, so a long list in one view leads near the same words in the other.

/**
 * The last of `marks` that `holds`, which holds for every mark before it: found in a few looks, not one a mark.
 * @param {Array<HTMLElement>} marks in order
 * @param {function(HTMLElement): boolean} holds true up to one mark, false after it
 * @returns {number} its place, or -1
 */
function last(marks, holds) {
  let low = -1, high = marks.length;                                 // holds at low, does not at high
  while (high - low > 1) {                                           // something between them
    const middle = (low + high) >> 1;                                // half way
    if (holds(marks[middle])) low = middle; else high = middle;      // one half left
  }
  return low;                                                        // the last one that holds
}

/**
 * The marks of the pane, and the top edge of what it shows (inside its margin).
 * @param {HTMLElement} body `.file-body`
 * @returns {{marks: Array<HTMLElement>, top: number, y: function(number): number, line: function(number): number}} the
 *   marks; the edge; the place on the screen of one, and its line
 */
function read(body) {
  const marks = [...body.querySelectorAll("[data-line]")];           // down the pane
  return { marks, top: body.getBoundingClientRect().top + parseFloat(getComputedStyle(body).paddingTop),
    y: (i) => marks[i].getBoundingClientRect().top, line: (i) => Number(marks[i].dataset.line) };
}

/**
 * The line of the file at the pane's top.
 * @param {HTMLElement} body `.file-body`
 * @returns {number|null} the line, with the share of the way to the next mark; null with no mark at or over the top
 */
export function lineAtTop(body) {
  const { marks, top, y, line } = read(body);                        // now
  const i = last(marks, (mark) => mark.getBoundingClientRect().top <= top + 1);  // the last one that starts over it
  if (i < 0) return null;                                            // no marks: another file, a problem
  if (i + 1 >= marks.length) return line(i);                         // the last one
  const share = (top - y(i)) / Math.max(1, y(i + 1) - y(i));         // how much of it is over the top
  return line(i) + Math.max(0, share) * (line(i + 1) - line(i));     // as much of its lines
}

/**
 * Scroll the pane so that a line of the file is at its top.
 * @param {HTMLElement} body `.file-body`, drawn
 * @param {number|null} wanted what `lineAtTop` gave; null leaves the pane as it is
 */
export function toLine(body, wanted) {
  if (wanted === null) return;                                       // no place was read
  const { marks, top, y, line } = read(body);                        // as drawn now
  const i = last(marks, (mark) => Number(mark.dataset.line) <= wanted);  // the last one that starts before it
  if (i < 0) return;                                                 // it starts over the first mark
  const more = i + 1 < marks.length;                                 // another one after it
  const share = more ? (wanted - line(i)) / Math.max(1, line(i + 1) - line(i)) : 0;  // how much of its lines
  body.scrollTop += y(i) + (more ? share * (y(i + 1) - y(i)) : 0) - top;  // as much of its height
}

/**
 * Scroll the pane so that something in it is at its top.
 * @param {HTMLElement} body `.file-body`
 * @param {HTMLElement} el what it holds
 */
export function toElement(body, el) {
  body.scrollTop += el.getBoundingClientRect().top - read(body).top;  // the pane alone: nothing around it moves
}
