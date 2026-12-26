// New session's `↵ sign in` (`js/panel_new`): a start on an account nobody is signed in on. The CLI's own login opens
// in the pane (`js/account_login`), which closes the panel, and the start waits here, in the page alone. Once the login
// has ended and the account is pushed as signed in, it is sent as «New session in <folder>» sends its own
// (`js/start_here`: the message line's words, the new row selected by the backend). It is forgotten when the account is
// still signed out `WAIT_MS` after the login ended, when the person cancelled it, when the account left, or when another session is selected meanwhile:
// nothing starts that the person no longer waits for.
import { openLogin } from "./account_login.js";                      // the login in the pane
import { onCancel } from "./login_leave.js";                         // a login that the person ended
import { send } from "./start_here.js";                              // a start with its words
import { getState } from "./store.js";                               // the last push

const WAIT_MS = 15000;                                               // the CLI is asked at once when a login ends
let held = null;                                                     // the start that waits, or null

/**
 * Open the login of a start's account; the start follows it.
 * @param {object} args the start's arguments, its `source` among them
 * @returns {Promise<{ok: boolean, error: string, result: object}>} refused in words, or open: the panel is closed then
 */
export async function signInFirst(args) {
  const error = await openLogin(args.source);                        // refused, or in the pane
  if (!error) {                                                      // refused: one that waits already goes on waiting
    const { view, terminal } = getState();                           // its push may have come before the answer
    forget();                                                        // the last one alone: not the time of one before
    held = { args, selected: view.selected, ran: terminal.kind === "login", timer: 0 };
  }
  return { ok: !error, error, result: { selected: false } };         // as a start is answered
}

/**
 * Follow a push (`js/main`): the login that runs, that ended, and the account signed in.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (!held) return;                                                 // nothing waits
  if (state.terminal.kind === "login") { held.ran = true; return; }  // it runs in the pane
  if (!held.ran) return;                                             // not drawn yet
  const one = state.sources.find((source) => source.id === held.args.source);  // the account as it is now
  if (!one || state.view.selected !== held.selected) return forget();  // it left, or the person went on
  if (one.lacks) { held.timer ||= setTimeout(forget, WAIT_MS); return; }  // still asked, or the login was left
  const { args } = held;                                             // signed in
  forget();                                                          // once
  send(args, args.folder.split("/").pop() || args.folder);           // named as a row names its folder
}

onCancel(forget);                                                    // whatever that account is a moment later

/** Nothing waits any more. */
function forget() {
  if (held) clearTimeout(held.timer);                                // its last chance
  held = null;
}
