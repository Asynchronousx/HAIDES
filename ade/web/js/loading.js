// The sign a panel draws while its first read for the selected session is under way (`state.panels.pending`, the
// backend's names `files`, `diff`): the pane card's spinner glyphs and the word «Loading…», dim, in the panel's own
// size; laid out at once and painted 300 ms after it enters the page (loading.css), so that a read that ends sooner
// never flashes it. A screen reader finds its word there and is told when the read ends (`js/told_pushes`). Used by
// js/files and js/diff; js/artifacts asks `waiting` alone (`artifacts`) and draws no sign. And how long a card's work lasts (`counts`: js/card, a session that goes on with
// another account). It imports nothing.

/**
 * Whether the panel `name` waits for its first read: a session is selected and the backend names the panel in
 * `panels.pending` (no selection, no sign, whatever the names say).
 * @param {object} state `model/state.State`
 * @param {string} name `files`, `diff` or `artifacts`
 * @returns {boolean} true: draw the sign
 */
export function waiting(state, name) {
  return !!state.view.selected && (state.panels.pending || []).includes(name);  // named, for a selected session
}

/**
 * A new sign: `div.loading` holding the word (its glyph is the sheet's `::before`). A module keeps one
 * and puts the same element back, so that its 300 ms are counted once.
 * @returns {HTMLElement} the sign
 */
export function sign() {
  const el = document.createElement("div");                         // one line
  el.className = "loading";                                          // loading.css: dim, the glyph, the delay
  el.textContent = "Loading…";                                       // the word
  return el;                                                         // kept by its module
}

/**
 * Make `sign` the only child of `el`, unless it is already (taken out and put back, it would wait 300 ms again).
 * @param {HTMLElement} el the panel's body or note
 * @param {HTMLElement} sign the module's sign
 */
export function hold(el, sign) {
  if (el.childNodes.length === 1 && el.firstChild === sign) return;  // in place: its delay goes on
  el.replaceChildren(sign);                                          // alone in it
}

/**
 * The line of a card that says how long its work lasts: nothing in its first two seconds, `3 s` from the third on. Its
 * room is kept from the start (loading.css), so nothing moves when the number comes. For the eye alone: a reader would
 * hear every second of it.
 * @returns {{el: HTMLElement, draw: function(?object): void}} the line; `draw` takes `state.terminal.card`, or null, at
 *   every push: it counts while the card has `since`, the backend's (ms), and is empty and away otherwise
 */
export function counts() {
  const el = document.createElement("span");
  el.className = "pane-card-count";
  el.setAttribute("aria-hidden", "true");
  el.hidden = true;                                                  // until a card counts
  let since = 0, timer = 0;                                          // whose seconds; its next one
  const tick = () => {
    const passed = Math.max(0, Date.now() - since), seconds = Math.floor(passed / 1000);
    const text = seconds < 3 ? "" : `${seconds} s`;
    if (el.textContent !== text) el.textContent = text;
    timer = setTimeout(tick, 1000 - (passed % 1000));                // as the next one begins
  };
  return { el, draw(card) {
    const from = (card && card.since) || 0;
    if (from === since) return;                                      // it goes on, or there is none
    clearTimeout(timer);
    since = from;
    el.hidden = !from;
    if (from) tick();
  } };
}
