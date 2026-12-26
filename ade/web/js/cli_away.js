// The coding CLIs that HAIDES knows of and that are not in the app, for the row of signs (`js/cli_row`): each stands
// there faint, so that the row is the same with one CLI as with five, and a press opens the form that adds it or says
// how to get it (`js/accounts_menu` `offer`). The backend is asked (`accounts`) as the row opens and when an account
// came or went, never by the clock; the last answer is drawn until then. Nothing is run for it.
import { sendCommand } from "./api.js";                              // the one way out

const s = { known: [], of: null };                                   // the last answer; who was in the app then

/**
 * Ask which there are, once for these accounts.
 * @param {object} state `model/state.State`
 * @param {boolean} fresh the row opens now: asked again, a CLI may have been installed since
 * @param {function(): void} then called once the answer is another one
 */
export function look(state, fresh, then) {
  const of = JSON.stringify((state.sources || []).map((one) => one.id));  // who is in the app
  if (!fresh && of === s.of) return;                                 // asked already
  s.of = of;                                                         // by this question
  sendCommand("accounts").then((answer) => {                         // nothing is run for it
    if (!answer.ok) return;                                          // the row without them: the form says why
    const was = JSON.stringify(s.known);                             // as drawn
    s.known = answer.result.addable;                                 // those described, each with its sign
    if (JSON.stringify(s.known) !== was) then();                     // drawn again
  });
}

/**
 * Those that are not in the app, as the row draws them.
 * @param {object} state `model/state.State`
 * @returns {object[]} `{id, cli, full, away}` of each, in the order they are offered: `js/cli_signs` `patched`
 */
export function away(state) {
  const here = new Set((state.sources || []).map((one) => one.cli));  // whatever their accounts
  return s.known.filter((one) => !here.has(one.cli) && (one.sign || one.letter)).map((one) => ({
    id: one.cli, full: one.label, cli: { sign: one.sign, line: one.line, letter: one.letter },
    away: one.found ? ["not in HAIDES yet", "press to add it"]       // on the computer, or to be installed first
      : ["not on this computer", "press to see how to get it"] }));
}
