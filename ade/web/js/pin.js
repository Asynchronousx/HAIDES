// The pin of a session row (the person: «Having a lot of session and having some of them becoming more important would
// be useful to have a feature that take them on top»): a pinned row stands at the top of the list, the backend's order
// (`model/pin`); the page only asks and draws. The act's one path for the rows' menu (`js/sessions_menu`, «Pin» or
// «Unpin») and the edit mode's control (`pinControl`) is `pinAct`: one `pin` with the row and the state wanted, a
// refusal said in the command's words. The key `p` is the key map's value `pin`, run by `js/keys` as `s` is (`pin` with
// the selected session: the other way), in the edit mode too (`js/edit` lets it act). The control stands before the
// row's trash, drawn only in the edit mode (edit.css): `pin`, dim on a row that is not pinned, in `text` on a
// pinned one, never the accent; its class is its own (`row-pin`, never `row-act`: the «hide all» armed red and the
// trash's checks select that one); a press on it is no row's press and opens no row menu (`js/sessions` `keyAt`,
// `js/sessions_menu` `target`) and keeps the focus where it was. The agent view's row gets none of it.
// Every pinned row shows the pin right before its dot (`pinMark`), grey: in the accent it would read as «working»
// there. The same drawing, made once with the row in its first line and drawn by the sheet from the row's class `pinned`
// (bar.css), so that it follows every push; not in the edit mode, where the control stands in that line. A mark, never
// a control: no handler, no hint, no role, its class its own (never `row-pin`, never `row-act`).
import { sendCommand } from "./api.js";                              // the one way out
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { control, icon } from "./look.js";                           // the look's small builders
import { getState } from "./store.js";                               // the rows as last pushed

export const CONTROL = "row-pin";                                    // the control's class: the sheet's, the checks'
export const MARK = "pin-mark";                                      // the mark's class: the sheet's, the checks'
const PIN = "Pin this session: it stays at the top of the list (p)";  // the hint on a row that is not pinned
const UNPIN = "Unpin this session: it goes back to its place (p)";   // the hint on a pinned row

/**
 * Whether the row is pinned, as last pushed (`row.pinned`).
 * @param {string} key the row's key
 * @returns {boolean} pinned
 */
export function isPinned(key) {
  const state = getState();                                          // the last push
  const row = state ? state.rows.find((r) => r.key === key) : null;  // the row, when listed
  return Boolean(row && row.pinned);                                 // absent: not pinned
}

/**
 * Pin the row, or unpin it: one `pin` sent; a refusal said (a session outside the app, a row with no conversation).
 * @param {string} key the row's key
 * @param {boolean} wanted true pins it, false unpins it
 */
export function pinAct(key, wanted) {
  sendCommand("pin", { session: key, pinned: wanted }).then((answer) => {  // on top, or back at its place
    if (!answer.ok) say(refused("pin", answer.error));               // said, nothing changed
  });
}

/**
 * The edit mode's pin control of one session row: one press pins the row, or unpins a pinned one.
 * @param {string} key the row's key
 * @returns {HTMLElement} the control, placed by `js/sessions` before the row's trash
 */
export function pinControl(key) {
  const el = control(icon("pin"), PIN, () => pinAct(key, !isPinned(key)));  // the other way, as drawn
  el.classList.add(CONTROL);                                         // named for the sheet and the checks
  el.addEventListener("mousedown", (ev) => ev.preventDefault());     // the focus stays where it was
  return el;                                                         // in the row's first line
}

/**
 * The mark of a pinned session row: the control's own drawing, hidden from a screen reader (`cellSign`
 * sets `aria-hidden`); shown only on a row of the class `pinned`, grey (bar.css).
 * @returns {SVGElement} the mark, placed by `js/sessions` before the row's dot, by `js/group_line` after a group's count
 */
export function pinMark() {
  const el = icon("pin");                                            // the drawing, `aria-hidden` already
  el.classList.add(MARK);                                            // named for the sheet and the checks
  return el;                                                         // no handler: a press is the row's
}

/**
 * The control's words for the row's state: «Pin …» or «Unpin …» (its colour is the sheet's, from the row's class).
 * @param {HTMLElement} el the control
 * @param {boolean} pinned the row is pinned
 */
export function drawControl(el, pinned) {
  const words = pinned ? UNPIN : PIN;                                // what a press does now
  if (el.title === words) return;                                    // drawn already
  el.title = words;                                                  // its hint
  el.setAttribute("aria-label", words);                              // its name
}
