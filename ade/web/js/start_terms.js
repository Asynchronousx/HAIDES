// What a start from New session runs with, as the backend knows it: on which account, with which model and effort of
// the person's last start there, and whether the chosen folder can give a session a worktree of its own
// (`start-choice`), and which models that account offers (`models`). Asked when the panel opens, with no folder where
// none is chosen yet, so that the lines say the likely account from the first moment; when another folder has been
// the chosen one for a moment, when the person says another account, and when the account's models are known anew
// (`state.sources[].models`); never at each key. The lines that show it are `js/panel_with` and `js/panel_choice`.
// The account: the one the person says on `with`; else the default one, where they chose one; else the one the list
// is narrowed to; else the folder's last one, or the likely one, as the backend answers. One whose program is not on
// this computer is never it. With one account there is nothing to ask of it: its model and effort are in the
// settings, as pushed, and only the folder is asked about. A start waits for the answer about its own folder
// (`settled`): what is sent is what the lines then say.
import { sendCommand } from "./api.js";                              // the one way out
import { defaultOf, grouped, offers, onlyListed, properName, several }
  from "./sources.js";                                              // what is chosen, offered; names; one, or more
import { getState } from "./store.js";                               // the last push

const SETTLE_MS = 300;                                               // a folder kept this long is asked about
const AUTO = "auto";                                                 // the wire's word for no value (model/settings)
const NOTHING = { source: "", ask: false, model: AUTO, effort: AUTO, dropped: {}, repository: false };  // no answer
const NONE = { models: [], waiting: false, takes: "list", set: null, why: null };  // no answer yet
let t = null;                                                        // for the panel that is open

/**
 * A panel opens.
 * @param {function(boolean): void} changed called when an answer came; true: the person is to say the account
 */
export function begin(changed) {
  end();                                                             // nothing of an older panel
  t = { changed, picked: null, tree: false, folder: undefined, said: null, turn: 0, going: false, timer: 0,
        asked: false };
}

/** The panel closes: an answer on its way is nobody's. */
export function end() {
  if (t) clearTimeout(t.timer);                                      // nothing more is asked
  t = null;
}

/**
 * The folder a start would use now; asked about at once for a panel just opened, then once it is kept.
 * @param {string|null} folder absolute; null: none yet, or one that is still being typed: what was said last stays
 */
export function show(folder) {
  if (!t || folder === t.folder || (folder === null && t.asked)) return;  // nothing new to ask
  t.folder = folder;                                                 // from now on
  clearTimeout(t.timer);                                             // the last one was only passed over
  if (!several(getState()) && (folder === null || !offers(getState(), "worktree"))) return;  // it would change nothing
  t.timer = setTimeout(ask, t.asked ? SETTLE_MS : 0);
  t.asked = true;
}

/**
 * The answer about `folder` on the account chosen now, there or waited for: a start is sent after this alone.
 * @param {string} folder absolute
 * @returns {Promise<void>} once the lines say it, or the panel is closed
 */
export async function settled(folder) {
  const mine = t;                                                    // the panel the start is from
  if (!several(getState()) && !(mine && mine.tree)) return;          // nothing of it goes into the start
  while (mine && t === mine && !holds(folder)) {                     // another's, or none yet
    t.folder = folder;
    await ask();                                                     // again, when it was overtaken by another
  }
}

/**
 * Whether the answer that is there is about `folder` on the account chosen now: what else is asked about that account
 * and folder waits for it.
 * @param {string|null} folder absolute
 * @returns {boolean} with one account: nothing to wait for
 */
export function known(folder) {
  return !several(getState()) || holds(folder);                      // the one there is, or answered
}

/**
 * Follow a push: the chosen account's models are known anew, or the account is gone.
 */
export function render() {
  if (!t || !t.said || t.going || !several(getState())) return;      // nothing asked yet, or on its way; or one alone
  if (!holds(t.said.folder) || numberOf(t.said.source) > t.said.number) ask();  // told anew: both again
}

/**
 * The account a start runs on.
 * @returns {string} its id; "" with one alone
 */
export function source() {
  if (!several(getState())) return "";                               // the one there is
  return wish() ?? there(t && t.said ? t.said.source : null);        // said; else as answered
}

/**
 * Whether it is known on which account a start would run: until the first answer came nobody has said it, and none is
 * named that another one would take the place of a moment later.
 * @returns {boolean} with one account that can be used, or one the person said: at once
 */
export function decided() {
  const state = getState();                                          // the last push
  if (!several(state) || usable(state).length < 2) return true;      // nobody chooses
  return wish() !== null || Boolean(t && t.said);                    // said, narrowed to, or answered
}

/**
 * The accounts a start can run on: all but those whose program is not here.
 * @param {object} state `model/state.State`
 * @returns {object[]} of `state.sources`, by CLI
 */
export function usable(state) {
  return grouped(state.sources).filter((one) => one.lacks !== "program");  // one that is signed out can sign in
}

/**
 * The account New session would begin with if it opened now, for the start card: asked of the backend at most once a
 * call, and not at all where nothing but the page's own state says it.
 * @param {string|null} folder the folder it would open on, absolute; null: none is listed
 * @returns {Promise<string|null>} its id; null: with no folder to say either, that card says none
 */
export async function opening(folder) {
  const all = usable(getState()), chosen = defaultOf(getState());    // the ones a start can run on; the default one
  if (all.length < 2) return all.length ? all[0].id : null;          // nobody chooses
  const said = [chosen, onlyListed(getState())].find((id) => id !== null && there(id) === id);  // as `wish`, with
  if (said !== undefined) return said;                               // nothing said by hand
  return folder === null ? null : there((await about(folder, null)).source);  // the folder's last one, or the likely one
}

/**
 * What a start begins with, in a few words, on the start card.
 * @param {object} state `model/state.State`
 * @param {string} folder the folder as a person reads it; "": not said
 * @param {string|null} id the account; null: not known yet
 * @param {string} [model] the model as its CLI names it, where one is named
 * @returns {string} `~/shop · Claude Code · work`
 */
export function words(state, folder, id, model = "") {
  return [folder, id === null ? "" : properName(state, id), model].filter(Boolean).join(" · ");  // what there is of it
}

/**
 * The account a start runs on, one alone too.
 * @returns {string|null} its id; null: no CLI is on this computer
 */
export function account() {
  const all = usable(getState());                                    // those a start can run on
  if (!all.length) return null;
  return several(getState()) ? source() : all[0].id;
}

/** Whether nobody is signed in on the chosen account: a start signs in first. */
export function signedOut() {
  const one = sourceOf(account());                                   // one alone too: its login comes first as well
  return Boolean(one) && one.lacks === "login";
}

/** Whether a start may go on all the same: its CLI can work by a key of the person's own, with nobody signed in. */
export function anyway() {
  return signedOut() && offers(getState(), "unsigned", account());    // the person's to say: no CLI is named here
}

/**
 * The person says the account: asked about at once.
 * @param {string} id its id
 */
export function pick(id) {
  if (!t || t.picked === id) return;                                 // closed meanwhile, or said already
  t.picked = id;                                                     // from now on, whatever the folder
  if (t.folder !== undefined) ask();                                 // its models, its last choice
}

/**
 * The person looks at the models: the CLI is asked again when its last answer is older than a minute (the backend
 * knows), and what is known stays meanwhile. Its new answer comes as a push (`render`). With one account alone they are
 * the settings'.
 */
export async function look() {
  const mine = t, said = mine && mine.said;                          // the answer that is there
  if (!said || !several(getState())) return;
  const list = await sendCommand("models", { source: said.source, ...at(said.folder), fresh: true });
  if (t !== mine || mine.said !== said || !list.ok) return;          // closed, or asked about another since
  Object.assign(said, { models: list.result, number: list.result.number });
  mine.changed(false);                                               // the lines
}

/**
 * What the chosen account offers of a model and an effort, and the person's last choice on it. While another account is
 * asked about, the one before stays.
 * @returns {{of: string, models: string[], all: object[], called: function(string): string, efforts:
 *   function(string): string[], model: string, effort: string, dropped: object, recent: string[], takes: string,
 *   set: string, why: string, waiting: boolean, known: boolean}} whose; the words `start` takes, each with its name
 *   and its provider, and what a person reads for one; the efforts of one model (`auto`: of the one it stands for,
 *   or of any); the two last ones, or `auto`; those that are offered no more; the models named last; how a start is
 *   given one (`model/model_list`); what `auto` stands for, ""; why there is none, or none newer, ""; whether its
 *   CLI is still being asked; whether it was answered on which account a start runs
 */
export function offer() {
  const state = getState();                                          // the last push
  if (state && !several(state)) return ofSettings(state.settings);   // the backend's lists
  const said = (t && t.said) || NOTHING, list = said.models || NONE;  // as answered
  const efforts = (model) => {                                       // `auto`: of the one it stands for, or of any
    const id = model === AUTO && list.set ? list.set.id : model;
    return [...new Set(list.models.filter((one) => id === AUTO || one.id === id).flatMap((one) => one.efforts))];
  };                                                                 // each once, in their order
  const called = (word) => {                                         // as its CLI names it; by its id where two have
    const { name } = [...list.models, list.set].find((one) => one && one.id === word) || { name: word };  // that name
    return list.models.filter((one) => one.name === name).length > 1 ? word : name;
  };
  return { of: said.source, models: list.models.map((one) => one.id), all: list.models, called, efforts,
    model: said.model, effort: said.effort, dropped: said.dropped, recent: said.recent || [], takes: list.takes,
    set: list.set ? called(list.set.id) : "", why: list.why || "", waiting: list.waiting, known: Boolean(t && t.said) };
}

/**
 * The same for one account alone.
 * @param {object} settings `model/state.SettingsState`
 * @returns {object} as `offer` answers
 */
function ofSettings(settings) {
  const { last_model: model, last_effort: effort } = settings.values;  // the person's, or none yet
  const models = settings.models || [], tries = settings.efforts || [];  // the closed lists of the one there is
  return { of: "", models, all: models.map((id) => ({ id, name: id, group: "" })), called: (word) => word,
    efforts: () => tries, model: model ?? AUTO, effort: effort ?? AUTO, dropped: {}, recent: [],
    takes: models.length || tries.length ? "list" : "nothing", set: "", why: "", waiting: false, known: true };
}

/** Whether a session of the chosen account can have a worktree of its own in the chosen folder. */
export function canTree() {
  return Boolean(t && t.said && t.said.repository) && offers(getState(), "worktree", source()) && !signedOut();
}

/** Whether the next session gets one: the person said so in this panel, and it can. */
export function tree() {
  return Boolean(t) && t.tree && canTree();                          // never kept for another panel
}

/**
 * The person says it.
 * @param {boolean} own a worktree of its own (true), or in place
 */
export function setTree(own) {
  if (t) t.tree = own;                                               // until the panel closes
}

/**
 * The account that is said already, before the folder is looked at.
 * @returns {string|null} its id; null: the backend says which
 */
function wish() {
  const state = getState();                                          // the last push
  if (!t || !several(state)) return null;                            // nothing to say
  return [t.picked, defaultOf(state), onlyListed(state)].find((id) => id !== null && there(id) === id) ?? null;  // by
}                                                                    // hand; once for all; the list's ("" is one too)

/**
 * An account that a start can run on.
 * @param {string|null} id the one wanted; null: none
 * @returns {string} it, or the first one there is when it left or its program is not here; "" with none at all
 */
function there(id) {
  const all = usable(getState());                                    // in their order
  return (all.find((one) => one.id === id) || all[0] || { id: "" }).id;
}

/**
 * Whether the answer that is there is about `folder` on the account chosen now.
 * @param {string|null} folder absolute
 * @returns {boolean} false: the lines are about to change
 */
function holds(folder) {
  return Boolean(t && t.said) && t.said.folder === folder && t.said.wish === wish() && t.said.source === source();
}

/**
 * An account as pushed.
 * @param {string} id its id
 * @returns {object|undefined} of `state.sources`
 */
function sourceOf(id) {
  return getState().sources.find((one) => one.id === id);
}

/**
 * How often the models of an account were told anew, as pushed.
 * @param {string} id its id
 * @returns {number} 0 for one that left, or was never asked
 */
function numberOf(id) {
  return (sourceOf(id) || {}).models ?? 0;                           // `model/model_list`
}

/**
 * A folder as a command takes it.
 * @param {string|null} folder absolute; null: none is chosen yet
 * @returns {object} the argument, or none
 */
function at(folder) {
  return folder === null ? {} : { folder };
}

/**
 * What the backend knows of a folder.
 * @param {string|null} folder absolute; null: none is chosen yet
 * @param {string|null} id the account said already; null: it says which
 * @returns {Promise<object>} `start-choice`'s answer; when it is refused, nothing known: the start then says why
 */
async function about(folder, id) {
  const answer = await sendCommand("start-choice", id === null ? at(folder) : { ...at(folder), source: id });
  return answer.ok ? answer.result : { ...NOTHING, source: id ?? there(null) };
}

/** Ask about the chosen folder, then for that account's models; the lines change once both are there. */
async function ask() {
  const mine = t, turn = ++mine.turn, folder = mine.folder, said = wish();  // what is asked about
  const stale = () => t !== mine || mine.turn !== turn;              // closed, or asked again since
  clearTimeout(mine.timer);                                          // no second one for the same
  mine.going = true;                                                 // until the last one asked is answered
  let now = await about(folder, said);
  if (several(getState()) && now.source !== there(now.source)) {     // that account has left meanwhile
    now = await about(folder, there(now.source));                    // the one that is there
  }
  if (stale()) return;
  const list = several(getState()) ? await sendCommand("models", { source: now.source, ...at(folder) }) : null;
  if (stale()) return;                                               // the settings hold those of one account alone
  mine.going = false;
  mine.said = { ...now, folder, wish: said, models: list && list.ok ? list.result : null,
    number: list && list.ok ? list.result.number : numberOf(now.source) };
  mine.changed(Boolean(now.ask));                                    // the lines, and the launch line
  render();                                                          // what was pushed meanwhile
}
