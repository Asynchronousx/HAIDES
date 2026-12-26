// A menu at a point (the Files rows' own, `js/files_menu`; the session rows', `js/sessions_menu`; the pages a
// session published, `js/artifacts`): one box fixed over the page, its top-left corner at the point given, moved
// left and/or up by what it needs to stay whole inside a box (the window by default, `--s6` from its edges; a peeked
// bar when the caller says so, the window again when the menu does not fit in it). It knows nothing of what its
// entries do: each comes as `{label, run}`, a rule between two groups as `null`; text only, but for a sign the
// caller drew (`mark`) before the words and another (`end`) at the line's end, and a `hint` under a resting pointer.
// A menu whose sheet gives it a bound (`kind`) scrolls, and the keys keep the lit entry in sight. An entry may stay
// (`stay`): choosing it does not close the menu, and its `run` is handed a function that rewrites that entry's words
// while the menu is open (a press asked twice); its `room`, the longest words it will show, is laid out from the
// start (menu.css), so that the box never changes size; what takes a sentence is said under the entry instead (the
// second function `run` is handed, `js/said_under`), and the box grows downwards. Its `key`, a value of the key map (`pin`, `page:new`), draws the
// key that does the same at the right, as the map is at the opening; one that has no key draws nothing. While it is open it holds the keys, before the page's other
// listeners (a window capture listener): ↑ ↓ light an entry and stop at the ends, ↵ runs the lit one, Esc closes, a
// chord of `state.window_keys` closes it and goes on (the key map then acts on it, as anywhere), and every other key
// does nothing. The first entry is lit at a keyboard opening; none at a pointer opening until the pointer or an
// arrow lights one. A press anywhere else (its down, up and click) closes it and does nothing more; the
// `contextmenu` of a right press is never held, so a right press on another row closes this menu and opens that
// row's. The window's blur, a resize and a change of the zoom close it too. The focus goes to the box at the opening
// and back where it was at the closing: the element focused before the press that opened it (read at every press by
// one capture listener, before the press moves the focus) or, at a keyboard opening, the one focused then. The
// caller hears every closing, whatever closed it. A `plain` entry is words between the others: neither the pointer nor a
// key lights it, and a reader has them from the entries' own (`said`). A menu that follows the pushes is drawn again in
// its place (`redraw`), the lit entry kept by its `id`. A screen reader is given a menu with the name the caller gives it
// (what its entries act on) and the entry that is lit.
import { aloud } from "./aloud.js";                                  // a key's sign, in a word
import { point, write } from "./aria.js";                            // what a reader is told
import { chordWord } from "./keymenu.js";                            // a key as drawn
import { isWindowChord } from "./keys.js";                           // the chords that act from anywhere
import { span } from "./look.js";                                    // an entry's words, its end
import { forgetUnder, sayUnder } from "./said_under.js";             // what a first press says, under its entry
import { getState, subscribe } from "./store.js";                    // the window's chords; the zoom, as pushed

const PRESSES = ["pointerdown", "pointerup", "mousedown", "mouseup", "click"];  // a press elsewhere, whole
const SEEN_MS = 500;                                                 // by then a line that came is read
const s = {                                                          // the module's page-local state
  box: null, open: false, items: [], lit: -1,                        // the box; its entries as drawn; the lit one
  at: null, options: {},                                             // where it was asked to stand, and how
  back: null, down: null, swallow: false, onClose: null, zoom: null, // the focus to give back; a press elsewhere
};

/**
 * Build the box once; hold the keys and the presses while it is open; follow the zoom.
 */
export function mount() {
  s.box = document.createElement("div");                             // the menu's box
  s.box.className = "popup-menu";                                    // menu.css
  s.box.tabIndex = -1;                                               // takes the focus while open
  write(s.box, { role: "menu" });                                    // read as a menu
  s.box.hidden = true;                                               // until a menu opens
  s.box.addEventListener("pointerleave", () => light(-1));           // the pointer gone: nothing lit by it
  document.body.append(s.box);                                       // fixed over the page
  document.addEventListener("pointerdown", () => { if (!s.open) s.down = document.activeElement; }, true);  // before it
                                                                     // moves; a press in the menu moves nothing
  window.addEventListener("keydown", onKey, true);                   // before every other listener of the page
  for (const kind of PRESSES) window.addEventListener(kind, onPointer, true);  // a press elsewhere, consumed whole
  for (const kind of ["blur", "resize"]) window.addEventListener(kind, () => close(true));  // the window moved on
  subscribe(follow);                                                 // a change of the zoom closes it
}

/**
 * Open a menu: its entries drawn, placed at `at`, the focus taken. A menu open already is replaced (the focus to give
 * back stays the first one's).
 * @param {Array<?{label: string, run: function(function(string): void, function(string): void): void, stay?: boolean, room?: string,
 *   mark?: Element, end?: Element, hint?: string, said?: string,
 *   key?: string, id?: string, cls?: string, plain?: boolean}>} entries the entries in order; `null` draws a rule;
 *   `stay` keeps the menu open at its choice, `room` its longest words; `mark` and `end` as above; `said` its words to a reader, where
 *   the drawn ones are not enough; `hint` its own, for the pointer; `key` what it does, in the key map; `id` its
 *   name between two draws, `cls` a class of its own, `plain` words that nobody presses
 * @param {{x: number, y: number}} at the box's top-left corner wanted, in the window's pixels
 * @param {{within?: DOMRect, keyboard?: boolean, right?: boolean, onClose?: function(): void, name?: string, kind?: string}} [options]
 *   the box to stay inside (none: the window), a keyboard opening (the first entry lit), `at.x` the box's right edge,
 *   what to call at the closing,
 *   the menu's name to a reader, a class of its own
 */
export function open(entries, at, options = {}) {
  const fresh = !s.open;                                             // a first menu, or one replaced
  const back = fresh ? (options.keyboard || !s.down ? document.activeElement : s.down) : s.back;  // before the press
  close(false);                                                      // the one before, if any, said closed
  s.down = null;                                                     // used: a later press records its own
  s.box.className = options.kind ? `popup-menu ${options.kind}` : "popup-menu";  // its own width, where it has one
  fill(entries);                                                     // drawn whole
  write(s.box, { "aria-label": options.name || null });              // what its entries act on
  Object.assign(s, { open: true, at, options, back, onClose: options.onClose || null });
  s.box.hidden = false;                                              // shown, so that it can be measured
  place();                                                           // whole inside its box
  light(options.keyboard ? 0 : -1);                                  // the first at a keyboard opening, else none
  s.box.focus({ preventScroll: true });                              // the keys come here
}

/**
 * Draw the entries of the open menu again, in its place, the lit one still lit where it is still there; nothing when no
 * menu is open. A press on its way when another entry comes to stand there was not meant for that one (`SEEN_MS`).
 * @param {Array<?object>} entries as `open` takes them, each with its `id`
 */
export function redraw(entries) {
  if (!s.open) return;                                               // closed meanwhile
  const stood = s.items.map((item) => item.id), lit = stood[s.lit];  // by their names: their places may be others
  fill(entries);                                                     // whole
  s.items.forEach((item, at) => { if (item.id !== stood[at]) item.came = performance.now(); });  // where another was
  place();                                                           // its size may be another
  light(lit === undefined ? -1 : s.items.findIndex((item) => item.id === lit));  // or none, when it went
}

/**
 * The box's lines, from the top.
 * @param {Array<?object>} entries as `open` takes them
 */
function fill(entries) {
  s.items = [];                                                      // the entries, in the keys' order
  s.box.replaceChildren(...entries.map((entry) => (!entry ? rule() : entry.plain ? words(entry) : line(entry))));
}

/**
 * Words between the entries: no entry, for the pointer and the keys.
 * @param {{label: string}} entry as `open` takes it
 * @returns {HTMLElement} the line
 */
function words({ label }) {
  const el = document.createElement("div");                          // one line
  el.className = "popup-plain";                                      // its menu's sheet
  el.textContent = label;                                            // as worded
  return write(el, { "aria-hidden": "true" });                       // an entry says it to a reader
}

/**
 * Close the menu: its box hidden and emptied; the focus given back when `back`; the caller told.
 * @param {boolean} [back] give the focus back where it was
 */
export function close(back = true) {
  if (!s.open) return;                                               // closed already
  s.open = false;                                                    // from now on
  s.box.hidden = true;                                               // gone
  s.box.replaceChildren();                                           // nothing of it left in the page
  const was = s.back, told = s.onClose;                              // the focus before; who listens
  Object.assign(s, { items: [], lit: -1, back: null, onClose: null });  // used
  if (back && was && was.isConnected && typeof was.focus === "function") was.focus({ preventScroll: true });
  if (told) told();                                                  // the caller's own state follows
}

/**
 * One entry: its words; the pointer over it lights it, a click runs it; a staying entry's longest words laid out too.
 * @param {object} entry the entry, as `open` takes it
 * @returns {HTMLElement} the line
 */
function line(entry) {
  const at = s.items.length;                                         // its place in the keys' order
  const el = document.createElement("div");                          // one line
  el.className = entry.cls ? `popup-line ${entry.cls}` : "popup-line";  // raised when lit (menu.css)
  write(el, { role: "menuitem" });                                   // read as an entry
  if (entry.said) write(el, { "aria-label": entry.said });           // its words, whole
  el.textContent = entry.label;                                      // as worded
  if (entry.end !== undefined) {                                     // its sign, its words, its end, on one line
    const end = span("popup-end");                                   // at the right
    end.append(entry.end);                                           // an icon
    el.replaceChildren(...(entry.mark ? [entry.mark] : []), span("popup-words", entry.label), end);  // left to right
  }
  const word = entry.key ? chordWord(getState().keys, entry.key) : "";  // as the key map is now; or it has none
  if (word || (entry.mark && entry.end === undefined)) keyed(el, entry, word);  // its sign, its words, the key
  if (entry.hint) el.title = entry.hint;                             // more of it, at a rest of the pointer
  if (entry.room) (el.querySelector(".popup-words") ?? el).dataset.room = entry.room;  // its longest words take their
                                                                     // room (menu.css)
  el.addEventListener("pointermove", () => { if (s.lit !== at) light(at); });  // under the pointer: lit
  el.addEventListener("click", (event) => {                          // inside the click: the act's gesture
    if (!(event.timeStamp - s.items[at].came < SEEN_MS)) choose(at);  // never for what stood there a moment ago
  });
  s.items.push({ el, id: entry.id, run: entry.run, stay: !!entry.stay });  // in order
  return el;                                                         // placed by `open`
}

/**
 * An entry that a key does too, or one with a sign of its own: the sign, the words, then the key at the right, dim and the
 * first to give way. A reader hears the words as its name and the key after them.
 * @param {HTMLElement} el the line
 * @param {object} entry the entry, as `open` takes it
 * @param {string} word its key, as drawn; "" where it has none
 */
function keyed(el, entry, word) {
  el.classList.add("keyed");                                         // on one line (menu.css)
  el.replaceChildren(...(entry.mark ? [entry.mark] : []), span("popup-words", entry.label),
    ...(word ? [span("popup-key", word)] : []));                     // left to right
  write(el, { "aria-label": entry.said || entry.label, "aria-description": word ? aloud(word) : null });  // never read as one word
}

/**
 * The rule between two groups.
 * @returns {HTMLElement} the rule
 */
function rule() {
  const el = document.createElement("div");                          // one line of `--line`
  el.className = "popup-rule";                                       // menu.css
  return write(el, { role: "separator" });                           // placed by `open`; never an entry
}

/**
 * The box's place: its top-left corner, or its top-right one with `right`, where it was asked for, moved left and/or up
 * to stay whole inside `within` (or the window when it is none, or when the menu does not fit in it), `--s6` from its
 * edges.
 */
function place() {
  const { at, options: { within, right } } = s;                      // as `open` was told
  const gap = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--s6")) || 0;  // at the zoom
  const w = s.box.offsetWidth, h = s.box.offsetHeight;               // the menu as drawn
  const view = document.documentElement;                             // the window's own box
  const fits = within && within.width >= w + 2 * gap && within.height >= h + 2 * gap;  // room in the given box
  const room = fits ? within : { left: 0, top: 0, right: view.clientWidth, bottom: view.clientHeight };
  s.box.style.left = `${Math.max(room.left + gap, Math.min(right ? at.x - w : at.x, room.right - gap - w))}px`;  // moved left if needed
  s.box.style.top = `${Math.max(room.top + gap, Math.min(at.y, room.bottom - gap - h))}px`;   // moved up if needed
}

/**
 * Light one entry (or none with -1), the others unlit.
 * @param {number} at its place, or -1
 */
function light(at) {
  s.lit = at;                                                        // where the keys are
  s.items.forEach((item, i) => item.el.classList.toggle("lit", i === at));  // one at most
  point(s.box, at < 0 ? null : s.items[at].el);                      // the one ↵ runs, to a reader
}

/**
 * An entry chosen: the menu closes with the focus back where it was, then the entry runs (still inside the click's
 * or the key's handler). A staying entry runs with the menu left open, handed the rewrite of its own words.
 * @param {number} at its place
 */
function choose(at) {
  const item = s.items[at];                                          // read before the close empties the list
  if (item && item.stay) return void item.run((words) => relabel(item, words), (words) => under(item, at, words));  // open still; its words its own
  close(true);                                                       // the keys back where they were
  if (item) item.run();                                              // the act
}

/**
 * A staying entry's new words, while its menu is open (a call after the close does nothing).
 * @param {{el: HTMLElement}} item the entry as drawn
 * @param {string} words its words now
 */
function relabel(item, words) {
  if (!s.open || !s.items.includes(item)) return;                    // closed, or another menu
  const own = item.el.querySelector(".popup-words");                 // beside its key, where it has one
  (own ?? item.el).textContent = words;                              // its key stays
  if (own) write(item.el, { "aria-label": words });                  // as drawn
  item.el.classList.toggle("twice", words !== item.label);           // other words: it waits for a second press
}

/**
 * What a first press on a staying entry says under it, while the menu is open; "" once that is over.
 * @param {{el: HTMLElement}} item the entry as drawn
 * @param {number} at its place, for the second press
 * @param {string} words the sentence, or ""
 */
function under(item, at, words) {
  if (!s.open || !s.items.includes(item)) return;                    // closed, or another menu
  if (words) sayUnder(item.el, words, () => choose(at)); else forgetUnder(s.box);
}

/**
 * A key while the menu is open: a window chord closes it and goes on; every other key is held here: Esc closes,
 * ↓ ↑ light and stop at the ends, ↵ runs the lit entry, any other does nothing.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!s.open) return;                                               // the page's keys as always
  if (isWindowChord(event)) return void close(true);                 // closed; the key map acts
  event.preventDefault();                                            // nothing typed, nothing scrolled
  event.stopImmediatePropagation();                                  // no session, no panel, no key map
  const last = s.items.length - 1;                                   // the lowest entry
  if (event.key === "Escape") return void close(true);               // the focus back where it was
  if (event.key === "Enter" && event.repeat) return;                 // held down: one press, never a second
  if (event.key === "Enter") return void (s.lit >= 0 && choose(s.lit));  // the lit entry, inside the key's handler
  if (event.key === "ArrowDown") light(s.lit < 0 ? 0 : Math.min(s.lit + 1, last));  // down; the end stays
  if (event.key === "ArrowUp") light(s.lit < 0 ? last : Math.max(s.lit - 1, 0));    // up; the top stays
  if (s.lit >= 0) s.items[s.lit].el.scrollIntoView({ block: "nearest" });  // in sight, in a menu that scrolls
}

/**
 * Every press while the menu is open: one in the box is its own; one anywhere else closes it at its down and is
 * consumed whole (down, up, click), so that it does nothing else.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  if (event.type === "pointerdown") s.swallow = s.open && !s.box.contains(event.target);  // a press elsewhere
  if (!s.swallow) return;                                            // the menu's own, or none open
  if (event.type === "pointerdown") close(true);                     // gone at the press; a menu its right press
                                                                     // opens afterwards stays
  event.preventDefault();                                            // no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
}

/**
 * Every push: a change of the zoom closes the menu (it was placed at the old one).
 * @param {object} state `model/state.State`
 */
function follow(state) {
  const zoom = state.settings ? state.settings.vars["--zoom"] : null; // the pushed factor
  if (s.zoom !== null && zoom !== s.zoom) close(true);               // placed at the old zoom
  s.zoom = zoom;                                                     // kept for the next push
}
