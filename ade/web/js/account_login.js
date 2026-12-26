// A CLI's own login, opened in the pane: from the box under the person icon (`js/accounts_menu`, `js/account_form`) and
// from the card of a CLI with no account signed in (`js/card`). `account-login` is sent once (nothing while one is
// unanswered); answered, an open panel closes, the box closes and the keys go to the terminal, where the login runs;
// refused, its words go to whoever asked. `signOut` does the same for a CLI's sign-out, where that asks something. `ended`
// says at which push the pane stopped running a login, whoever had started it: whose account was read before is read again then. No login file is read, here or anywhere.
import * as box from "./account_box.js";                             // the box closes when the login opens
import { sendCommand } from "./api.js";                              // the one way out
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { began, signedOut } from "./login_leave.js";                 // whose it is, for the way out of it; and its end
import * as panels from "./panels.js";                               // an open panel closes when the login opens

const s = { sending: false, watch: false, runs: false };             // one unanswered; one to give the keys; one there

/**
 * Open the login of an account in the pane, or its CLI's own choice among the sign-ins that the account holds.
 * @param {string} [source] the account's id (left out: the first one)
 * @param {boolean} [choose] the choice, not the login
 * @returns {Promise<string>} a refusal's words, "" when it opened or while one is unanswered
 */
export async function openLogin(source = "", choose = false) {
  if (s.sending) return "";                                          // one is unanswered: nothing more is sent
  s.sending = true;                                                  // until its answer
  s.watch = true;                                                    // its pty, once pushed, takes the keys
  const args = { ...(source ? { source } : {}), ...(choose ? { choose } : {}) };  // nothing said: as ever
  const answer = await sendCommand("account-login", args);           // opened and shown, or refused
  s.sending = false;                                                 // answered
  s.watch = s.watch && answer.ok;                                    // refused: nothing to follow
  if (!answer.ok) return refused("account-login", answer.error);     // a launch holds the pane, or no pty
  began(source, choose ? "choice of a sign-in" : "login");
  toPane();                                                          // the pane is the login's now
  return "";                                                         // open
}

/**
 * A CLI's own sign-out for an account: run by the backend, or opened in the pane where it asks something.
 * @param {string} [source] the account's id (left out: the first one)
 * @returns {Promise<string>} why nobody was signed out, in words; "" when it was done, or is asked in the pane
 */
export async function signOut(source = "") {
  s.watch = true;                                                    // its pty, if there is one, takes the keys
  const answer = await sendCommand("account-logout", source ? { source } : {});  // done, opened, or refused
  s.watch = s.watch && answer.ok && answer.result.pane;              // nothing to follow but a pty
  if (!answer.ok) return refused("account-logout", answer.error);    // somebody is still signed in, or no pty
  if (!answer.result.pane) { signedOut(source); return ""; }         // nobody is: said
  began(source, "sign-out");
  toPane();                                                          // the pane is the sign-out's now
  return "";                                                         // the person answers it
}

/**
 * The pane belongs to a line of a CLI now: whatever stood over it goes, and it has the keys.
 */
function toPane() {
  panels.closeOpen(false);                                           // New session, Settings
  box.close(false);                                                  // the box goes, the focus with the login
  toTerminal();                                                      // the keys to the terminal
}

/**
 * Follow a push: this page's own login takes the keys once its pty is drawn.
 * @param {object} state `model/state.State`
 * @returns {boolean} true: a login that ran in the pane has just ended, or was left
 */
export function ended(state) {
  const running = Boolean(state.terminal && state.terminal.kind === "login"), was = s.runs;  // now; at the last push
  if (s.watch && running) { s.watch = false; setTimeout(toTerminal, 0); }  // its pty drawn: the keys there
  s.runs = running;                                                  // for the next push
  return was && !running;                                            // it ended, or was cancelled
}

/**
 * The keys to the terminal (`js/main` routes them).
 */
function toTerminal() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // the login's prompt
}
