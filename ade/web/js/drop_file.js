// Files dropped on the session's terminal: their paths go into its input, never sent (`js/input_text`, the command
// `dropped`). A page is never told where a dropped file lies; the host window says it (`js/shell_bridge.filePath`).
// Without one that can, nothing is taken and the pointer shows it, as over the rest of the page. Nothing is drawn: the
// pointer's own sign says that a file can be dropped here. No byte of the file is read.
import { sendCommand } from "./api.js";                              // `dropped`
import * as inputText from "./input_text.js";                        // the text typed
import { refused, say } from "./keymenu.js";                         // why nothing was typed
import { filePath, saysPaths } from "./shell_bridge.js";             // where a file lies

/**
 * Listen on the session's terminal, once.
 * @param {HTMLElement} el the terminal's region
 */
export function mount(el) {
  for (const kind of ["dragenter", "dragover"]) el.addEventListener(kind, (ev) => { if (offered(ev)) take(ev); });
  el.addEventListener("drop", (ev) => {
    if (!offered(ev)) return;                                        // the page's own drag, or nobody to ask
    take(ev);                                                        // the window never opens the file
    const paths = [...ev.dataTransfer.files].map(filePath);          // read now: the list is empty after the event
    if (paths.every(Boolean)) inputText.put("dropped", asked(paths));  // the rule, then typed
    else say(refused("not typed", "the desktop gives no path for what was dropped"));  // a picture off a web page
  });
}

/**
 * Ask the backend for the texts, once the program that takes them is ready for a file.
 * @param {string[]} paths where the files lie
 * @returns {Promise<object>} the command's answer
 */
async function asked(paths) {
  await inputText.ready();                                           // a CLI that has just been woken is not
  return sendCommand("dropped", { paths });
}

/**
 * Whether a drag carries files whose place can be asked.
 * @param {DragEvent} ev the drag over the terminal
 * @returns {boolean} files, and a host window that says where they lie
 */
function offered(ev) {
  return ev.dataTransfer !== null && ev.dataTransfer.types.includes("Files") && saysPaths();  // not a text's drag
}

/**
 * The drag taken: the pointer shows that the file can be dropped, and the browser does nothing of its own.
 * @param {DragEvent} ev the drag over the terminal
 */
function take(ev) {
  ev.preventDefault();                                               // else the drop never comes
  ev.dataTransfer.dropEffect = "copy";                               // the file stays where it is
}
