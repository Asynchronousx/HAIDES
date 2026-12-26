// The keys that go from one stop of New session to the next (`js/panel_new`). Tab and Shift+Tab walk everything in the
// order it is read: in, with, the prompt, model, edits, the start, `start anyway`, `or resume one`, an open list right
// after its value; past either end they go round, never out of the panel (`js/panel_tab`). On a value or a control ← →
// go along its line, ↑ ↓ to the line above or below. In the prompt an arrow moves in the text: ↑ on its top row goes to
// the start of the text first and leaves for `in` only from there, ↓ on its last row to the end, then to the line under
// it. With Shift, Alt, Ctrl or ⌘ an arrow is the field's. What a value does with ↵ and in its list: `js/new_values`.
import * as values from "./new_values.js";                           // the values, the open list

/**
 * The keys of every stop of the box.
 * @param {object} parts as `js/new_box.build` gives it
 * @param {function(): HTMLElement[]} after the stops under the box, in their order (`or resume one`)
 */
export function mount(parts, after) {
  parts.el.addEventListener("keydown", (event) => onKey(event, parts, after));
}

/**
 * The lines of stops, from the top.
 * @param {object} parts as `js/new_box.build` gives it
 * @param {function(): HTMLElement[]} after the stops under the box
 * @returns {HTMLElement[][]} those that are there
 */
function linesOf({ prompt, go, anyway }, after) {
  const all = values.stops(), on = (top) => all.filter((one) => one.top === top).map((one) => one.el);
  return [on(true), [prompt], [...on(false), go], anyway.hidden ? [] : [anyway], after()].filter((line) => line.length);
}

/**
 * A key that nothing under it took.
 * @param {KeyboardEvent} event the key
 * @param {object} parts as `js/new_box.build` gives it
 * @param {function(): HTMLElement[]} after the stops under the box
 */
function onKey(event, parts, after) {
  if (event.defaultPrevented) return;                                // taken
  if (event.key === "Tab" && !event.ctrlKey && !event.altKey && !event.metaKey) return tab(event, parts, after);
  const way = { ArrowUp: -1, ArrowDown: 1, ArrowLeft: -1, ArrowRight: 1 }[event.key];
  if (!way || event.shiftKey || event.altKey || event.ctrlKey || event.metaKey) return;  // the field's own, a chord
  const lines = linesOf(parts, after), at = lines.findIndex((line) => line.includes(event.target));
  if (at < 0) return;                                                // in an open list, or in the sections
  const across = event.key === "ArrowLeft" || event.key === "ArrowRight";
  if (event.target === parts.prompt && (across || !leaves(event, parts.prompt, way))) return;  // in the text
  const line = lines[at], next = across ? line[line.indexOf(event.target) + way] : (lines[at + way] || [])[0];
  if (next) next.focus();                                            // else it stays: there is nothing that way
  if (event.target !== parts.prompt || next) event.preventDefault();
}

/**
 * Whether an arrow leaves the prompt: only from the text's own end on that side. On its first or last row it goes to
 * that end first, which not every system's field does by itself.
 * @param {KeyboardEvent} event the key
 * @param {HTMLTextAreaElement} f the prompt
 * @param {number} way -1 up, +1 down
 * @returns {boolean} it leaves
 */
function leaves(event, f, way) {
  const end = way < 0 ? 0 : f.value.length, [from, to] = [f.selectionStart, f.selectionEnd];
  if (from === end && to === end) return !event.repeat || !f.value;  // there already; a key held down stops there
  setTimeout(() => {                                                 // once the browser moved the cursor, if it did
    if (f.selectionStart === from && f.selectionEnd === to) f.setSelectionRange(end, end);
  });
  return false;
}

/**
 * Tab: the next stop in reading order, or the one before; the list it leaves closes.
 * @param {KeyboardEvent} event the key
 * @param {object} parts as `js/new_box.build` gives it
 * @param {function(): HTMLElement[]} after the stops under the box
 */
function tab(event, { prompt, go, anyway }, after) {
  const all = values.stops(), on = (top) => all.filter((one) => one.top === top).flatMap((one) => [one.el, ...one.stops]);
  const stops = [...on(true), prompt, ...on(false), go, ...(anyway.hidden ? [] : [anyway]), ...after()];
  const at = stops.indexOf(event.target), next = at < 0 ? null : stops[at + (event.shiftKey ? -1 : 1)];
  const open = all.find((one) => one.stops.includes(event.target));  // the list it is in
  if (next) { next.focus(); event.preventDefault(); }                // else the panel's own rule: round, or on
  if (open && next !== open.el && !open.stops.includes(next)) values.close();
}
