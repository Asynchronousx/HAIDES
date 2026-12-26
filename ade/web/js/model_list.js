// A long choice of models in the new-session panel: a field to search at its top and the lines under it, eight high.
// First `Auto`, then the ones that were last used, then all of them under a head for each provider, in the CLI's own
// order; with words in the field only those whose name, id or provider holds every word. Where a CLI lists none, the
// field takes a model's name as it is typed. It stands in the open list of `model` (`js/new_values` places it).
// The keys stay in the field: ↑ ↓ (Page up, Page down) move over the lines, ↵ chooses, Esc closes the list alone, Tab
// walks on. The pointer and the keys share one highlight; the wheel moves by a line. Eight lines are ever in the page,
// whatever the list holds: they are written anew where they stand, so that a press never loses the line it is on.
// What there is, what is chosen and what a press does is its owner's (`js/panel_choice`).
import { aloud, many } from "./aloud.js";                            // a number and its word
import { mute, point, write } from "./aria.js";                      // what a reader is told
import { span } from "./look.js";                                    // the look's small builders

export const AUTO = "auto";                                          // the wire's word for no value (model/settings)
const FEW = 3, LINES = 8;                                            // drawn at once: at least, and at most
let s = null;                                                        // the list of the panel that is open

/**
 * What the list is drawn from, asked again at each draw.
 * @typedef {object} Owner
 * @property {function(): {id: string, name: string, group: string}[]} models all of them, in the CLI's order
 * @property {function(): string[]} recent the ids that were last used, the last one first
 * @property {function(): string} chosen the id shown as chosen, or `auto`
 * @property {function(): string} auto the model that `auto` stands for, as a person reads it; "": nobody said
 * @property {function(): boolean} typed whether a name is taken as it is typed: the CLI lists none
 * @property {function(): boolean} asking whether the CLI is asked again now
 * @property {function(string): void} choose a line chosen
 * @property {function(): void} leave Esc: the list is to close
 */

/**
 * The list of a panel that opens; its lines come at the first `draw`.
 * @param {Owner} owner what it shows
 * @returns {{el: HTMLElement, stop: HTMLElement, draw: function(boolean): void}} the whole of it; its field, where the
 *   keys stay; a draw, told whether the list is in sight
 */
export function build(owner) {
  const el = div("model-list"), head = div("model-find"), box = div("model-lines"), more = div("list-more");
  const field = document.createElement("input"), count = span("model-count");  // the words; how many there are
  field.className = "model-field";                                   // read by the menu bar (`js/menu_entries`)
  field.spellcheck = false;                                          // a model's name is no word
  field.autocomplete = "off";
  write(field, { role: "combobox", "aria-expanded": true, "aria-autocomplete": "list" });
  write(box, { role: "listbox", "aria-label": "Models" });
  field.setAttribute("aria-controls", box.id = "model-lines");       // one panel is open at a time
  mute(more);                                                        // each line says its place itself
  head.append(field, count), el.append(head, box, more);             // top to bottom
  s = { owner, field, count, box, more, rows: [], lines: [], at: -1, top: 0, was: false, key: "", high: LINES };
  s.rows = Array.from({ length: LINES }, (_, n) => row(n));          // the eight, for good
  box.append(...s.rows);
  field.addEventListener("input", () => { s.key = ""; draw(true); });  // from the first that matches
  field.addEventListener("keydown", onKey);                          // before the panel's own keys
  box.addEventListener("wheel", (event) => {                         // a line a notch
    turn(Math.sign(event.deltaY)), event.preventDefault();           // kept here: the panel does not scroll
  }, { passive: false });
  return { el, stop: field, draw };                                  // placed by its line
}

/**
 * Draw it; nothing is done while it is out of sight.
 * @param {boolean} shown whether it is in sight
 */
function draw(shown) {
  if (!shown) { s.was = false; s.high = LINES; return; }                             // folded: its next opening begins anew
  const { owner, field } = s, models = owner.models(), chosen = owner.chosen();
  if (!s.was) { field.value = ""; s.key = ""; }                      // the words of the last time are gone
  s.was = true;
  const key = JSON.stringify([field.value, chosen, owner.recent(), owner.auto(), owner.typed(), models.length,
    models.length && models[0].id, models.length && models[models.length - 1].id]);  // what its lines come from
  if (key !== s.key || s.models !== models) {                        // changed, or opened
    const kept = s.key && s.models !== models && s.lines[s.at];      // told anew: the highlight stays where it was
    s.key = key, s.models = models;
    s.lines = linesOf(owner, models, field.value.trim());
    const at = s.lines.findIndex((one) => one.value === (kept ? kept.value : field.value.trim() ? null : chosen));
    s.at = at >= 0 ? at : s.lines.findIndex((one) => one.value !== undefined);  // the chosen one, or the first
    s.top = 0;
    show();                                                          // in sight
  }
  write(field, { placeholder: owner.typed() ? "a model's name" : "search",
    "aria-label": owner.typed() ? "A model's name" : "Search the models" });
  const said = owner.typed() ? "" : owner.asking() ? "asking again…" : many(models.length, "model");  // at its right
  if (s.count.textContent !== said) s.count.textContent = said;
  s.rows.forEach(drawRow);                                           // the eight
  const under = s.lines.slice(s.top + s.high).filter((one) => one.value !== undefined).length;  // heads are not counted
  s.more.textContent = under ? `… ${under} more` : "";
  point(field, s.rows[s.at - s.top] || null);                        // the keys' line, named
}

/**
 * The lines: heads (`{head}`), what can be chosen (`{value, text, dim}`) and a word where nothing is found (`{says}`).
 * @param {Owner} owner what it shows
 * @param {object[]} models all of them
 * @param {string} find what is typed
 * @returns {object[]} in their order
 */
function linesOf(owner, models, find) {
  const words = find.toLowerCase().split(/\s+/).filter(Boolean);     // each is to be in it
  const holds = (one) => words.every((word) => `${one.name} ${one.id} ${one.group}`.toLowerCase().includes(word));
  const known = new Map(models.map((one) => [one.id, one]));         // by its id
  const recent = owner.recent().filter((id) => owner.typed() ? holds({ id, name: "", group: "" }) : known.has(id));
  const lines = [];
  if (owner.typed() && find) lines.push({ value: find, text: find, dim: "as typed" });
  if (!find) lines.push({ value: AUTO, text: "Auto", dim: owner.auto() });  // no value
  if (recent.length && (owner.typed() || !find)) {                   // a search goes through all of them once
    lines.push({ head: "Last used" }, ...recent.filter((id) => id !== find).map((id) => {
      const { name, group } = known.get(id) || { name: id, group: "" };  // one that was typed is its own name
      return { value: id, text: name, dim: group };
    }));
  }
  const groups = new Map();                                          // a provider → its models, in the CLI's order
  for (const one of models.filter(holds)) {
    if (!groups.has(one.group)) groups.set(one.group, []);
    groups.get(one.group).push(one);
  }
  for (const [group, those] of groups) {                             // one that nobody named: its head says all of them
    if (group || recent.length) lines.push({ head: group || "All" });
    lines.push(...those.map((one) => ({ value: one.id, text: one.name, dim: "", group })));
  }
  if (!lines.some((one) => one.value !== undefined)) lines.push({ says: `none has «${find}» in its name` });
  let place = 0;                                                     // of those that can be chosen
  lines.forEach((one) => { if (one.value !== undefined) one.place = ++place; });
  lines.all = place;
  return lines;
}

/**
 * One of the eight, empty: a press on it chooses what stands on it then.
 * @param {number} n its place, from the top
 * @returns {HTMLElement} the line
 */
function row(n) {
  const el = div("model-line");                                      // model_list.css
  el.append(span("model-name"), span("model-dim"));                  // its name | what stands beside it
  const over = () => {                                               // the pointer moved here: the one highlight
    const at = s.top + n;
    if (at !== s.at && s.lines[at] && s.lines[at].value !== undefined) { s.at = at; draw(true); }
  };
  el.addEventListener("pointermove", over);                          // never by a list that moves under it
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay in the field
  el.addEventListener("click", () => { over(); if (s.at === s.top + n) pick(); });
  return el;                                                         // placed for good
}

/**
 * Write one of the eight.
 * @param {HTMLElement} el the line
 * @param {number} n its place
 */
function drawRow(el, n) {
  const one = n < s.high ? s.lines[s.top + n] : undefined, can = Boolean(one) && one.value !== undefined;  // else no press
  const isChosen = can && one.value === s.owner.chosen(), [name, dim] = el.children;
  const cls = ["model-line", one && one.head !== undefined ? "head" : "", one && one.says ? "says" : "",
    isChosen ? "chosen" : "", can && s.top + n === s.at ? "on" : ""].filter(Boolean).join(" ");
  if (el.className !== cls) el.className = cls;
  const words = one ? one.text || one.head || one.says : "", beside = one ? one.dim || "" : "";
  if (name.textContent !== words) name.textContent = words;          // never HTML
  if (dim.textContent !== beside) dim.textContent = beside;
  el.hidden = !one;                                                  // a short list is as high as it is
  if (can) el.dataset.value = one.value; else delete el.dataset.value;  // read by the checks
  const heard = can ? [aloud(one.text), one.dim || one.group].filter(Boolean).join(", ") : null;  // and its provider
  write(el, { role: can ? "option" : "presentation", "aria-selected": can ? isChosen : null, "aria-label": heard,
    "aria-posinset": can ? one.place : null, "aria-setsize": can ? s.lines.all : null });
}

/**
 * The list opened: as many of its lines as there is room for, three at least; it keeps that height until it is closed,
 * whatever is typed.
 * @param {number} spare px that are left, or that it is too high by when negative
 */
export function high(spare) {
  if (!s || !s.was) return;                                          // not this one
  const line = s.rows.find((el) => !el.hidden).getBoundingClientRect().height;
  s.high = Math.max(FEW, Math.min(LINES, s.high + Math.floor(spare / line)));  // it was drawn with `high` of them
  show(), draw(true);
  s.box.style.minHeight = "";
  s.box.style.minHeight = `${s.box.offsetHeight}px`;
}

/**
 * The keys of the field.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const by = { ArrowDown: 1, ArrowUp: -1, PageDown: s.high - 1, PageUp: 1 - s.high }[event.key];  // lines on, or back
  if (event.altKey || event.ctrlKey || event.metaKey) return;        // a chord
  if (by) step(by);
  else if (event.key === "Enter") pick();                            // the line, never a start
  else if (event.key === "Escape") s.owner.leave();                  // the list, never the panel
  else return;                                                       // typing; Tab is the fold's
  event.preventDefault();                                            // no cursor
  event.stopPropagation();                                           // the panel never sees it
}

/** The line that has the highlight is chosen; nothing where none is. */
function pick() {
  const one = s.lines[s.at];
  if (one && one.value !== undefined) s.owner.choose(one.value);     // its owner's
}

/**
 * The highlight so many lines on, held at the ends; heads are passed over.
 * @param {number} by lines, back when negative
 */
function step(by) {
  const way = Math.sign(by), last = s.lines.length - 1;              // the way it goes
  let at = Math.max(0, Math.min(last, s.at + by));                   // as far as there is something
  while (s.lines[at] && s.lines[at].value === undefined) at += way;  // past a head
  if (!s.lines[at]) at = s.at;                                       // the first line under the first head: it stays
  s.at = at;
  show(), draw(true);
}

/** Bring the highlight into sight, with the head right above it. */
function show() {
  const head = s.at > 0 && s.lines[s.at - 1].value === undefined ? 1 : 0;  // whose it is, or what stands above it
  if (s.at - head < s.top) s.top = Math.max(0, s.at - head);
  if (s.at >= s.top + s.high) s.top = s.at - s.high + 1;
}

/**
 * A turn of the wheel: the lines move by one, the highlight with them.
 * @param {number} by +1 or -1
 */
function turn(by) {
  const top = Math.max(0, Math.min(s.lines.length - s.high, s.top + by));  // held at the ends
  if (top === s.top) return;                                         // nothing to move
  s.at += top - s.top, s.top = top;                                  // it stays under the pointer
  if (s.lines[s.at].value === undefined) s.at += s.at + 1 < s.lines.length ? 1 : -1;  // on a head: the one beside it
  show(), draw(true);
}

/**
 * A block.
 * @param {string} cls its class
 * @returns {HTMLElement} the element
 */
function div(cls) {
  const el = document.createElement("div");
  el.className = cls;                                                // model_list.css
  return el;
}
