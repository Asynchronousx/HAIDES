// A key pressed twice («Restart asks, stop does not»): the pending first press — which
// value of the key map, which row, since when — and nothing else. It is the page's own state, like which panel is
// open: the commands do not change, and another page on the same backend shows nothing. Five seconds cancel it; every
// change is told with `ade:twice` (its detail the pending press, or null), so that the list and the menu draw again.
// `js/keys` decides when a press arms, sends or cancels; «hide» uses this module too.
// An act whose own control asks twice at a place of its own (a panel's head, a line) hands that place in (`place`): a
// key of the person's own bound to it presses there, so both ask with the same words at the same place.

export const WAIT_MS = 5000;                                         // how long a first press waits for its second
let pending = null;                                                  // {value, row, at}, or null
let timer = null;                                                    // the five seconds' timer
const places = new Map();                                            // a command → its control's own two presses

/**
 * Hand in the place where an act asks for its second press.
 * @param {string} command the act's command
 * @param {function(): boolean} press one press there, the first or the second; false: that place is not in sight
 */
export function place(command, press) {
  places.set(command, press);                                        // one place an act
}

/**
 * One press of an act at its own place.
 * @param {string} command the act's command
 * @returns {boolean} true: that place took it; false: it has none, or none in sight
 */
export function pressPlace(command) {
  const press = places.get(command);                                 // its control's
  return Boolean(press) && press();
}

/**
 * Hold a first press of `value` on the row `row`, from now; one that was pending is replaced.
 * @param {string} value a value of the key map (`restart`)
 * @param {string} row the row's key
 * @param {string} [words] what the second one does, when the row says it; left out: said elsewhere
 */
export function arm(value, row, words = "") {
  clearTimeout(timer);                                               // a pending press is replaced
  pending = { value, row, words, at: Date.now() };                   // which, on which row, since when
  timer = setTimeout(cancel, WAIT_MS);                               // five seconds cancel it
  tell();                                                            // drawn
}

/**
 * The pending press, or null.
 * @returns {{value: string, row: string, words: string, at: number}|null} which value, which row, since when
 */
export function pressed() {
  return pending;                                                    // as held
}

/**
 * Forget the pending press, if any (the second press, another key, Esc, the time, a selection or a focus that moved).
 */
export function cancel() {
  if (!pending) return;                                              // nothing held
  clearTimeout(timer);                                               // its timer too
  pending = null;                                                    // forgotten
  tell();                                                            // drawn
}

/**
 * Tell the page's modules the pending press changed.
 */
function tell() {
  document.dispatchEvent(new CustomEvent("ade:twice", { detail: pending }));  // the list and the menu draw again
}
