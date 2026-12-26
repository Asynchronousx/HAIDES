// A command the page shows for the person to run in a terminal: the one of a first-run card (`js/card`,
// `terminal.card.command`), and the same words in the list's problem line (`js/sessions`). Two rules.
// No word of it breaks: a browser may end a line after a hyphen or a slash, and `curl -` with `fsSL` under it reads as
// another command. Each word stands in a box of its own (`.word`, style.css) that goes whole to the next line, and
// breaks inside only when it is wider than the line itself. The spaces stay text, so what a person selects is the
// command to the letter.
// It is copied whole: in the card the command has a line of its own, in the text colour as a key is, with a copy at its
// right (`copy`), always drawn. A press puts the command in the clipboard (`js/clipboard`) and shows `check`
// for 1.5 s once it is there (in the accent, accent.css), as the file pane's copy does; a refused write is said on the
// message line. The page runs none of it and sends nothing.
import { write } from "./clipboard.js";                              // the clipboard's one module
import { control, icon, span } from "./look.js";                     // the small builders

const COPY = "Copy the command";                                     // the copy's hint and name
const CHECKED_MS = 1500;                                             // how long the copy's check stands
const parts = { line: null, words: null, copy: null };               // the card's line, built once
let checkTimer = null;                                               // what puts `copy` back

/**
 * Write `text` in `el`, each word in a box that is never broken while it fits; nothing when the text is the same, so
 * that a selection in it stays.
 * @param {HTMLElement} el where the text goes
 * @param {string} text the text, as the backend wrote it
 */
export function fill(el, text) {
  if (el.textContent === text) return;                               // drawn already
  const pieces = text.split(/(\s+)/).filter(Boolean);                // the words, and what stands between them
  el.replaceChildren(...pieces.map((piece) => piece.trim() ? span("word", piece) : piece));  // never HTML
}

/**
 * Build the card's line, hidden until there is a command.
 * @returns {HTMLElement} the line, placed by the caller
 */
export function mount() {
  parts.line = document.createElement("div");                        // the command, its copy
  parts.line.className = "pane-card-command";                        // on the card's middle (centre.css)
  parts.words = span("command-words");                               // its words
  parts.copy = control(icon("copy"), COPY, pressed);                 // the whole command to the clipboard
  parts.copy.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  parts.line.append(parts.words, parts.copy);                        // left to right
  parts.line.hidden = true;                                          // nothing to run yet
  return parts.line;                                                 // placed by the card
}

/**
 * Draw the card's command, or none.
 * @param {string} command `terminal.card.command`, or ""
 */
export function draw(command) {
  if (parts.words.textContent !== command) face(false);              // another one: its copy was not pressed
  parts.line.hidden = !command;                                      // a line only for a command
  fill(parts.words, command);                                        // each word whole
}

/**
 * The copy pressed: any check cleared at once, and shown again once the command is in the clipboard.
 * @param {MouseEvent} event the click
 */
function pressed(event) {
  event.stopPropagation();                                           // not the card's own click (an open)
  face(false);                                                       // a press clears the check and its time
  write(parts.words.textContent).then((ok) => { if (ok) face(true); });  // written: the check
}

/**
 * The copy's icon: the check, its one timer started again, which puts `copy` back after `CHECKED_MS`; or `copy` now.
 * @param {boolean} check the check shown
 */
function face(check) {
  clearTimeout(checkTimer);                                          // one timer at most
  checkTimer = check ? setTimeout(() => face(false), CHECKED_MS) : null;  // back to `copy` by itself
  const name = check ? "check" : "copy";                             // the icon it shows now
  if (parts.copy.firstChild.dataset.icon !== name) parts.copy.replaceChildren(icon(name));  // only when it changes
}
