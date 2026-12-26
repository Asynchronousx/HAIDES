// A session row's words and marks as plain values, from the pushed `state.rows` entry: the one rule for what a row
// says, read by the session list (`js/sessions`, which builds and patches the row's element from them) and by the
// session switcher (`js/switcher`, whose entries read as the list's rows). What a screen reader says of it goes with
// them (`js/row_said`); what the box at a rest of the pointer says is `js/row_facts`'. Nothing is drawn or decided here.
import { leadClass } from "./lead_words.js";                         // whether it leads the others
import { isOut } from "./own_window.js";                             // whether it is in a window of its own
import { wordsOf } from "./row_apart.js";                            // what it says there
import { rowMore, rowSaid } from "./row_said.js";                    // the same row, heard
import { marked } from "./sources.js";                               // the sign that says whose a row is, or its number
import { getState } from "./store.js";                               // the CLIs, as last pushed

/**
 * What one row shows, as plain values: the name and its dot (its tone the backend's: orange, alive or dim); its
 * folder, its words and `+n,-n`, the folder alone for a row at rest (the backend's words "" where it would say «your
 * turn»), a pending press drawn in the words' place (`js/row_line`); the class `pinned` on a row the person
 * pinned (the list's sheet draws the pin before the row's dot from it: `js/pin` `pinMark`, bar.css), `out` on one in a window
 * of its own (`js/row_apart` `outMark`, the same way), `leads` on the one that leads the others (`js/lead_sign`,
 * the same); its CLI, for the sign it carries (`js/row_marks`); what a
 * screen reader says of it, and what it adds after.
 * @param {object} row `model/state.RowState`
 * @param {boolean} selected drawn as an inverse block
 * @param {string} pending a pending press's words, drawn in place of the words and the wait; "" for none
 * @returns {object} the row's parts
 */
export function drawn(row, selected, pending) {
  const out = isOut(getState(), row.key) ? " out" : "";               // its window's sign, its grey
  const words = wordsOf(row);                                        // its state's, or where it is
  return {
    key: row.key,
    cls: `row${selected ? " selected" : ""}${row.attachable ? "" : " still"}${row.pinned ? " pinned" : ""}${out}${leadClass(getState(), row.key)}`,
    pinned: Boolean(row.pinned),                                     // on top: the edit mode's control's words
    name: row.name, dotCls: `dot ${row.tone}`,                       // line 1; its tone
    dot: row.group === "interactive" ? "○" : "●",                    // hollow: open elsewhere
    cli: marked(getState(), row),                                    // its CLI's sign, its number; null: neither
    where: row.folder, words, wordsCls: `words${calls(row, words)}`,  // line 2; at rest: the folder alone
    counts: row.counts_seen ? null : row.counts,                     // seen on its Diff tab: none drawn
    waited: row.waited ? ` · ${row.waited}` : "", pending,           // how long it needs you; a pending press
    said: rowSaid(getState(), row), more: rowMore(row),              // heard: the row, then what else it draws
  };
}

/**
 * The class of a state's words that ask something of the person, in the colour of their dot: that it needs them, or
 * that it is ready and nobody has looked. What goes on by itself, or rests, is as quiet as the folder.
 * @param {object} row `model/state.RowState`
 * @param {string} words what its line says: its state, or where it is
 * @returns {string} "" for a quiet one
 */
function calls(row, words) {
  if (row.orange) return " orange";
  return row.tone === "ready" && words === row.words ? " ready" : "";  // not of one that says where it is
}
