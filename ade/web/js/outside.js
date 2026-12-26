// A file opened outside the app, by the computer's own program: what the page does with the backend's answer. The backend
// chooses, checks and opens (`usecases/outside`), and gives the words. Where a program comes forward only for the one in
// front, it leaves the opening to the app's own window: it answers with the path (`opened: "window"`), and the window's
// process opens it (`js/shell_bridge.openItem`), which looks at its ending once more. No region, no `render`.
import { sendCommand } from "./api.js";                              // the one way out of the page
import { done, say } from "./keymenu.js";                            // the message line
import { openItem, opensItems } from "./shell_bridge.js";            // the app's own window, or none

/**
 * A command that may open a file outside: sent, and what came of it done and said.
 * @param {function(object): Promise<{ok: boolean, result: object, error: string}>} ask sends the caller's own command
 *   (`open-file`, `open-default`), with these arguments beside its own
 * @returns {Promise<{ok: boolean, result: object, error: string}>} the answer; one with `result.said` opened it outside
 */
export async function settled(ask) {
  let answer = await ask(opensItems() ? { window: true } : {});      // checked there
  if (answer.ok && answer.result && answer.result.opened === "window" && !(await openItem(answer.result.path))) {
    answer = await ask({});                                          // a window that cannot: as without one
  }
  if (answer.ok && answer.result && answer.result.said) done(answer.result.said);  // «film.mp4: opened outside HAIDES»
  return answer;                                                     // the caller says a refusal
}

/**
 * The pane's own «open outside»: a file of the backend's list alone; a refusal is said.
 * @param {string} path the file, relative to the checkout
 */
export function openOutside(path) {
  settled((more) => sendCommand("open-default", { path, listed: true, ...more }))  // a person's, by the table
    .then((answer) => { if (!answer.ok) say(answer.error); });       // why not
}
