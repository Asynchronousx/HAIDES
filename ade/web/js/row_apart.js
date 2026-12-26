// A session's own window as its row has it, in the list and in the switcher: the sign of one that is out,
// `panel-top`, in the dot's place, made once with the row and drawn by the sheet from the row's class `out` (apart.css,
// where such a row is grey), so that it follows every push; the words it has on its second line; which session may go out; the press with Ctrl (Cmd on macOS,
// where Ctrl and a press are a right press), which sends it out or brings its window to the front; and the entry of the
// row's menu. The two acts themselves are `js/apart_out`'s, the refusals the backend's. In a browser there are no
// windows: no entry, no such press.
import { bring, show } from "./apart_out.js";                       // the two acts
import { host, MACOS } from "./host.js";                             // the system served
import { icon } from "./look.js";                                    // the look's small builders
import { isOut } from "./own_window.js";                             // which sessions are out
import { has } from "./shell_bridge.js";                             // whether there are windows at all
import { getState } from "./store.js";                               // the last push

export const MARK = "out-mark";                                      // the sign's class: the sheet's, the checks'

/**
 * The sign of a session in a window of its own: a mark, never a control, hidden from a screen reader (the row says it).
 * @returns {SVGElement} for the first line of a row, right before its dot, which is not drawn then
 */
export function outMark() {
  const el = icon("panel-top");                                      // the drawing, `aria-hidden` already
  el.classList.add(MARK);                                            // named for the sheet and the checks
  return el;                                                         // no handler: a press is the row's
}

/**
 * What the second line of a session says while it is in a window of its own; one that needs the person says that first.
 * @param {object} row `model/state.RowState`
 * @returns {string} its words
 */
export function wordsOf(row) {
  return isOut(getState(), row.key) && !row.orange ? "in its own window" : row.words;  // else its state's, as pushed
}

/**
 * Whether a session is one that can be asked out: any row of the list that is not out already. One that sleeps is
 * started in its window; one that cannot go (`usecases/apart_start` has the last word) says why when it is asked.
 * @param {object|undefined} row `model/state.RowState`, or none: a group's line, the agent view's row
 * @returns {boolean} it may
 */
export function mayGo(row) {
  return Boolean(row) && has() && !isOut(getState(), row.key);
}

/**
 * What the row's menu offers: out, or back; nothing in a browser.
 * @param {object} row `model/state.RowState`
 * @returns {object[]} one entry of `js/popup_menu`, or none
 */
export function entries(row) {
  if (isOut(getState(), row.key)) return [{ label: "Bring it back", key: "back", run: () => bring(row.key) }];
  return mayGo(row) ? [{ label: "Open in its own window", key: "out", run: () => show(row.key) }] : [];
}

/**
 * Whether a press asks for the session's own window: Ctrl held, or Cmd on macOS, and no other modifier.
 * @param {MouseEvent} ev the press, or its release
 * @returns {boolean} it does; never in a browser
 */
export function asks(ev) {
  const [held, other] = host() === MACOS ? [ev.metaKey, ev.ctrlKey] : [ev.ctrlKey, ev.metaKey];  // the system's own
  return has() && held && !other && !ev.shiftKey && !ev.altKey;      // that one alone
}

/**
 * A press in a list whose entry goes to the window of a session that is out: that window to the front.
 * @param {string} key a row's key
 * @returns {boolean} done; false: it is not out, the press is the list's
 */
export function raised(key) {
  if (!isOut(getState(), key)) return false;                         // in the main window, or nowhere
  show(key);                                                         // opened already: brought to the front
  return true;
}
