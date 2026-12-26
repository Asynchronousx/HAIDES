'use strict';
/**
 * The question of a closing window in the real one, as `entry.js` runs it (its modes `asks…`; `asks_run.js` starts each
 * and judges what it reports): the fake app holds Claude Code's rows and two other coding CLIs, whose program runs in
 * real terminals (`tests/fakes/clis/both.py`): one whose sessions a server keeps, one whose sessions end with the app.
 * Keys and presses are the window's own input; a closing is `win.close()`, which is what the desktop's control does.
 *  - `asks`: a text not sent, work, a wait for the person, a program that says nothing: the box each time, the window
 *    kept by Esc and by ↵; then «Close», pressed.
 *  - `asks-twice`: two presses at once, then a second one: the first pair is one press.
 *  - `asks-hangs`: the page's script never ends. `asks-gone`: the backend is killed under the question.
 *  - `asks-signal`: the app gets the terminate signal. `asks-none`: nothing would be lost.
 * What a closing brings is written as it happens, each on a line of its own (`E2E-ASKS <word> <ms>`), for the app ends.
 */
const fs = require('node:fs');                                               // the backend's pid, from /proc
const { BrowserWindow } = require('electron');                               // Electron's own part

const ALONE = 'madeup/0000000a';                                             // it ends with the app
const KEPT = 'keeper/0000000b';                                              // its server keeps it
const BOX = `(() => { const b = document.querySelector('.closing'); if (!b || b.hidden) return null;
  return [b.querySelector('.closing-title').textContent, ...[...b.querySelectorAll('.closing-row')].map((e) => e.textContent),
    b.querySelector('.act.on').textContent]; })()`;                          // as drawn: the title, the lines, what ↵ presses
const HIDDEN = "(b => Boolean(b) && b.hidden)(document.querySelector('.closing'))";  // built, not shown
const CLOSE = `(r => [r.left + r.width / 2, r.top + r.height / 2].map(Math.round))(
  document.querySelector('.closing .act:last-child').getBoundingClientRect())`;  // the middle of «Close»
const OPEN = `fetch('command', { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ name: 'select', args: { session: 'KEY', now: true, open: true } }) }).then((r) => r.json())`;
const ROW = "window.__ade.state().rows.find((r) => r.key === 'KEY') || {}";  // a session's row, as pushed
const WORKS = "JSON.stringify(window.__ade.state().rows.filter((r) => r.state === 'working').map((r) => r.key))";
const TERM = "Boolean(document.activeElement && document.activeElement.closest('#term'))";  // the keys are in the terminal
const LOST = 'JSON.stringify((window.__ade.state().closing || []).map((one) => one.words))';  // as pushed now
const say = (word, from) => process.stdout.write(`E2E-ASKS ${word} ${Date.now() - from}\n`);  // at once: the app may end

/** @param {object} e `entry.js`'s parts: `report`, `tell` (it is written now), `until`, `wait`, `stateOf`, `mode`; the
 *  steps of that mode */
async function seen(e) {
  e.win = await e.until(async () => BrowserWindow.getAllWindows()[0]);       // made at ready
  e.js = (code) => e.win.webContents.executeJavaScript(code);                // on its page
  e.report.ready = Boolean(await e.until(async () => (await e.stateOf(e.win)) === 'ready'));  // the page's own state
  if (e.mode === 'asks-none') { e.tell(); return closes(e); }                // as it is
  await opened(e, KEPT); await types(e, 'work 600');                         // it goes on: never in the box
  await opened(e, ALONE);
  if (e.mode === 'asks') await words(e); else await types(e, 'work 600');
  await told(e, e.mode === 'asks' ? 'open' : 'working');                     // the window knows of it
  await STEPS[e.mode](e);
}

/** The terminal of a session of the run before, opened as a press on its card does; its program is there, and the keys
 *  are in it. */
async function opened(e, key) {
  await e.js(OPEN.replace('KEY', key));
  await e.until(() => e.js(`(${ROW}).state === 'idle' && window.__ade.state().terminal.alive`.replace('KEY', key)));
  await e.until(() => e.js(`(document.querySelector('#term textarea').focus(), ${TERM})`));  // what is typed goes there
  await e.wait(800);                                                         // its program has asked its questions
}

/** Text typed into what has the keys, a key at a time, and ↵ behind it unless `sent` is false. */
async function types(e, text, sent = true) {
  for (const sign of [...text, ...(sent ? ['Enter'] : [])]) { press(e, sign); await e.wait(15); }  // as a person does
}

/** One key of the keyboard, down and up; one that is a character gives it in between. */
function press(e, keyCode) {
  const kinds = keyCode.length === 1 || keyCode === 'Enter' ? ['keyDown', 'char', 'keyUp'] : ['keyDown', 'keyUp'];
  for (const type of kinds) e.win.webContents.sendInputEvent({ type, keyCode });
}

/** The backend has said that closing would end one thing, by this word. */
const told = (e, words) => e.until(async () => (await e.js(LOST)) === JSON.stringify([words]));

/** The window closed with this at stake: the box, then the key that keeps it open; both told to the runner. */
async function asked(e, name, words, keep) {
  const there = await told(e, words);
  e.win.close();
  const box = await e.until(() => e.js(BOX));                                // drawn
  press(e, keep);
  const gone = await e.until(() => e.js(HIDDEN));
  e.report[name] = [Boolean(there), box, Boolean(gone) && !e.win.isDestroyed(), await e.until(() => e.js(TERM))];
}

/** Each thing that closing would end, in the one terminal that nothing keeps. */
async function words(e) {
  await types(e, 'work', false); await asked(e, 'unsent', 'has unsent text', 'Escape');
  await types(e, ' 600'); await asked(e, 'working', 'working', 'Enter');
  press(e, 'Escape'); await e.wait(400);                                     // its turn cut short
  await types(e, 'permission'); await asked(e, 'waits', 'needs you', 'Escape');
  press(e, 'Escape'); await e.wait(400);
  await types(e, 'silent'); await asked(e, 'silent', 'open', 'Enter');
}

/** The person closes: when the window has gone. @param {number} [from] when they did */
function closes(e, from = Date.now()) {
  e.win.once('closed', () => say('closed', from));                           // before the app ends
  e.win.close();
}

/** The question stands: the window closed, the box there. */
async function stands(e) {
  e.report.works = JSON.parse(await e.js(WORKS));                            // whatever else is under way
  closes(e);
  e.report.box = await e.until(() => e.js(BOX));
  e.tell();
}

const STEPS = {
  asks: async (e) => {
    await stands(e);
    const [x, y] = await e.js(CLOSE);                                        // where a person presses
    for (const type of ['mouseMove', 'mouseDown', 'mouseUp']) {
      e.win.webContents.sendInputEvent({ type, x, y, button: 'left', clickCount: 1 });
    }
  },
  'asks-twice': async (e) => {
    closes(e); e.win.close();                                                // a double click
    e.report.box = await e.until(() => e.js(BOX));
    e.win.close(); await e.wait(700);                                        // still the same press
    e.report.stays = !e.win.isDestroyed(); e.tell();
    say('again', Date.now()); e.win.close();
  },
  'asks-hangs': async (e) => {
    e.js('setTimeout(() => { for (;;) { /* never ends */ } }, 0); true').catch(() => {});
    await e.wait(500);                                                       // it does nothing else now
    e.tell(); closes(e);
  },
  'asks-gone': async (e) => {
    await stands(e);
    const own = fs.readFileSync(`/proc/${process.pid}/task/${process.pid}/children`, 'utf8').split(' ').filter(Boolean);
    const backend = own.find((pid) => fs.readFileSync(`/proc/${pid}/cmdline`, 'utf8').includes('tests.fakes.app'));
    process.kill(Number(backend), 'SIGKILL');                                // it says nothing more
  },
  'asks-signal': async (e) => {
    const from = Date.now();                                                 // a shutdown, a logout, a kill
    e.tell(); say('signal', from);
    process.kill(process.pid, 'SIGTERM');
    for (;;) { if (await e.js(BOX).catch(() => null)) say('box', from); await e.wait(20); }  // until the app ends
  },
};

module.exports = { seen };                                                   // for entry.js
