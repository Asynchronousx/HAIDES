// A shell's tail written into its widget again (`js/shell_widget`), when a page shows a shell that ran before. A program
// names places by the grid it has, so the tail comes in parts, each after the grid it was drawn on
// (`usecases/shell_tail`): written on another one, the cursor of a shell that had been narrower for a while stood rows
// away from its prompt. After the last part the widget takes its own grid again.

/**
 * Write a queue to its end, in its order.
 * @param {object} term the xterm `Terminal`, cleared
 * @param {Array<Uint8Array|number[]>} queue bytes to draw, and grids to take, `[cols, rows]`; it is emptied, and what
 *   its owner adds to it before this ends is written too
 * @param {function(): boolean} asked whether this queue is still the one to write: another shell may be shown by now
 * @returns {Promise<boolean>} true once all of it is drawn; false when it was asked for no more
 */
export async function replay(term, queue, asked) {
  while (queue.length) {                                             // what is added meanwhile, too
    for (const part of queue.splice(0)) {                            // in order
      if (part instanceof Uint8Array) { term.write(part); continue; }  // drawn when the widget comes to it
      await drawn(term);                                             // on the grid it was given
      if (!asked()) return false;                                    // the widget is another shell's
      term.resize(...part);                                          // the next one's
    }
    await drawn(term);                                               // the last part's
    if (!asked()) return false;                                      // the widget is another shell's
  }
  return true;                                                       // nothing left
}

/**
 * Until the widget has drawn all it was given.
 * @param {object} term the xterm `Terminal`
 * @returns {Promise<void>}
 */
function drawn(term) {
  return new Promise((done) => { term.write("", done); });           // its turn comes after everything before
}
