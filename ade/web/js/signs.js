// The family of signs that the page draws («Cells»: every sign on the cells that Cerberus and the start screen are made
// of): which tables they come from, and a sign's own as `js/cells` takes it. Another family is other tables here, and
// nothing else changes: every sign of the page is asked for by its name, through `js/look`.
import { FILES } from "./signs_files.js";                            // Files, and the file beside the session
import { LIST } from "./signs_list.js";                              // the session list
import { WINDOW } from "./signs_window.js";                          // the window around them

export const SIGNS = { ...LIST, ...WINDOW, ...FILES };                // a sign's name → its table, as text
const read = new Map();                                              // a sign's name → its table, once it was asked for

/**
 * A sign's drawing at each size, read from its table: drawings of any size side by side, a space between two, and
 * under one that ends before the others another, after an empty line.
 * @param {string} text the table
 * @returns {string[][]} the sizes, finest first, each its rows of cells, `#` or `.`
 */
export function sizesOf(text) {
  const lines = text.split("\n").slice(1), sizes = [];               // the first is empty: the text begins under its name
  let left = 0;                                                      // where a drawing begins
  for (const top of lines[0].split(" ")) {                           // each that stands side by side
    let rows = [];                                                   // of one size
    for (const line of [...lines, ""]) {                             // down to the end
      const row = line.slice(left, left + top.length).trimEnd();     // this one's part of the line
      if (row) rows.push(row);                                       // a row of it
      else if (rows.length) { sizes.push(rows); rows = []; }         // it ended: another may follow
    }
    left += top.length + 1;                                          // the next, after a space
  }
  return sizes;                                                      // as they stand: the largest first
}

/**
 * The table of a sign.
 * @param {string} name a key of `SIGNS`
 * @returns {string[][]} its sizes, the same list each time (`js/cells` keeps what it drew of it)
 */
export function signTable(name) {
  if (!read.has(name)) read.set(name, sizesOf(SIGNS[name]));         // read once
  return read.get(name);                                             // every sign of the name shares it
}
