// One line that keeps its two ends and loses its middle (the new-session panel's command line; the folder list's
// dim line too; the branches Files names): whole when it fits; else a folder's middle cut with «…», the line's
// first and last parts kept whole, and the folder's first and last segments too while there is room. The most of the
// folder that fits is found by halving, measured on the element itself (one line, its overflow hidden by its sheet).

/**
 * Write `head + middle + tail` in `el`, the middle cut with «…» as much as needed for the line to fit its width.
 * @param {HTMLElement} el the line (`white-space: nowrap`, `overflow: hidden`)
 * @param {string} head what stands before the folder, kept whole
 * @param {string} middle the folder, cut in its middle when the line does not fit
 * @param {string} tail what stands after it, kept whole
 * @param {function(string, number): string} [cut] how the middle is cut to so many characters (left out: as a folder)
 */
export function fitMiddle(el, head, middle, tail, cut = middleCut) {
  el.textContent = `${head}${middle}${tail}`;                        // whole, first
  if (fits(el)) return;                                              // it fits
  let low = 0, high = middle.length - 1;                             // characters of the folder kept: bounds
  while (low < high) {                                               // the most that fits
    const mid = Math.ceil((low + high) / 2);                         // a try
    el.textContent = `${head}${cut(middle, mid)}${tail}`;            // drawn so
    if (fits(el)) low = mid; else high = mid - 1;                    // more, or fewer
  }
  el.textContent = `${head}${cut(middle, low)}${tail}`;              // the most that fits
}

/**
 * Write a branch's name in `el`, its two ends kept alike: branches often differ in their last letters alone.
 * @param {HTMLElement} el the line, as in `fitMiddle`
 * @param {string} name the branch
 * @param {string} tail what stands after it, kept whole
 */
export function fitBranch(el, name, tail) {
  fitMiddle(el, "", name, tail, endsCut);                            // a prefix as `feature/` is worth no more than its end
}

/**
 * A name with its middle cut to `keep` characters and «…»: as many of its first ones as of its last ones, the odd one
 * at the end.
 * @param {string} name the name
 * @param {number} keep how many of its characters to keep
 * @returns {string} the name, cut
 */
function endsCut(name, keep) {
  const first = Math.floor(keep / 2);                                // before the «…»; the rest after it
  return `${name.slice(0, first)}…${name.slice(name.length - (keep - first))}`;  // both ends
}

/**
 * Whether an element's one line of text fits its width.
 * @param {HTMLElement} el the element
 * @returns {boolean} nothing hidden at its end
 */
function fits(el) {
  return el.scrollWidth <= el.clientWidth;                           // whole pixels, as laid out
}

/**
 * A folder with its middle cut to `keep` characters and «…»: its first segment (`~/`, `/var/`) and its last one
 * (`/billing`) kept whole while there is room for both, the rest shared between the two ends; with less room the
 * first segment whole (where the folder lies: the home, or the root) and the end of the last one.
 * @param {string} folder the folder as drawn
 * @param {number} keep how many of its characters to keep
 * @returns {string} the folder, cut
 */
function middleCut(folder, keep) {
  const second = folder.indexOf("/", 1), slash = folder.lastIndexOf("/");  // where its first and last segments end
  const first = second < 0 ? 0 : second + 1, last = slash < 0 ? folder.length : folder.length - slash;  // their sizes
  const tail = keep >= first + last ? last + Math.ceil((keep - first - last) / 2) : keep - Math.min(first, keep);  // end
  return `${folder.slice(0, keep - tail)}…${folder.slice(folder.length - tail)}`;  // the beginning, «…», the end
}
