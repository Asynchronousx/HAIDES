// The panels' rule: the one place that knows which panel is open
// and what closes it. A person's action in this page that asks to look at something else (select a row, open a
// file, a tab, a subagent, fold, unfold, the file alone, the next session that waits) closes the open panel first,
// then sends its command: the call sites send these eight commands only through the senders below. What stays (the panels' own commands,
// `collapse`, `ls`, a width, stop, restart, delete, a start, every read, `open-link`) never closes one, and nothing
// pushed from elsewhere does: only this page's person closes a panel. Which panel is open stays local.
// Imported, it calls nothing (it closes an import cycle through `js/layout` and `js/keymenu`, harmless so).
import { isDrawn, sendCommand } from "./api.js";                     // the one way out; what of it is drawn
import { again as attachAgain } from "./apart_out.js";              // in a session's own window
import * as panelAbout from "./panel_about.js";                      // the About panel
import * as panelHelp from "./panel_help.js";                        // the help panel
import * as panelHistory from "./panel_history.js";                  // the history panel
import * as panelNew from "./panel_new.js";                          // the new-session panel
import * as panelSettings from "./panel_settings.js";                // the settings panel
import { afterSelect, loginRuns } from "./pane_views.js";            // a login a selection ends: said once
import { id as own } from "./own_window.js";                        // a session's own window, or null
import { settled } from "./outside.js";                              // a file the computer's own program opened
import { getState } from "./store.js";                              // the pane as last pushed

export const LEAVING = new Set(["select", "open-file", "tab", "show-subagent", "fold", "unfold", "centre",
  "next-waiting"]);                                                  // the names (`next-waiting`: the key `w`)
let asked = null;                                                    // the last select sent: its row, its answer

/**
 * Close whichever panel is open. A leaving action leaves the focus where the same action leaves it with no panel
 * (`focus` false); Esc gives it to the terminal, as a panel's own Esc does (`focus` true).
 * @param {boolean} [focus] give the focus to the terminal, as the panel's own close does
 * @returns {boolean} whether a panel was open
 */
export function closeOpen(focus = false) {
  const closed = [panelNew.close(focus), panelSettings.close(focus), panelHelp.close(focus),
    panelHistory.close(focus), panelAbout.close(focus)];             // each says if it was (the fifth: About)
  return closed.some(Boolean);                                       // one was open
}

/**
 * `select`, after the open panel closed; a live login it ends is said once (`js/pane_views`). In a session's own window
 * the one select there is opens that session again: there it is `out`, which attaches it in that window.
 * @param {object} args its arguments
 * @returns {Promise<object>} the table's answer
 */
export function select(args) {
  if (own !== null) return attachAgain();                           // its own window: attached again there
  closeOpen();                                                      // the session clicked is shown
  const ran = loginRuns(getState());                                 // a live login this select ends
  const mine = asked = { key: args.session, answer: null };          // in place of the one before
  return sendCommand("select", args).then((answer) => {              // then selected
    mine.answer = answer;
    return afterSelect(ran, answer);                                 // said once
  });
}

/**
 * The row the list's keys act on: the one asked for last, though the page has not drawn it yet (an arrow and ↵ or `s`
 * right behind it), else the one that is selected.
 * @returns {?string} its key
 */
export function chosen() {
  const { key = null, answer = null } = asked || {};                 // none was asked for yet: as drawn
  const coming = asked !== null && (answer === null || (answer.ok && !isDrawn(answer)));  // refused: it never comes
  return coming ? key : getState().view.selected;
}

/**
 * `open-file`, after the open panel closed: the file pane shows it, or, for one it cannot show, the computer's own
 * program opens it, which is said here (`js/outside`).
 * @param {object} args its arguments
 * @returns {Promise<object>} the table's answer
 */
export function openFile(args) {
  closeOpen();                                                       // the file is shown
  return settled((more) => sendCommand("open-file", { ...args, ...more }));  // then opened
}

/**
 * `tab`, after the open panel closed.
 * @param {object} [args] its arguments
 * @returns {Promise<object>} the table's answer
 */
export function tab(args = {}) {
  closeOpen();                                                       // the tab is shown
  return sendCommand("tab", args);                                   // then switched
}

/**
 * `show-subagent`, after the open panel closed.
 * @param {object} [args] its arguments
 * @returns {Promise<object>} the table's answer
 */
export function showSubagent(args = {}) {
  closeOpen();                                                       // the subagent is shown
  return sendCommand("show-subagent", args);                         // then picked
}

/**
 * `fold`, after the open panel closed.
 * @returns {Promise<object>} the table's answer
 */
export function fold() {
  closeOpen();                                                       // the session alone, not a panel over it
  return sendCommand("fold");                                        // then folded
}

/**
 * `unfold`, after the open panel closed: the backend decides what comes back (`commands/arrange`).
 * @returns {Promise<object>} the table's answer
 */
export function unfold() {
  closeOpen();                                                       // the manager, not a panel over it
  return sendCommand("unfold");                                      // then unfolded, or nothing
}

/**
 * `next-waiting`, after the open panel closed (the key `w`).
 * @returns {Promise<object>} the table's answer
 */
export function nextWaiting() {
  closeOpen();                                                       // the session that waits is shown
  return sendCommand("next-waiting");                                // then selected, as an arrow selects
}

/**
 * `centre`, after the open panel closed.
 * @param {object} [args] its arguments
 * @returns {Promise<object>} the table's answer
 */
export function centre(args = {}) {
  closeOpen();                                                       // the file alone is shown
  return sendCommand("centre", args);                                // then switched
}
