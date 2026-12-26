// The session list as a screen reader hears it, written over what `js/sessions` drew: the list and its rows, each row's
// place among the sessions, the one in front, and the row the keys are on. The keys stay on `#sessions`, or in the
// filter's field, or on the list itself (the browser makes it a stop of Tab while it scrolls); the one that has them
// names that row. What a row says is `js/row_said`'s, written with the row.
// A list of choices may hold no control: in the edit mode, and while a name is a field, the rows hold a field, a pin, a
// trash and arrows, so the list is a grid then, each of a row's lines a cell of it.
// The sessions, the agent view's row, what the filter offers and the hidden entries it found are four kinds, each
// counted by itself: a session's place is where it stands among them. A folded list is on the page for nobody.
// The field names a row only after ↑ or ↓ (`stepped`): while the person types, the reader stays with the text.
import { idOf, listed, point, write } from "./aria.js";              // the one way to write it
import * as edit from "./edit.js";                                   // the mode; a name that is a field
import { KEY as VIEW } from "./view_row.js";                         // the agent view's row

const NAME = "Sessions";                                             // the list's, and what holds it
const KINDS = [".row", `.row[data-key="${VIEW}"]`, ".filter-folder, .filter-folders-more", ".filter-hidden"];
const parts = { region: null, rows: null, body: null, field: null };  // `#sessions`, `.rows`, what scrolls in it; the
                                                                     // filter's field
let steps = false;                                                   // the field's last key moved over the rows

/**
 * Name what stays, once, and follow what changes with no push: the edit mode, a name that becomes a field or a name.
 * @param {HTMLElement} region `#sessions`, its parts built
 */
export function mount(region) {
  const rows = region.querySelector(".rows");                        // as `js/sessions` placed them
  Object.assign(parts, { region, rows, body: rows.querySelector(".list-body"),
    field: region.querySelector(".filter-field") });                 // kept for every draw
  write(region, { role: "group", "aria-label": NAME });              // what holds the keys
  write(parts.field, { role: "combobox", "aria-autocomplete": "list", "aria-expanded": true,
    "aria-controls": idOf(parts.body) });                            // a field whose arrows move in the list
  for (const kind of ["ade:edit", "ade:rename"]) document.addEventListener(kind, () => draw());  // a grid, or not
}

/**
 * Write what the rows are, once they are drawn.
 */
export function draw() {
  const grid = edit.isOn() || edit.renaming() !== null;              // the rows hold controls
  const found = new Map(KINDS.map((kind) => [kind, []]));            // the elements of each kind
  for (const el of parts.body.children) if (kindOf(el)) found.get(kindOf(el)).push(el);  // in the drawn order
  write(parts.body, { role: grid ? "grid" : "listbox", "aria-label": NAME });  // one or the other
  write(parts.field, { "aria-haspopup": grid ? "grid" : "listbox" });  // as the list it controls
  for (const [kind, els] of found) {                                 // each counted by itself
    listed(els, kind.startsWith(".row") ? "selected" : null, grid ? "row" : "option");  // a session may be in front
  }
  light();                                                           // the one the keys are on
}

/**
 * Name the row the keys are on: the filter's highlight, a group's line the arrows stand on, else the row in front, or
 * the folded line it is under. At each draw, and when the highlight moved with no push.
 */
export function light() {
  if (!parts.body) return;                                           // nothing built yet
  const first = (one) => parts.body.querySelector(`:scope > ${one}`);  // drawn so
  const lit = [".chosen", ".group-line.stop", ".row.selected", ".group-line.front"].map(first).find(Boolean);
  const row = lit && !parts.rows.hidden ? lit : null;                // none in a folded list
  for (const holder of [parts.region, parts.body]) point(holder, row);  // from the list
  point(parts.field, steps ? row : null);                            // from the field, after an arrow
}

/**
 * The filter's field was given a key.
 * @param {boolean} on ↑ or ↓: the row they reach is named; else the text is
 */
export function stepped(on) {
  steps = on;                                                        // until the next key
  light();                                                           // named from now on, or not
}

/**
 * The kind of an element of the list.
 * @param {Element} el the element
 * @returns {string|undefined} one of `KINDS`, the narrower one (the view's row is a row too); none for what stands
 *   between two kinds
 */
function kindOf(el) {
  return KINDS.filter((kind) => el.matches(kind)).pop();             // the last it is of
}
