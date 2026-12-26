// The widget's own answers to what a program asks its terminal (what it is, where its cursor stands, which colours it
// has), silenced while the pane shows a session whose terminal the backend keeps open: that program was answered there,
// at once and with no page open, and a second answer would reach it as keys that nobody typed. The lines such a session
// keeps above its screen come with it, for a program that draws in the ordinary screen.
// The rest of what the widget sends is a person's: keys, a paste, the mouse, the focus coming and going.
const CSI = [{ final: "c" }, { prefix: ">", final: "c" },            // what are you
  { final: "n" }, { prefix: "?", final: "n" },                       // are you well, and where is the cursor
  { intermediates: "$", final: "p" }, { prefix: "?", intermediates: "$", final: "p" }];  // is this mode on
const COLOURS = [4, 10, 11, 12];                                     // OSC: one of the palette, text, ground, cursor
const now = { silent: false, turn: 0 };                              // who answers; the last `reset` seen

/**
 * Put the silence in place, once: each question is taken before the widget's own handler sees it, or left to it.
 * @param {object} term the xterm `Terminal` of the pane
 */
export function wireReplies(term) {
  for (const id of CSI) term.parser.registerCsiHandler(id, () => now.silent);  // true: nothing more is done with it
  for (const n of COLOURS) term.parser.registerOscHandler(n, (text) => now.silent && text.split(";").includes("?"));  // a
                                                                     // colour that is set, and not asked, is set
  term.parser.registerDcsHandler({ intermediates: "$", final: "q" }, () => now.silent);  // which setting stands
}

/**
 * The pane shows another program, from its `reset` on.
 * @param {object} term the xterm `Terminal` of the pane, cleared
 * @param {{held?: boolean, lines?: number}} frame the `reset` frame
 * @returns {boolean} whether the widget keeps another number of lines now: its grid may be another
 */
export function shows(term, frame) {
  const turn = now.turn += 1, lines = frame.lines || 0;              // this program's turn; its history
  if (frame.held) now.silent = true;                                 // before its first byte
  else term.write("", () => { if (turn === now.turn) now.silent = false; });  // once the last one's bytes are read
  if (term.options.scrollback === lines) return false;               // as before
  term.options.scrollback = lines;                                   // kept, or let go
  return true;                                                       // the bar beside them takes its width
}
