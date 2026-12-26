// The words of a hide that waits for its second press, and the longest of them that stands whole where they are drawn:
// for one session (a pending `d`, a row's trash: `js/sessions` writes them on the row's second line) and for every
// session listed (`js/edit_all`, on a line of its own). They say what the second press ends: a session at work, whose
// terminal the hide stops: its dot orange or in the accent's colour, or, with a grey one, a command of its own that
// still runs (`busy`) or a round that is to come (`working`: a loop, a wait). One of another terminal, or that is not
// running, is hidden with no stop, and is not counted. One on its way to another account cannot be hidden until it is
// there: that is said in place of a second press, which would be refused. Words are never cut: a shorter form that is
// true takes their place, and a row gives them its whole second line first.
import { span } from "./look.js";                                    // the look's small builders

const AT_WORK = new Set(["orange", "alive"]);                        // the dot of a session that needs you, or works

/**
 * Whether a session is at work, whatever its dot says, or waits for the person in the middle of it.
 * @param {object} row `model/state.RowState`
 * @returns {boolean} false: at rest, or not running
 */
export function works(row) {
  return AT_WORK.has(row.tone) || row.status === "busy" || row.state === "working";  // its dot, its CLI
}

/**
 * Whether hiding a session ends something: it is at work and the hide stops it (the backend's `stop` applies to it:
 * `model.session.actions_for`, of what its CLI offers).
 * @param {object} row `model/state.RowState`
 * @returns {boolean} true: said before it is done
 */
export function ends(row) {
  return works(row) && row.actions.includes("stop");                 // both, as pushed
}

/**
 * The words for one session, the longest first.
 * @param {object} row `model/state.RowState`
 * @param {string} chord the key pressed once, as drawn; "" for its trash
 * @returns {string[]} e.g. `d again to hide · esc cancel`
 */
export function rowForms(row, chord) {
  if (row.session_id && !row.actions.includes("hide")) {             // it goes on with another account just now
    return ["on its way: hide it once it is there", "on its way: hide it then", "on its way"];  // refused till then
  }
  const again = chord ? `${chord} again` : "again";                  // which press
  if (ends(row)) return [`${again}: stops it, hides it`, `${again}: stops it`, `${again}: stops`];  // what it ends first
  return [`${again} to hide · esc cancel`, `${again} to hide`, `${again}: hide`];  // it goes to the history
}

/**
 * The words for every session listed: on one line, and the two they stand on where that does not fit.
 * @param {object[]} rows the rows drawn (`js/whole_order` `drawnRows`)
 * @returns {{one: string, two: string[]}} the second line only with a session at work
 */
export function allForms(rows) {
  const ended = rows.filter(ends).length;                            // those the hide stops at work
  const hide = `again: hide all ${rows.length}`, stops = ended ? [`stops ${ended} at work`] : [];  // the two parts
  return { one: [`press ${hide}`, ...stops].join(", "), two: [hide, ...stops] };  // the same facts
}

/**
 * Write a row's words so that they stand whole: with the folder before them, else with the line to themselves (the
 * folder, the counts and the edit mode's arrow not drawn: `asks`, edit.css), else a shorter form there.
 * @param {HTMLElement} el the row, drawn, the longest words in it
 * @param {string[]} forms the longest first
 */
export function fitRow(el, forms) {
  const pending = el.querySelector(".pending");                      // the words, cut by their own box
  const whole = () => [pending, pending.parentElement].every((e) => e.scrollWidth <= e.clientWidth);  // by whichever cuts
  el.classList.remove("asks");                                       // measured beside the folder first
  pending.textContent = forms[0];                                    // the longest
  if (whole()) return;                                               // room for all of it
  el.classList.add("asks");                                          // no folder: the whole line
  for (const form of forms) {                                        // the longest that fits; else the shortest
    pending.textContent = form;
    if (whole()) return;
  }
}

/**
 * Write the line of a hide of every session: one line, else its two parts one under the other, from where the names
 * begin; from the rows' own edge where a part would not fit there (`wide`, edit.css).
 * @param {HTMLElement} el the line, drawn
 * @param {{one: string, two: string[]}} forms `allForms`
 */
export function fitLine(el, { one, two }) {
  const inner = () => el.getBoundingClientRect().right - parseFloat(getComputedStyle(el).paddingRight);  // its end
  const whole = () => [...el.children].every((part) => part.getBoundingClientRect().right <= inner() + 0.5);
  for (const [wide, parts] of [[false, [one]], [false, two], [true, two]]) {  // the best first
    el.classList.toggle("wide", wide);                               // where it begins
    el.replaceChildren(...parts.map((words) => span("", words)));    // each on its line
    if (whole()) return;                                             // drawn so; the last one wraps, never cut
  }
}
