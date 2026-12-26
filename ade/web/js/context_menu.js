// The browser's own menu at a right press (the person's remark: «i can right click in the app via chrome and see the
// web page right click menu»). The desktop window builds no menu of its own; in a browser this module keeps the
// browser's menu from opening anywhere in the page but over an editable field, where its cut, copy and paste are the
// field's. Over the terminal and the shell a right press pastes (`js/clipboard`); in the diff and the file pane a
// selection is copied with Ctrl+C.
//
// The middle button is Linux' own paste: at its release the browser writes the marked text where the keys are, wherever
// the pointer is. The keys stay in the session while a person presses an icon or a heading, so such a press wrote the
// text into the session, and its first line was sent. It pastes only where what is pointed at takes text: a field, a
// terminal.
const EDITABLE = "input, textarea, [contenteditable]:not([contenteditable='false'])";  // where the menu stays
const TERMINAL = ".xterm";                                           // a terminal widget, any part of it

/**
 * Keep the browser's menu from the page, and its paste from where nobody pointed, once.
 */
export function mount() {
  document.addEventListener("contextmenu", (ev) => {                 // a right press, or the menu key
    if (!editable(ev.target)) ev.preventDefault();                   // anywhere but a field: no menu
  });
  window.addEventListener("mouseup", (ev) => {                       // the browser pastes after the release
    if (ev.button === 1 && !takesText(ev.target)) ev.preventDefault();  // the middle one, beside a text: no paste
  }, true);                                                          // capture: no listener can stop it first
}

/**
 * True when a middle press on it is a paste the person aimed.
 * @param {EventTarget} target what was pointed at
 * @returns {boolean} a field or a terminal, or a part of one
 */
function takesText(target) {
  return editable(target) || (target instanceof Element && Boolean(target.closest(TERMINAL)));
}

/**
 * True over an editable field.
 * @param {EventTarget} target what was pressed
 * @returns {boolean} an input, a text area or an editable element, or inside one
 */
function editable(target) {
  return target instanceof Element && Boolean(target.closest(EDITABLE));  // the field, or a part of it
}
