// The value `in` of New session: the folder a start runs in, and its list. It is the one of the session in front as the
// panel opens, else the last one a session was started in (`state.panels.folders`, the backend's order); after that only
// the person changes it. The list: one field, empty as it opens, and under it the folders known so far, the chosen one
// first; what is typed narrows them, and a name or a path finds folders of the home (`js/folder_complete`). With none
// known the home's own folders stand there at once, the home itself before them for a press alone.
import { ask, attach } from "./folder_complete.js";                  // the field, as a shell's line
import { size } from "./folder_list.js";                             // how high its rows stand
import * as host from "./shell_bridge.js";                          // a host window's own dialog
import { getState } from "./store.js";                               // the folders, as last pushed

const FIRST = "choose a folder first";                               // why nothing starts
let t = null;                                                        // for the panel that is open

/**
 * The value, for a panel that opens: the first known folder chosen.
 * @param {{taken: function(): void, leave: function(): void, room: function(): number}} hooks a folder was taken; Esc
 *   in the list, or Enter that keeps the folder; how high the list may be
 * @returns {object} `js/new_values.Value`
 */
export function value(hooks) {
  const field = document.createElement("input");
  field.className = "other-folder";                                  // read by the checks
  field.placeholder = "type a name or a path";
  field.setAttribute("aria-label", "Folder");
  field.spellcheck = false;
  const el = document.createElement("div");
  el.className = "new-folder";                                       // panel_new.css
  t = { chosen: folders()[0] || null, hooks, sized: false };
  t.part = attach(field, { known, take: choose, none, leave: () => hooks.leave("value"), drawn: () => high() });
  el.append(...t.part.els);
  return { name: "in", top: true, word: "in", offered: () => true, writes: true,
    value: () => (t.chosen ? t.chosen.shown : "which folder?"),
    opened: () => { t.sized = false; dialog(); t.part.open(); },
    rows: [{ name: "folder", own: { el, stop: field, draw() {}, offered: () => true } }] };
}

/** The panel closed: nothing is chosen any more. */
export function end() {
  t = null;
}

/** @returns {?{path: string, shown: string}} the chosen folder, whole and as a person reads it; null: none yet */
export function chosen() {
  return t && t.chosen;
}

/**
 * The person chose a folder.
 * @param {{path: string, shown: string}} folder as `chosen` gives it
 */
function choose(folder) {
  t.chosen = { path: bare(folder.path), shown: bare(folder.shown) };  // named as its row is, however it was typed
  t.hooks.taken();
}

/**
 * New session is asked for on a folder: as if the person had chosen it, before anything is drawn.
 * @param {string} path the folder, whole
 */
export function begin(path) {
  const one = folders().find((each) => each.path === path);          // known: said as it reads
  t.chosen = one || { path, shown: path };
  if (one) return;
  const mine = t, wanted = t.chosen;
  ask(path).then(({ ok, result }) => {                               // how a person reads it
    if (t !== mine || t.chosen !== wanted || !ok || !result.shown) return;  // closed, or another since
    t.chosen = { path, shown: bare(result.shown) };
    t.hooks.taken(true);
  });
}

/** Why nothing starts, said in the list: there is no folder. */
export function first() {
  t.part.after(FIRST);                                               // in the place of the words the list opens with
}

/** The rows as high as there is room for, once an opening; then they stay so. */
export function high() {
  if (!t || t.sized || !t.part.state.listed) return;                 // sized, or nothing to size yet
  t.sized = true;
  const el = t.part.els[2], around = el.parentElement.offsetHeight - el.offsetHeight;  // the field, the dim line
  size(t.part.state, t.hooks.room() - around);
}

/** Enter on the empty field: the folder there is stays; with none, why nothing happens. */
function none() {
  if (!t.chosen) return FIRST;
  t.hooks.leave("prompt");
  return "";
}

/** @returns {object[]} the folders known so far, as pushed */
function folders() {
  return getState().panels.folders;
}

/** The desktop's dialog is offered only where there is one. */
function dialog() {
  t.part.browse.hidden = !(getState().settings.folder_dialog === true || host.has());
}

/**
 * What the empty field lists, in the form of an answer: the known folders, the chosen one first and named as what Enter
 * keeps; with none, the home's own.
 * @returns {Promise<object>} `{ok, result}` or `{ok: false, error}`
 */
async function known() {
  const { chosen: one } = t, rest = folders().filter((each) => !one || each.path !== one.path);
  const all = one ? [one, ...rest] : rest, nothing = { suggestion: null, suggested: null, completed: null, absolute: null };
  if (all.length) {
    return { ok: true, result: { ...nothing, said: one ? `↵ keeps ${one.shown}` : "",
      names: all.map((each) => each.shown), paths: all.map((each) => each.path), typed_directory: "", more: 0 } };
  }
  const answer = await ask("~/");                                    // the home's
  return answer.ok ? { ok: true, result: { ...answer.result, home: true } } : answer;
}

/** A folder without the slash that a completed text ends in; a root keeps its own. */
function bare(path) {
  return /^([A-Za-z]:)?[\\/]+$/.test(path) ? path : path.replace(/[\\/]+$/, "");
}
