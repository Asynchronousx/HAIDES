// The new-session panel: the folder table of `state.panels.folders`, the optional first prompt, `↵ start`,
// `esc cancel`. Enter sends `start`.
// It takes the centre pane (which panel is open is local to the page). The selected session's folder is the
// first row and is pre-chosen. The table shows at most six rows and scrolls (`js/scroll`).
// «Another folder» is a block of its own, as «First prompt» is: a rule, its head, its box, the dim line under it
// (`js/folder_complete`); ↓ from the table's last row goes to it and ↑ comes back; ↓ in the field gives the keys to the
// prompt with the field still the chosen folder, ↑ in the prompt gives them back. Enter alone starts
// an empty session in the chosen folder; Shift+Enter in the prompt is a new line. The panel closes once the pane
// shows what was pressed. «Complete first, then start»: while the field is the chosen folder, every start (Enter in
// the field or the prompt, the `↵ start` button) asks the field's answer first; when it says what Enter writes, that
// is written and nothing starts; else `start` is sent the answer's absolute form, whatever the text's form. Under the
// start, the panel's tail (`js/panel_tail`): its sections, in their order; ↓ from the prompt enters the first drawn.
// Its last row opens Claude Code's agent view (`js/panel_agents`): its press is sent here, in the folder a start uses.
import { sendCommand } from "./api.js";                              // the one way out
import * as folderComplete from "./folder_complete.js";             // the list under «another folder»
import { span } from "./look.js";                                    // the look's small builders
import { fitMiddle } from "./middle_cut.js";                         // a line cut in its middle
import { changed } from "./same.js";                                 // what was drawn
import { getState } from "./store.js";                               // the last pushed state, at a press's answer
import * as choice from "./panel_choice.js";                         // the row «Model and effort» and its two rows
import * as tail from "./panel_tail.js";                             // the sections under the start, in their order
import { makeList } from "./scroll.js";                              // the table scrolls, no native bar
import * as host from "./shell_bridge.js";                          // a host window's own dialog

let region = null;                                                   // `#panel`, while this panel is open
let folders = [];                                                    // the table's rows, as pushed
let chosen = 0;                                                      // the chosen row (past the last: the field)
let starting = false;                                                // the pane's kind a press waits for, or false
let parts = null;                                                    // the panel's elements
let built = 0;                                                       // how many times the panel was built
const rows = new Map();                                              // a folder's path → its row in the table, kept
let pressed = null;                                                  // the row's path under the pointer at its down
let shown = -1;                                                      // the row last brought into view
let dialog = false;                                                  // the backend found a folder dialog
let fieldAnswer = null;                                              // the field's answer for its text now
const LINE_HEAD = "claude --bg · ", LINE_TAIL = " · edits in place";  // the command line's two whole ends

/**
 * Show the panel over the centre pane (which panel is open is local to the page). Asked again while it is open (`n`,
 * the head's `+`, the empty card's line), nothing is built again: what was typed and what was chosen stay, and the
 * prompt takes the keys.
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  if (region) return void parts.prompt.focus();                      // open already: kept whole, the prompt focused
  region = el;                                                       // the panel's place
  chosen = 0;                                                        // the selected session's folder
  starting = false;                                                  // nothing sent yet
  fieldAnswer = null;                                                // the new field is empty: no answer of an older one
  shown = -1;                                                        // the chosen row brought into view at once
  parts = build();                                                   // its elements
  built += 1;                                                        // a new table: drawn whole
  rows.clear();                                                      // no row of an older table is kept
  region.replaceChildren(parts.box, ...parts.after);                 // the column, then the tail's last sections
  region.hidden = false;                                             // shown
  showTitle("new", "New session");                                   // it takes the centre and names it
  drawFolders();                                                     // the table
  parts.prompt.focus();                                              // type the prompt, or press Enter
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and buttons give the focus to the terminal; an action
 * that leaves for something else (`js/panels`) closes it without moving the focus.
 * @param {boolean} [focus] give the focus to the terminal (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  region = parts = null;                                             // closed
  if (focus) document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // where the launch shows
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
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  folders = state.panels.folders;                                    // the selected session's folder first
  choice.render(state.settings);                                     // the two lists and the last choice
  dialog = state.settings.folder_dialog === true || host.has();      // the backend's dialog, or the host's
  if (!region) return;                                               // not open: nothing to draw
  if (starting && state.terminal.kind === starting) return toPane();  // the pane shows what was pressed: done
  drawFolders();                                                     // the table may have changed
}

/**
 * The panel's elements: the folder block, a thin line, the block «Another folder», a thin line, the prompt block and
 * under its box the row «Model and effort» with its dim line and its two rows (`js/panel_choice`), a thin line, then
 * `↵ start` and `esc cancel`, and the command line on a row of its own under them, at the column's width (with a
 * model and an effort it does not fit beside them); a start refused before it ran is said under the rows.
 * @returns {object} the elements by name
 */
function build() {
  const box = div("panel-new");                                      // one centred column
  const table = div("folders");                                      // path | sessions, six rows at most
  const list = makeList(table);                                      // clipped, `… n more`, the wheel
  table.addEventListener("pointerdown", (ev) => { pressed = ev.button === 0 ? pathAt(ev) : null; });  // by key
  table.addEventListener("pointerup", (ev) => {                      // the same row under it: a press
    const path = ev.button === 0 ? pathAt(ev) : null;                // the row under the pointer now
    const at = folders.findIndex((f) => f.path === path);            // its place in the table as pushed
    if (path !== null && path === pressed && at >= 0) { chosen = at; drawFolders(); parts.prompt.focus(); }  // chosen
    pressed = null;                                                  // used
  });
  const other = document.createElement("input");                     // another path, a block of its own
  other.className = "other-folder";                                  // its field
  other.placeholder = "a name, or ~/…";                              // what it takes: a name, or a path
  other.setAttribute("aria-label", "Another folder");                // its name
  other.addEventListener("focus", () => { chosen = folders.length; drawFolders(); });  // choosing it
  other.addEventListener("input", () => { fieldAnswer = null; drawFolders(); });  // the command line follows the text
  other.addEventListener("folder:answer", (event) => { fieldAnswer = event.detail; drawFolders(); });  // and its answer
  const prompt = document.createElement("textarea");                 // shaped like Claude Code's prompt
  prompt.className = "first-prompt";                                 // one line that grows with Shift+Enter
  prompt.id = "new-first-prompt";                                    // named by its head
  prompt.placeholder = "empty: the session opens and waits for you";  // optional, and what empty means
  prompt.rows = 1;                                                   // one line
  const field = div("prompt-box");                                   // the box around it
  field.append(span("prompt-mark", ">"), prompt);                    // Claude Code's prompt sign, then the text
  const error = div("problem");                                      // a start refused before it ran
  const go = button("start", "↵ start", () => start());              // Enter does the same
  const cancel = button("cancel", "esc cancel", () => close());      // Esc does the same
  const line = div("launch-line");                                   // `claude --bg · <folder> [· model] [· effort] · …`
  new ResizeObserver(() => fitLine()).observe(line);                 // another width: cut again
  const picker = folderComplete.attach(other);                       // its box and icon; the list under it
  const otherHead = head("Another folder", "");                      // its head, as «First prompt»'s: its note is
                                                                     // drawn with the folders (dialog or not)
  const rows = choice.build(() => drawFolders(), prompt);            // nothing pressed yet: what was pushed
  const sections = tail.mount({ prompt: () => prompt.focus(), close: () => close(),  // the sections under the start
    said: (text) => { error.textContent = text; }, send: (say) => start("agents", say) });  // its line; the last row
  box.append(head("Folder", "open sessions"), table, div("rule"), otherHead, picker.box, picker.said, picker.note,
    picker.list, div("rule"), head("First prompt", "optional", prompt.id), field, ...rows, error,
    div("rule rule-last"), go, cancel, line, sections.box);          // the tail's first block, under start
  box.addEventListener("keydown", onKey);                            // Enter, Esc, ↑ ↓
  return { box, after: sections.after, table, list, other, otherBox: picker.box, otherNote: otherHead.lastChild,
           browse: picker.browse, picker, prompt, error, line };     // by name
}

/**
 * A block's head: its name at the left, a dim note at the right.
 * @param {string} text the name
 * @param {string} note the note
 * @param {string} [forId] the field the name labels
 * @returns {HTMLElement} the head
 */
function head(text, note, forId) {
  const el = div("field-head");                                      // one dim line
  const name = document.createElement("label");                      // the block's name
  name.textContent = text;                                           // as worded
  if (forId) name.htmlFor = forId;                                   // a click on it focuses the field
  el.append(name, span("note", note));                               // name | note
  return el;                                                         // placed by the caller
}

/**
 * One of the panel's two buttons (not focusable: the keys stay in the panel's fields).
 * @param {string} cls its class
 * @param {string} text its words
 * @param {function(): void} onClick what it does, as its key does
 * @returns {HTMLElement} the button
 */
function button(cls, text, onClick) {
  const el = span(`act ${cls}`, text);                               // styled by panel.css
  el.setAttribute("role", "button");                                 // read as a button
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the focus stays in the field
  el.addEventListener("click", onClick);                             // what its key does
  return el;                                                         // placed by the caller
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

/**
 * Draw the folder table and the command line, when what they show changed: a row lives
 * as long as its folder is listed and is patched in place; a press is taken by the table's own listener, by the row
 * under the pointer at its down and at its up.
 */
function drawFolders() {
  if (!parts) return;                                                // closed meanwhile
  tail.show(chosen < folders.length ? folders[chosen].path : fieldAnswer && fieldAnswer.suggested === null
    ? fieldAnswer.absolute : null);                                  // its past conversations (a whole folder only)
  const line = `${LINE_HEAD}${shownFolder() || "<folder>"}${lineTail()}`;  // what will run
  if (!changed("panel_new.folders", { built, folders, chosen, line, dialog })) return;  // drawn already
  parts.browse.hidden = !dialog;                                     // no greyed control where there is none
  const note = dialog ? "a name or a path, or browse" : "a name or a path";  // the head's words
  if (parts.otherNote.textContent !== note) parts.otherNote.textContent = note;  // when they changed
  parts.list.setRows(folders.map((f, i) => folderRow(f, i === chosen)));  // one row per folder, kept ones in place
  for (const path of [...rows.keys()]) if (!rows.get(path).isConnected) rows.delete(path);  // gone
  if (chosen < folders.length && chosen !== shown) parts.list.reveal(chosen);  // a newly chosen row, in view
  shown = chosen;                                                    // brought into view once, not at every push
  parts.otherBox.classList.toggle("chosen", chosen >= folders.length);  // the field chosen: its line lit
  if (parts.line.dataset.line !== line) { parts.line.dataset.line = line; parts.line.title = line; fitLine(); }  // whole
}

/**
 * The command line on one line: whole when it fits; else the folder's middle cut with «…», the
 * line's first and last parts kept whole (`js/middle_cut`, which the folder list's dim line shares).
 * The whole line stays in its hint and in `data-line`.
 */
function fitLine() {
  if (!parts || !parts.line.isConnected) return;                     // closed meanwhile
  fitMiddle(parts.line, LINE_HEAD, shownFolder() || "<folder>", lineTail());  // the folder as drawn, cut to fit
}

/**
 * The command line after the folder: the model and the effort the rows show, each only when named (`auto` passes
 * nothing, so the line names nothing for it), then ` · edits in place`; kept whole when the line is cut.
 * @returns {string} the line's end
 */
function lineTail() {
  const c = choice.chosen();                                         // what Enter will send: a name, or null
  return `${c.model ? ` · ${c.model}` : ""}${c.effort ? ` · ${c.effort}` : ""}${LINE_TAIL}`;  // only what is passed
}

/**
 * One row of the folder table, the one kept for that folder patched in place: the folder as read | open sessions.
 * @param {object} f `model/state.FolderState`
 * @param {boolean} isChosen drawn inverse
 * @returns {HTMLElement} the row
 */
function folderRow(f, isChosen) {
  let row = rows.get(f.path);                                        // kept since the last draw
  if (!row) {                                                        // a new folder
    row = div("folder");                                             // 32 px (panel.css)
    row.dataset.path = f.path;                                       // read by the table's listener
    row.append(span("path"), span("count"));                         // the folder | its sessions
    rows.set(f.path, row);                                           // kept
  }
  const cls = `folder${isChosen ? " chosen" : ""}`;                  // the chosen one inverse
  if (row.className !== cls) row.className = cls;                    // when it changed
  const [path, count] = row.children;                                // its two parts
  if (path.textContent !== f.shown) path.textContent = f.shown;      // the folder as read
  if (count.textContent !== String(f.sessions)) count.textContent = String(f.sessions);  // open sessions
  return row;                                                        // placed by the table
}

/**
 * The folder of the table's row under the pointer, or null.
 * @param {PointerEvent} ev the press or its release
 * @returns {string|null} the row's path
 */
function pathAt(ev) {
  const hit = document.elementFromPoint(ev.clientX, ev.clientY);     // what is under the pointer now
  const row = hit && hit.closest(".panel-new .folders .folder");     // its row
  return row ? row.dataset.path : null;                              // by key, whatever was redrawn
}

/**
 * The chosen folder as the command line draws it: a row's `shown` (`~/…`); for the field, the folder its next Enter
 * writes when its answer says one (where the start will run), else its text as typed.
 * @returns {string} the folder, drawn
 */
function shownFolder() {
  if (chosen < folders.length) return folders[chosen].shown;         // a row, as read
  return (fieldAnswer && fieldAnswer.suggested) || parts.other.value.trim();  // as the answer says, or as typed
}

/**
 * The panel's keys: Enter starts (Shift+Enter is a new line in the prompt), Esc cancels, ↑ ↓ choose a folder: ↓
 * from the table's last row goes to «Another folder», ↑ from it comes back to that row and gives the keys to the
 * prompt (the field is not left holding them while a row is chosen). While the field is the chosen folder, ↓ in
 * the field gives the keys to the prompt and ↑ in the prompt gives them back; ↓ in the prompt stays.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  event.stopPropagation();                                           // the key map is not asked
  if (event.key === "Escape") { event.preventDefault(); return close(); }  // cancel
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); return start(); }  // start
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;  // typing
  if (event.target === parts.prompt && parts.prompt.value.includes("\n")) return;  // moving inside a long prompt
  event.preventDefault();                                            // a folder, not the cursor
  const down = event.key === "ArrowDown", field = chosen >= folders.length;  // the key; the field chosen
  if (field && (event.target === parts.other) === down) return (down ? parts.prompt : parts.other).focus();  // across
  if (field && down && tail.enter()) return;                         // ↓ in the prompt: the tail's first section drawn
  chosen = Math.max(0, Math.min(folders.length, chosen + (down ? 1 : -1)));  // past the last: the field
  drawFolders();                                                     // shown
  if (chosen >= folders.length) parts.other.focus();                 // type another folder
  else if (document.activeElement === parts.other) parts.prompt.focus();  // back in the table: the field let go
}

/**
 * A press: Enter or `↵ start` starts a session (`launch`); the last row opens Claude Code's agent view (`agents`).
 * A row of the table is sent as it is; for the field, «complete first»: its answer once the keys pressed before have
 * acted; a folder its Enter writes is written and nothing runs; else the answer's absolute form is sent. An empty
 * field starts nothing; the agent view then opens in the folder the panel opened on, or says there is none. Ignored
 * while a press is awaited.
 * @param {string} [kind] `launch` or `agents`: what the pane shows once it ran
 * @param {function(string): void} [say] where its words are drawn (left out: the panel's line)
 */
function start(kind = "launch", say = (text) => { parts.error.textContent = text; }) {
  if (!parts || starting) return;                                    // closed, or already sent
  const prompt = kind === "launch" ? parts.prompt.value.trim() : "";  // a start's first prompt, optional
  if (chosen < folders.length) return send(kind, folders[chosen].path, prompt, say);  // a row: as it is
  if (kind === "agents" && !parts.other.value.trim()) return folders.length  // the field chosen and empty
    ? send(kind, folders[0].path, "", say) : say("choose a folder first");  // the folder it opened on, or none
  parts.picker.settled().then((answer) => {                          // the field's answer, in order
    if (!parts || starting) return;                                  // closed meanwhile, or already sent
    if (!answer.ok) return say(answer.error);                        // its words
    const r = answer.result;                                         // `model/complete.FolderMatchState`
    if (r.suggested !== null) return parts.picker.write(r.suggested);  // complete first: written, nothing runs
    if (r.absolute !== null) send(kind, r.absolute, prompt, say);    // a folder, or no match: the command answers
  });
}

/**
 * Send the press with the model and the effort the rows show: a start always says both, a named value or `auto`
 * (no value); the agent view gets the named ones only (`auto` left out, no flag); the panel stays until the pane
 * shows `kind`, or says why not.
 * @param {string} kind `launch` (`start`) or `agents` (`agent-view`)
 * @param {string} where the folder, absolute (a row's path, or the field's answer's absolute form)
 * @param {string} prompt a start's first prompt, or empty
 * @param {function(string): void} say where its words are drawn
 */
function send(kind, where, prompt, say) {
  if (!parts) return;                                                // closed meanwhile
  starting = kind;                                                   // until the pane shows it
  say(kind === "launch" ? "starting…" : "opening…");                 // said
  const c = choice.chosen();                                         // what the rows show
  const args = kind === "launch" ? choice.startArgs(where, prompt, c) : { folder: where };  // a start says both
  if (kind !== "launch" && c.model) args.model = c.model;            // the view: a named model only, auto left out
  if (kind !== "launch" && c.effort) args.effort = c.effort;         // the same for the effort
  (kind === "launch" ? sendCommand("start", args) : sendCommand("agent-view", args)).then((answer) => {
    if (!parts) return;                                              // closed already
    if (answer.ok) return render(getState());                        // the close rule again: a view opened over an
                                                                     // open one changes nothing pushed
    starting = false;                                                // it can be tried again
    say(answer.error);                                               // as written
  });
}

/**
 * Small builders.
 * @param {string} cls its classes
 * @returns {HTMLElement} a div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by style.css and panel.css
  return el;                                                         // placed by the caller
}
