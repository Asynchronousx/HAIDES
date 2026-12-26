// How a person gets a coding CLI that is not on the computer, in the form that adds one (`js/account_form`): its sign
// and its name, a link to its maker's page, and its maker's own install line for this system with a button that copies
// it. The line is the one its file has (`[install]`, `ade/model/cli_description`); HAIDES shows it and never runs it.
// Where its maker gives no line for this system the link stands alone.
import { mute } from "./aria.js";                                    // seen, never read
import * as box from "./account_box.js";                             // what the box's lines are made with
import { signEl } from "./cli_sign.js";                              // a CLI's sign
import { write as copy } from "./clipboard.js";                      // the clipboard's one module
import { fill } from "./command_line.js";                            // a command whose words are never broken
import { open as openLink } from "./link_open.js";                   // the one way a link leaves the app
import { icon, span } from "./look.js";                              // the look's small builders

const CHECKED_MS = 1500;                                             // how long a copy's check stands
const PARTS = /(?<=[^/]\/)(?=[^/])/;                                 // after each «/» of an address but those of «://»
let copied = "";                                                     // the CLI whose line was copied a moment ago

/**
 * The lines of one CLI.
 * @param {{cli: string, label: string, install: (string|undefined), page: (string|undefined)}} one as `accounts` has it
 * @returns {HTMLElement[]} its name with the link, then its install line; the keys stop at both
 */
export function lines(one) {
  const name = one.label;                                            // as its maker writes it
  const faces = [...(one.sign || one.letter ? [signEl(one)] : []), span("tb-menu-words dim", name)];  // whose
  const heard = `${one.label}: how its maker says to install it, in the browser`;  // to a reader
  const says = { tone: "account", name: heard, at: `page ${one.cli}` };  // a stop of the keys
  const link = [span("tb-menu-end", "its page"), icon("arrow-up-right")];  // at the line's right
  const top = one.page ? box.line([...faces, ...link], () => openLink(one.page), says)
    : box.text("tb-menu-line account still");                        // nothing to open
  if (!one.page) top.append(...faces);                               // its name alone
  return one.install ? [top, line(one)] : [top];                     // one below the other
}

/**
 * The install line: a press anywhere on it, or ↵, copies it whole.
 * @param {object} one as `lines` takes it
 * @returns {HTMLElement} the line, its copy at the right
 */
function line(one) {
  const words = span("tb-menu-command"), mark = icon(copied === one.cli ? "check" : "copy");  // which it is now
  fill(words, one.install);                                          // as its maker wrote it, never HTML
  for (const word of words.querySelectorAll(".word")) parted(word);  // an address longer than the box
  const el = box.line([words, mute(mark)], () => take(one),
    { tone: "install", name: `Copy the install line of ${one.label}: ${one.install}`, at: `copy ${one.cli}` });
  el.title = "Copy the line";                                        // what a press does
  return el;                                                         // placed by `lines`
}

/**
 * An address in its parts, each of them kept whole as a word is: it goes on after a «/» where the box is too narrow,
 * never inside a name. What is copied is the line itself, never what is drawn.
 * @param {HTMLElement} word one word of the line
 */
function parted(word) {
  const parts = word.textContent.split(PARTS);                       // one: no address, or one with nothing after it
  if (parts.length > 1) word.replaceWith(...parts.map((part) => span("word", part)));
}

/**
 * The line put in the clipboard, and its check shown for a moment; a refused write is said by the clipboard's module.
 * @param {object} one as `lines` takes it
 */
async function take(one) {
  if (!await copy(one.install)) return;                              // nothing was copied
  copied = one.cli;                                                  // the check in the copy's place
  box.draw();                                                        // in the form, if it is still open
  setTimeout(() => { if (copied === one.cli) { copied = ""; box.draw(); } }, CHECKED_MS);  // and back
}
