// What the pane offers for a file it cannot show, or not whole: «open outside» for one of the backend's list
// (`panels.file.outside`; of a text that is cut, the answer's own `outside`), and the file in its folder. Beside the
// words that say why; both are presses, and nothing here opens anything by itself.
import { sendCommand } from "./api.js";                              // the one way out
import { div } from "./diff.js";                                     // the small builder
import { fileManager } from "./host.js";                             // what the system calls it
import { say } from "./keymenu.js";                                  // the message line
import { span } from "./look.js";                                    // the look's small builders
import { openOutside } from "./outside.js";                          // the computer's own program
import { reveal } from "./reveal.js";                                // the one way to the file manager

const LONG = "too long to show whole";                               // over the lines of a file that is cut

/**
 * A word that is pressed.
 * @param {string} words what it does
 * @param {function(): void} run the act
 * @returns {HTMLElement} the word
 */
function press(words, run) {
  const el = span("offer", words);                                   // blue, as what opens more is
  el.tabIndex = 0;                                                   // reached by Tab
  el.setAttribute("role", "button");                                 // read as one
  el.addEventListener("click", run);                                 // pressed
  el.addEventListener("keydown", (event) => {                        // by ↵ and Space too
    if (event.key !== "Enter" && event.key !== " ") return;          // the page's own key
    event.preventDefault();                                          // taken here
    if (!event.repeat) run();                                        // once
  });
  return el;                                                         // placed by the caller
}

/**
 * Show the file in its folder; a refusal is said.
 * @param {string} path the file, relative to the checkout
 */
function inFolder(path) {
  reveal((more) => sendCommand("reveal-file", { path, ...more })).then((answer) => {  // checked by the backend
    const problem = answer.ok && answer.result ? answer.result.problem : null;  // no file manager could start
    say(answer.ok ? (problem ? problem.message : "") : answer.error);  // said, or the line cleared
  });
}

/**
 * The line of offers for the open file, or none when it is shown whole.
 * @param {{path: string, mode: string, outside: ?boolean}} panel `model/state.FilePaneState`
 * @param {{ok: boolean, result: object}} answer the answer of `file` or `file-diff` it is drawn from
 * @returns {HTMLElement|null} the line
 */
export function offers(panel, answer) {
  if (!answer.ok) return null;                                       // gone, or refused: there is nothing to open
  const { note, cut, lines } = answer.result;                        // what it said of the file
  const diff = panel.mode === "diff" && !("outside" in answer.result);  // a change; a new file's lines are the file
  const none = Boolean(note) && lines.length === 0 && (!diff || panel.outside);  // not text; a diff with no change is
  if (!none && !(cut && !diff)) return null;                         // shown, or as much as a diff ever shows
  const el = div("file-offers");                                     // one line, over the file's
  if (cut) el.append(span("offer-why", LONG));                       // why it is there
  const outside = panel.outside || answer.result.outside;            // of the list alone
  if (outside) el.append(press("open outside", () => openOutside(panel.path)));  // the computer's own program
  el.append(press(`Show in ${fileManager()}`, () => inFolder(panel.path)));  // for any
  return el;                                                         // placed by the pane
}
