// A coding CLI's small grey sign: a drawing, in cells or as thin lines as every sign of the app is, or a capital letter
// of its command where nobody drew one (`state.sources`, `model/source_state`; whose it is: `js/sources`). The backend
// counted the cells from the line that the CLI's file draws (`model/cli_cells`) and says that line too; both are drawn
// as the app's own are (`js/cells`): whatever a file holds, it colours cells or draws a line, and nothing else. How
// large and how dark every sign is, the sheet says for all of them (clis.css). The words beside a sign say the same
// thing, so a reader passes it by.
import { mute } from "./aria.js";                                    // seen, never read
import { cellSign } from "./cells.js";                               // on whole pixels of the screen
import { LINE_SIGNS } from "./line_signs.js";                        // the app's own, as lines
import { signTable } from "./signs.js";                              // and in cells

const GRID = 14;                                                     // the side of a file's grid (`model/cli_sign`)
const read = new Map();                                              // a CLI's cells as pushed → its one table
const lines = new Map();                                             // its line as pushed → its one drawing (js/lines)

/**
 * The sign of one CLI, still and out of the pointer's way.
 * @param {{sign?: string, line?: string, own?: string, letter?: string, number?: boolean}} cli its cells and its line as
 *   pushed, or the letter it was given; `own`: a sign of the app's by its name, for what is not one CLI; `number`: the
 *   letter is a session's number, `12.`, which stands in the sign's place
 * @returns {HTMLElement} the sign, placed by the caller
 */
export function signEl({ sign, line, own, letter, number = false }) {
  const el = document.createElement("span");                         // its one box, whichever it is
  const table = own ? signTable(own) : sign && tableOf(sign);        // what is drawn
  el.className = table ? "cli-sign" : `cli-sign ${number ? "number" : "letter"}`;  // clis.css
  const drawing = own ? LINE_SIGNS[own] : line && lineOf(line);      // the same as a line
  if (table) el.append(cellSign(table, "cli-cells", own || "cli", drawing));  // as the window draws its signs
  else el.textContent = letter;                                      // or a letter, never HTML
  return mute(el);                                                   // the words beside it are the ones read
}

/**
 * A CLI's cells as a table (`js/cells`), the same one each time: what was drawn of it is kept by it.
 * @param {string} cells its sizes with a space between two, each its rows with a comma between two, a row one number in
 *   base 16: a bit for each cell, as many as there are rows; what is no number is a row without ink
 * @returns {string[][]} the sizes, finest first, each its rows of `#` and `.`
 */
function tableOf(cells) {
  if (!read.has(cells)) read.set(cells, cells.split(" ").map((size) => size.split(",").map((row, _, all) => (
    (parseInt(row, 16) || 0).toString(2).padStart(all.length, "0").replaceAll("0", ".").replaceAll("1", "#")))));
  return read.get(cells);
}

/**
 * A CLI's line as a drawing (`js/lines`), the same one each time, as its table is.
 * @param {string} d the data of its path
 * @returns {{grid: number, parts: Array}} one path on the grid a file draws on
 */
function lineOf(d) {
  if (!lines.has(d)) lines.set(d, { grid: GRID, parts: [["path", { d }]] });
  return lines.get(d);
}
