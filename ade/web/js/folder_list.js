// The folders under New session's field (`js/folder_complete`): its rows, the one that is lit, a press on one. The rows
// are those of an answer (`FolderMatchState`: names under `typed_directory`, or whole paths), or of the folders known so
// far (`js/new_folder`), as they came. The list keeps the height it opened with until it closes (`size`), so that
// nothing under it moves while one types. The pointer and the keys share one light, which a list that changes under a
// still pointer never moves. Nothing is decided here.
import { idOf, listed, point, write } from "./aria.js";              // what a reader is told
import { span } from "./look.js";                                    // the small builder
import { fitMiddle } from "./middle_cut.js";                         // a row that loses its middle
import { makeList } from "./scroll.js";                              // no native scroll bar, `… n more`

const FEW = 3, MANY = 8;                                             // lines at least, and at most

/**
 * The list's elements on the field's state `s`: `s.list`, and the rows' region in it.
 * @param {object} s the field's state (`js/folder_complete`)
 * @param {function(number): void} onRow a press on a row: its place
 * @param {function(): void} onHome a press on the home itself
 * @returns {HTMLElement} the list
 */
export function build(s, onRow, onHome) {
  const names = s.list = div("folder-names");                        // panel_new.css
  s.rows = makeList(names);                                          // scrolls by wheel, says `… n more`
  s.kept = new Map();                                                // a row kept per name, patched in place
  s.listed = null;                                                   // the answer whose rows are listed
  s.at = -1;                                                         // no row lit
  s.names = names;
  write(names, { role: "listbox", "aria-label": "Folders" });        // the field's own list
  write(s.field, { role: "combobox", "aria-autocomplete": "both", "aria-expanded": true, "aria-controls": idOf(names) });
  names.addEventListener("mousedown", (event) => event.preventDefault());  // a press keeps the field's focus
  pressByName(s, names, onRow, onHome);
  names.addEventListener("pointermove", (event) => {                 // moved by a hand, never by a list under it
    const row = event.target instanceof Element ? event.target.closest(".folder-name:not(.cut)") : null;
    const at = row && !row.dataset.home ? s.listed.names.indexOf(row.dataset.name) : s.at;
    if (at !== s.at) { s.at = at; draw(s, false); }                  // the one light
  });
  return names;
}

/**
 * List an answer's rows, none lit.
 * @param {object} s the field's state
 * @param {{names: string[], typed_directory: string, more: number, home: (boolean|undefined)}} r an answer, or the
 *   known folders in its form; `home`: the home itself stands before them, for a press alone
 */
export function show(s, r) {
  s.listed = r;
  s.at = -1;
  draw(s);
}

/**
 * The list as high as its rows are now, as far as there is room; it keeps that until it is told again.
 * @param {object} s the field's state
 * @param {number} room px there is for it
 */
export function size(s, room) {
  const row = s.names.querySelector(".folder-name:not([hidden])"), all = s.kept.size;
  if (!row) return;                                                  // nothing listed yet
  const high = row.getBoundingClientRect().height, hint = getComputedStyle(s.names.querySelector(".list-more"));
  const more = Math.ceil(parseFloat(hint.minHeight) + parseFloat(hint.paddingTop));  // `… n more`, at the zoom
  const lines = Math.min(MANY, Math.max(FEW, Math.min(all, Math.floor((room - more) / high))));
  s.names.style.height = `${lines * high + more}px`;                 // the hint's line is free while it says nothing
  s.names.dataset.lines = lines;                                     // read by the checks
}

/**
 * Draw the listed rows, the lit one, and the count the cap left out.
 * @param {object} s the field's state
 * @param {boolean} [seen] bring the lit row into view (left out: yes)
 */
export function draw(s, seen = true) {
  const r = s.listed;
  if (!r) return;                                                    // nothing listed yet
  const rows = r.names.map((name, i) => nameRow(s, name, i === s.at));  // one per row, kept by name
  listed(rows, "on");                                                // each its place, the lit one
  point(s.field, rows[s.at]);                                        // the keys stay in the field, which names it
  const home = r.home ? [homeRow(s)] : [];                           // before them
  if (r.more) rows.push(nameRow(s, `… ${r.more} more not listed`, false, true));  // the cap, said
  s.rows.setRows([...home, ...rows]);                                // placed: only what came, went or moved
  for (const key of [...s.kept.keys()]) if (!s.kept.get(key).isConnected) s.kept.delete(key);  // gone
  s.kept.forEach(fit);                                               // two folders often differ in their ends alone
  if (s.at >= 0 && seen) s.rows.reveal(s.at + home.length);          // in view
}

/**
 * Move the light; above the first row, none is lit.
 * @param {object} s the field's state
 * @param {number} delta +1 down, -1 up
 */
export function move(s, delta) {
  const n = s.listed ? s.listed.names.length : 0;                    // the rows listed
  s.at = Math.max(-1, Math.min(n - 1, s.at + delta));                // within the list
  draw(s);
}

/**
 * A row's folder cut in its middle where it does not fit, once a width; its hint says it whole.
 * @param {HTMLElement} row the row, scrolled past or not
 */
function fit(row) {
  const words = row.firstChild, was = row.hidden, wide = String(row.parentElement.clientWidth);
  if (words.dataset.wide === wide) return;                           // cut for it already
  row.hidden = false;                                                // else it has no width
  words.dataset.wide = wide;
  fitMiddle(words, "", words.dataset.whole, "");
  row.hidden = was;
}

/** The home itself: a press takes it, the arrows pass it, so that nobody starts in all of it by habit. */
function homeRow(s) {
  const row = nameRow(s, "~/", false);
  if (!row.dataset.home) { row.dataset.home = "1"; row.append(span("folder-dim", "your home folder")); }
  return write(row, { role: "option", "aria-label": "your home folder" });
}

/**
 * One row of the list, the one kept for that name patched in place (a press on it survives a push).
 * @param {object} s the field's state
 * @param {string} name the row's name or path, or the cap's words
 * @param {boolean} on highlighted
 * @param {boolean} [cut] the cap's words, not a row
 * @returns {HTMLElement} the row
 */
function nameRow(s, name, on, cut = false) {
  const key = cut ? "\0more" : name;                                 // the cap's line has a key of its own
  let row = s.kept.get(key);                                         // kept since the last draw
  if (!row) { row = div("folder-name"); row.append(span("path")); s.kept.set(key, row); }  // a new row
  if (!cut) row.dataset.name = name;                                 // read by the list's listener
  const cls = `folder-name${on ? " on" : ""}${cut ? " cut" : ""}`;   // inverse while highlighted
  if (row.className !== cls) row.className = cls;                    // when it changed
  const words = row.firstChild;                                      // never HTML
  if (words.dataset.whole !== name) { words.dataset.whole = row.title = words.textContent = name; delete words.dataset.wide; }
  return cut ? write(row, { role: "option", "aria-disabled": true }) : row;  // placed by the list
}

/**
 * A press on a row: the row under the pointer at the press and at its release, the same one.
 * @param {object} s the field's state
 * @param {HTMLElement} names the rows' region
 * @param {function(number): void} onRow what a press does with the row's place
 * @param {function(): void} onHome what a press on the home does
 */
function pressByName(s, names, onRow, onHome) {
  const nameAt = (ev) => {                                           // the row's name under the pointer, or null
    const hit = ev.button === 0 ? document.elementFromPoint(ev.clientX, ev.clientY) : null;  // a left press only
    const row = hit && hit.closest(".folder-name:not(.cut)");        // a row
    return row && names.contains(row) ? row.dataset.name : null;     // by name, whatever was redrawn
  };
  names.addEventListener("pointerdown", (ev) => { s.pressed = nameAt(ev); });  // at the press
  names.addEventListener("pointerup", (ev) => {                      // at the release
    const name = nameAt(ev);                                         // the same row: a press
    const same = name !== null && name === s.pressed && s.listed;    // whatever was redrawn meanwhile
    s.pressed = null;                                                // used
    if (same && s.kept.get(name)?.dataset.home) onHome();
    else if (same) onRow(s.listed.names.indexOf(name));              // handed on
  });
}

/**
 * A div with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by panel_new.css
  return el;                                                         // placed by the caller
}
