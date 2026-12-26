// The key menu in `#keymenu` (chosen on pictures):
// a cell at its left that this module keeps empty (its arrow went; the update line's), the keys of
// the moment centred, each key bright and its word dim (`look.keyWord`), 28 px between two and no sign (in a
// bar keys stand apart by space alone) — `n new session`, `↵ open`, `f session alone`, `? help`, with
// `e file alone` after `↵ open` while a file is open, then, while that file has two views and the keys, its own key and
// what it shows (`ctrl+shift+v show as text`, `js/file_views`), `w waiting` before `? help` while a row needs you
// (`state.need_you`), and `r restart to update` before `? help` while the selected row's process runs an older Claude
// Code than the installed one (below) — and at its right end the shell control, its icon then its word, never lit (a
// press runs what the shell's chord runs, through `run`, and moves no focus itself; its hint names the chord, read from
// the key map at each draw). Settings stands in the top bar (`js/topbar`); the menu is shown or hidden for good by
// `quick_commands` there. Every entry
// takes the menu's own `dim`, each key the text colour; no bar. The other keys of the map (`d`, `tab`, `o`,
// `ctrl+q`, …) keep working by their keys and are listed by the help panel. One line in the keys' place says the last
// thing the page must tell the person (an answer that refused, a part not built yet, once each a settings file the
// start could not use); it takes no room of the session's.
// The entries themselves are `js/menu_entries`'; the menu opened by the reserved chord is `js/quick_bar`'s.
// Every entry is a control that runs what its key runs («No new key»): `js/main` hands
// this module the key map's one function (`keys.run`) at mount, so that no import cycle is made; a press on an entry
// never takes the focus. The menu follows the focus, the page's own state (`js/keys_here`): with the focus in the
// terminal it shows
// only what works there, `ctrl+q quick commands` and `help` (no key drawn: `?` is the session's there), with
// `restart to update` between them (no key drawn) on the same terms as in the list; anywhere else the keys above; with
// the focus in the shell's drawer, `ctrl+q quick commands`, the shell's chord to hide it, and
// `help`. A field, a menu, a list opened over the page or a panel that has the focus keeps the keys from the list: the
// menu then shows the few that work in it (`KEEPERS`: `↵ open`, `esc close`, `help` in the filter's line, `↵ save`, `esc
// cancel` in a rename; on a line's number the file's own key too), and a press on one is that key pressed there. The
// Diff tab's filter shows what the terminal does. It draws again from the store when the focus moves. While the list's
// edit mode is on (heard as `ade:edit`), the list's entries are the mode's only: `↵ rename`, `d hide`, `p pin`, `esc
// done`.
// `restart to update` is drawn only while the selected row's `behind` (the backend's words) is not empty, its `actions`
// hold `restart`, the edit mode is off and the agent view's row is not lit (no session is acted on then); with no chord
// for `restart` in the key map it is drawn with no key and works by a press. It runs `restart` through `run`, as `r`
// does (pressed twice: `js/keys` brings the keys to the list first when they are the session's and the list is shown);
// while a `restart` is pending for that row (`js/twice`, heard as `ade:twice`) its word reads `again to restart`.
// The menu hidden by the person's setting `quick_commands` (`js/layout` writes `hidden`): a message is never
// lost. Each non-empty `say` puts `data-said` on the region for five seconds from that `say` (a new message starts the
// time again, an empty one ends it at once), wherever the window is; `centre.css` draws the message line alone, out of
// the flow, while the region is hidden, carries it, is not peeked and the window is not the session alone. It is the
// page's own state, as `js/twice`'s pending press is: nothing is sent, another page shows nothing of it. Shown or
// hidden, a message's words go at the end of its five seconds, and at once at the next key press (heard first, in the
// capture phase, before `js/keys` acts on that press: a message said by the same press comes after and keeps its time).
// A message said by `sayHeld` has no five seconds: it stays until the next key press, the next pointer press anywhere
// in the window (one listener of the window, in the capture phase: the press that led to it came before it), or the
// next `say` of anyone, an empty one too (a link shown in its folder: the file manager takes the focus, and a timed
// message would be gone at the return). The press that brings the window back to the front does not count: whoever comes
// back from the browser to a sign-in would lose its answer by the very press that shows it.
// All of it has the look of the line that stands after a session was hidden (`js/hidden_said`; the owner on 26 December:
// «from now on, we should follow this style»): the words in their hue on a faint ground of it, over the whole line
// (`centre.css`). Yellow is what is refused, warns or asks (`say`); the green of «ready», after the family's check, what the
// person did and worked (`done`); the palette's red, that of a leading hound's eyes, after the trash, what is gone for
// good (`gone`); the text's colour what is only so (`news`). It comes up from the window's lower edge and goes back as
// every message does (`js/message_moves`): gone for the page at once, whatever still moves.
import * as fileViews from "./file_views.js";                       // the open file's other view, while it has the keys
import { align } from "./head_caps.js";                              // the shell's icon on its word's capitals
import { control, icon } from "./look.js";                           // the look's small builders
import { where } from "./keys_here.js";                              // where the keys go now
import { chordOf, kept, keptEntries, listEntries, runs, shellEntries, terminalEntries, updateEntry,
  viewEntry } from "./menu_entries.js";                              // the keys that apply, as controls
import { comes, goes } from "./message_moves.js";                    // how a message comes and goes
import * as quick from "./quick_bar.js";                             // the menu opened by the reserved chord
import { changed } from "./same.js";                                 // what was drawn last
import { getState } from "./store.js";                               // the last pushed state, for a focus that moved
import { tell } from "./told.js";                                    // the line a screen reader hears

const SHELL_HINT = "Show or hide the shell";                        // the shell control's hint; its chord added
const SAID_MS = 5000;                                                // a message's five seconds as the line alone
const BACK_MS = 500;                                                 // a press so soon after the window came back is its own
const SAID = "data-said";                                            // the region's attribute for that time (centre.css)
const OVER = "data-over";                                            // and for a message in place of the keys
let editing = false;                                                 // the list's edit mode is on (`ade:edit`)
let items = null;                                                    // the centred keys
let said = null;                                                     // the last message
let region = null;                                                   // `#keymenu`, which carries `data-said`
let saidTimer = null;                                                // the running five seconds, or null
let held = false;                                                    // the line's message waits for a press (`sayHeld`)
let back = -Infinity;                                                // when the window came to the front last
let act = () => {};                                                  // runs a value of the key map, as its key does
let shell = null;                                                    // the shell control, at the right end
let told = new Set();                                                // the settings' problems said on this page

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 * @param {function(string): void} [run] runs a value of the key map exactly as its key does (`keys.run`)
 */
export function mount(el, run = act) {
  act = run;                                                         // the key map's one path
  runs(run);                                                         // each entry's too
  region = el;                                                       // for the message's five seconds
  said = document.createElement("div");                              // the message line
  said.className = "said";                                           // in the keys' place, only when it says something
  const left = document.createElement("div");                        // the left end, kept empty: the keys stay
  left.className = "menu-left";                                      // centred in the menu's three columns
  items = document.createElement("div");                             // the keys
  items.className = "menu-keys";                                     // centred
  const right = document.createElement("div");                       // the right end
  right.className = "menu-right";                                    // the shell control
  shell = control(face("square-terminal", "shell"), SHELL_HINT, () => act("shell"));  // what the shell's chord runs
  shell.classList.add("menu-shell");                                 // in the menu's one tone
  shell.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  right.append(shell);                                               // placed
  new ResizeObserver(() => align(shell.firstChild, right)).observe(right);  // the icons on the words' capitals
  el.append(said, left, items, right);                               // in the region
  window.addEventListener("keydown", cleared, true);                 // the capture phase: before `js/keys`
  window.addEventListener("pointerdown", released, true);            // a pointer press: a held message goes
  window.addEventListener("focus", () => { back = performance.now(); });  // from another window
  for (const kind of ["focusin", "focusout"]) {                      // the focus moved: the menu follows it
    document.addEventListener(kind, () => { if (getState()) render(getState()); });  // from the last push
  }
  document.addEventListener("ade:edit", (event) => { editing = event.detail; if (getState()) render(getState()); });
  document.addEventListener("ade:listed", () => { if (getState()) render(getState()); });  // a list of New session's, or none
  document.addEventListener("ade:quick", () => { if (getState()) render(getState()); });  // opened, or gone
  document.addEventListener("ade:twice", () => { if (getState()) render(getState()); });  // the entry's pending word
}

/**
 * Draw the pushed state (at every push, and when the focus moves). Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  sayProblems(state);                                                // a settings file the start could not use
  if (quick.leaving()) return;                                       // on its way out: its keys stay as they are
  const waiting = state.need_you > 0;                                // someone needs you: `w` applies
  const terminal = typedInDiff() ? "term" : where();                 // where the keys go now (js/keys_here)
  const own = kept();                                                // the keys of a field, a menu or a panel, or null
  const facts = fileViews.withKeys();                                // the open file, with two views and the keys
  const view = facts && fileViews.words(facts.two_views, facts.path).toLowerCase();  // what its key shows, or null
  const update = updateEntry(state, editing);                        // `restart to update`'s word and hint, or null
  if (!changed("keymenu", { keys: state.keys, file: state.view.file !== null, waiting, terminal, own, editing,
    update, view })) return;                                         // the same keys as drawn
  const entries = own ? keptEntries(own, viewEntry(state.keys, view))  // a field's, a menu's; a line's number
    : terminal === "term" ? terminalEntries(state.keys, update)      // the session's
      : terminal === "shell" ? shellEntries(state.keys) : listEntries(state, waiting, update, view,
        editing);                                                    // the list's
  items.replaceChildren(...entries);                                 // whole
  const chord = chordWord(state.keys, "shell");                      // the chord that does what the control does
  const hint = chord ? `${SHELL_HINT}, as ${chord} does` : SHELL_HINT;  // with none mapped, the words alone
  shell.title = hint;                                                // its hint
  shell.setAttribute("aria-label", hint);                            // and its name
}

/**
 * An icon and its word side by side, as a control of the right end shows them.
 * @param {string} name a key of `look.ICONS`
 * @param {string} word the word after it
 * @returns {HTMLElement} the face of the control
 */
function face(name, word) {
  const el = document.createElement("span");                         // its icon and its word
  el.className = "with-icon";                                        // side by side (gap 6)
  el.append(icon(name), word);                                       // the icon, then the word
  return el;                                                         // given to `look.control`
}

/**
 * Whether the Diff tab's filter has the focus: its field keeps every key but a chord, Tab and Esc (`js/diff_filter`),
 * as the terminal does.
 * @returns {boolean} true: the terminal's entries are drawn
 */
function typedInDiff() {
  return Boolean(document.activeElement && document.activeElement.closest(".diff-filter"));  // read as `where` reads it
}

/**
 * Say once, in the message line, each problem of a file of the app's; again when it was well meanwhile.
 * @param {object} state `model/state.State`
 */
function sayProblems(state) {
  const fresh = state.settings.problems.filter((p) => !told.has(p.message));  // not said yet on this page
  told = new Set(state.settings.problems.map((p) => p.message));     // once each, while it lasts
  if (fresh.length) say(fresh.map((p) => p.message).join("; "));    // after the start, in the message line
}

/**
 * Show one message in the place of the keys for five seconds from now, or until the next key press; while the menu
 * is hidden by the setting it is drawn alone for that time (`data-said` on the region, drawn by `centre.css`). A screen
 * reader is told it too (`js/told`).
 * @param {string} text what the person should read
 */
export function say(text) {
  if (!said) return;                                                 // not mounted yet: nothing to write in
  const stood = region.hasAttribute(SAID);                           // one stands there
  const stays = stood && text && (region.hasAttribute(OVER) || text === said.textContent);  // new words for a held row,
                                                                     // or the same ones: in its place
  if (stood && !stays) goes(line(), "bottom");                       // the one before
  held = false;                                                      // a held message ends with any `say`
  said.textContent = text;                                           // replaced whole
  said.className = "said";                                           // yellow, as what is refused or asks (centre.css)
  clearTimeout(saidTimer);                                           // a new message starts the time again
  saidTimer = text ? setTimeout(unsaid, SAID_MS) : null;             // five seconds from the `say`; none for silence
  region.toggleAttribute(SAID, !!text);                              // on for a message, off at once for silence
  region.removeAttribute(OVER);                                      // the keys are back, whoever speaks
  if (text && !stays && !peeked()) comes(line(), "bottom");
  tell(text);                                                        // and heard
}

/**
 * What is drawn of a message: the whole foot while the menu is closed, its own line over the keys while it stands.
 * @returns {HTMLElement} what comes and goes
 */
function line() {
  return region.hidden && !peeked() ? region : said;                 // centre.css
}

/**
 * Whether the pointer at the lower edge shows the menu: a message is a line in it then, and comes with it.
 * @returns {boolean} true while it is shown so
 */
function peeked() {
  return region.classList.contains("peek");                          // js/peek
}

/**
 * Show good news there: as `say`, in the text's colour, for it warns of nothing.
 * @param {string} text what was done
 */
export function news(text) {
  say(text);                                                         // for as long, and heard
  if (said) said.classList.add("news");                              // centre.css
}

/**
 * Say there that what the person did worked: the family's check, then the words, in the green of «ready».
 * @param {string} text what was done
 * @param {boolean} [stays] with no time, as `sayHeld`: the person may be in another window
 */
export function done(text, stays = false) {
  (stays ? sayHeld : say)(text);                                     // as every message, and heard
  signed("done", "check");
}

/**
 * Say there that something is gone for good: the trash, then the words, in the palette's red. What comes back is not
 * said here but beside its «undo» (`js/hidden_said`).
 * @param {string} text what is gone
 */
export function gone(text) {
  say(text);                                                         // as every message, and heard
  signed("gone", "trash");
}

/**
 * Give the message that was just written its hue and its sign.
 * @param {string} tone the hue's class (centre.css)
 * @param {string} name the sign, a key of `look.ICONS`
 */
function signed(tone, name) {
  if (!said) return;                                                 // not mounted yet
  said.classList.add(tone);
  said.prepend(icon(name));                                          // in the look that is chosen (`js/look`)
}

/**
 * Show one message in the place of the keys with no time: it stays until the next key press, the next pointer press
 * in the window, or the next `say` (an empty one too); while the menu is hidden it is drawn alone as long.
 * @param {string} text what the person should read
 */
export function sayHeld(text) {
  say(text);                                                         // written as any message, `data-said` with it
  clearTimeout(saidTimer);                                           // no five seconds for this one
  saidTimer = null;                                                  // none runs
  held = Boolean(text) && Boolean(said);                             // a press ends it; silence holds nothing
}

/**
 * Show one message in place of the keys, with no time (as `sayHeld`): the menu keeps its height to the pixel, so the
 * terminal keeps its size; while the menu is hidden it is drawn alone, as every message.
 * @param {string} text what the person should read
 */
export function sayOver(text) {
  sayHeld(text);                                                     // until a press, or the next `say`
  if (region) region.toggleAttribute(OVER, held);                    // the keys not drawn meanwhile (centre.css)
}

/**
 * Take a message away once what it was about is over; another one said meanwhile stays.
 * @param {string} text the message, as it was said
 */
export function unsay(text) {
  if (said && said.textContent === text) say("");                    // it stands there still
}

/**
 * A pointer press anywhere in the window, heard before the page acts on it: a held message goes at once, but for the
 * press that brought the window back; a timed one keeps its time.
 */
function released() {
  if (held && performance.now() - back > BACK_MS) say("");           // silence ends it
}

/**
 * The five seconds of the last message are over: its words go, from the menu's line and from the line alone.
 */
function unsaid() {
  saidTimer = null;                                                  // spent
  goes(line(), "bottom");                                            // the way it came
  region.removeAttribute(SAID);                                      // centre.css draws nothing of it now
  said.textContent = "";                                             // the words go, the menu shown or hidden
}

/**
 * A key press, heard before the page acts on it: a message standing goes at once.
 */
function cleared() {
  if (said && said.textContent) say("");                             // silence ends the time too
}

/**
 * A refused answer's words with the command named once: the error as it is when it already begins with the
 * command's own name and a colon (the table names it when an argument is refused: `size: must be…`), else the
 * page's word for what was asked before it (`open: a.py: no such file…`). The table's answers do not change.
 * @param {string} word the page's word for what was asked (`widths`, `open`)
 * @param {string} error the answer's `error`
 * @param {string} [name] the command's name, when it is not `word` (`open-file` for `open`)
 * @returns {string} what the person reads
 */
export function refused(word, error, name = word) {
  return String(error).startsWith(`${name}:`) ? String(error) : `${word}: ${error}`;  // the name said once
}

/**
 * The chord the menu draws for a value of the key map (`r`, `ctrl+q`, `↵`), or "" when the map has none.
 * @param {object} keys `state.keys`: chord → value
 * @param {string} value a command's name or `page:<action>`
 * @returns {string} for the eye
 */
export function chordWord(keys, value) {
  return chordOf(keys, value);                                       // as its entries draw it
}
