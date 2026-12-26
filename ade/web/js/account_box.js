// The box under the person icon of the window's top bar (`js/account_menu`): one view at a time, made of the lines its
// owner builds with the builders below (`js/accounts_menu`: the accounts, and each one's own; `js/account_form`: one
// more of them). It is fixed under the icon, its right edge on the icon's, `--s6` under it. A window too low for a view
// scrolls it; what `foot` holds stays at the lower edge, the last of it one line that says what a press on the lit stop
// would do.
// One stop of a view at most is lit, by the pointer or by the keys, whichever moved last: ↓ lights the first and ↓ ↑
// move, stopping at the ends; ↵ presses the lit one, and so does → where it leads to another view; ← and Esc go one
// view back, and Esc closes the first. A line can hold several stops (`row`): ↓ ↑ go from line to line, ← → along one.
// In a form (`form`) Tab and shift+Tab walk the stops too; one that `holds` the
// focus is a field, which keeps every other key, or a row of buttons, which `turn` with ← →; the pointer passing over a
// form lights nothing, or the field would lose its keys.
// While the box is open every key is held here before the page's other listeners (a window capture listener), so no
// letter reaches a session and no page action runs; a chord of the window's own (Ctrl+Q, the zoom) closes it and goes
// on, as at every box over the page (`js/keys`, `isWindowChord`). A second press on the icon, Esc, a press anywhere
// else (that press does nothing more), the window's blur and a resize close it, and the focus goes back where it was; a
// form stays open at the last two, or a look into another window would lose what was typed.
// A screen reader is given a menu: its lines that are no entry (the state, the note, a refusal, the address once shown)
// are what it is described by, and the lit entry is named; a view that takes another's place is read anew. A form is a
// dialog, its stops focused one by one.
import { mute, point, write } from "./aria.js";                      // what a reader is told
import { isWindowChord } from "./keys.js";                           // the chords that act from anywhere
import { tell } from "./told.js";                                    // a refusal, heard at once

const NAME = "Account";                                              // what the box is called until a view says better
const TEXTS = ["tb-menu-state", "tb-menu-address", "tb-menu-note", "tb-menu-said"];  // its lines that are no entry
const STEPS = { ArrowDown: 1, ArrowUp: -1 };                         // the keys that walk the stops, and where to
const part = { ctl: null, box: null };                               // the icon's control; the box
const s = {                                                          // what is open now
  view: null, stops: [], lit: -1, wish: null, said: "",              // its lines that can be pressed, the lit one
  hint: null, rest: "",                                              // the line that says what a press does; at rest
  back: null, down: null, swallow: false,                            // the focus to give back; a press elsewhere
};

/**
 * Build the box, once; hold the keys and the presses while it is open.
 * @param {HTMLElement} ctl the icon it opens under
 */
export function mount(ctl) {
  part.ctl = ctl;                                                    // lit while the box is open
  part.box = document.createElement("div");                          // the box
  part.box.id = "tb-menu";                                           // accounts.css
  part.box.tabIndex = -1;                                            // takes the focus while open
  write(part.box, { role: "menu", "aria-label": NAME, "aria-describedby": TEXTS.join(" ") });  // read as a menu
  part.box.hidden = true;                                            // until the icon is pressed
  document.body.append(part.box);                                    // fixed over the page
  window.addEventListener("keydown", onKey, true);                   // before every other listener of the page
  for (const kind of ["pointerdown", "pointerup", "mousedown", "mouseup", "click"]) {
    window.addEventListener(kind, onPointer, true);                  // a press elsewhere, consumed whole
  }
  for (const kind of ["blur", "resize"]) window.addEventListener(kind, moved);  // the window moved on
  part.box.addEventListener("focusin", arrived);                     // a field pressed by the pointer
}

/**
 * Whether the box is open.
 * @returns {boolean} true: a view is drawn
 */
export function isOpen() {
  return s.view !== null;                                            // one is shown
}

/**
 * Whether `view` is the one drawn now.
 * @param {object} view as `show` took it
 * @returns {boolean} false: closed, or another took its place
 */
export function shows(view) {
  return s.view === view;                                            // that very one
}

/**
 * Open the box under the icon, for its first view.
 */
function unfold() {
  s.back = s.down || document.activeElement;                         // where the focus was before the press
  part.ctl.classList.add("on");                                      // lit while open
  write(part.ctl, { "aria-expanded": true });                        // and told so
  place();                                                           // under the icon
  part.box.hidden = false;                                           // shown, so that it can take the focus
}

/**
 * Close the box: hidden and emptied (an address with it), the icon unlit; the focus given back when `back`.
 * @param {boolean} back give the focus back where it was
 */
export function close(back) {
  if (!s.view) return;                                               // closed already
  const was = s.back;                                                // the focus before
  Object.assign(s, { view: null, stops: [], lit: -1, wish: null, said: "", back: null });  // from now on
  part.box.hidden = true;                                            // gone
  part.box.replaceChildren();                                        // nothing of it left in the page
  part.ctl.classList.remove("on");                                   // unlit
  write(part.ctl, { "aria-expanded": false });                       // and told so
  if (back && was && was.isConnected && typeof was.focus === "function") was.focus({ preventScroll: true });
}

/**
 * Draw a view: in the place of the one before, or as the first one, in the box opened for it.
 * @param {{name: string, lines: function(): HTMLElement[], back: ?function(boolean): void, said: ?function(): string,
 *   form: ?boolean}} view what a reader calls it; its lines, built at each drawing with the builders below; the way to
 *   the view before it (told whether by the keys), none at the first; why something was refused; whether it is a form
 * @param {?string} [at] the name of the stop lit as soon as it is there, until a key moves; none: nothing lit
 */
export function show(view, at = null) {
  if (!s.view) unfold();                                             // closed until now
  part.box.blur();                                                   // the focus comes anew: a reader reads the view,
                                                                     // and the key menu says what Esc does in it
  Object.assign(s, { view, lit: -1, said: "" });                     // nothing said of the one before
  write(part.box, { role: view.form ? "dialog" : "menu", "aria-label": view.name });  // what it is, and its name
  part.box.toggleAttribute("data-inner", Boolean(view.back));        // Esc goes back from it (`js/keymenu`)
  draw(at);                                                          // its lines
}

/**
 * Draw the shown view again: what it is built from has changed. The lit stop stays lit; nothing while closed.
 * @param {?string} [at] the name of the stop lit from now on, as `show` takes it; none: the one that is
 */
export function draw(at = s.wish) {
  if (!s.view) return;                                               // nothing to draw
  const was = (s.stops[s.lit] || {}).at;                             // the lit one's name: a line may come above it
  Object.assign(s, { stops: [], hint: null });                       // entered by the builders, in order
  const lines = s.view.lines(), more = s.view.said ? s.view.said() : "";  // the view's own; what it has to say itself
  const said = text("problem tb-menu-said", s.said || more, TEXTS[3]);  // a refusal, as written (hidden when empty)
  part.box.replaceChildren(...lines, said);                          // drawn whole
  const foot = part.box.querySelector(".tb-menu-foot");              // what stays in sight: a lit line stops over it
  part.box.style.scrollPaddingBottom = foot ? `${foot.offsetHeight}px` : "";
  const there = at === null ? -1 : s.stops.findIndex((one) => one.at === at);  // the one asked for, once it is there
  s.wish = there < 0 ? at : null;                                    // still to come, or done
  const still = was ? s.stops.findIndex((one) => one.at === was) : -1;  // where the lit one stands now
  s.lit = there >= 0 ? there : still >= 0 ? still : Math.min(s.lit, s.stops.length - 1);  // gone: the one in its place
  drawLit();                                                         // the keys' stop
}

/**
 * Say in the open box why something was refused, under its lines; it stays until another view or another word.
 * @param {string} words as written; "" takes it away
 */
export function say(words) {
  s.said = words;                                                    // drawn at the end
  draw();                                                            // in the box, which stays
  if (!words) return;
  part.box.lastElementChild.scrollIntoView({ block: "nearest" });    // under all else: in a low window too
  tell(words);                                                       // and heard
}

/**
 * A line that a press, or ↵ while it is lit, runs.
 * @param {string|Array<Node|string>} faces its words, or its pieces in order
 * @param {function(boolean): void} run what a press does; told whether by the keys
 * @param {{tone?: string, further?: boolean, name?: string, at?: string, says?: string}} [more] its classes beside its
 *   own; whether it leads to another view (→ presses it too); what a reader calls it, where its words are not enough;
 *   its stop's name; what a press does, for `hint`
 * @returns {HTMLElement} the line, placed by the caller
 */
export function line(faces, run, { tone = "", further = false, name = null, at = "", says = "" } = {}) {
  const n = s.stops.length, el = text(`tb-menu-line${tone ? ` ${tone}` : ""}`);  // its place; raised while lit
  write(el, { role: s.view.form ? "button" : "menuitem", "aria-label": name });  // read as an entry
  el.append(...(Array.isArray(faces) ? faces : [faces]));            // as worded
  el.addEventListener("pointermove", () => { if (s.lit !== n) hover(n); });  // under the pointer: lit
  el.addEventListener("pointerleave", () => { if (s.lit === n) hover(-1); });  // left, and not lit by a key since
  el.addEventListener("click", () => run(false));                    // a press
  return stop(el, { run, further, at, says });                       // in the keys' order
}

/**
 * A line with more than one thing to press: its main one, which is all of it but the others, and those at its right.
 * @param {{main: ?object, faces: ?Node[], tone: ?string, state: ?string, parts: ?object[]}} of the main stop (`faces`,
 *   `run`, `at`, `says`: what a press does, in words or a function that gives them; `name`: what a reader calls it), or
 *   the faces of a line that is none; its classes; dim words at the main one's right; the other stops, as `main`,
 *   with `further` as `line` takes it (null: the place of the dots, on a line that has none)
 * @returns {HTMLElement} the line, placed by the caller
 */
export function row({ main = null, faces = [], tone = "", state = "", parts = [] }) {
  const el = text(`tb-menu-line tb-menu-row${main ? "" : " still"}${tone ? ` ${tone}` : ""}`);  // raised if one is lit
  write(el, { role: main ? "group" : "presentation" });              // its stops are the entries
  const first = main ? piece(el, main, "tb-menu-main") : text("tb-menu-main");  // the first one by the keys too
  if (!main) first.append(...faces);
  if (state) first.append(text("tb-menu-end", state));               // what is out of the ordinary
  el.append(first, ...parts.map((one) => (one ? piece(el, one, "tb-menu-part") : mute(text("tb-menu-hold")))));
  el.addEventListener("pointerleave", () => { if ((s.stops[s.lit] || {}).row === el) hover(-1); });  // left
  return el;
}

/**
 * One stop of a line.
 * @param {HTMLElement} el the line
 * @param {object} one as `row` takes it
 * @param {string} cls its class: the main one, or one at the right
 * @returns {HTMLElement} the stop
 */
function piece(el, one, cls) {
  const n = s.stops.length, made = text(cls);
  write(made, { role: "menuitem", "aria-label": one.name });         // state and act, whole
  made.append(...one.faces);
  made.addEventListener("pointermove", () => { if (s.lit !== n) hover(n); });  // under the pointer: lit
  made.addEventListener("click", () => one.run(false));              // a press
  return stop(made, { run: one.run, further: one.further, at: one.at, says: one.says, row: el });
}

/**
 * What stays at the box's lower edge, however far the lines over it are scrolled.
 * @param {...HTMLElement} els in order
 * @returns {HTMLElement} their place
 */
export function foot(...els) {
  const el = text("tb-menu-foot");                                   // accounts.css
  el.append(...els);
  return el;
}

/**
 * The line that says what a press on the lit stop does. One of a view, always there.
 * @param {string} rest what it says while none is lit, or one that says nothing
 * @param {string} [cls] its class beside its own
 * @returns {HTMLElement} the line
 */
export function hint(rest, cls = "one") {
  Object.assign(s, { rest, hint: text(`tb-menu-note tb-menu-hint dim ${cls}`, rest, TEXTS[2]) });
  return s.hint;
}

/**
 * What a press does has changed: that line says it anew.
 */
function told() {
  if (!s.hint) return;                                               // a view with none
  const { says } = s.stops[s.lit] || {}, words = (typeof says === "function" ? says() : says) || s.rest;
  if (s.hint.textContent !== words) s.hint.textContent = words;
}

/**
 * Enter an element of a form among the stops: a field, or a row of buttons.
 * @param {HTMLElement} el the element
 * @param {{run?: function(boolean): void, further?: boolean, at?: string, holds?: boolean, row?: HTMLElement,
 *   says?: string|function(): string, turn?: function(number): void, leave?: function(): void}} does what ↵ runs;
 *   whether → does too; its name; the line it shares with others; what a press does, in words; whether
 *   the focus is its own while
 *   it is lit; what ← and → do (-1, 1); what Esc does there, in place of the view before
 * @returns {HTMLElement} the element
 */
export function stop(el, does) {
  s.stops.push({ el, ...does });                                     // in the keys' order
  return el;                                                         // placed by the caller
}

/**
 * The head line of a state, holding its spans.
 * @param {...HTMLElement} words its spans
 * @returns {HTMLElement} the line
 */
export function head(...words) {
  const el = text("tb-menu-head", "", TEXTS[0]);                     // strong, the dim part apart
  el.append(...words);                                               // in order
  return el;                                                         // placed by the caller
}

/**
 * The address, in the place of the line that asked for it.
 * @param {string} who the address, as the CLI printed it
 * @returns {HTMLElement} the line
 */
export function address(who) {
  return text("tb-menu-address", who, TEXTS[1]);                     // in the text's colour, selectable
}

/**
 * The rule between two groups.
 * @returns {HTMLElement} the rule
 */
export function rule() {
  return write(text("tb-menu-rule"), { role: "separator" });         // one line of `--line`, no entry
}

/**
 * A dim note that wraps.
 * @param {...string} sentences those there are, in order
 * @returns {HTMLElement} the note
 */
export function note(...sentences) {
  return text("tb-menu-note dim", sentences.filter(Boolean).join(" "), TEXTS[2]);  // one paragraph
}

/**
 * A `div` with its classes.
 * @param {string} cls its classes
 * @param {string} [words] its text, never HTML
 * @param {string} [id] its id, for a line that describes the menu
 * @returns {HTMLElement} the element
 */
export function text(cls, words = "", id = "") {
  const el = document.createElement("div");                          // a line of the box
  el.className = cls;                                                // accounts.css
  if (words) el.textContent = words;                                 // as worded
  if (id) el.id = id;                                                // one of `TEXTS`
  return el;                                                         // placed by the caller
}

/**
 * Light one stop, or none, by the keys, by the pointer or by the focus that came to it.
 * @param {number} n its place, or -1 for none
 */
function light(n) {
  Object.assign(s, { lit: n, wish: null });                          // where the keys go on from
  drawLit();                                                         // drawn
}

/**
 * The focus came to a stop by itself (a press on a field): the keys go on from there.
 * @param {FocusEvent} event the focus
 */
function arrived(event) {
  const n = s.stops.findIndex((one) => one.holds && one.el === event.target);  // the field, or none of them
  if (n >= 0 && n !== s.lit) light(n);                               // the one lit now
}

/**
 * The pointer over a line, or off it: lit as a key would light it, so that two are never lit; not in a form.
 * @param {number} n its place, or -1 for none
 */
function hover(n) {
  if (!s.view.form) light(n);                                        // a form's field keeps its keys
}

/**
 * The lit stop drawn so, the focus where its keys go, and a reader told which it is.
 */
function drawLit() {
  const lit = s.stops[s.lit], own = Boolean(lit && lit.holds);       // the stop; whether the focus is its own
  for (const one of s.stops) one.el.classList.toggle("lit", one === lit);  // one at most
  for (const { row: line } of s.stops) if (line) line.classList.toggle("raised", Boolean(lit) && lit.row === line);
  const holder = own ? lit.el : part.box;                            // who has the keys
  if (document.activeElement !== holder) holder.focus({ preventScroll: true });  // they come here
  point(part.box, lit && !own ? lit.el : null);                      // the one ↵ presses, to a reader
  if (lit) (lit.row || lit.el).scrollIntoView({ block: "nearest" });  // in a window too low for all of them
  told();                                                            // what a press on it does
}

/**
 * The box under the icon: its top `--s6` under the icon's bottom, its right edge on the icon's right edge.
 */
function place() {
  const r = part.ctl.getBoundingClientRect();                        // the icon as drawn now
  part.box.style.top = `calc(${r.bottom}px + var(--s6))`;            // a small gap under it
  part.box.style.right = `${document.documentElement.clientWidth - r.right}px`;  // the two right edges on one line
}

/**
 * The window left, or made larger or smaller: the box closes; a form stays, in its place.
 */
function moved() {
  if (s.view && s.view.form) return place();                         // what was typed stays
  close(true);                                                       // nothing while closed
}

/**
 * One view back, or closed at the first.
 */
function leave() {
  if (s.view.back) return s.view.back(true);                         // by the keys: the line it came from is lit
  close(true);                                                       // the focus back where it was
}

/**
 * The keys one line on, or one back, to its first stop: the first line, then down; both ends stay, and with nothing lit
 * up lights nothing.
 * @param {number} by 1 or -1
 */
function step(by) {
  const line = (one) => one.row || one.el, all = [...new Set(s.stops.map(line))];  // each once, in the drawn order
  const at = s.lit < 0 ? -1 : all.indexOf(line(s.stops[s.lit]));     // the lit one's
  if (at < 0 && by < 0) return;
  const next = all[Math.min(Math.max(at + by, 0), all.length - 1)];
  if (all[at] !== next) light(s.stops.findIndex((one) => line(one) === next));  // at an end: as it was
}

/**
 * The stop beside the lit one on its line.
 * @param {number} by 1 or -1
 * @returns {number} its place; -1: none there
 */
function beside(by) {
  const here = s.stops[s.lit], there = s.stops[s.lit + by];          // entered line by line
  return here && here.row && there && there.row === here.row ? s.lit + by : -1;
}

/**
 * A key while the box is open: held whole, but for the window's chords, which close it, and the keys a lit field keeps.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!s.view) return void (s.down = null);                          // the page's keys as always; no press opens it now
  if (isWindowChord(event)) return close(true);                      // closed, the focus back; the chord goes on
  event.stopImmediatePropagation();                                  // no session, no panel, no key map
  const key = event.key === "Tab" && s.view.form ? (event.shiftKey ? "ArrowUp" : "ArrowDown") : event.key;  // a walk
  const lit = s.stops[s.lit] || {}, typed = lit.el instanceof HTMLInputElement;  // where the keys are; in a field
  if (typed && !(key in STEPS || key === "Enter" || key === "Escape")) return;  // the field's
  event.preventDefault();                                            // nothing typed, nothing scrolled
  if (key === "Escape") return lit.leave ? lit.leave() : leave();    // the field's own way out; back, or closed
  if (key in STEPS) return step(STEPS[key]);                         // up or down
  if (key === "Enter" && lit.run) return lit.run(true);              // the lit stop pressed
  const next = key === "ArrowRight" ? beside(1) : key === "ArrowLeft" ? beside(-1) : -1;  // along the line
  if (next >= 0) return light(next);
  if (key === "ArrowRight" && lit.further) return lit.run(true);     // the view it leads to
  if (lit.turn && (key === "ArrowLeft" || key === "ArrowRight")) return lit.turn(key === "ArrowRight" ? 1 : -1);
  if (key === "ArrowLeft" && s.view.back) leave();                   // the view before; the first stays open
}

/**
 * Every press: where the focus was before it moved. While the box is open, a press in it or on the icon is theirs (in
 * a form one beside the field leaves it the keys); a press anywhere else is consumed whole (down, up and click) and
 * closes it, so that it does nothing else.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  const inside = part.box.contains(event.target);                    // in the box
  if (event.type === "pointerdown") {                                // a new press
    s.down = document.activeElement;                                 // before the press moves the focus
    s.swallow = s.view !== null && !inside && !part.ctl.contains(event.target);  // elsewhere
  }
  const aside = inside && s.view !== null && s.view.form && !(event.target instanceof HTMLInputElement);  // its field
  if (aside && event.type === "mousedown") event.preventDefault();  // the keys stay where they are
  if (!s.swallow) return;                                            // the box's, the icon's, or none
  close(true);                                                       // the box goes, the focus back
  event.preventDefault();                                            // no focus moved, no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
}
