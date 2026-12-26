// The new-session panel: one box, in the order it is read (`js/new_box`): `in` a folder (`js/new_folder`), `with` an
// account (`js/panel_with`), the first prompt, `model` (`js/panel_choice`), `edits`, the start; under it one line for
// what has to be said (`js/new_said`) and `or resume one` (`js/panel_tail`). Everything has a value as it opens, the
// likely one, and the keys are in the prompt: ↵ starts, whatever else is or is not said. A value is a word that opens
// its list in the box (`js/new_values`); the keys between them are `js/new_keys`'.
// This module opens and closes the panel, and starts. It takes the centre pane (which panel is open is local to the
// page) and closes once the pane shows what was pressed. What a start begins with is the backend's answer about the
// chosen folder (`js/start_terms`), and a start waits for it. An account nobody is signed in on makes the start
// `↵ sign in`: its login first, then the session (`js/start_later`). A prompt that was not sent stands there again at the
// next opening (`js/prompt_kept`). With no folder known `in` stands open, with no CLI on the computer `with`.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { giveBack, lend } from "./keys_here.js";                    // who had the keys gets them back
import { sayHeld } from "./keymenu.js";                              // the message line, for a start refused late
import * as added from "./new_added.js";                             // one more account, asked for from here
import * as box from "./new_box.js";                                 // the elements, the room for a list
import * as folder from "./new_folder.js";                           // the value `in`
import * as keys from "./new_keys.js";                               // Tab, the arrows between the stops
import * as said from "./new_said.js";                               // the line under the box
import * as values from "./new_values.js";                           // the values and their lists
import * as paneKeys from "./pane_keys.js";                         // the keys of a session just opened
import * as choice from "./panel_choice.js";                         // the value `model`
import * as tail from "./panel_tail.js";                             // `or resume one`
import { accountSaid, editsValue, withValue } from "./panel_with.js";  // the values `with` and `edits`
import * as promptKept from "./prompt_kept.js";                     // a prompt typed and not sent
import { properName, several } from "./sources.js";                  // what an account is called; one, or more
import { signInFirst } from "./start_later.js";                      // a login, then the start
import * as terms from "./start_terms.js";                           // the account, and what is known of the folder
import { getState } from "./store.js";                               // the last pushed state, at a press's answer

const NO_TREE = "no worktree can be made there: it would edit in place";  // the folder changed under the press
const LOW = 180;                                                     // px a list opens with without asking for more
let region = null;                                                   // `#panel`, while this panel is open
let starting = false;                                                // the pane's kind a press waits for, or false
let parts = null;                                                    // the panel's elements
let wanted = null;                                                   // what the next opening begins with (`begin`)

/**
 * Show the panel over the centre pane. Asked again while it is open (`n`, the head's `+`, the empty card's line),
 * nothing is built again: what was typed and what was chosen stay, and the prompt takes the keys.
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  if (region) { take(); draw(); return begun(); }                    // kept whole, but for what it is asked to begin with
  lend();                                                            // who has the keys gets them back
  region = el;                                                       // the panel's place
  starting = false;                                                  // nothing sent yet
  terms.begin(answered);                                             // what a start there begins with
  parts = build();
  region.replaceChildren(parts.el);
  region.scrollTop = 0;                                              // from its top, wherever another panel stood
  region.hidden = false;                                             // shown
  showTitle("new", "New session");                                   // it takes the centre and names it
  const draft = promptKept.left();                                   // typed the last time, and not sent
  if (draft) { parts.prompt.value = draft.text; wanted = wanted || draft; }  // with its folder and account, unless others are asked for
  take();                                                            // what it was asked to begin with
  draw();
  begun();
}

/** Where the keys begin: the prompt; the list of what is missing before anything can start. */
function begun() {
  const missing = !folder.chosen() ? "in" : terms.account() === null ? "with" : "";
  if (missing) values.open(missing); else parts.prompt.focus();
}

/**
 * Open the panel on a folder and an account; nothing starts.
 * @param {{folder?: string, source: string}} what the folder, absolute (left out: the one it opens on); the account's id
 */
export function begin(what) {
  wanted = what;                                                     // until it is open
  document.dispatchEvent(new CustomEvent("ade:panel", { detail: "new" }));  // as `+` asks for it (`js/main`)
}

/** What the panel was asked to begin with, taken once, as if the person had chosen it. */
function take() {
  if (!wanted) return;                                               // by `n` or `+`: as ever
  const { folder: path, source } = wanted;
  wanted = null;                                                     // the next opening is its own
  if (source !== undefined && source !== null) terms.pick(source);   // as if said on `with`
  if (path) folder.begin(path);                                      // left out: the one it opens on
}

/**
 * What is known of the chosen folder has come, or changed: the values say it.
 * @param {boolean} ask the account is for the person to say, once in a panel: the list of `with` stands open under the
 *   likely one, and the keys stay in the prompt, where ↵ starts on it
 */
function answered(ask) {
  draw();
  if (ask && !values.isOpen()) values.open("with", false);           // never over a list the person opened
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and buttons give the keys back where they were as it opened;
 * an action that leaves for something else (`js/panels`) closes it without moving them.
 * @param {boolean} [focus] give the keys back (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  promptKept.keep(parts.prompt.value, (folder.chosen() || {}).path, terms.account());  // not sent yet
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  region = parts = null;                                             // closed
  terms.end();                                                       // nothing more is asked
  folder.end();
  added.left(focus);                                                 // one more account is waited for, or not
  if (focus) giveBack();                                             // where they were
  return true;                                                       // it was open
}

/**
 * The pane shows what was pressed: the panel closes, and the keys go there once this push is drawn whole. Until then a
 * card may still stand in the pane (the start card, a session at rest), and what is not displayed takes no focus: the
 * question a new folder is asked would be read in the pane and answered in the list.
 */
function toPane() {
  close(false);                                                      // the centre comes back
  queueMicrotask(() => document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" })));  // the keys there
}

/**
 * A session was opened from the panel's tail: the panel closes, and the keys go to it as soon as the pane shows it.
 * @param {string} key its row's key
 */
function opened(key) {
  close(false);                                                      // the centre comes back
  paneKeys.open(key);                                                // under its loader, then in its terminal
}

/**
 * A start answered and the pane never showed its launch: a CLI whose sessions run in a terminal of their own
 * (`usecases/start_held`). The panel closes, the keys with the new session unless the person moved on meanwhile.
 * @param {{key: ?string, selected: (boolean|undefined)}} session the answer
 */
function started(session) {
  if (session.selected) return opened(session.key);                  // it is in the pane
  close(false);                                                      // listed, not selected: the keys stay
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (!region) return;                                               // not open: nothing to draw
  if (starting && state.terminal.kind === starting) return toPane();  // the pane shows what was pressed: done
  terms.render();                                                    // the models known anew, an account that left
  draw();
}

/**
 * The panel's elements, its values and its keys.
 * @returns {object} the elements by name (`js/new_box.build`)
 */
function build() {
  const p = box.build({ start: () => start(), cancel: () => close(), anyway: () => start("launch", said.says, true) });
  const room = () => box.room(p);                                    // for an open list
  const took = (later) => { if (later) return draw(); values.taken(); if (terms.account() === null) values.open("with"); };
  const within = folder.value({ taken: took, leave: (to) => values.close(to), room });  // with no CLI, that is next
  values.build([within, withValue(() => added.ask(folder.chosen())), choice.modelValue(), editsValue()], {
    lines: p.lines, under: p.under, prompt: p.prompt, listed: () => high(p),
    changed: () => { if (!starting) said.chosen(); draw(); } });
  said.begin(p);
  const its = (then) => (key) => { if (!parts || parts === p) then(key); };  // answered late: not for the next panel
  p.el.append(...tail.mount({ prompt: () => p.prompt.focus(), close: () => close(),  // the line, what it folds
    opened: its(opened), toPane: its(toPane), said: (text) => said.says(text), send: (say) => start("agents", say) }));
  keys.mount(p, tail.stops);
  p.el.addEventListener("keydown", onKey);                           // after them: ↵, Esc
  p.prompt.parentElement.addEventListener("pointerdown", () => values.close());  // a press there: no list open
  return p;
}

/** The open list as high as leaves the prompt and the start in sight; it keeps that height. */
function high(p) {
  const list = p.under.find((el) => !el.hidden);
  p.el.dataset.open = values.isOpen() || "";                         // the prompt is as high as its words then
  document.dispatchEvent(new CustomEvent("ade:listed"));             // Esc is another key now (`js/menu_entries`)
  delete p.el.dataset.tight;
  if (!list) return;
  if (box.room(p) < LOW) p.el.dataset.tight = "";                    // the prompt gives what it does not use
  const room = box.room(p);
  list.style.setProperty("--room", `${Math.max(0, Math.floor(room))}px`);  // where its boxes scroll (panel_new.css)
  folder.high();                                                     // once its rows are there
  choice.high(room - list.offsetHeight);                             // a long choice of models: fewer lines
}

/**
 * Say which panel takes the centre: the pane hides its tabs and shows the title, and the top line names it.
 * @param {string|null} name the panel (`new`), or null when it closes
 * @param {string} title the words over the panel
 */
function showTitle(name, title) {
  const pane = document.getElementById("pane");                      // the centre
  pane.classList.toggle("panel-open", name !== null);                // it takes the centre (centre.css)
  if (name) pane.dataset.panel = name; else delete pane.dataset.panel;  // read by `js/topline`
  document.getElementById("pane-title").textContent = title;         // over the panel, in the tab row
  document.dispatchEvent(new CustomEvent("ade:panel-shown", { detail: name }));  // the top line redraws
}

/** Draw what is chosen and what follows from it. */
function draw() {
  if (!parts) return;                                                // closed meanwhile
  const at = folder.chosen(), path = at && at.path;
  terms.show(path);                                                  // what a start there begins with
  values.draw();                                                     // the values, as they are now
  said.draw();                                                       // what has to be said of them
  const known = path !== null && terms.known(path);                  // else its conversations wait for the account
  tail.show(known ? path : null, terms.source(), path !== null && !known);
  const out = terms.signedOut(), words = out ? "↵ sign in" : "↵ start";  // what Enter does
  if (parts.go.textContent !== words) parts.go.textContent = words;
  const where = at ? `starts in ${at.shown}` : "", whose = accountSaid();  // said round the prompt for the eye
  const all = [where, whose].filter(Boolean).join(", ");
  write(parts.go, { "aria-label": out ? "sign in" : "start", "aria-description": all || null });
  write(parts.prompt, { "aria-description": all || null });          // where the keys are
}

/**
 * The panel's own keys, once nothing in it took them: Enter starts (Shift+Enter is a new line in the prompt), Esc closes
 * the open list, the keys on its value, then the panel.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  event.stopPropagation();                                           // the key map is not asked
  if (event.defaultPrevented) return;                                // taken: a stop, a list
  if (event.key === "Escape") { event.preventDefault(); return void (values.close("value") || close()); }
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); start(); }
}

/**
 * A press: Enter or the start begins a session (`launch`); the agent view's row opens it (`agents`). With no folder, or
 * no CLI, what is missing opens and nothing starts. Ignored while a press is awaited.
 * @param {string} [kind] `launch` or `agents`: what the pane shows once it ran
 * @param {function(string, boolean=): void} [say] where its words are drawn, and whether they refuse (left out: the
 *   line under the box)
 * @param {boolean} [unsigned] `start anyway`: the account works with nobody signed in
 */
function start(kind = "launch", say = said.says, unsigned = false) {
  if (!parts || starting) return;                                    // closed, or already sent
  const at = folder.chosen();
  if (!at) { values.open("in"); return folder.first(); }             // why nothing starts, said there
  if (terms.account() === null) return values.open("with");          // no CLI yet
  send(kind, at.path, kind === "launch" ? parts.prompt.value.trim() : "", say, unsigned);
}

/**
 * Send the press with what the values show, once they show what is known of its folder: a start always says the model
 * and the effort, a named value or `auto` (no value), with several accounts the account, and a worktree when it is to
 * have one; the agent view gets the named ones only (`auto` left out, no flag); the panel stays until the pane
 * shows `kind`, or says why not. Where nobody is signed in, the start is its account's login first, unless the person
 * said to start anyway: the backend keeps that with the account.
 * @param {string} kind `launch` (`start`) or `agents` (`agent-view`)
 * @param {string} where the folder, absolute
 * @param {string} prompt a start's first prompt, or empty
 * @param {function(string, boolean=): void} say where its words are drawn, and whether they refuse
 * @param {boolean} unsigned `start anyway`
 */
async function send(kind, where, prompt, say, unsigned) {
  const mine = parts, own = terms.tree();                            // the panel the press is from; as it was drawn
  starting = "asked";                                                // not twice; an earlier launch may be in the pane
  say(kind === "launch" && (unsigned || !terms.signedOut()) ? "starting…" : "opening…");  // said
  await terms.settled(where);                                        // the account that folder starts on
  if (parts !== mine) return;                                        // closed meanwhile
  if (own && !terms.tree()) { starting = false; return say(NO_TREE, true); }  // never in place unasked
  const args = argsOf(kind, where, prompt, unsigned);
  const signIn = kind === "launch" && terms.signedOut() && !args.unsigned;  // nothing runs there yet
  if (signIn) args.source = terms.account();                         // one alone too: its login is named
  starting = kind;                                                   // sent: until the pane shows it
  const answer = await (signIn ? signInFirst(args)
    : kind === "launch" ? sendCommand("start", args) : sendCommand("agent-view", args));
  if (answer.ok && kind === "launch" && !signIn) began(prompt);      // the session has it
  if (parts !== mine) return void (answer.ok || sayHeld(`${properName(getState(), args.source)} did not start: ${
    answer.error.replace(/^error: /, "")}`));                        // closed meanwhile (a login does as it opens): said there
  if (answer.ok && kind === "launch") return started(answer.result);  // no launch showed in the pane
  if (answer.ok) return render(getState());                          // the close rule again: a view opened over an
                                                                     // open one changes nothing pushed
  starting = false;                                                  // it can be tried again
  say(answer.error, true);                                           // as written
}

/**
 * What is sent, from what the values show.
 * @param {string} kind as `send` takes it
 * @param {string} where the folder
 * @param {string} prompt the first prompt
 * @param {boolean} unsigned `start anyway`
 * @returns {object} the command's arguments
 */
function argsOf(kind, where, prompt, unsigned) {
  const c = choice.chosen();                                         // what the rows show
  if (kind !== "launch") return { folder: where, ...(c.model ? { model: c.model } : {}), ...(c.effort ? { effort: c.effort } : {}) };
  const args = choice.startArgs(where, prompt, c);                   // a start says both
  if (several(getState())) args.source = terms.source();             // one alone is not named
  if (terms.tree()) args.worktree = true;                            // else its edits are in place
  if (unsigned && terms.anyway()) args.unsigned = true;              // on the account it was said of
  return args;
}

/** A session runs with this prompt: it is kept no more, and leaves the panel, which may have been opened again since. */
function began(prompt) {
  promptKept.sent(prompt);                                           // until now, whatever became of the panel
  if (parts && parts.prompt.value.trim() === prompt) parts.prompt.value = "";  // not to be sent twice
}
