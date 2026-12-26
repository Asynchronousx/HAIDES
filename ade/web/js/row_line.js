// The second line of a session's row, in the list and in the box of Ctrl+Tab (`js/sessions`, `js/switcher`). At its left
// what the session is: its folder, under its name, right behind it the counts of lines, which tell of that folder, and
// that it ends with the window, when nothing keeps it. At its right its state alone, under the dot that shows it, and how
// long it has waited. So the states of all rows end on one line, the one the dots stand on, whatever stands at the left,
// and no row moves another (style.css).
// What has no room goes by whole parts: the folder's name is cut first, down to `LEAST` characters; then its end with the
// window is left out, then the counts, then the wait; a state's own words are cut last, with `…`. What a colon adds to
// them («asleep: a click wakes it») is said in a wide list.
import { mute } from "./aria.js";                                    // a dot that no reader hears
import { counts, span } from "./look.js";                            // the small builders
import { ENDS } from "./row_said.js";                                // what the backend adds to a state's words

const JOIN = " · ", THEN = ": ";                                     // before the wait or the end; between a state and what to do
const LEAST = 7, MORE = 0.3;                                         // a folder's characters; a hair, or its box would cut
const drawnCounts = new WeakMap();                                   // a counts element → what it shows

/**
 * The line of a new row.
 * @param {boolean} [list] in the list: with the counts, and a place for the words of a press that waits for its second
 * @returns {HTMLElement} its folder, then its state; `write` fills it
 */
export function made(list = false) {
  const where = span("where split"), place = span("where-place"), state = span("where-state");  // left; right
  place.append(span("where-folder"), ...(list ? [counts(null)] : []), span("where-ends"));
  state.append(span("words"), span("words-more"), span("waited"), ...(list ? [span("pending")] : []));
  where.append(place, state);
  return where;
}

/**
 * Write a row's second line, only where it changed (a write of the same words is still a change of the page).
 * @param {HTMLElement} where the line, as `made`
 * @param {object} v the row's plain values (`row_words.drawn`); `pending` takes the words' place
 */
export function write(where, v) {
  const [place, state] = where.children, [folder, sums] = place.children;
  const [words, more, waited, pending] = state.children, least = `${Math.min(LEAST, [...v.where].length) + MORE}ch`;
  const ends = v.words.endsWith(ENDS), said = ends ? v.words.slice(0, -ENDS.length).replace(/ · $/, "") : v.words;
  const at = said.indexOf(THEN), first = at < 0 ? said : said.slice(0, at);  // what it is; then what to do
  set(folder, "textContent", v.where);
  if (where.style.getPropertyValue("--least") !== least) where.style.setProperty("--least", least);  // cut no further
  set(place.lastChild, "textContent", ends ? JOIN + ENDS : "");      // of the session, so in no state's colour
  set(words, "className", v.wordsCls); set(words, "textContent", first);  // orange: needs you
  set(more, "className", v.wordsCls.replace("words", "words-more")); set(more, "textContent", said.slice(first.length));
  dotted(waited, v.waited);                                          // an element of its own
  if (!pending) return;                                              // the box of Ctrl+Tab
  if (JSON.stringify(drawnCounts.get(sums) || null) !== JSON.stringify(v.counts)) {  // the counts changed
    const fresh = counts(v.counts);                                  // `+n,-n`
    drawnCounts.set(fresh, v.counts);
    sums.replaceWith(fresh);                                         // in its place
  }
  for (const one of [words, more, waited]) set(one, "hidden", !!v.pending);  // a pending press takes their place
  set(pending, "textContent", v.pending);                            // `r again to restart · esc cancel`
}

/**
 * Write how long someone waits: the dot before it dim, since a dot in a colour is a state; no reader hears it.
 * @param {HTMLElement} el what holds it, orange
 * @param {string} words ` · 3m`, or "" for nothing
 */
export function dotted(el, words) {
  if (el.textContent === words) return;                              // as written already
  el.replaceChildren(...(words ? [mute(span("dim", JOIN)), words.slice(JOIN.length)] : []));
}

/**
 * Set one property only when it differs.
 * @param {object} target an element
 * @param {string} name the property
 * @param {*} value its value
 */
function set(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}
