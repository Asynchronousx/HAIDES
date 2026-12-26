// Who draws the formatted view of a file: the name a row of the backend's table gives (`model/file_views.TABLE`, `draw`,
// carried by the answer of `file-formatted`) → the module that draws it. The pane (`js/filepane`) asks here and knows no
// view; a drawer knows neither the pane nor another view. Each one is `draw(el, answer, pane)`: it fills `el`, which is
// not in the page yet, from the answer's plain values, with elements and text or in a frame where nothing runs, and is
// given `pane.path`, `pane.session` (for the folder's pictures alone), `pane.body` (what scrolls), `pane.toText()` (the
// file's text shown instead) and `pane.shown()` (whether the drawing is still wanted). What it answers, if anything, or a
// promise of it: `why`, it cannot be drawn after all, in words; `alone`, true when nothing but the answer is in it, no
// picture of the folder: the same answer is then left standing as it is; `keep(body)`, called with the last drawing still in the
// pane; `placed()`, called once `el` stands there; `reach(line)`, called before the pane is scrolled to a line of the file
// when some of the drawing is made as it comes into sight.
import * as branches from "./view_branches.js";                      // JSON, folded by branch
import * as drawing from "./view_drawing.js";                        // SVG, as an image
import * as markdown from "./markdown.js";                           // Markdown, and a notebook in the same pieces
import * as sheet from "./view_sheet.js";                            // CSV and TSV, a table
import * as webpage from "./view_webpage.js";                        // HTML, without its programs

const DRAWERS = { markdown, drawing, sheet, branches, webpage };     // the table's names

/**
 * Draw a `file-formatted` answer with the drawer it names.
 * @param {HTMLElement} el where it goes, not in the page yet
 * @param {{ok: boolean, result: object}} answer the table's answer (`model/state.FormattedState`)
 * @param {object} pane what a drawer may ask of the pane, as this file's head says
 * @returns {Promise<{why: ?string, alone: ?boolean, keep: ?function, placed: ?function, reach: ?function}>} what the drawer answered
 */
export async function draw(el, answer, pane) {
  const drawer = DRAWERS[answer.result.draw];                        // the row's
  if (!drawer) return { why: "this window cannot draw it" };         // a page older than its backend
  return (await drawer.draw(el, answer, pane)) || {};                // nothing more to ask of it
}
