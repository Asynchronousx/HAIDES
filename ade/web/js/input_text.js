// A text put in the selected session's own input for something done on the page, and never sent: the person goes on
// typing. A line's number pressed (`js/line_ref`), files dropped on the terminal (`js/drop_file`) and the first words
// for a session that leads (`js/lead`) come here. Whether a text may be typed, and which, is the backend's answer
// (never while the session waits for an answer); the widget then types it as the person's paste
// (`js/terminal.typeText`) into the program the pane showed when it was asked for, never into another. Several files
// dropped at once are a paste each, in their order: of two paths in one paste some CLIs see two paths and no picture.
// For the same reason a file waits until the program's screen has stood for a moment (`ready`): a CLI that was just
// woken reads the path of a picture as words. Refused, the message line says why; done, nothing is said: the text is in
// the input, which has the keys.
import { sendCommand } from "./api.js";                              // `close-file`
import { refused, say } from "./keymenu.js";                         // why nothing was typed
import * as panels from "./panels.js";                               // a panel over the session, closed
import { getState, subscribe } from "./store.js";                    // every pushed state; the last one
import { paneNumber, typeText } from "./terminal.js";                // the widget types, or says why not

const FOCUS_WAIT_MS = 2000;                                          // the session comes back in sight with a push
const APART_MS = 25;                                                 // between two pastes: tried with every CLI
const READY_MS = 2000;                                               // by then a CLI takes a picture's path for one
const screen = { pane: null, since: 0 };                             // the program in sight, and since when
let owed = 0;                                                        // until when the terminal is owed the keys

/**
 * Follow the pushed states, once: the session brought back in sight takes the keys it is owed.
 */
export function mount() {
  subscribe((state) => {
    look(state);                                                     // which program's screen stands
    if (owed) queueMicrotask(takeFocus);                             // once the push is drawn
  });
}

/**
 * Note which program stands in the pane with no card over it, and since when.
 * @param {?object} state the pushed one
 */
function look(state) {
  const now = !state || state.terminal.card ? null : paneNumber();   // under a card there is nothing to put a file in
  if (now !== screen.pane) Object.assign(screen, { pane: now, since: performance.now() });
}

/**
 * Wait until the program's screen has stood for long enough to take a file. Before the backend is asked, never after: a
 * question that comes meanwhile is known then.
 * @returns {Promise<void>} at once where it has
 */
export async function ready() {
  look(getState());                                                  // the terminal may be newer than the last push
  const left = screen.since + READY_MS - performance.now();
  if (left > 0) await new Promise((resolve) => setTimeout(resolve, left));
}

/**
 * Type what was asked for (`text`, or `texts`, a paste each) into the program the pane showed when it was asked for;
 * then the session in sight with the keys. Refused by the backend or by the widget: said, and nothing else changes.
 * @param {string} command `reference` or `dropped`, as a refusal may name it
 * @param {Promise<object>} asked the command's answer, sent in this same moment
 * @returns {Promise<boolean>} whether it was typed
 */
export async function put(command, asked) {
  const pane = paneNumber();                                         // the program in the pane now
  const answer = await asked;                                        // the rule, the text
  const { text, texts = [text] } = answer.result || {};              // one, or one for each file
  const why = answer.ok ? await typeAll(texts, pane) : answer.error; // typed, or why not
  if (why) { say(refused("not typed", why, command)); return false; }  // said once
  panels.closeOpen();                                                // a panel stands over the session
  if (document.querySelector("#app[data-file-narrow]")) sendCommand("close-file");  // so does the file when narrow
  owed = Date.now() + FOCUS_WAIT_MS;                                 // the person goes on typing there
  takeFocus();                                                       // now, or once it is in sight
  return true;
}

/**
 * Each text typed as a paste of its own, right behind the one before; the first one refused ends it.
 * @param {string[]} texts one, or one for each file, in their order
 * @param {number} pane the program they are for
 * @returns {Promise<string>} "" once all are typed, else why not
 */
async function typeAll(texts, pane) {
  for (const [at, text] of texts.entries()) {
    if (at) await new Promise((resolve) => setTimeout(resolve, APART_MS));  // the program reads two, not one
    const why = typeText(text, pane);                                // asked again of the pane at each
    if (why) return why;                                             // the rest stays out
  }
  return "";                                                         // all of them
}

/**
 * The keys to the terminal, once it has a box: the backend's push brings its tab back. Too late, they stay.
 */
function takeFocus() {
  if (Date.now() > owed) { owed = 0; return; }                       // not owed, or too late
  if (!document.getElementById("term").offsetHeight) return;         // not in sight yet: at the next push
  owed = 0;                                                          // once
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // routed by js/main
}
