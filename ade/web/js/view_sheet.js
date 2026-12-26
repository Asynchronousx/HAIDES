// A CSV or a TSV file as a table (`model/views/sheet`): its first row a head that stays while the rows scroll under it,
// columns of numbers at the right, each column as wide as its longest cell up to a bound. The rows are made as they come
// into sight (`js/as_seen`); what is left out is said under them. A cell is text: nothing in it is worked out or followed.
import { asSeen } from "./as_seen.js";                               // rows as they come into sight
import { div } from "./diff.js";                                     // the small builder

const STEP = 100;                                                    // rows made at a time

/**
 * One row of the table.
 * @param {string} tag `th` for the head, `td` for the others
 * @param {number} line the file's line it starts on (`js/file_place`)
 * @param {string[]} cells its cells
 * @param {object} data the table's facts
 * @returns {HTMLElement} the row
 */
function row(tag, line, cells, data) {
  const el = document.createElement("tr");                          // one line
  el.dataset.line = line;                                            // where the text has it
  data.wide.forEach((_, i) => {                                      // every column, a short row's too
    const cell = document.createElement(tag);                       // one cell
    cell.textContent = cells[i] ?? "";                               // never HTML
    if (data.right[i]) cell.className = "number";                    // on its digits' side
    if (tag === "th") cell.scope = "col";                            // the name of what is under it
    el.append(cell);                                                 // left to right
  });
  return el;                                                         // placed by the caller
}

/**
 * A line that says what is left out, and shows the text when it is pressed.
 * @param {number} count how many
 * @param {string} what `row` or `column`
 * @param {function(): void} toText shows the file's text
 * @returns {HTMLElement[]} the line, or none
 */
function left(count, what, toText) {
  if (!count) return [];                                             // all of them are there
  const el = div("diff-page", `… ${count} more ${what}${count === 1 ? "" : "s"}: show the text`);  // the text has them
  el.setAttribute("role", "button");                                 // read as one
  el.addEventListener("click", toText);                              // pressed
  return [el];                                                       // under the table
}

/**
 * Draw the table into `el`.
 * @param {HTMLElement} el where it goes
 * @param {{result: {data: object}}} answer `model/views/sheet.make`'s
 * @param {{body: HTMLElement, toText: function(): void}} pane what scrolls; the file's text
 * @returns {{reach: function(number): void}} the rows made up to a line of the file
 */
export function draw(el, answer, { body, toText }) {
  const { data } = answer.result, { rows, wide } = data;             // its rows, its columns' widths
  const table = document.createElement("table"), under = document.createElement("tbody");  // the rows under the head
  const columns = document.createElement("colgroup"), head = document.createElement("thead");  // fixed: no row moves them
  table.className = "sheet";                                         // views.css
  for (const chars of wide) {                                        // each column
    const one = document.createElement("col");                      // its width
    one.style.width = `calc(${chars}ch + var(--s24))`;               // its longest cell, and the room round it
    columns.append(one);                                             // left to right
  }
  table.style.width = `calc(${wide.reduce((sum, chars) => sum + chars, 0)}ch + ${wide.length} * var(--s24))`;  // all
  head.append(row("th", data.head_line, data.head, data));           // the first row of the file
  table.append(columns, head, under);                                // the head stays at the pane's top
  table.addEventListener("mouseover", ({ target }) => {              // a cell pointed at
    if (target.scrollWidth > target.clientWidth) target.title = target.textContent;  // one that is cut says it whole
  });
  const seen = asSeen(under, body, { count: rows.length, step: STEP, make: (i) => row("td", ...rows[i], data) });
  el.append(table, seen.end, ...left(data.rest, "row", toText), ...left(data.wider, "column", toText));  // then the rest
  return { alone: true, reach: (line) => seen.reach(rows.findLastIndex(([at]) => at <= line) + STEP) };  // and what is under it
}
