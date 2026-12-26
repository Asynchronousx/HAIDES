// The pane's views: the kinds of `state.terminal.kind` that run one of a CLI's own screens over the selection
// instead of a session (the backend's `model.driving.VIEWS`, pinned to it by a test), and the name the tab line gives
// each in the Session tab's place: a login is named by whose it is, as the backend's note beside it begins. While one
// runs the list draws no row selected (the selection itself is unchanged); a press on any row, or a key move, ends it
// and opens that row; a login ended so is said once in the message line. Nothing is sent from here.
import { left } from "./login_leave.js";                             // a login that was left: its words
import { getState } from "./store.js";                               // the note beside the pane, as pushed

export const VIEW_KINDS = Object.freeze(["agents", "login"]);        // `PtyKind.AGENTS`, `PtyKind.LOGIN`
const AGENTS = "Claude Code's agent view";                           // the one CLI that has one

/**
 * The view the pane runs now, or null (no pty, a session, a launch).
 * @param {object|null} state `model/state.State`
 * @returns {string|null} `agents`, `login` or null
 */
export function viewOf(state) {
  const kind = state && state.terminal ? state.terminal.kind : null;  // what the pane's pty runs
  return VIEW_KINDS.includes(kind) ? kind : null;                    // a view's kind only
}

/**
 * The name the tab line gives a view in the Session tab's place.
 * @param {string|null} kind a view's kind, or null
 * @returns {string|null} its name, or null
 */
export function viewName(kind) {
  if (kind !== "login") return kind === "agents" ? AGENTS : null;    // as worded
  return ((getState() || {}).terminal?.note || "login").split(" · ")[0];  // `Codex login`, without the way out of it
}

/**
 * Whether a live login runs in the pane: a selection sent now ends it (`select` closes the pane's pty).
 * @param {object|null} state `model/state.State`
 * @returns {boolean} true while the login's child runs
 */
export function loginRuns(state) {
  return viewOf(state) === "login" && Boolean(state.terminal.alive);  // a login that ended by itself: no
}

/**
 * After a `select` sent while a live login ran: said once when it was answered ok (the login closed by it).
 * @param {boolean} ran `loginRuns` read when the select was sent
 * @param {object} answer the table's answer
 * @returns {object} the answer, unchanged
 */
export function afterSelect(ran, answer) {
  if (ran && answer.ok) left();                                      // once, in the message line
  return answer;                                                     // to the caller
}
