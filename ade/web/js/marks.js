// The mark of `#marks` that is never folded away: the notice of the last outside command with its caller, from
// `state.driving`: a dim word and a filled box, as the top line's marks («Top line»): `outside` with the command's
// name and `from <caller>`. Where the line is short they go one after the other (control.css): `outside`, the box,
// `from`; who did it is the last to be cut. Silent when there is nothing to say: the region is left empty and
// `centre.css` takes it out of the tab row. The backend decides; the page draws it.
import { span } from "./look.js";                                    // the look's small builders
import { comes, goes } from "./message_moves.js";                    // how a message comes and goes
import { changed } from "./same.js";                                 // what was drawn last

let region = null;                                                   // `#marks`

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  region = el;                                                       // drawn into at every push
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const driving = state.driving;                                     // who is driving, as the backend judged it
  if (!changed("marks", driving)) return;                            // the same mark as drawn
  const old = region.firstElementChild, mark = driving.outside ? outsideMark(driving.outside) : null;  // until a press
  const same = old && mark && old.textContent === mark.textContent;  // the next of the same: in its place
  if (old && !same) goes(old, "place");
  region.replaceChildren(...(mark ? [mark] : []));                   // or nothing
  if (mark && !same) comes(mark, "place");
}

/**
 * The notice of the last outside command: `outside`, a box with the command's name, `from <caller>`.
 * @param {{command: string, caller: string, at: number}} outside the notice as pushed
 * @returns {HTMLElement} the mark
 */
function outsideMark(outside) {
  const mark = span("mark mark-outside", "");                        // its parts, from the first to go to the last
  mark.title = `${outside.command} from ${outside.caller} at ${clock(outside.at)}; shown until you press a key or click`;
  mark.append(part("mark-word", span("", "outside")), part("mark-what", span("mark-box", outside.command)),
    part("mark-from", span("", "from")), span("mark-caller", outside.caller));  // what, and who
  return mark;                                                       // placed by render
}

/**
 * A part of the notice with the space after it, so that the two go together.
 * @param {string} cls its class (control.css: when it gives way)
 * @param {HTMLElement} el its word
 * @returns {HTMLElement} the part
 */
function part(cls, el) {
  const one = span(`mark-part ${cls}`, "");                          // cut as one
  one.append(el, " ");                                               // the word, its space
  return one;                                                        // in the notice
}

/**
 * Wall-clock seconds as `hh:mm` in the page's own time zone.
 * @param {number} seconds since the epoch
 * @returns {string} the hour and minute
 */
function clock(seconds) {
  const at = new Date(seconds * 1000);                               // the instant
  const two = (n) => String(n).padStart(2, "0");                     // two digits
  return `${two(at.getHours())}:${two(at.getMinutes())}`;            // as the person's clock
}
