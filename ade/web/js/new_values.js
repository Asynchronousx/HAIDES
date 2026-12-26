// The values of New session's box: `in ~/guide ▾`, `with ✳ personal ▾` over the prompt, `model Auto ▾`,
// `edits this folder ▾` under it. A value is a word with a chevron; a press opens its list in the box, under its own
// line, one at a time; a choice closes it, writes the word and gives the keys back to the prompt. What a value says and
// offers is its owner's (`Value`): this module draws it, opens and closes its list, and holds the keys on both.
// On a value ← → go along its line, ↑ ↓ to the line above or below, ↵ and space open it and close it again. In an open
// list the arrows move a light and ↵, space or a press takes what it is on; Esc closes it, the keys on its value. Tab
// walks everything in reading order (`js/new_keys`) and closes the list it leaves. A list can be its owner's own element
// in the place of boxes (`own`: the folders, a long choice of models), with one stop for the keys.
// A value that does not fit loses its middle, whole in its hint; past that the line breaks between two values
// (panel_new.css). A value that is `still` can only be read: dim, no chevron.
import { aloud } from "./aloud.js";                                  // two values, heard
import { point, write } from "./aria.js";                            // what a reader is told
import { icon, span } from "./look.js";                              // the look's small builders
import { fitMiddle } from "./middle_cut.js";                         // a word that loses its middle

/**
 * One value, as its owner gives it. Every function is asked again at each draw.
 * @typedef {object} Value
 * @property {string} name its `data-row`, read by the checks
 * @property {boolean} [top] over the prompt; left out: under it
 * @property {function(): boolean} offered whether it is there now
 * @property {string} word the dim word before it
 * @property {function(): string} value what a start runs with, in words
 * @property {function(): string} [said] the same as it is heard, and as its hint says it
 * @property {function(): (HTMLElement|null)} [mark] a sign before the value
 * @property {function(): boolean} [still] whether it can only be read now
 * @property {function(): void} [opened] called each time it opens, before it is drawn
 * @property {function(): void} [closed] called once its list is closed
 * @property {boolean} [writes] whether a key that writes opens it, and lands in it
 * @property {Row[]} rows what its list holds, in order
 */

/**
 * One row of boxes in a list.
 * @typedef {object} Row
 * @property {string} name its `data-row`
 * @property {string} [head] a dim word over it
 * @property {string} label its name to a reader
 * @property {function(): Box[]} boxes what there is to choose; none: the row is not drawn
 * @property {function(): string} chosen the `value` of the one shown as chosen
 * @property {function(string): (boolean|void)} choose one taken; true: nothing more is done here
 * @property {string} [then] the row that has the keys next, where it is there; left out: the list closes
 * @property {{el: HTMLElement, stop: HTMLElement, draw: function(boolean): void, offered: function(): boolean}} [own]
 *   an element of its owner's in the place of all these but the name: it, where its keys go, its draw (whether it is in
 *   sight), whether it is there now
 */

/**
 * One box: its value, its words, and what may stand beside them.
 * @typedef {object} Box
 * @property {string} value what `choose` is given
 * @property {string} text its words
 * @property {string} [said] the same as heard and as its hint, where its sign says a part of it
 * @property {function(): (HTMLElement|null)} [mark] a sign before them
 * @property {string} [dim] a dim word after them
 */

let s = null;                                                        // the values, for the panel that is open

/**
 * The values of a panel that opens, every list closed; drawn at the next `draw`.
 * @param {Value[]} values in their order
 * @param {{lines: HTMLElement[], under: HTMLElement[], prompt: HTMLElement, changed: function(): void,
 *   listed: function(): void}} at the two lines and the places of their lists, the one over the prompt first; the
 *   prompt; called once something was chosen; called once a list opened or closed
 */
export function build(values, { lines, under, prompt, changed, listed }) {
  s = { values: values.map(made), open: null, lines, under, prompt, changed, listed };
  for (const one of s.values) {                                      // in their order, before what ends the line
    const at = one.value.top ? 0 : 1;
    lines[at].insertBefore(one.el, lines[at].querySelector(".new-acts"));
    under[at].append(one.list);
  }
  const mine = s, again = new ResizeObserver(() => { if (s === mine) fit(); });  // another width: cut again
  for (const line of lines) again.observe(line);
}

/** Draw every value and the open list, each part when what it is drawn from changed. */
export function draw() {
  if (!s) return;                                                    // no panel yet
  const held = document.activeElement;                               // who has the keys, before anything goes
  if (s.open && (!s.open.value.offered() || still(s.open))) s.open = null;  // its list went with it
  s.values.forEach(drawValue);
  for (const one of s.values) one.rows.forEach((row) => drawRow(row, one));
  s.under.forEach((el, at) => { el.hidden = !s.open || Boolean(s.open.value.top) !== (at === 0); });  // the line's place
  fit();
  giveOn(held);                                                      // the keys are never left on what is not there
}

/** @returns {?string} the name of the value whose list is open; null: none */
export function isOpen() {
  return s && s.open ? s.open.value.name : null;
}

/**
 * Open a value's list, the one that was open closed.
 * @param {string} name the value's
 * @param {boolean} [keys] the keys go into it (left out: yes)
 */
export function open(name, keys = true) {
  const one = s.values.find((each) => each.value.name === name);
  if (!one || s.open === one || !one.value.offered() || still(one)) return;  // open already, or nothing to open
  const before = s.open;
  s.open = one;                                                      // one at a time
  if (before && before.value.closed) before.value.closed();
  for (const row of one.rows) row.lit = null;                        // the light begins on what is chosen
  if (one.value.opened) one.value.opened();                          // it may ask anew for what it shows
  draw();
  s.listed();                                                        // as high as there is room for
  if (keys) into(one);
}

/**
 * Close the open list, if there is one.
 * @param {string} [to] who has the keys then: `value`, `prompt`; left out: they stay where they are
 * @returns {boolean} whether one was open
 */
export function close(to = "") {
  if (!s || !s.open) return false;
  const one = s.open;
  s.open = null;
  if (to === "value") one.el.focus({ preventScroll: true });         // before its list goes from under the keys
  if (to === "prompt") s.prompt.focus();
  draw();
  if (one.value.closed) one.value.closed();
  s.listed();
  return true;
}

/**
 * Something was taken in an open list: what is said changes, then the row that comes after it has the keys, or the list
 * closes and the prompt has them.
 * @param {string} [then] the next row's name
 */
export function taken(then = "") {
  draw();
  const next = s.open && s.open.rows.find((r) => r.row.name === then && !r.el.hidden);  // the effort after a model
  if (next) next.stop.focus();
  else close("prompt");
  s.changed();                                                       // the panel draws what follows from it
}

/** @returns {{value: object, el: HTMLElement, stops: HTMLElement[]}[]} each value there is, with what is open under it */
export function stops() {
  return s.values.filter((one) => one.el.isConnected && !one.el.hidden && one.el.tabIndex >= 0).map((one) => ({
    top: Boolean(one.value.top), el: one.el,
    stops: s.open === one ? one.rows.filter((r) => !r.el.hidden).map((r) => r.stop) : [] }));
}

/**
 * A value's elements, built once.
 * @param {Value} value as its owner gives it
 * @returns {object} `{value, el, word, list, rows}`
 */
function made(value) {
  const el = div("choice-fold"), list = div("choice-list");          // the value; its rows
  el.dataset.row = list.dataset.of = value.name;                     // read by the checks
  el.append(span("choice-word", value.word), span("choice-mark"), span("choice-value"), icon("chevron-down"));
  write(el, { role: "button" });
  const one = { value, el, list, rows: value.rows.map((row) => ({ row, el: row.own ? row.own.el : boxes(row), lit: null })) };
  for (const r of one.rows) {
    r.stop = r.row.own ? r.row.own.stop : r.el;                      // what has the keys of it
    if (!r.row.own) r.el.addEventListener("keydown", (event) => onRow(event, one, r));
    list.append(r.el);
  }
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the focus moves by what the press does
  el.addEventListener("click", () => press(one, "prompt"));
  el.addEventListener("keydown", (event) => onValue(event, one));
  return one;
}

/**
 * An empty row of boxes.
 * @param {Row} row as its owner gives it
 * @returns {HTMLElement} its place; the boxes come at the first draw
 */
function boxes(row) {
  const el = div("choice-inner");
  el.dataset.row = row.name;                                         // read by the checks
  el.tabIndex = 0;                                                   // one stop, whatever it holds
  write(el, { role: "radiogroup", "aria-label": row.label });
  if (row.head) el.append(span("choice-head", row.head));
  el.append(span("choice-end"));
  el.addEventListener("focus", () => el.querySelector(".lit")?.scrollIntoView({ block: "nearest" }));
  return el;
}

/**
 * A press on a value: its list opens with the keys in it, or closes.
 * @param {object} one the value
 * @param {string} back who has the keys once it closed
 */
function press(one, back) {
  if (s.open === one) close(back); else open(one.value.name);
}

/** The keys into an open list: its first row that is there. */
function into(one) {
  const row = one.rows.find((r) => !r.el.hidden);
  if (row) row.stop.focus({ preventScroll: true });
}

/** @returns {boolean} whether a value can only be read now */
function still(one) {
  return Boolean(one.value.still && one.value.still());
}

/**
 * A value: its word, its sign, whether its list is open.
 * @param {object} one as `made` gives it
 */
function drawValue(one) {
  const { value, el } = one, there = value.offered();
  el.hidden = !there;
  if (!there) return;                                                // nothing of it is drawn
  const words = value.value(), only = still(one), on = s.open === one, mark = value.mark ? value.mark() : null;
  const [, sign, word, chevron] = el.children, key = JSON.stringify([words, mark && mark.outerHTML]);
  if (el.dataset.drawn !== key) {                                    // changed
    el.dataset.drawn = key;
    sign.replaceChildren(...(mark ? [mark] : []));
    word.textContent = word.dataset.whole = words;                   // whole: `fit` cuts it
  }
  const heard = value.said ? value.said() : words;                   // its sign says a part of it
  if (el.title !== heard) el.title = heard;                          // whole, whatever is cut
  chevron.toggleAttribute("hidden", only);
  el.classList.toggle("choice-still", only);
  el.classList.toggle("open", on);
  el.tabIndex = only ? -1 : 0;                                       // the keys pass what can only be read
  write(el, { "aria-label": `${value.word}, ${aloud(heard)}`, "aria-expanded": only ? null : on,
    "aria-disabled": only || null });
}

/** Cut each value in its middle as far as its line asks for: all whole first, for they share the room. */
function fit() {
  if (!s) return;
  const words = s.values.filter((one) => !one.el.hidden).map((one) => one.el.querySelector(".choice-value"));
  for (const el of words) el.textContent = el.dataset.whole;
  for (const el of words) if (el.scrollWidth > el.clientWidth) fitMiddle(el, "", el.dataset.whole, "");
}

/**
 * One row of an open list: hidden while the list is closed, or with nothing to choose.
 * @param {object} r `{row, el, stop, lit}`
 * @param {object} one the value it stands under
 */
function drawRow(r, one) {
  const { row, el } = r, on = s.open === one;
  if (row.own) {                                                     // its owner's
    el.hidden = !on || !row.own.offered();
    return row.own.draw(!el.hidden);
  }
  const all = on ? row.boxes() : [], chosen = on ? row.chosen() : "", end = el.lastChild;
  el.hidden = !all.length;
  if (!all.length) return;
  if (!all.some((b) => b.value === r.lit)) r.lit = (all.find((b) => b.value === chosen) || all[0]).value;  // on it
  const key = JSON.stringify([all.map((b) => [b.value, b.text, b.dim]), chosen]);
  if (end.dataset.drawn !== key) {                                   // else only the light moved
    end.dataset.drawn = key;
    end.replaceChildren(...all.map((b) => box(b, b.value === chosen, one, r)));
  }
  for (const each of end.children) each.classList.toggle("lit", each.dataset.value === r.lit);
  point(el, end.querySelector(".lit"));                              // the row has the keys: it names the one lit
}

/**
 * One box: a press takes it.
 * @param {Box} b what it is
 * @param {boolean} chosen drawn as the chosen one
 * @param {object} one the value
 * @param {object} r its row
 * @returns {HTMLElement} the box
 */
function box(b, chosen, one, r) {
  const el = span(`choice-btn${chosen ? " chosen" : ""}`), mark = b.mark ? b.mark() : null, words = span("choice-text", b.text);
  el.append(...(mark ? [mark] : []), words, ...(b.dim ? [span("choice-dim", b.dim)] : []));
  el.dataset.value = b.value;                                        // read by the checks
  el.title = b.said || b.text;                                       // whole, whatever is cut
  const heard = [aloud(b.said || b.text), b.dim].filter(Boolean).join(", ");  // its words, and what it lacks
  write(el, { role: "radio", "aria-checked": chosen, "aria-label": heard === el.textContent ? null : heard });
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the focus moves by what the press does
  el.addEventListener("click", () => take(one, r, b.value));
  return el;
}

/**
 * A box taken, by the pointer or by a key.
 * @param {object} one the value
 * @param {object} r its row
 * @param {string} value the box's
 */
function take(one, r, value) {
  r.lit = value;
  if (r.row.choose(value) !== true) taken(r.row.then);               // true: its owner goes on by itself
}

/**
 * The keys stay in the panel: from a row or a value that went to its value, or to the prompt.
 * @param {Element} held what had them before the draw
 */
function giveOn(held) {
  const one = s.values.find((each) => each.el === held || each.list.contains(held));  // one of these
  if (!one || (!held.closest("[hidden]") && held.tabIndex >= 0)) return;  // none, or still there
  (!one.el.hidden && one.el.tabIndex >= 0 ? one.el : s.prompt).focus();
}

/**
 * The keys of a value that has them, but Tab and the arrows between the stops (`js/new_keys`).
 * @param {KeyboardEvent} event the key
 * @param {object} one the value
 */
function onValue(event, one) {
  if (event.ctrlKey && !event.getModifierState("AltGraph") || event.metaKey) return;  // a chord: the window's
  if (event.key === "Enter" || event.key === " ") press(one, "value");  // as a press does
  else if (event.key === "ArrowDown" && s.open === one) into(one);   // into the list under it
  else if (one.value.writes && writes(event)) {                      // the field has the keys at the key's press: its
    if (s.open === one) into(one); else open(one.value.name);        // character lands there, a dead key's too
    return void event.stopPropagation();                             // never kept from the browser
  } else return;                                                     // the stops', the panel's
  event.preventDefault();                                            // no scroll
  event.stopPropagation();                                           // the panel never starts by it
}

/** @returns {boolean} whether a key puts a character in a field: a letter, a dead key, an input method's */
function writes(event) {
  return (event.key.length === 1 && !(event.altKey && !event.getModifierState("AltGraph"))) || event.key === "Dead"
    || event.key === "Process" || event.isComposing;
}

/**
 * The keys of a row of boxes: the arrows move the light, ↵ and space take what it is on.
 * @param {KeyboardEvent} event the key
 * @param {object} one the value
 * @param {object} r its row
 */
function onRow(event, one, r) {
  if (event.ctrlKey || event.metaKey || event.altKey) return;        // a chord: the window's
  const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key], key = event.key;
  if (key === "Enter" || key === " ") take(one, r, r.lit);
  else if (by && (key === "ArrowUp" || key === "ArrowDown") && beside(one, r, by)) beside(one, r, by).stop.focus();
  else if (by) step(r, by);
  else return;                                                       // Tab: the stops'; Esc: the panel's
  event.preventDefault();
  event.stopPropagation();
}

/** @returns {?object} the row of the same list over this one or under it, or nothing */
function beside(one, r, by) {
  const there = one.rows.filter((each) => !each.el.hidden);
  return there[there.indexOf(r) + by];
}

/**
 * The light one box on or back, held at the row's ends.
 * @param {object} r the row
 * @param {number} by +1 or -1
 */
function step(r, by) {
  const all = [...r.el.lastChild.children], at = all.findIndex((el) => el.dataset.value === r.lit);
  const next = all[Math.max(0, Math.min(all.length - 1, at + by))];
  r.lit = next.dataset.value;
  for (const el of all) el.classList.toggle("lit", el === next);
  point(r.el, next);                                                 // heard
  next.scrollIntoView({ block: "nearest" });                         // in a list that is higher than its place
}

/**
 * A block.
 * @param {string} cls its class
 * @returns {HTMLElement} the element
 */
function div(cls) {
  const el = document.createElement("div");
  el.className = cls;                                                // panel_new.css
  return el;
}
