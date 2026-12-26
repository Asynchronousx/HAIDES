// The sign of the session that leads the others: Cerberus, three heads side by side, in cells (js/cerberus_cells) or as
// thin lines (js/cerberus_lines) as every sign of the window, on whole pixels of the screen (js/cells), as high as the
// icons beside it and as wide as he is. Grey where a press would let a session lead; where one does, the whole of him is
// in the accent and his eyes are red, under the pointer or not (lead.css, accent.css). It is hidden from a screen
// reader: what it stands on says it in words.
import { cellSign } from "./cells.js";                               // a drawing on whole pixels
import { CERBERUS } from "./cerberus_cells.js";                      // his drawing, a table a size
import { CERBERUS_LINES } from "./cerberus_lines.js";                // and as lines

export const NAME = "lead";                                          // what `data-icon` calls it
export const MARK = "lead-mark";                                     // the row's sign: the sheet's, the checks'

/**
 * The sign at an icon's height.
 * @param {boolean} [leads] a session leads; left out: it does
 * @param {string} [more] a class besides
 * @returns {SVGElement} the drawing
 */
export function leadSign(leads = true, more = "") {
  const cls = `icon lead-sign${more && ` ${more}`}`;                 // as wide as lead.css says
  return light(cellSign(CERBERUS, cls, NAME, CERBERUS_LINES), leads);
}

/**
 * Whether it says that a session leads: the same drawing, its eyes lit.
 * @param {SVGElement} svg the sign
 * @param {boolean} leads a session does
 * @returns {SVGElement} the same sign
 */
export function light(svg, leads) {
  svg.classList.toggle("leads", leads);                              // the accent, red eyes
  return svg;
}

/**
 * The sign of the row that leads: a mark, never a control, hidden from a screen reader (the row says it).
 * @returns {SVGElement} for the first line of a row, right before its dot
 */
export function leadMark() {
  return leadSign(true, MARK);
}
