// Wings, fold and the handles: shows what `state.view` says of the two wings (the bar and the
// key menu), of the tab and of the open file, and draws the controls at the right end of the line over the session:
// the help control (`js/help_control`), then `fold` (the session alone, or back); the mark has its one place in the
// window's top bar (`js/topbar`). The fold's icon follows what a click does:
// `maximize-2` while it hides all, `minimize-2` while it brings back (the arrows of a file's own enlarge).
// The bar's arrow (`‹` in the Sessions head, `›` at the line's left end) is built here too and placed by its modules.
// The session alone is ONE predicate, decided here once from the pushed view and
// this page's panel: no wing, no open file, the selected key names a pushed row, no panel open. It is the attribute
// `data-alone` of `#app` (the sheets draw it); everything else is the manager, and the key menu is drawn whenever the
// window is not the session alone and the person's setting `quick_commands` is `always`, whatever the
// wing `menu` says: this module is the one writer of its `hidden`. Hidden by the setting, a message of `keymenu.say` is
// still drawn, alone, for five seconds (`js/keymenu`, `centre.css`): never lost, and never written here. The
// attribute `data-folded` keeps its own job, the narrow margin while neither the bar nor the menu's wing is shown.
// While the setting is `asked` the menu stands there only once the reserved chord opened it (`js/quick_bar`, asked
// here). Closed, nothing of it is drawn; the pointer's way to it is the arrow in the window's corner (`js/quick_arrow`).
// The two drag handles (bar | centre, centre | file) resize the boxes while dragged (the one dragged carries
// `dragging`, beside the document's: accent.css lights its line) and send the width with `widths`
// when released: a kept width is `state.view.widths`, each null until dragged (the sheet's own rule applies:
// `--bar-width`, and the file pane's in settings.css). The page's own exception: what a narrow window hides is decided here from the
// window's width alone, and changes nothing in the shared view; whether the list is shown is that bar, as drawn now
// (`listShown`: the wing set and the narrow rule not hiding it; the edge peek is not the list shown), asked here by
// the modules that differ by it (the arrows, the start card's line). The file alone is the shared view's
// `centre`: drawn as the narrow rule draws a file in the centre's place; while a panel is open (local to the page,
// `ade:panel-shown`) the pane shows the panel and the file pane waits, so that a panel never opens unseen.
// Zoom is one factor, the pushed `--zoom`: the drag ranges and a kept width are in the 100 % scale (a
// width is sent divided by the factor and drawn times it), a share of the window stays a share, and the narrow
// rules see the window divided by the factor, as under a browser's zoom (drawing: the page's own exception).
// The shell's drawer: its top edge is dragged as the bar's width is (between six lines and 70 % of the
// pane, by `shell.css`; sent as `widths` `shell`), and a focus in it leaves with the file alone, as the terminal's does.
// Its control left this line for the key menu (`js/keymenu`, before «settings»).
import { sendCommand } from "./api.js";                              // the one way out
import { helpControl } from "./help_control.js";                     // the help panel's control, before the fold
import { leadControl } from "./lead.js";                             // the session that leads, before it
import { refused, say } from "./keymenu.js";                         // a refused width, said with its name once
import { placeOf } from "./keys_here.js";                           // who has the keys, as they are asked for
import { control, icon } from "./look.js";                           // the small control and its icon
import * as paneKeys from "./pane_keys.js";                         // the keys of what a file hides
import * as quickArrow from "./quick_arrow.js";                      // the pointer's way to it
import * as quick from "./quick_bar.js";                             // the key menu opened by the reserved chord
import * as panels from "./panels.js";                              // `fold`, closing an open panel first
import { changed } from "./same.js";                                 // what was drawn last

const FOLD_WORDS = { alone: "Session alone", back: "Back" };         // the fold control's one word pair
const FILE_TAKES_CENTRE_PX = 1100;                                   // model/settings: narrower, a file takes the centre
const BAR_HIDDEN_PX = 700;                                           // model/settings: narrower, the bar starts hidden
const BAR = { lo: 240, hi: 560, share: 0.32, name: "--bar-width" };  // the bar's drag range and window share
const FILE = { lo: 300, hi: 760, share: 0.4, name: "--file-width" }; // the same for the file pane
const $ = (id) => document.getElementById(id);                       // a region by its id
let current = null;                                                  // the last pushed state
let fold = null;                                                     // the fold control, at the line's right end
let drag = null;                                                     // a drag in progress (local)
const narrow = { hidesBar: false, was: null, barInView: null };      // this page's narrow rule for the bar
let panelOpen = false;                                               // a panel takes the centre in this page
let zoom = 1;                                                        // the pushed factor (`--zoom`; none yet: 1)
let redraws = 0;                                                     // this page's own reasons to draw again
let barNow = false;                                                  // the bar drawn by the last render

/**
 * Build the two controls in `#controls` (help, then the fold) and the two handles' drags, once; redraw when the
 * window is resized.
 * @param {HTMLElement} root the `#app` element
 */
export function mount(root) {
  fold = control(icon("maximize-2"), FOLD_WORDS.alone, () => panels.fold());  // hide all, or bring back
  fold.classList.add("fold-ctl");                                    // named for the sheets and the checks
  fold.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  root.querySelector("#controls").replaceChildren(leadControl(), helpControl(), fold);  // the line's end
  quick.mount(root);                                                 // closed until the reserved chord
  document.addEventListener("ade:quick", redraw);                    // the menu comes, takes its room, or goes
  rowsHandle($("handle-shell"), () => $("shell"));                   // the drawer's top edge
  handle($("handle-bar"), BAR, 1, () => $("bar"));                   // dragged right: a wider bar
  handle($("handle-file"), FILE, -1, () => $("filepane"));           // dragged left: a wider file
  window.addEventListener("resize", redraw);                         // the narrow rules follow the window
  document.addEventListener("ade:panel-shown", (event) => {         // a panel opened or closed in this page
    panelOpen = event.detail !== null;                              // which one is the panel's own business
    redraw();                                                       // the file pane waits, or comes back
  });
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here but the page's own narrow rules.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  current = state;                                                   // for the controls' clicks
  zoom = Number(state.settings.vars["--zoom"]) || 1;                 // the factor as pushed; the empty state: 1
  const wings = state.view.wings;                                    // the wings of the shared view
  const width = window.innerWidth / zoom;                            // this page's window, in the 100 % scale
  const row = state.rows.some((r) => r.key === state.view.selected); // the selection names a pushed row
  const menuOff = state.settings.values.quick_commands !== "always";  // the key menu closed until the reserved chord
  if (!changed("layout", { view: state.view, zoom, width, panelOpen, hides: narrow.hidesBar, redraws, row,
    menuOff })) return;                                              // a press on the row draws at once
  const bar = barShown(wings.includes("bar"), width);                // the view's bar, unless narrow here
  $("bar").hidden = $("handle-bar").hidden = !bar;                   // the bar and its separator
  barNow = bar;                                                      // the one answer of `listShown`
  const file = placeFile(state.view, width);                         // the file pane, beside the centre or in its place
  $("session-tab").hidden = state.view.tab !== "session";            // the terminal and the strip
  $("diff-tab").hidden = state.view.tab !== "diff";                  // the diff (`js/diff`'s content)
  $("shell-tab").hidden = state.view.tab !== "shell";                // the tab's shell (`js/shell_tab`'s content)
  const one = alone(state.view, row);                                // the session alone, or the manager
  $("app").toggleAttribute("data-alone", one);                       // the sheets draw it (centre.css)
  quick.follow(menuOff, one);                                        // the setting or the fold may end it
  $("keymenu").hidden = one || (menuOff && !quick.here());           // with the manager: always, or by its chord
  quickArrow.draw(menuOff && !one && !panelOpen, quick.here());      // the pointer's way to it, and out of it
  $("app").toggleAttribute("data-folded", !bar && !wings.includes("menu"));  // the narrow margin
  keptWidths(state.view.widths);                                     // the widths the person chose
  const open = wings.length > 0 || file;                             // something to fold away
  foldFace(open);                                                    // its icon, words and colour
}

/**
 * Whether the session list is shown: the bar drawn by the layout now (its wing set, the narrow rule not hiding it).
 * The edge peek's bar is not counted: it shows while the pointer rests at the edge.
 * @returns {boolean} the list is shown
 */
export function listShown() {
  return barNow;                                                     // as the last render drew it
}

/**
 * The fold's face: `maximize-2` and «Session alone» while something is shown to hide, `minimize-2` and «Back», lit,
 * while a click brings back what was hidden: the icon follows what a click does.
 * @param {boolean} open a wing or a file is shown
 */
function foldFace(open) {
  const name = open ? "maximize-2" : "minimize-2";                   // what a click does, drawn
  if (fold.firstChild.dataset.icon !== name) fold.replaceChildren(icon(name));  // swapped only when it changes
  lit(fold, !open, open ? FOLD_WORDS.alone : FOLD_WORDS.back);       // lit when it brings back
}

/**
 * The session alone: no wing, no open file, the selected key names a pushed row (as
 * `js/topline` finds it) and no panel open on this page. Anything else is the manager: a first start, a file, a
 * panel never show an empty window, a panel always has its title and a file its line.
 * @param {object} view `state.view`
 * @param {boolean} row the selection names a pushed row
 * @returns {boolean} the window is the session alone
 */
function alone(view, row) {
  return view.wings.length === 0 && view.file === null && row && !panelOpen;  // the predicate, written once
}

/**
 * Show the file pane and its gutter (one owner: here), beside the centre or in its place: in a narrow window
 * or alone (`centre` false). While a panel is open the pane shows it and the file pane waits.
 * A terminal hidden this way gives up the focus to the list, so that nothing is typed into a session not shown; the
 * file's × gives it back (`js/pane_keys`).
 * @param {object} view `state.view`
 * @param {number} width the window's width
 * @returns {boolean} a file is open
 */
function placeFile(view, width) {
  const file = view.file !== null;                                   // a file is open
  const narrowFile = file && width < FILE_TAKES_CENTRE_PX;           // the narrow rule gives it the centre's place
  const fileOnly = file && (narrowFile || !view.centre);             // in the centre's place
  const waits = fileOnly && panelOpen;                               // a panel is open: the pane shows it
  $("filepane").hidden = !file || waits;                             // its region: shown and hidden here alone
                                                                     // (and its gutter below); `js/filepane` draws inside
  $("handle-file").hidden = !file || fileOnly;                       // a handle only beside the centre
  $("app").toggleAttribute("data-file-only", fileOnly && !waits);    // the pane gives the file its place
  $("app").toggleAttribute("data-file-narrow", narrowFile);          // the file head's «file alone» has nothing to do
  const at = document.activeElement;                                 // what has the keys
  if (fileOnly && !waits && at && at.closest("#term, .pane-card, #shell, #shell-tab")) {  // hidden with the focus in it
    paneKeys.covered(placeOf(at));                                   // whose they were
    at.blur();                                                       // no key reaches it from here on
    document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the list takes the keys
  }
  return file;                                                       // for the fold control
}

/**
 * A small control that shows or hides one wing (the bar's `chevron-left` in the Sessions head, its `panel-left-open`
 * at the line's left end).
 * @param {string} wing `bar` or `menu`
 * @param {boolean} shown what it asks for
 * @param {SVGElement} glyph its drawing, an icon of `look.icon`
 * @param {string} title its hint
 * @returns {HTMLElement} the control, placed by its module
 */
export function wingArrow(wing, shown, glyph, title) {
  const el = control(glyph, title, () => {                           // one command, as the table has it
    if (wing === "bar" && shown) showBarHere();                      // asked for here: the narrow rule gives way
    sendCommand("wing", { wing, shown });                            // the shared view
  });
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  return el;                                                         // placed by its module
}

/**
 * The narrow rule of the bar: below `BAR_HIDDEN_PX` the bar starts hidden in this page, when the window
 * becomes that narrow or the page starts so; it shows again when the window widens, when the view's bar is asked
 * for anew (a wing or an unfold), or when the person shows it from this page. Nothing is sent.
 * @param {boolean} inView the view's bar wing
 * @param {number} width the window's width
 * @returns {boolean} the bar is shown in this page
 */
function barShown(inView, width) {
  const isNarrow = width < BAR_HIDDEN_PX;                            // this window
  if (isNarrow && narrow.was !== true) narrow.hidesBar = true;       // became narrow, or starts so: hidden
  if (!isNarrow || (inView && narrow.barInView === false)) narrow.hidesBar = false;  // wide, or asked anew
  narrow.was = isNarrow;                                             // remembered for the next draw
  narrow.barInView = inView;                                         // likewise
  return inView && !narrow.hidesBar;                                 // shown here
}

/**
 * Show the bar in this page although the window is narrow: a click asks for it here, or the keys are to go to the list
 * (`js/keys`).
 */
export function showBarHere() {
  if (!narrow.hidesBar) return;                                      // it is not this page that hides it
  narrow.hidesBar = false;                                           // the person's choice wins in this page
  redraw();                                                          // drawn now, before any push
}

/**
 * Draw the last pushed state again for a reason of this page's own (a resize, a panel, the end of a drag).
 */
function redraw() {
  redraws += 1;                                                      // drawn again even with the same state
  if (current) render(current);                                      // now
}

/**
 * Apply the kept widths: a number is the person's width, never more than its share of the window (so the
 * centre keeps its room in a smaller window); a null leaves the sheet's own rule. A drag draws its own.
 * @param {{bar: number|null, file: number|null}} widths `state.view.widths`
 */
function keptWidths(widths) {
  if (drag) return;                                                  // the drag's width stays until it ends
  const style = $("app").style;                                      // the variables of the grid
  if (widths.bar === null) style.removeProperty(BAR.name); else style.setProperty(BAR.name, capped(widths.bar, BAR));
  if (widths.file === null) style.removeProperty(FILE.name); else style.setProperty(FILE.name, capped(widths.file, FILE));
}

/**
 * A kept width as CSS: itself, at most the larger of the range's floor and the window's share; the width and the
 * floor are in the 100 % scale and drawn times the factor in whole pixels, the share is not.
 * @param {number} px the kept width
 * @param {object} range `BAR` or `FILE`
 * @returns {string} a CSS length
 */
function capped(px, range) {
  return `min(${drawn(px)}px, max(${drawn(range.lo)}px, ${range.share * 100}vw))`;  // the width rule, zoomed
}

/**
 * A width of the 100 % scale as drawn at the pushed factor: rounded half up to a whole pixel, in whole numbers, as
 * the sheets' measures are (`model/scale`): 245 at 110 % is 270 (269.5), never 269.50000000000006.
 * @param {number} px a whole number of px at 100 %
 * @returns {number} whole px
 */
function drawn(px) {
  return Math.floor((px * Math.round(zoom * 100) + 50) / 100);       // half up, once: no float in the sum
}

/**
 * Make one handle draggable: the width follows the pointer within the range while dragged, and is sent with
 * `widths` when released (a drag in progress is local).
 * @param {HTMLElement} el the handle
 * @param {object} range `BAR` or `FILE`
 * @param {number} sign +1 when dragging right widens the box, -1 when dragging left does
 * @param {function(): HTMLElement} box the box it resizes
 */
function handle(el, range, sign, box) {
  el.addEventListener("pointerdown", (event) => {                    // a press on the handle
    if (event.button !== 0) return;                                  // the main button only
    event.preventDefault();                                          // no text selection starts
    el.setPointerCapture(event.pointerId);                           // the moves come here, wherever the pointer is
    const from = Math.round(box().getBoundingClientRect().width);    // the width as drawn
    drag = { range, x: event.clientX, from, width: from };           // in progress
    document.documentElement.classList.add("dragging");              // settings.css: the cursor stays
    el.classList.add("dragging");                                    // accent.css: the bar's line, the file's edge lit
  });
  el.addEventListener("pointermove", (event) => {                    // the pointer moves
    if (!drag || drag.range !== range) return;                       // not this handle's drag
    const lo = drawn(range.lo);                                      // the floor as drawn, whole px
    const hi = Math.min(drawn(range.hi), Math.max(lo, Math.round(window.innerWidth * range.share)));  // the cap now
    const width = Math.max(lo, Math.min(hi, drag.from + sign * (event.clientX - drag.x)));  // within the range
    drag.width = Math.round(width);                                  // whole pixels: a zoomed page or a scaled screen
                                                                     // moves the pointer by fractions
    $("app").style.setProperty(range.name, `${drag.width}px`);       // the box follows
  });
  const end = () => {                                                // released, cancelled, or the capture lost
    if (!drag || drag.range !== range) return;                       // not this handle's drag
    const { width, from } = drag;                                    // what the drag reached
    drag = null;                                                     // over
    document.documentElement.classList.remove("dragging");           // the cursor back
    el.classList.remove("dragging");                                 // its line at rest again
    if (width === from) return void redraw();                        // a click: nothing changes
    const kept = Math.round(width / zoom);                           // in the 100 % scale
    const args = range === BAR ? { bar: kept } : { file: kept };     // one width
    sendCommand("widths", args).then((answer) => {                   // kept for every page and the next start
      if (!answer.ok) { say(refused("widths", answer.error)); redraw(); }  // refused: said, put back
    });
  };
  for (const kind of ["pointerup", "pointercancel", "lostpointercapture"]) el.addEventListener(kind, end);  // each end
}

/**
 * Mark a control lit (text colour) or not (dim), and give it a new hint when one is passed.
 * @param {HTMLElement} el the control
 * @param {boolean} on lit
 * @param {string} [title] a new hint
 */
function lit(el, on, title) {
  el.classList.toggle("on", on);                                     // the colour (style.css)
  if (title) { el.title = title; el.setAttribute("aria-label", title); }  // its words follow what it does
}

/**
 * Make the shell's drawer's top edge draggable: its height follows the pointer while dragged, within the
 * bounds `shell.css` gives it, and the height drawn is sent with `widths` (as `shell`, in the 100 % scale) when released.
 * @param {HTMLElement} el the handle
 * @param {function(): HTMLElement} box the drawer
 */
function rowsHandle(el, box) {
  let from = null;                                                   // a drag in progress: where it began
  el.addEventListener("pointerdown", (event) => {                    // a press on the edge
    if (event.button !== 0) return;                                  // the main button only
    event.preventDefault();                                          // no text selection starts
    el.setPointerCapture(event.pointerId);                           // the moves come here
    from = { y: event.clientY, height: Math.round(box().getBoundingClientRect().height) };  // as drawn
    document.documentElement.classList.add("dragging-rows");         // shell.css: the cursor stays
  });
  el.addEventListener("pointermove", (event) => {                    // dragged up: taller
    if (from) box().style.setProperty("--shell-height", `${Math.round(from.height + from.y - event.clientY)}px`);
  });
  const end = () => {                                                // released, cancelled, or the capture lost
    if (!from) return;                                               // not dragging
    const drawn = Math.round(box().getBoundingClientRect().height), moved = drawn !== from.height;  // within bounds
    from = null;                                                     // over
    document.documentElement.classList.remove("dragging-rows");      // the cursor back
    if (!moved) return void redraw();                                // a click: nothing changes
    sendCommand("widths", { shell: Math.round(drawn / zoom) }).then((answer) => {  // kept for every page
      if (!answer.ok) { say(refused("widths", answer.error)); redraw(); }  // refused: said
    });
  };
  for (const kind of ["pointerup", "pointercancel", "lostpointercapture"]) el.addEventListener(kind, end);  // each end
}
