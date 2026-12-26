// The help panel: the keys of `state.keys`, what the session list's dot means, the table's commands (`commands`),
// and the known limits of this shell (the keys the browser keeps, Ctrl+Enter).
// It takes the centre pane like the other panels. It holds no list of keys of its own: every chord is the key map
// the backend checked, each told by its command's own help from the table, or by the words of the page's own
// action, in four short groups (moving, sessions, beside a session, the window), each action once with every chord that
// runs it; one that a person's map adds and no group names stands in the last. The commands are the table's listing. Only
// the limits and the dot's legend are the page's words (the person asked for the dot's colours to be explained). The
// legend draws each glyph in the class the list draws it with, so that it shows the list's own colours; its last line is the signs of the CLIs,
// where the rows have them. The panel's first line, between the «Keys» head and the key list (no row of the list), is
// About's: the 16 px mark and what About says; a press opens it.
import { aloud } from "./aloud.js";                                  // a chord, heard
import { sendCommand } from "./api.js";                              // the one way out
import { mute, write } from "./aria.js";                             // what a reader is told
import { shown } from "./chord_shown.js";                            // a chord as the key menu draws it
import { signEl } from "./cli_sign.js";                              // the sign of a CLI
import { host, MACOS } from "./host.js";                             // whose keys the browser keeps
import { giveBack, lend } from "./keys_here.js";                    // who had the keys gets them back
import { leadSign } from "./lead_sign.js";                           // the sign of the one that leads
import { span } from "./look.js";                                    // the look's small builders
import { markIcon } from "./mark.js";                                // the 16 px mark of About's line
import { makeList } from "./scroll.js";                              // lists without a native scroll bar
import { listable, signed } from "./sources.js";                     // the accounts of the list; the rows' signs

const ACTIONS = {                                                    // a page action of the key map → its words
  "page:up": "move up the list", "page:down": "move down the list", "page:type": "type in the session, or open it",
  "page:move-up": "move the selected session up in the list (its row can also be dragged)",  // Alt+↑
  "page:move-down": "move the selected session down in the list",    // Alt+↓
  "page:group-fold": "fold the selected session's group",            // ←
  "page:group-unfold": "unfold it, or the next folded group in the list",  // →
  "page:open": "open the highlighted file", "page:new": "a new session", "page:settings": "the settings",
  "page:help": "this help", "page:back": "go back: close a panel, or leave the session alone",
  "page:waiting": "go to the next session that needs you, longest wait first",  // `w`
  "page:edit": "the list's edit mode: ↵ renames a row, d hides it, p pins it, esc leaves",  // `m`
  "page:filter": "filter the list and the history by words; esc closes the line",  // `/`
  "page:cli-row": "choose which CLIs the list shows, by their signs",  // `a`: the robot's row
  "page:clis": "the CLIs and their accounts: sign in, or add one",      // `c`: the box under the person's icon
  "page:history": "the history: the hidden sessions, to restore or forget",  // `h`
  "page:switch": (chord) => `choose a session (${shown(back(chord))}: back)`,  // Ctrl+Tab: the switcher's box
  "unfold": "the quick commands: the keys go to the list, what they do stands at the foot; esc goes back",  // the chord
  "page:view": "the open file formatted, or as text, while it has the keys (a click in it gives them)",  // VS Code's
};
const GROUPS = [                                                     // a group's name, its actions in reading order
  ["Moving", ["page:up", "page:down", "page:type", "page:waiting", "page:switch", "page:filter", "page:group-fold",
    "page:group-unfold"]],
  ["Sessions", ["page:new", "restart", "stop", "hide", "page:history", "pin", "page:move-up", "page:move-down",
    "page:edit", "page:cli-row"]],
  ["Beside a session", ["tab", "shell", "page:open", "page:view", "centre"]],  // its diff, its shell, a file
  ["The window", ["unfold", "fold", "page:back", "page:settings", "page:clis", "page:help", "zoom-in", "zoom-out",
    "zoom-reset"]],
];
const LEGEND = [                                                     // the list's dot: glyph, its class, what it means
  ["●", "dot orange", "needs you"],                                  // the backend's tone `orange`
  ["●", "dot alive", "working"],                                     // `alive`: the accent, breathing
  ["●", "dot ready", "ready: finished, not looked at yet"],          // `ready`: its own green, lit and still
  ["●", "dot waits", "waiting: its turn is over, what it started runs on"],  // `waits`: the deep violet, breathing
  ["●", "dot dim", "idle: your turn, or not running"],               // `dim`
  ["○", "dot dim", "open in another terminal"],                      // an interactive row's hollow dot
  ["a dimmed name", "dim", "not running: ↵ or a click wakes it"],    // `.row.still .name`, in the same role
];
let region = null;                                                   // `#panel`, while this panel is open
let parts = null;                                                    // the panel's elements
let last = null;                                                     // the last pushed state
let drawnKeys = "";                                                  // what the key list was last drawn from
let listing = null;                                                  // the `commands` answer

document.addEventListener("ade:panel-shown", (event) => {            // another panel took the centre
  if (region && event.detail !== null && event.detail !== "help") region = parts = null;  // this one is gone
});

/**
 * Show the panel over the centre pane (which panel is open is local to the page).
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  lend();                                                            // who has the keys gets them back
  region = el;                                                       // the panel's place
  listing = null; drawnKeys = "";                                    // asked and drawn again at each opening
  parts = build();                                                   // its elements
  region.replaceChildren(parts.box);                                 // drawn
  region.hidden = false;                                             // shown
  showTitle("help", "Help");                                         // it takes the centre and names it
  parts.box.focus({ preventScroll: true }); region.scrollTop = 0;    // Esc closes it; from its top
  sendCommand("commands").then((answer) => { listing = answer; draw(); });  // the table's own listing
  draw();                                                            // what is known now
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and buttons give the keys back to where they were when help
 * was asked for; an action that leaves for something else
 * (`js/panels`) closes it without moving the focus.
 * @param {boolean} [focus] give the focus back (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  region = parts = null;                                             // closed
  if (focus) giveBack();                                             // where they were
  return true;                                                       // it was open
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  last = state;                                                      // the key map, as checked
  if (region) draw();                                                // only while open
}

/**
 * The panel's elements: Keys, the terminal's line, The dot, Limits, Commands, then `esc close`.
 * @returns {object} the elements by name
 */
function build() {
  const box = document.createElement("div");                         // one centred column
  box.className = "panel-help";                                      // settings.css
  box.tabIndex = -1;                                                 // takes the keys (Esc)
  write(box, { role: "document", "aria-labelledby": "pane-title" });  // words to read, named as the panel is
  box.addEventListener("keydown", (event) => {                       // the panel's keys
    event.stopPropagation();                                         // the key map is not asked
    if (event.key === "Escape") { event.preventDefault(); close(); } // `esc close`
  });
  const keys = div("settings-list help-keys");                       // the key map
  const commands = div("settings-list help-commands");               // the table
  keys.dataset.wheel = commands.dataset.wheel = "pass";              // a turn neither list uses scrolls the help
  write(commands, { role: "list", "aria-label": "Commands" });       // the keys are a list for each group
  const terminal = div("settings-note help-terminal");              // focus in the terminal
  const apart = div("settings-note help-apart");                    // the same, in a session's own window
  const limits = limitWords().map((text) => { const el = div("settings-note"); el.textContent = text; return el; });
  const dots = legend(), foot = div("settings-foot");                // `esc close` under all of it
  const closer = span("act cancel", "esc close");                    // dim
  closer.setAttribute("role", "button");                             // read as a button
  closer.addEventListener("click", () => close());                   // as Esc
  foot.append(closer);                                               // alone
  box.append(head("Keys", "focus in the list"), aboutLine(), keys, terminal, apart, div("rule"), head("The dot", ""),
    dots, div("rule"), head("Limits", "of this shell"), ...limits, div("rule"),
    head("Commands", "also from a terminal: haides <command>"), commands, div("rule rule-last"), foot);  // reading order
  return { box, keys: makeList(keys), commands: makeList(commands), terminal, apart,
    signs: dots.lastChild };  // by name
}

/**
 * What this shell cannot pass on, each key drawn as in the lists. The browser's own keys are held with the main key of
 * the system; on the second one that is Command, so the same letters held with Control do reach the session there.
 * @returns {string[]} the limits, a sentence each
 */
function limitWords() {
  const command = host() === MACOS;                                  // the main key is Command
  const [t, n, w] = ["t", "n", "w"].map((key) => shown(`${command ? "meta" : "ctrl"}+${key}`));  // the browser's three
  const rest = command ? `${shown("ctrl+t")}, ${shown("ctrl+n")} and ${shown("ctrl+w")} do.`  // no key of a browser there
    : "in the app's own window no key is known to be kept.";         // the same three
  return [
    `${shown("ctrl+enter")} reaches the session as a plain ${shown("enter")}.`,
    `${shown("shift+enter")} is sent as a line feed: a new line, never a submit.`,
    `In a browser tab, ${t}, ${n} and ${w} are the browser's and never reach the session; ${rest}`,
    `In a browser tab, ${shown("ctrl+tab")} is the browser's own (its tabs); in the app's own window it chooses a session.`,
  ];                                                                 // in this order, under «Limits»
}

/**
 * Draw the key map and the table as known now.
 */
function draw() {
  if (!parts || !last) return;                                       // closed, or nothing pushed yet
  drawSigns();                                                       // the legend's last line
  const helps = new Map((listing && listing.ok ? listing.result : []).map((c) => [c.name, c.help]));  // name → help
  drawKeys(helps);                                                   // the key map, by group
  const kept = (last.window_keys || []).map((c) => `${shown(c)} (${last.keys[c] === "unfold" ? "the quick commands"
    : wordsOf(c, last.keys[c], helps)})`);  // each chord the page keeps, what it does
  if (last.paste_keys) kept.push(`${last.paste_keys.map((c) => shown(c)).join(" and ")} (paste)`);  // as in its own terminals
  parts.terminal.textContent = `Focus in the terminal: every key goes to the session`
    + (kept.length ? `, except ${kept.join(", ")}.` : ".");           // the reserved chord and the zoom chords
  parts.apart.textContent = ownWindowKeys();                        // a session's own window
  if (listing && !listing.ok) return parts.commands.setRows([said(`commands: ${listing.error}`)]);  // said
  parts.commands.setRows((listing ? listing.result : []).map((c) => line(c.name, c.help)));  // the table, by name
}

/**
 * The key map in its four groups, each action one line with every chord that runs it; drawn when it changed.
 * @param {Map<string, string>} helps the table's commands and their helps
 */
function drawKeys(helps) {
  const chords = new Map();                                          // action → its chords, in the map's order
  for (const [chord, value] of Object.entries(last.keys)) chords.set(value, [...(chords.get(value) || []), chord]);
  const named = new Set(GROUPS.flatMap(([, values]) => values));     // those with a group of their own
  const groups = GROUPS.map(([name, values], i) => [name, [...values,  // and the person's others, in the last
    ...(i === GROUPS.length - 1 ? [...chords.keys()].filter((value) => !named.has(value)) : [])]
    .filter((value) => chords.has(value))  // those there are
    .map((value) => [chords.get(value), wordsOf(chords.get(value)[0], value, helps)])]);
  const now = JSON.stringify(groups);                                // what they are drawn from
  if (now === drawnKeys) return;                                     // drawn already
  drawnKeys = now;                                                   // drawn from now on
  parts.keys.setRows(groups.filter(([, lines]) => lines.length).map(([name, lines]) => group(name, lines)));
}

/**
 * One group of keys: its name over its lines.
 * @param {string} name what they are about
 * @param {Array<[string[], string]>} lines each action's chords, and its words
 * @returns {HTMLElement} the group
 */
function group(name, lines) {
  const el = div("help-group"), head = span("help-group-name", name);  // panel.css
  const list = write(div("help-group-keys"), { role: "list", "aria-label": `Keys: ${name}` });  // its lines
  const drawn = (chords) => chords.map((chord) => shown(chord)).join(" or ");  // `n or +`
  list.append(...lines.map(([chords, words]) => line(drawn(chords), words)));  // in the group's order
  el.append(write(head, { role: "heading", "aria-level": 3 }), list);  // under «Keys»
  return el;                                                         // placed by `drawKeys`
}

/**
 * What a chord of the key map does, in words.
 * @param {string} chord the key map's name of it
 * @param {string} value what it is mapped to
 * @param {Map<string, string>} helps the table's commands and their helps
 * @returns {string} the page's words for its own action, else the command's help
 */
function wordsOf(chord, value, helps) {
  const own = ACTIONS[value];                                        // words, or words that name a key beside the chord
  return (typeof own === "function" ? own(chord) : own) || helps.get(value) || value;
}

/**
 * The chord that goes the other way: the same with Shift held (`js/switcher`).
 * @param {string} chord `ctrl+tab`
 * @returns {string} `ctrl+shift+tab`
 */
function back(chord) {
  return chord.replace(/([^+]+|\+)$/, "shift+$1");                   // before its key
}

/**
 * The keys of a session's own window: all of them the session's, but the reserved chord and the scale's.
 * @returns {string} one sentence
 */
function ownWindowKeys() {
  const kept = (last.window_keys || []).filter((c) => last.keys[c] === "unfold"), scale = (last.window_keys || [])
    .filter((c) => last.keys[c].startsWith("zoom-"));               // the two kinds that act there
  return `In a session's own window: every key goes to it, except ${kept.map((c) => shown(c)).join(" and ")} (then `
    + `${shown("enter")} brings it back, ${shown("esc")} goes on)${scale.length ? `, and ${scale.map((c) => shown(c)).join(", ")}`
      + " (the scale)" : ""}.`;                                     // any other chord of the window does nothing there
}

/**
 * About's line: the 16 px mark in the names' column, what About says in the words'; a press opens it.
 * @returns {HTMLElement} the line, outside the key list
 */
function aboutLine() {
  const el = div("help-row help-about");                             // 24 px, as the key list's lines
  el.setAttribute("role", "button");                                 // read as a button
  const name = span("help-name");                                    // the names' column
  name.append(markIcon());                                           // the mark at its own 16 px
  el.append(name, span("help-what", "about HAIDES: version, creator, repository, licence"));  // what About says
  el.addEventListener("click", () => document.dispatchEvent(new CustomEvent("ade:panel", { detail: "about" })));
  return el;                                                         // placed by `build`
}

/**
 * The dot's legend: one line per kind of dot, its glyph drawn in the class the session list gives
 * it, then what it means, dim; a dimmed name, as a row that is not running draws it;
 * then the sign of the one that leads; then the signs' line, empty.
 * @returns {HTMLElement} the lines
 */
function legend() {
  const el = write(div("help-legend"), { role: "list", "aria-label": "The dot" });  // its own block: its lines fit
  for (const [glyph, cls, what] of LEGEND) {                         // in the order of the list's groups
    const row = div("help-row");                                     // 24 px, as the key list's lines
    row.append(span(`help-name ${cls}`, glyph), span("help-what", what));  // the glyph in its class | its meaning
    if (/^\W$/.test(glyph)) mute(row.firstChild);                    // a dot's colour: its meaning is said beside it
    el.append(write(row, { role: "listitem" }));                     // in order
  }
  const leads = write(div("help-row help-lead"), { role: "listitem" });  // the sign over a session, before «?»
  leads.append(span("help-name"), span("help-what", "leads the others: it gives them work and reads their answers"));
  leads.firstChild.append(leadSign());
  el.append(leads);
  const signs = write(div("help-row"), { role: "listitem" });        // filled by `drawSigns`
  signs.append(span("help-name"), span("help-what"));                // the signs | what they say
  el.append(signs);
  return el;                                                         // placed by `build`
}

/**
 * The legend's last line: the sign of each CLI whose sessions the list can show, and where the rows have it; not there
 * while the rows have none («CLI icon» in Settings, `js/sources` `signed`).
 */
function drawSigns() {
  const clis = [...new Set(listable(last).map((one) => signed(last, one.id)))].filter(Boolean);  // each once
  const key = JSON.stringify(clis), { signs } = parts;               // what it is drawn from
  if (signs.dataset.drawn === key) return;                           // drawn already
  signs.dataset.drawn = key;                                         // drawn from now on
  signs.hidden = !clis.length;                                       // no sign, no line
  signs.firstChild.replaceChildren(...clis.map(signEl));             // as on the rows
  signs.lastChild.textContent = "at the left of a session: the CLI it runs on";  // its place
}

/**
 * One line of a list: a name in its column, then what it does, dim.
 * @param {string} name a chord or a command
 * @param {string} what what it does
 * @returns {HTMLElement} the line
 */
function line(name, what) {
  const el = div("help-row");                                        // 24 px
  el.append(span("help-name", name), span("help-what", what));       // name | what
  if (aloud(name) !== name) write(el.firstChild, { role: "img", "aria-label": aloud(name) });  // `↑`, heard as «up»
  return write(el, { role: "listitem" });                            // in a list
}

/**
 * Say which panel takes the centre: the pane hides its tabs and shows the title, and the top line is told.
 * @param {string|null} name the panel, or null when it closes
 * @param {string} title the words over the panel
 */
function showTitle(name, title) {
  const pane = document.getElementById("pane");                      // the centre
  pane.classList.toggle("panel-open", name !== null);                // it takes the centre (centre.css)
  if (name) pane.dataset.panel = name; else delete pane.dataset.panel;  // read by `js/topline`
  document.getElementById("pane-title").textContent = title;         // over the panel, in the tab row
  document.dispatchEvent(new CustomEvent("ade:panel-shown", { detail: name }));  // the top line redraws
}

/**
 * A block's head: its name, and a dim note at the right (`.field-head`).
 * @param {string} text the name
 * @param {string} note the note
 * @returns {HTMLElement} the head
 */
function head(text, note) {
  const el = div("field-head");                                      // panel.css
  el.append(span("help-head", text), span("", note));                // name | note
  write(el.firstChild, { role: "heading", "aria-level": 2 });        // under the panel's title
  return el;                                                         // placed by the caller
}

/**
 * A line that says a refusal as written.
 * @param {string} text the backend's words
 * @returns {HTMLElement} the line
 */
function said(text) {
  const el = div("problem help-row");                                // yellow (style.css)
  el.textContent = text;                                             // as written
  return el;                                                         // in a list
}

/**
 * A div with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by the sheets
  return el;                                                         // placed by the caller
}
