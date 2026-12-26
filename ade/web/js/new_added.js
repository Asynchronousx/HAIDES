// One more CLI or account, asked for in the list of `with` (`js/panel_with`): the form is the one under the person icon
// (`js/accounts_menu.offer`). The list stays open behind it, for Esc in the form gives the keys back to it; once the
// account is there the list closes on it, the keys in the prompt, the words and the folder kept. What is waited for is the push that lists an account that was not there. Where its login runs in the
// pane, which closes the panel, the panel opens again once that has ended. It is forgotten when the person closes the
// panel or goes on to another session meanwhile.
import * as accounts from "./accounts_menu.js";                      // the form, in the box under the person icon
import { onCancel } from "./login_leave.js";                         // a login that the person ended
import { close } from "./new_values.js";                             // the open list
import { begin } from "./panel_new.js";                              // New session again
import * as terms from "./start_terms.js";                           // the account chosen
import { getState } from "./store.js";                               // the last push

const LOGIN_MS = 5000;                                               // a login shows in the pane within this
let w = null;                                                        // what is waited for, or null

/**
 * The person asks for one more.
 * @param {?{path: string}} folder the folder chosen in the panel
 */
export function ask(folder) {
  const { sources, view } = getState();
  w = { known: new Set(sources.map((one) => one.id)), folder: folder ? folder.path : undefined, id: null, login: false,
        away: false, selected: view.selected, timer: 0 };
  accounts.offer();
}

/**
 * The panel closed: by the person, or for something that takes the pane, a login as it may be.
 * @param {boolean} own by its own Esc or button
 */
export function left(own) {
  if (!w) return;
  if (own) return forget();
  w.away = true;
  if (!w.login) w.timer = setTimeout(forget, LOGIN_MS);              // for something else
}

/**
 * Follow a push (`js/main`): the account that came, the login that runs or has ended.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (!w) return;
  const came = state.sources.find((one) => !w.known.has(one.id));
  if (came && w.id === null) { w.id = came.id; terms.pick(came.id); close("prompt"); }  // where the panel stands
  if (state.terminal.kind === "login") { w.login = true; return void clearTimeout(w.timer); }  // it runs in the pane
  if (state.view.selected !== w.selected) return forget();           // the person went on
  if (w.login && w.away) again();                                    // it ended
}

onCancel(() => w && w.login && again());                             // it stands again with what there is

/** New session as it stood, with the account that came, if it is still there. */
function again() {
  const { id, folder } = w, there = getState().sources.some((one) => one.id === id);
  forget();
  begin({ folder, source: there ? id : null });
}

/** Nothing is waited for any more. */
function forget() {
  if (w) clearTimeout(w.timer);
  w = null;
}
