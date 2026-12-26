// The field in the list of `in` (`js/new_folder`) as a shell's line. The backend decides everything (`folders`,
// `model/complete`): the dim line, the grey rest, what →, End, Tab and Enter lead to, the rows; this module draws its
// answer and takes the keys. Empty, it lists the folders known so far; typing asks after a short pause, and the rows,
// the dim line under the field (one line high always: where Enter leads) and the grey rest follow. Tab writes what
// completes the text, else walks the rows (`js/folder_walk`): each writes itself in the field, a typed `/` goes on
// from there; it never leaves the field. ↓ ↑ and the pointer light a row; Tab or `/` then goes into it. Enter takes the
// lit row, else what the dim line says; Esc leaves. A key pressed while an answer is awaited waits for it. The browse
// control opens the system's own dialog (`pick-folder`), and a folder from there is taken at once.
import { aloud } from "./aloud.js";                                  // the dim line, heard
import { sendCommand } from "./api.js";                              // the one way out
import * as aria from "./aria.js";                                   // what a reader is told
import { control, icon } from "./look.js";                           // the small control and its icon
import { host as system, MACOS, native } from "./host.js";           // whose keys; a path as it leaves the page
import { fitMiddle } from "./middle_cut.js";                         // the dim line cut in its middle
import * as list from "./folder_list.js";                            // the rows
import { tell } from "./told.js";                                    // the line a screen reader hears
import * as walk from "./folder_walk.js";                            // Tab's walk through the rows
import * as host from "./shell_bridge.js";                          // the host window's own dialog

const PAUSE_MS = 150;                                                // typing settles this long before a read
const HOME = "~";                                                    // the home itself, as a person types it

/**
 * Wrap the field: its line (the field over its grey rest, then the browse control at the right), the dim line under it,
 * the rows. Nothing is read until it opens.
 * @param {HTMLInputElement} field the input (`.other-folder`)
 * @param {{known: function(): Promise<object>, take: function({path: string, shown: string}): void, none:
 *   function(): string, leave: function(): void, drawn: function(): void}} hooks what an empty field lists, in the
 *   form of an answer; a folder taken; Enter with nothing named: the words that say why nothing happens, or ""; Esc;
 *   called once rows are drawn
 * @returns {{els: HTMLElement[], browse: HTMLElement, state: object, open: function(): void, after:
 *   function(string): void}} one under the other; the control, shown only where there is a dialog; for `js/folder_list.size`; the field
 *   as it opens, empty; words on the dim line, after those of the field's own answer
 */
export function attach(field, hooks) {
  const s = { field, hooks, answer: null, answerFor: null, asked: null, pending: null, chain: Promise.resolve(),
              timer: 0, walk: null, quiet: false, turn: 0 };
  const browse = control(icon("folder-open"), "Choose a folder…", () => pick(s));  // the system's folder dialog
  browse.classList.add("browse");                                    // at the line's right end
  browse.hidden = true;                                              // drawn only where there is a dialog
  browse.tabIndex = -1;                                              // Tab is the field's
  browse.addEventListener("mousedown", (event) => event.preventDefault());  // the field keeps the focus
  s.ghost = ghost();                                                 // the grey rest, under the field's text
  const over = div("other-field"), line = div("other-box");          // the field over its grey rest; the line
  over.append(s.ghost, field);                                       // the field drawn last: on top
  line.append(over, browse);
  s.said = div("folder-said");                                       // the dim line: where Enter leads
  new ResizeObserver(() => fitSaid(s)).observe(s.said);              // another width: cut again
  const rows = list.build(s, (at) => takeRow(s, at), () => takeText(s, HOME));  // a press takes a row
  field.addEventListener("input", () => typed(s));                   // typing: read after the pause
  field.addEventListener("keydown", (event) => onKey(s, event));
  for (const name of ["keyup", "click", "scroll", "select"]) field.addEventListener(name, () => drawGhost(s));  // the cursor
  field.addEventListener("keydown", (event) => afterMeta(s, event)); // where a key's release may never be told
  return { els: [line, s.said, rows], browse, state: s, open: () => begin(s), after: (text) => answerNow(s).then(() => say(s, text)) };
}

/**
 * Ask `folders` for a text now.
 * @param {string} text the text
 * @returns {Promise<object>} the table's answer (`model/complete.FolderMatchState` as its result)
 */
export function ask(text) {
  return sendCommand("folders", { typed: text });                    // read by the backend
}

/** The field as it opens: empty, the known folders under it, none lit. */
function begin(s) {
  s.answer = s.answerFor = s.asked = s.pending = null;               // nothing of the last time
  clearTimeout(s.timer);
  Object.assign(s, { chain: Promise.resolve(), walk: null, listed: null, at: -1, turn: s.turn + 1 });
  s.field.value = "";
  answerNow(s);
}

/** The person typed: no row is lit any more, the old grey goes, the text is read after the pause; at once when emptied. */
function typed(s) {
  if (s.quiet) return;                                               // written here: read by the writer
  clearTimeout(s.timer);                                             // the pause starts again
  s.walk = null; s.at = -1;                                          // a letter goes on from what the field holds
  list.draw(s);
  drawGhost(s);                                                      // the old grey is not this text's
  s.timer = setTimeout(() => answerNow(s), s.field.value ? PAUSE_MS : 0);  // once typing settles
}

/**
 * The answer of the field's text as it is now: the one held, the one awaited, or a new one asked; drawn when it
 * arrives while the text is still the field's.
 * @param {object} s the field's state
 * @returns {Promise<object>} `{ok, result}` or `{ok: false, error}`
 */
function answerNow(s) {
  const text = s.field.value;                                        // as it is now
  if (s.answer && s.answerFor === text) return Promise.resolve(s.answer);  // held
  if (s.pending && s.asked === text) return s.pending;               // awaited
  clearTimeout(s.timer);                                             // asked now: no read pending
  s.asked = text;                                                    // the answer that counts
  const mine = s.pending = (text.trim() ? ask(text) : s.hooks.known()).then((answer) => {  // read by the backend
    if (s.pending === mine) [s.answer, s.answerFor, s.pending] = [answer, text, null];  // held for this text
    if (s.field.value === text) drawAnswer(s, answer);               // still the field's: drawn
    return answer;                                                   // for the key that waits
  });
  return mine;
}

/**
 * Run `act` after the keys pressed before it have acted.
 * @param {object} s the field's state
 * @param {function(): (Promise|void)} act what a key does
 */
function queue(s, act) {
  s.chain = s.chain.then(act).catch(() => null);                     // in order; one failure stops no later key
}

/**
 * The field's keys, each in its order: Tab, → and End at the text's end, ↓ ↑, Enter, and `/` with a row lit. Esc acts
 * at once. The others are typing, or the browser's.
 * @param {object} s the field's state
 * @param {KeyboardEvent} event the key
 */
function onKey(s, event) {
  const { key, shiftKey: back } = event, by = { ArrowDown: 1, ArrowUp: -1 }[key];
  if (event.ctrlKey || event.altKey || event.metaKey) return;        // a chord, or a character of its own
  if (key === "Escape") return take(event, s.hooks.leave);
  if (key === "Tab") return take(event, () => queue(s, () => tab(s, back)));
  if ((key === "ArrowRight" || key === "End") && !back && atEnd(s.field)) return take(event, () => queue(s, () => right(s)));
  if (by && !back) return take(event, () => queue(s, () => move(s, by)));
  if (key === "Enter") return take(event, () => queue(s, () => enter(s)));
  if (key === "/" && s.at >= 0 && !s.walk) return take(event, () => into(s, s.at));  // from the row that is lit
}

/**
 * The grey rest once the cursor moved by a key held with Meta: with Meta down the second system may never tell of the
 * other key's release, which draws it everywhere else, so there it is drawn on the frame after the press.
 * @param {object} s the field's state
 * @param {KeyboardEvent} event the key
 */
function afterMeta(s, event) {
  if (event.metaKey && system() === MACOS) requestAnimationFrame(() => drawGhost(s));  // the cursor is there by then
}

/**
 * Tab: on in the walk; into the row that is lit; else what completes the text is written, or the walk begins.
 * @param {object} s the field's state
 * @param {boolean} back Shift+Tab
 */
async function tab(s, back) {
  if (s.walk) return walk.step(s, back ? -1 : 1, quietly);           // the next row, the one before
  if (s.at >= 0) return back ? undefined : into(s, s.at);            // an arrow lit it
  const answer = await answerNow(s);                                 // the text's own answer
  if (!answer.ok) return;                                            // refused: its words are on the dim line
  if (answer.result.completed !== null) return quietly(s, answer.result.completed);
  if (s.listed && s.listed.names.length) walk.step(s, back ? -1 : 1, quietly);  // they are in sight already
}

/** → or End at the end: what the dim line says, written, when the answer says so. */
async function right(s) {
  const answer = await answerNow(s);                                 // the text's own answer
  if (answer.ok && answer.result.suggested !== null) { s.walk = null; s.at = -1; quietly(s, answer.result.suggested); }
}

/** ↓ or ↑: in the walk its next row, else the light. */
async function move(s, by) {
  await answerNow(s);                                                // the rows of the text as it is
  if (s.walk) walk.step(s, by, quietly); else list.move(s, by);
}

/** Enter: the lit row, else what the dim line says; nothing where it names no folder. */
async function enter(s) {
  if (s.at >= 0) return takeRow(s, s.at);
  const answer = await answerNow(s);                                 // the text's own answer
  if (!answer.ok) return;                                            // refused: its words are on the dim line
  const r = answer.result;                                           // `FolderMatchState`
  if (!s.field.value.trim()) return say(s, s.hooks.none());          // never the home by itself
  if (r.suggested !== null) return takeText(s, r.suggested);
  if (r.absolute !== null && !r.nothing) s.hooks.take({ path: r.absolute, shown: r.shown });
}

/**
 * A row taken, by Enter or a press.
 * @param {object} s the field's state
 * @param {number} at its place
 */
function takeRow(s, at) {
  const r = s.listed;
  if (r.paths) return s.hooks.take({ path: r.paths[at], shown: r.names[at] });  // known: nothing to ask
  return takeText(s, `${r.typed_directory}${r.names[at]}`);
}

/** A folder by its text, taken once the backend has said where it is. */
async function takeText(s, text) {
  const turn = ++s.turn, { ok, result, error } = await ask(text);
  if (turn !== s.turn || !s.field.offsetParent) return;              // another one since, or the list closed
  if (!ok) return say(s, error);                                     // its words
  s.hooks.take({ path: result.absolute, shown: result.shown });
}

/** Go into a row: the field holds it with its `/`, and its own folders are listed. */
function into(s, at) {
  const text = `${s.listed.typed_directory}${s.listed.names[at]}/`;
  s.walk = null; s.at = -1;                                          // its own folders come with the answer
  quietly(s, text);
}

/**
 * A key taken by the field: not the browser's, not the panel's.
 * @param {KeyboardEvent} event the key
 * @param {function(): void} then what it does
 */
function take(event, then) {
  event.preventDefault();                                            // no focus move, no character
  event.stopPropagation();                                           // the panel's keys are not asked
  then();
}

/**
 * Write `text` in the field without taking it for typing. In a walk the rows stay and only the light moves; else they
 * are the new text's as soon as they are known.
 * @param {object} s the field's state
 * @param {string} text the new text
 */
function quietly(s, text) {
  s.field.value = text;                                              // written
  s.field.scrollLeft = s.field.scrollWidth;                          // its end in view, as typing leaves it
  s.quiet = true;                                                    // not a typed key
  s.field.dispatchEvent(new Event("input"));                         // whoever follows the text
  s.quiet = false;                                                   // the person's keys are read again
  list.draw(s);                                                      // the light moved
  answerNow(s);                                                      // the dim line of the new text
}

/**
 * The browse control: the system's folder dialog, opened by the backend at the field's text (else the home), or the
 * host window's own (`js/shell_bridge`) when there is one. While it is open the dim line says so; the folder chosen is
 * taken; a cancel says nothing; a refusal is said in the words it answers.
 * @param {object} s the field's state
 */
function pick(s) {
  s.field.focus();
  say(s, "choosing a folder…");                                      // until it answers
  const typedNow = s.field.value.trim();                             // where it opens; "": the home
  const asked = host.has() ? viaHost(typedNow) : sendCommand("pick-folder", typedNow ? { start: typedNow } : {});
  asked.then((answer) => {
    if (!s.field.offsetParent) return;                               // the list closed meanwhile
    if (!answer.ok) return say(s, answer.error);                     // the backend's words
    if (answer.result.path === null) return s.answer && drawAnswer(s, s.answer);  // cancelled: as it was
    s.hooks.take({ path: answer.result.path, shown: answer.result.shown });
  });
}

/**
 * The host window's dialog, answered as `pick-folder` answers: it opens at the field's text made absolute by the
 * backend (`folders`'s `absolute`: the dialog does not read `~`), and the folder chosen is read once more through
 * `folders`, which says it as the person reads it (`shown`). No path rule here: the backend says both forms.
 * @param {string} typedNow the field's text
 * @returns {Promise<object>} `{ok, result: {path, shown}}`, `{ok, result: {path: null}}` or `{ok: false, error}`
 */
async function viaHost(typedNow) {
  const start = typedNow ? await ask(typedNow) : null;               // the text, absolute
  const at = start && start.ok ? start.result.absolute || "" : "";   // "": the home
  const chosen = await host.chooseFolder(native(at));                // as the desktop's own dialog reads a folder
  if (chosen.error !== undefined) return { ok: false, error: chosen.error };  // its words
  if (chosen.path === null) return { ok: true, result: { path: null } };  // cancelled
  const read = await ask(chosen.path);                               // as the person reads it
  const known = read.ok && read.result.absolute ? read.result : { absolute: chosen.path, shown: chosen.path };  // unread
  return { ok: true, result: { path: known.absolute, shown: known.shown } };  // as `pick-folder` answers
}

/**
 * Draw an answer of the field's own text: the dim line (or the refusal's words), the grey rest, and its rows, but in a
 * walk, which goes on through the rows it began with.
 * @param {object} s the field's state
 * @param {object} answer `{ok, result}` or `{ok: false, error}`
 */
function drawAnswer(s, answer) {
  say(s, answer.ok ? answer.result.said : answer.error, !answer.ok);  // the backend's words, either way
  drawGhost(s);                                                      // the grey rest of this answer
  if (s.walk) return;
  list.show(s, answer.ok ? answer.result : { names: [], typed_directory: "", more: 0 });
  s.hooks.drawn();                                                   // as high as it stays from now on
}

/**
 * Words on the dim line; a refusal is heard at once, any other with the field.
 * @param {object} s the field's state
 * @param {string} words what it says
 * @param {boolean} [refused] a refusal
 */
function say(s, words, refused = false) {
  if (s.said.dataset.line !== words) { s.said.dataset.line = s.said.title = words; fitSaid(s); }  // when it changed
  aria.write(s.field, { "aria-description": aloud(words) || null, "aria-invalid": refused || null });  // in whole
  if (refused) tell(words);
}

/**
 * The dim line on one line: whole when it fits, else its middle cut with «…» (its whole text in `data-line`).
 * @param {object} s the field's state
 */
function fitSaid(s) {
  if (s.said.dataset.line === undefined || !s.said.isConnected) return;  // nothing read yet, or the panel closed
  fitMiddle(s.said, "", s.said.dataset.line, "");                    // where Enter leads, cut to fit
}

/**
 * Whether the field's cursor stands at the end of its text, with nothing selected.
 * @param {HTMLInputElement} f the field
 * @returns {boolean} at the end
 */
function atEnd(f) {
  return f.selectionStart === f.value.length && f.selectionEnd === f.value.length;  // nothing after it
}

/**
 * Draw the grey rest: the typed text, invisible, then the rest dim, scrolled as the field's own text is; shown while
 * the field has the focus, its cursor at the end, and the answer is its text's own.
 * @param {object} s the field's state
 */
function drawGhost(s) {
  const f = s.field, a = s.answerFor === f.value ? s.answer : null;  // the text's own answer
  const rest = a && a.ok && a.result.suggestion && document.activeElement === f && atEnd(f) ? a.result.suggestion : "";
  const [typedPart, restPart] = s.ghost.children;                    // its two parts
  const text = rest ? f.value : "";                                  // under the field's own text
  if (typedPart.textContent !== text) typedPart.textContent = text;  // transparent, takes its room
  if (restPart.textContent !== rest) restPart.textContent = rest;    // dim, after it
  s.ghost.scrollLeft = f.scrollLeft;                                 // where the field's text stands
}

/**
 * The grey rest's element: the typed text (drawn transparent, to take its room), then the rest.
 * @returns {HTMLElement} placed under the field
 */
function ghost() {
  const el = div("other-ghost");                                     // under the field, the same font and padding
  el.setAttribute("aria-hidden", "true");                            // the field says what it holds
  for (const cls of ["ghost-typed", "ghost-rest"]) el.append(Object.assign(document.createElement("span"), { className: cls }));
  return el;                                                         // placed by `attach`
}

/**
 * A div with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by panel_new.css
  return el;                                                         // placed by the caller
}
