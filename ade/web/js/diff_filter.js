// The Diff tab's filter: from `panels.diff.shown.filter_from` files of
// the first group on, one line above the index; what is typed in it leaves the index entries and the heads whose
// relative path holds it, in any case, and hides the others. Nothing is sent and nothing is kept: the text stays while
// the same session is selected and goes with another. Its field keeps every key from the key map (each mapped
// letter would run a command, `s` stops the selected session, and never reach the field), but a chord, Tab and Esc,
// which stay the key map's (the reserved chord, zoom, the other tab, back).
import { write } from "./aria.js";                                   // what a reader is told
import { span } from "./look.js";                                    // the look's small builders

const HINT = "filter by path";                                       // the field's placeholder, dim
let line = null;                                                     // the line, kept across the column's redraws
let field = null;                                                    // its input, with what was typed
let changed = () => {};                                              // the column told the files shown changed

/**
 * The filter's line, the same element at every draw (what was typed stays); built at the first.
 * @param {function(): void} onChange called after each change of what is shown (the lines in view are fetched)
 * @returns {HTMLElement} the line
 */
export function filterLine(onChange) {
  changed = onChange;                                                // the column's, as last given
  if (line) return line;                                             // built already
  line = document.createElement("label");                            // a click anywhere on it reaches the field
  line.className = "diff-filter";                                    // diff.css
  field = document.createElement("input");                           // one line of text
  field.type = "text";                                               // plain text
  field.spellcheck = false;                                          // paths, not words
  field.placeholder = HINT;                                          // what it is for
  write(field, { "aria-label": "Filter the files by path" });        // its name: the line's own text is a `/`
  field.addEventListener("keydown", onKey);                          // the key map kept out
  field.addEventListener("input", () => { apply(line.parentElement); changed(); });  // filtered as typed
  line.append(span("diff-filter-mark", "/"), field);                 // a dim mark, then the field
  return line;                                                       // placed by the caller
}

/**
 * Another session is selected: its filter starts empty.
 */
export function clear() {
  if (field) field.value = "";                                       // nothing typed
}

/**
 * Hide what the typed text does not hold, in a column (`.diff-scroll`) just drawn; with nothing typed, or no filter
 * line drawn, everything is shown. The focus and the cursor go back to the field when it had them.
 * @param {HTMLElement} root the column
 * @param {{focus: boolean, start: number, end: number}|null} [had] the field's focus and cursor before the draw
 */
export function apply(root, had = null) {
  const text = field && root.contains(line) ? field.value.toLowerCase() : "";  // what is looked for
  for (const el of root.querySelectorAll(".diff-entry, .diff-file")) {  // index entries and sections
    const path = el.dataset.path || "";                              // its relative path (or a listed path)
    el.hidden = !!text && !path.toLowerCase().includes(text);        // shown when it holds the text
  }
  if (had && had.focus && field && root.contains(line)) {            // it had the keys before the draw
    field.focus({ preventScroll: true });                            // given back
    field.setSelectionRange(had.start, had.end);                     // the cursor where it was
  }
}

/**
 * The field's focus and cursor now, to give back after a redraw.
 * @returns {{focus: boolean, start: number, end: number}|null} null with no field
 */
export function held() {
  if (!field) return null;                                           // never drawn
  return { focus: document.activeElement === field, start: field.selectionStart, end: field.selectionEnd };
}

/**
 * A key in the field: typed there, never sent to the key map (`stopPropagation`, never `preventDefault`, which would
 * drop the character), but a chord (ctrl, alt, meta), Tab and Esc.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (event.ctrlKey || event.altKey || event.metaKey) return;        // a chord: the key map's
  if (event.key === "Tab" || event.key === "Escape") return;         // the other tab; back
  event.stopPropagation();                                           // typed, not a command
}
