// The sign of the CLI a session runs on, on its row in the list and on its entry in the switcher: at the row's left, in
// the middle of its two lines. Whether a row has one is the one rule's (`js/sources` `signed`); where it stands and how
// large it is, and where the words begin with it and without, the sheet's (clis.css). A row without a sign has no element
// for it, and no empty place. The marks that stand right before a row's dot are made here too, in their one order.
import { signEl } from "./cli_sign.js";                              // a CLI's sign
import { leadMark } from "./lead_sign.js";                           // it leads the others
import { pinMark } from "./pin.js";                                  // it stands at the top
import { outMark } from "./row_apart.js";                            // it is in a window of its own

const signs = new WeakMap();                                         // a row → its sign now, and what that draws

const BEFORE_DOT = [pinMark, leadMark, outMark];                     // left to right, the dot after the last: the window's
                                                                     // sign stands in its place

/**
 * The marks of a row before its dot, made once with its first line; the sheet draws those the row's classes call for.
 * @param {boolean} [pins] with the pin: the switcher's entries have none
 * @returns {SVGElement[]} one of each, in order
 */
export function beforeDot(pins = true) {
  return BEFORE_DOT.filter((make) => pins || make !== pinMark).map((make) => make());                           // none is drawn on a row without its class
}

/**
 * Put a row's sign where it belongs, or take away one it has no more; one that draws the same already is not touched.
 * @param {HTMLElement} el the row, or an entry of the switcher: its two lines
 * @param {object|null} cli the CLI whose sign it carries, as `js/sources` `signed` gives it; null: none
 */
export function put(el, cli) {
  const want = cli ? JSON.stringify([cli.sign, cli.letter]) : "", kept = signs.get(el);  // what is to be drawn
  if (kept ? kept.want === want : !want) return;                     // as it is, or none as ever
  if (kept && kept.sign) kept.sign.remove();                         // another CLI's, or none any more
  const sign = cli ? signEl(cli) : null;                             // the one it is
  if (sign) el.children[0].append(sign);                             // out of the lines' flow: the row places it
  signs.set(el, { sign, want });                                     // until another is wanted
}
