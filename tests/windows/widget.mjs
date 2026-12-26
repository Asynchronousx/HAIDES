// The app's terminal widget in Node, without its page, for `real_sizes.py`: a terminal's program draws into it and it is
// asked for its rows. One JSON line each way over its standard streams. It is told `{write: <base64>}` (what the program
// drew), `{size: [cols, rows]}`, `{tail: [[cols, rows], <base64>, …]}` (a shell shown again, written as the page writes it:
// what the widget answers to that reaches no program) and `{look: <a name>}`; it says `{answer: <text>}` for what a widget
// answers a program by itself, and `{look, rows, at}`: the rows that are in sight, as text, and where its cursor is.
//
//     node tests/windows/widget.mjs '{"cols": 100, "rows": 12, "scrollback": 200, "on": "windows"}'
//
// `on` is the system whose options the page gives it (`js/term_console`); any other word is an option of xterm's.
import { createInterface } from "node:readline";
import { consoleOptions } from "../../ade/web/js/term_console.js";
import { replay } from "../../ade/web/js/term_replay.js";
import { Terminal } from "../../ade/web/vendor/xterm.mjs";

const { on, ...more } = JSON.parse(process.argv[2]);                         // the system; its size, an option to try
const term = new Terminal({ allowProposedApi: false, ...consoleOptions(on), ...more });
const say = (what) => process.stdout.write(`${JSON.stringify(what)}\n`);

/** @returns {{rows: string[], at: number[]}} the rows in sight, without the blanks at their end; the cursor's column, row */
function seen() {
  const screen = term.buffer.active, rows = [];
  for (let y = 0; y < term.rows; y++) rows.push(screen.getLine(screen.baseY + y).translateToString(true).trimEnd());
  return { rows, at: [screen.cursorX, screen.cursorY] };
}

let again = false;                                                           // a tail is being written
term.onData((answer) => { if (!again) say({ answer }); });
for await (const line of createInterface({ input: process.stdin })) {
  const { write, size, tail, look } = JSON.parse(line);
  if (write !== undefined) await new Promise((done) => { term.write(Buffer.from(write, "base64"), done); });
  if (size) term.resize(...size);
  if (tail) {
    again = true;
    await replay(term, tail.map((part) => (Array.isArray(part) ? part : Buffer.from(part, "base64"))), () => true);
    again = false;
  }
  if (look !== undefined) say({ look, ...seen() });
}
