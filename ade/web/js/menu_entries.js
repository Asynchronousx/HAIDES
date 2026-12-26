// The key menu's entries (`js/keymenu` places them): which keys apply where the keys go now, each a control that runs
// what its key runs. The list's, the edit mode's, the session's, the shell drawer's, and those of what keeps every
// key while it has the focus. Nothing is decided here beyond that, and nothing is sent.
import { aloud } from "./aloud.js";                                  // a key's sign, in a word
import { write } from "./aria.js";                                   // what a reader is told
import { shown as drawn } from "./chord_shown.js";                   // a chord as this system's people read it
import { keyWord, control } from "./look.js";                  // the look's small builders
import { pressed } from "./twice.js";                                // a pending first press: the entry's words
import { lit as viewLit } from "./view_row.js";                      // the agent view's row lit: no session acted on

const ENTRIES = ["page:new", "page:type", "centre", "page:view", "fold", "page:waiting", "restart", "page:help"];
const RESTART = "restart", VIEW = "page:view";                       // drawn only for an older program; in a file alone
const UPDATE = { word: "restart to update", again: "again to restart" };  // its word; while a press is pending
const WORDS = {                                                      // a value of the key map → its word in the menu
  "page:new": "new session", "page:type": "open",
  centre: "file alone",                                              // only while a file is open
  fold: "session alone", "page:waiting": "waiting",                  // `w` only while a row needs you
  unfold: "quick commands", "page:help": "help",                           // the terminal's two, and help
  shell: "hide shell",                                               // the shell's drawer, from inside it
};
const HINTS = {                                                      // a control's hint: what it does
  "page:new": "A new session", "page:type": "Type in the session, or open it",
  centre: "Show the open file alone, or the session beside it",
  fold: "The session alone, or back to what it hid",
  unfold: "The quick commands: the keys go to the list, and this line shows what they do",
  "page:help": "Help: every key and what it does",                   // also its name (`look.control`)
  "page:waiting": "Go to the next session that needs you, the longest wait first",
  "page:view": "Show the open file, and every file of its kind, in its other view",
  shell: "Hide the shell, the keys back to the session",             // from inside the drawer
};
const MODE = [["page:type", "rename", "Rename the selected session in place"],  // the edit mode's entries
  ["hide", "hide", "Hide the selected session (pressed twice)"], ["pin", "pin", "Pin or unpin the selected session"],
  ["page:back", "done", "Leave the edit mode"]];
const HELP = ["", "help"];                                           // help with no key drawn: `?` is typed there
const KEEPERS = [                                                    // what keeps the keys while it has the focus; its own
  [".rename-field, .group-field, .account-name, .name-field",
    [["enter", "save", "Save the name"], ["esc", "cancel", "Leave the name as it was"]]],
  [".model-field", [["enter", "choose", "Choose this model"], ["esc", "close", "Close the list of models"]]],
  [".filter-field", [["enter", "open", "Open what is chosen in the list"], ["esc", "close", "Close the filter"], HELP]],
  [".cli-signs", [["enter", "list, or leave out", "List this CLI's sessions, or leave them out"],
    ["esc", "back", "Give the keys back to the list"], HELP]],       // the row of the CLIs' signs (`js/cli_signs`)
  [".closing", [["esc", "keep it open", "Keep the window open"]]],   // the question of a closing window (`js/closing`)
  ["#tb-menu[data-inner]", [["esc", "back", "Back to the view before"]]],  // behind the box's first view
  ['.switcher, .strip-list, .wt-list, [role="menu"]', [["esc", "close", "Close it"]]],  // a press elsewhere closes it too
  [".tab-pages", [["enter", "open", "Show the pages this session published"],
    ["esc", "back", "Give the keys back to the session"], HELP]],    // the word of a session's pages (`js/artifacts`)
  ["#whose.opens", [["enter", "accounts", "Show the accounts this session can go on with"],
    ["esc", "back", "Give the keys back to the session"], HELP]],    // the account's name (`js/change_account`)
  [".other-folder", [["enter", "take the folder", "Take the folder that is lit, or the one the line under the field names"],
    ["esc", "close the list", "Close the list, the folder as it was"]]],  // New session's lists (`js/new_values`)
  [".choice-inner", [["enter", "choose", "Choose what is lit"], ["esc", "close the list", "Close the list, as it was"], HELP]],
  [".panel-new:has(.choice-fold.open)", [["esc", "close the list", "Close the open list"], HELP]],
  ["#panel", [["esc", "close", "Close the panel"], HELP]],
  [".gutter[data-line]", [["enter", "put in the session", "Put this line's place in the session's input, unsent"],
    ["esc", "back", "Give the keys back to where they were"], HELP]],  // a line's number in the file pane (`js/line_ref`)
];
const AS_PRESSED = { enter: "Enter", esc: "Escape" };                // one of those keys → the browser's name for it
let act = () => {};                                                  // runs a value of the key map, as its key does

/**
 * Take the key map's one path, handed on by the menu.
 * @param {function(string): void} run runs a value of the key map exactly as its key does (`keys.run`)
 */
export function runs(run) {
  act = run;                                                         // for every entry's press
}

/**
 * The keys of what keeps every key while it has the focus (`KEEPERS`), or null: the list's or a terminal's work.
 * @returns {?Array<string[]>} its keys: the key's name, its word, its hint
 */
export function kept() {
  const el = document.activeElement;                                 // where the keys go
  const found = KEEPERS.find(([within]) => el && el.closest(within));  // the first that holds it
  return found ? found[1] : null;                                    // its own keys
}

/**
 * The entries while a field, a menu, a list or a panel keeps the keys: each a key of its own, a press on it that key
 * pressed there, and help with no key where it has one.
 * @param {Array<string[]>} keys as `kept` gives them
 * @param {HTMLElement[]} view the open file's other view (`viewEntry`): on a line's number alone
 * @returns {HTMLElement[]} the menu, left to right
 */
export function keptEntries(keys, view) {
  const own = keys.map(([key, word, hint]) => (key ? entry(key, drawn(key), word, hint, () => strike(key))
    : entry("page:help", "", word)));                                // `esc close`; `help`
  own.splice(-1, 0, ...view);                                        // before `help`
  return own;                                                        // left to right
}

/**
 * The open file's own key and what it shows, as a list of one; empty while the file has not the keys, or with no chord.
 * @param {object} keys `state.keys`
 * @param {?string} word `show as text`, `show formatted`, or null
 * @returns {HTMLElement[]} the entry, or none
 */
export function viewEntry(keys, word) {
  return word && chordFor(keys, VIEW) ? [entry(VIEW, chordOf(keys, VIEW), word)] : [];  // `ctrl+shift+v show as text`
}

/**
 * One key of the field, the menu or the panel that has the focus, pressed for the person: it hears it as from the
 * keyboard.
 * @param {string} key a name of `AS_PRESSED`
 */
function strike(key) {
  const event = new KeyboardEvent("keydown", { key: AS_PRESSED[key], bubbles: true, cancelable: true });  // the key
  (document.activeElement || document.body).dispatchEvent(event);    // heard where the keys are
}

/**
 * The entries with the focus in the shell's drawer: the reserved chord's, the shell's own chord, help with no key.
 * @param {object} keys `state.keys`
 * @returns {HTMLElement[]} the menu, left to right
 */
export function shellEntries(keys) {
  return [entry("unfold", drawn(chordFor(keys, "unfold")), WORDS.unfold),  // `ctrl+q quick commands`
    entry("shell", drawn(chordFor(keys, "shell")), WORDS.shell),     // `ctrl+` hide shell`
    entry("page:help", "", WORDS["page:help"])];                     // `help`
}

/**
 * The entries with the focus in the terminal: the reserved chord's, `restart to update` with no key while it applies,
 * and help with no key (`?` and `r` are the session's).
 * @param {object} keys `state.keys`
 * @param {?{word: string, hint: string}} update the entry's word and hint, or null
 * @returns {HTMLElement[]} the menu, left to right
 */
export function terminalEntries(keys, update) {
  const restart = update ? [entry(RESTART, "", update.word, update.hint)] : [];  // `restart to update`, no key
  return [entry("unfold", drawn(chordFor(keys, "unfold")), WORDS.unfold),  // `ctrl+q quick commands`
    ...restart, entry("page:help", "", WORDS["page:help"])];         // `help`
}

/**
 * The words and hint of `restart to update` for the selected row, or null when it is not drawn: its `behind` empty,
 * no `restart` among its `actions`, the edit mode on, or the agent view's row lit. While a `restart` is pending for that
 * row its word reads `again to restart`.
 * @param {object} state `model/state.State`
 * @param {boolean} editing the list's edit mode is on
 * @returns {?{word: string, hint: string}} what the entry reads, or null
 */
export function updateEntry(state, editing) {
  const row = state.rows.find((r) => r.key === state.view.selected);  // the selected row, as pushed
  if (!row || !row.behind || !row.actions.includes(RESTART) || editing || viewLit(state)) return null;  // not drawn
  const held = pressed();                                            // a first press, if any
  const again = Boolean(held) && held.value === RESTART && held.row === row.key;  // pending for this row
  return { word: again ? UPDATE.again : UPDATE.word,                 // its word now
    hint: `This session ${row.behind}. Restart it to update (pressed twice).` };  // the backend's words in it
}

/**
 * The entries anywhere else: the keys of the moment that are mapped and apply, in `ENTRIES`' order;
 * `restart to update` while it applies, with its key when the map has one and with none otherwise.
 * @param {object} state `model/state.State`
 * @param {boolean} waiting someone needs you
 * @param {?{word: string, hint: string}} update the entry's word and hint, or null
 * @param {?string} view what the open file's own key shows, or null
 * @param {boolean} editing the list's edit mode is on
 * @returns {HTMLElement[]} the menu, left to right
 */
export function listEntries(state, waiting, update, view, editing) {
  if (editing) return MODE.filter(([v]) => chordFor(state.keys, v))  // the edit mode's own
    .map(([v, word, hint]) => entry(v, drawn(chordFor(state.keys, v)), word, hint));
  const shown = ENTRIES.filter((v) => (v === RESTART ? Boolean(update) : chordFor(state.keys, v))  // mapped; or
    && (v !== "centre" || state.view.file !== null)                  // `file alone` beside a file
    && (v !== VIEW || view)                                          // its other view, while it has the keys
    && (v !== "page:waiting" || waiting));                           // `w` while someone needs you
  return shown.map((v) => (v === RESTART ? entry(v, chordOf(state.keys, v), update.word, update.hint)  // `r`
    : entry(v, drawn(chordFor(state.keys, v)), v === VIEW ? view : WORDS[v])));  // `n new session`
}

/**
 * One entry: a control that runs `value` as its key does, its press kept from the focus; its key bright, its word dim.
 * A reader hears its hint, which is its name, then its key.
 * @param {string} value a value of the key map
 * @param {string} key the chord as drawn, or "" (help in the terminal: the word alone)
 * @param {string} word what it does
 * @param {string} [hint] its hint, else the value's own
 * @param {function(): void} [run] what a press does, else the value through the key map's one path
 * @returns {HTMLElement} the entry
 */
function entry(value, key, word, hint = HINTS[value], run = () => act(value)) {
  const text = key ? `${key} ${word}` : word;                        // what it reads
  const el = control(key ? keyWord(key, word) : word, hint || text, run);  // what its key does
  el.classList.add("key");                                           // a key of the menu
  if (key) write(el, { "aria-description": aloud(key) });            // `ctrl+q`, `enter`
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  return el;                                                         // placed by `render`
}

/**
 * The chord the menu draws for a value of the key map (`r`, `ctrl+q`, `↵`), or "" when the map has none.
 * @param {object} keys `state.keys`: chord → value
 * @param {string} value a command's name or `page:<action>`
 * @returns {string} for the eye
 */
export function chordOf(keys, value) {
  const chord = chordFor(keys, value);                               // the first chord that runs it
  return chord ? drawn(chord) : "";                                  // drawn, or nothing
}

/**
 * The first chord of the key map that runs `value` (`n` before `+`), or undefined.
 * @param {object} keys `state.keys`: chord → value
 * @param {string} value a command's name or `page:<action>`
 * @returns {string|undefined} the chord
 */
function chordFor(keys, value) {
  return Object.keys(keys).find((chord) => keys[chord] === value);   // in the map's order
}
