// Copy on select and paste on a right press, for one terminal widget (the person's remark: «highlight + left click
// copy, then right click paste», as the terminal Claude Code runs in does it). A selection the pointer finished is
// written to the clipboard at the button's release, never at each change while dragging; a plain click selects
// nothing and writes nothing. A right press on the widget reads the clipboard and hands its text to the paste path the
// widget already uses for Ctrl+V, so that a paste here is bracketed, cleaned and chunked exactly as that one is: the
// page adds no byte of its own. While the program in the widget asked for mouse reports (vim, htop, tmux), a plain
// right press is the program's: xterm reports it and nothing is pasted; with Shift held it pastes, and xterm then
// reports nothing (Shift is also how a selection is made there). The browser's own menu never opens over the widget.
// A paste by a key brings the page an event with the text in it, which the widget takes. A file copied in a file
// manager brings an event with no type at all, while the clipboard read as text holds its path: such a paste asks for
// it, as a right press does, and the message line says when there is none. One that carries anything is left alone.
// A clipboard that refuses or fails is said once on the message line, never dropped in silence. The Files rows' menu
// (`js/files_menu`) writes a path through `copy`, from inside the click or the key that chose it; the file pane's copy
// (`js/file_copy`) through `write`, which says nothing on success and tells its caller whether the text went in.
import { done as worked, say } from "./keymenu.js";                  // the page's message line

/**
 * Give one widget copy on select and paste on a right press, once, after it was opened in its box.
 * @param {object} term the xterm widget (`term.element` is its root, where xterm listens)
 * @param {function(string): void} pasteInto the widget's own Ctrl+V path, handed the clipboard's text
 */
export function wire(term, pasteInto) {
  const drag = { armed: false };                                     // a left press began on this widget
  term.element.addEventListener("mousedown", (ev) => {               // a press on the widget
    if (ev.button === 0) drag.armed = true;                          // a selection may follow
    if (ev.button === 2) rightPress(term, pasteInto, ev);            // a paste, unless the program's
  }, true);                                                          // capture: before xterm's listeners stop it
  window.addEventListener("mouseup", (ev) => {                       // the release, wherever the drag ended
    if (ev.button !== 0 || !drag.armed) return;                      // not the end of a press on this widget
    drag.armed = false;                                              // once per press
    setTimeout(() => copySelection(term), 0);                        // after xterm closed its selection
  }, true);                                                          // capture: no listener can stop it first
  term.element.addEventListener("paste", (ev) => {                   // a paste by a key
    if (!ev.clipboardData || ev.clipboardData.types.length) return;  // it carries something: the widget's
    ev.preventDefault();                                             // nothing in it for the browser
    ev.stopImmediatePropagation();                                   // nor for the widget: it would send an empty one
    pasteRead(pasteInto);                                            // what the clipboard holds as text
  }, true);                                                          // capture: before the widget's own paste
  // the right press pastes: no menu over the widget, even where xterm puts its text area under the pointer first
  // (Firefox), which `js/context_menu` would take for an editable field
  term.element.addEventListener("contextmenu", (ev) => ev.preventDefault());  // kept from the browser
}

/**
 * A right press on the widget: the clipboard pasted through `pasteInto`, unless the program asked for the mouse and
 * Shift is not held (the press is then its report).
 * @param {object} term the widget
 * @param {function(string): void} pasteInto the widget's own paste path
 * @param {MouseEvent} ev the press
 */
function rightPress(term, pasteInto, ev) {
  if (term.modes.mouseTrackingMode !== "none" && !ev.shiftKey) return;  // the program's press: its report alone
  read(pasteInto, () => {});                                         // an empty clipboard: nothing to paste
}

/**
 * A paste that brought no text: the clipboard's own, or one line that says there is none.
 * @param {function(string): void} pasteInto the widget's own paste path
 */
export function pasteRead(pasteInto) {
  read(pasteInto, () => say("paste: the clipboard holds no text"));  // never silent
}

/**
 * The clipboard read as text and pasted; a refusal said.
 * @param {function(string): void} pasteInto the widget's own paste path
 * @param {function(): void} none what an empty one does
 */
function read(pasteInto, none) {
  Promise.resolve().then(() => navigator.clipboard.readText())       // no clipboard at all fails here too
    .then((text) => (text ? pasteInto(text) : none()),               // pasted, or nothing there
      (error) => say(`paste: the clipboard could not be read (${reason(error)})`));  // said, never silent
}

/**
 * The widget's selection written to the clipboard, when the press that ended made one.
 * @param {object} term the widget
 */
function copySelection(term) {
  const text = term.hasSelection() ? term.getSelection() : "";       // the selected cells as text, or nothing
  if (!text) return;                                                 // a plain click: nothing selected
  Promise.resolve().then(() => navigator.clipboard.writeText(text))  // no clipboard at all fails here too
    .catch((error) => say(`copy: the clipboard could not be written (${reason(error)})`));  // said, never silent
}

/**
 * Write `text` to the clipboard now (called from inside a person's click or key); `done` said once on the message line
 * when it was written, a refused or failed write said as this module says its own.
 * @param {string} text what is copied
 * @param {string} done what the message line says once it is in the clipboard
 */
export function copy(text, done) {
  write(text).then((ok) => { if (ok) worked(done); });                // its words once written; a refusal said
}

/**
 * Write `text` to the clipboard now (called from inside a person's click or key), saying nothing when it was written;
 * a refused or failed write said as this module says its own.
 * @param {string} text what is copied
 * @returns {Promise<boolean>} true once it is in the clipboard, false when it was refused (and said)
 */
export function write(text) {
  let written;                                                       // the clipboard's promise
  try {
    written = navigator.clipboard.writeText(text);                   // inside the handler: the person's gesture
  } catch (error) {                                                  // no clipboard at all
    written = Promise.reject(error);                                 // said as a refusal
  }
  return written.then(() => true, (error) => {                       // written; or refused
    say(`copy: the clipboard could not be written (${reason(error)})`);  // said, never silent
    return false;                                                    // nothing went in
  });
}

/**
 * The words of a failure, as the browser gave them.
 * @param {*} error what the clipboard's promise was rejected with
 * @returns {string} its message, or its text
 */
function reason(error) {
  return (error && error.message) || String(error);                  // e.g. «Read permission denied.»
}
