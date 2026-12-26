// A session's own window that its person closes (its button, the desktop, a key): the session goes to the history, as
// Hide takes it out of the list. The window asks this page first (`js/shell_bridge` `onClosing`, `shell/apart.js`). With
// nothing under way it is told «go» at once. A session at work wants a second press, as Hide does: Hide's own words
// (`js/hide_words`: `again: stops it, hides it`) stand in the window's line in place of the session's for `WAIT_MS`, and
// closing again within them goes on; the window itself hears that second press. Esc keeps the window, and does not reach
// the session, which it would interrupt; any other key is the session's as ever.
import { ends, rowForms } from "./hide_words.js";                    // whether it ends something; the words
import { answerClosing, onClosing } from "./shell_bridge.js";        // the window that asks
import { getState } from "./store.js";                               // the state as last pushed, projected
import { tell } from "./told.js";                                    // the line a screen reader hears
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const s = { asked: false, timer: null, draw: () => {} };             // a question with no answer; the wait for a second

/**
 * Listen to the window and to Esc, once, before the terminal's own listeners.
 * @param {function(): void} draw draws the window's line again
 */
export function mount(draw) {
  s.draw = draw;                                                     // `js/apart`'s
  window.addEventListener("keydown", onKey, true);                   // first of all
  onClosing(() => { s.asked = true; render(getState()); });          // answered now, or by the first state
}

/**
 * A state, or the question itself: the answer a window waits for.
 * @param {object|null} state `model/state.State`, projected; null: none yet
 */
export function render(state) {
  if (!s.asked || !state) return;                                    // nobody asks, or nothing is known yet
  s.asked = false;                                                   // once
  const row = state.rows.find((one) => one.key === state.view.selected);  // its session, as listed
  if (!row || !ends(row) || gone()) return answerClosing("go");      // nothing is lost by it
  clearTimeout(s.timer);                                             // a window that asks anew
  s.timer = setTimeout(stay, WAIT_MS);                               // left alone: as it was
  s.draw();                                                          // the words
  tell(words(row));                                                  // heard too
  answerClosing("shown");                                            // it waits for a person now
}

/**
 * What the window's line says in place of the session's state, while a first press waits for its second.
 * @param {object} row the session's row
 * @returns {string} Hide's words, the longest of them; "" with none
 */
export function words(row) {
  return s.timer === null ? "" : rowForms(row, "")[0];               // as its trash pressed once
}

/**
 * @returns {boolean} whether this window's session is back already: the page says so and nothing else
 */
function gone() {
  return document.documentElement.dataset.apart === "gone";          // `js/apart`'s word
}

/**
 * The window is kept: the line as it was, and the next closing asks anew.
 */
function stay() {
  clearTimeout(s.timer);                                             // its time too
  s.timer = null;                                                    // nothing pending
  s.draw();                                                          // the session's own words
  answerClosing("stay");                                             // the window's question is over
}

/**
 * Esc while a first press waits: the window stays, and the key is nobody else's.
 * @param {KeyboardEvent} event a key
 */
function onKey(event) {
  if (s.timer === null || event.key !== "Escape") return;            // the session's, or the window's
  event.preventDefault();                                            // nothing of the browser's
  event.stopImmediatePropagation();                                  // no interrupt of what it is doing
  stay();
}
