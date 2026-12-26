// The file pane's copy (the control in `js/filepane`'s head, `copy`): one press puts the open file's whole
// text in the clipboard. The text is the `file` answer's lines (`model/state.FileTextState`) joined with `\n`, the
// file as the pane shows it: the lines' split leaves a final newline out (a file ending in one copies without it), a
// `\r` stays in its line and a tab as it is. A changed or untracked file shown as its diff copies its text on disk,
// never the diff. A whole copy says nothing on the message line (the control answers on itself: `js/filepane` shows
// its check when the press resolves true) and clears a line an earlier refusal left. The backend reads up to its cap
// (`model/settings.FILE_MAX_BYTES`, 1 MB): a longer file is copied up to there and the line says so. A file that is
// not text (the answer's `note`), an empty one and a refused `file` (a deleted file) write nothing and say why on the
// message line, as the page says a refusal; so does a clipboard that refuses. One press at a time: a press while the
// last one waits for its answer does nothing. The write is made after the answer: it held in the desktop window and
// in the browser, also 1.6 s after the press (the read of 1 MB).
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./clipboard.js";                              // the write, its refusal said
import { refused, say } from "./keymenu.js";                         // a refusal, said with its name once

const CUT = "first 1 MB copied: the file is longer";                 // the line once the backend's cap cut it
const EMPTY = "copy: the file is empty";                             // nothing to copy: nothing written
let waiting = false;                                                 // a press waits for its answer

/**
 * The text of a `file` answer's result as the pane shows it: its lines joined with `\n`, no newline after the last.
 * @param {{lines: Array<Array<Array<string>>>}} result `model/state.FileTextState`: `[class, text]` pairs a line
 * @returns {string} the text
 */
export function textOf(result) {
  return result.lines.map((pieces) => pieces.map((piece) => piece[1]).join("")).join("\n");  // pieces, then lines
}

/**
 * Copy the file `path` of the row `session` to the clipboard: `file` asked, then its text written, or why not said.
 * Read at the press by the caller; a press while another waits does nothing.
 * @param {string} session the selected row's key
 * @param {string} path the open file, as the head shows it
 * @returns {Promise<boolean>} true once the text is in the clipboard; false when nothing was written (said, or a
 *   press while another waits)
 */
export async function copyFile(session, path) {
  if (waiting) return false;                                         // the last press still waits: nothing
  waiting = true;                                                    // this one waits now
  const answer = await sendCommand("file", { session, path });       // its text on disk, `FileTextState`
  waiting = false;                                                   // answered: a press counts again
  if (!answer.ok) { say(refused("copy", answer.error, "file")); return false; }  // refused (deleted, gone): said
  const result = answer.result;                                      // the text's facts
  if (result.note) { say(refused("copy", result.note)); return false; }  // not text, a folder: named, nothing written
  if (!result.lines.length) { say(EMPTY); return false; }            // no line: nothing written
  const ok = await write(textOf(result));                            // written, or its refusal said
  if (ok) say(result.cut ? CUT : "");                                // the cut said; a whole copy: silence
  return ok;                                                         // the control answers on itself
}
