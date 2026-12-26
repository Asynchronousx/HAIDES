'use strict';
/**
 * The windows of single sessions, driven inside Electron for `entry.js` (`E2E_MODE=apart-…`), on the fake app's rows of
 * Claude Code, sent out as the page sends them:
 * - `apart-two`: two out at two sizes, each its own session's; the one at work closed by its person, who is asked first:
 *   it is in the history, found there by its name, started again in the main window and sent out again; then the main
 *   window closed with the two out;
 * - `apart-files`: a script that fails to load once in an own window, then once in the main one with the own window
 *   there: each loads again; then one that fails at every load in an own window: it goes, its session is back.
 * - `apart-drag`: `apart_drag.js`.
 * What each saw goes in the report; `apart_run.js` judges it.
 */
const { BrowserWindow, session } = require('electron');                      // the windows as they are
const { drag } = require('./apart_drag');                                    // sessions of every state, by hand

const SEND = `((name, args) => fetch('command', { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ name, args }) }).then((r) => r.json()))`;           // a command as the page sends it
const OUT = 'JSON.stringify((window.__ade.state().apart || []).map((one) => one.key))';  // which are out, as pushed
const DRAWN = '(t => t.kind === "attach" && t.alive && !t.card && t.session)(window.__ade.state().terminal)';  // whose
const SEEN = `JSON.stringify({ apart: document.documentElement.dataset.apart, typed: typeof window.adeHost.look,
  list: Boolean(document.getElementById('sessions').getClientRects().length), opened: window.open(location.href) })`;
const MODULE = /^\/[^/]+\/js\/(?!main\.js$|first_paint\.js$|start_(mist|gate|scene)\.js$)/;  // a module of the page

/** @param {object} e `entry.js`'s parts: `report`, `until`, `wait`, `stateOf`, `mode`; the steps of that mode */
async function seen(e) {
  e.main = await e.until(async () => BrowserWindow.getAllWindows()[0]);      // made at ready, alone
  e.js = (code, win = e.main) => win.webContents.executeJavaScript(code);    // on a page
  e.report.ready = Boolean(await e.until(async () => (await e.stateOf(e.main)) === 'ready'));
  e.keys = JSON.parse(await e.js('JSON.stringify(window.__ade.state().rows.map((r) => r.key))'));  // the fake app's
  await STEPS[e.mode](e);
  e.report.done = true;                                                      // every step ran
}

/** @returns {object[]} the windows but the main one, in the order they were made */
const others = (e) => BrowserWindow.getAllWindows().filter((win) => win !== e.main).sort((a, b) => a.id - b.id);

/** Whether these are the sessions that are out, as the main page was told; waited for. */
const areOut = (e, keys) => e.until(async () => (await e.js(OUT)) === JSON.stringify(keys));

/** One session sent out: its window once its page is ready with its terminal, or null. */
async function out(e, key, width, height) {
  const before = others(e);                                                  // those there already
  e.answer = await e.js(`${SEND}('out', ${JSON.stringify({ session: key, open: true, width, height })})`);
  const win = await e.until(async () => others(e).find((one) => !before.includes(one)));  // a new one
  return win && await e.until(async () => (await e.js(DRAWN, win)) === key) ? win : null;  // its own session in it
}

/** What a window is, as plain values. */
async function facts(e, win) {
  const { sandbox, contextIsolation, nodeIntegration } = win.webContents.getLastWebPreferences();  // as its page runs
  const [width, height] = win.getSize();                                     // as made
  return { ...JSON.parse(await e.js(SEEN, win)), size: [width, height], title: win.getTitle(),
    safe: sandbox && contextIsolation && !nodeIntegration };
}

/** Two out, at two sizes; one closed; the app closed (by `entry.js`) with two out. */
async function two(e) {
  const [a, b] = e.keys;
  const names = JSON.parse(await e.js('JSON.stringify(window.__ade.state().rows.map((r) => r.name))'));  // as listed
  const first = await out(e, a, 900, 500), second = await out(e, b, 100, 100);  // the second asks for too little
  e.report.names = [names[0], names[1]];
  e.report.facts = first && second ? [await facts(e, first), await facts(e, second)] : [];
  e.report.out = Boolean(await areOut(e, [a, b]));
  await e.js(`${SEND}('out', ${JSON.stringify({ session: a })})`);           // again: raised, never a second one
  await e.wait(500);
  e.report.windows = others(e).length;                                       // still two
  const listed = () => e.js(`window.__ade.state().rows.some((r) => r.key === ${JSON.stringify(a)})`);  // in the list
  first.close();                                                             // as its person does
  await e.wait(800);                                                         // its page asks; long enough to be read
  e.report.asked = first.isDestroyed() ? null : await e.js("document.querySelector('.own-words').textContent", first);
  first.close();                                                             // a second time
  e.report.hidden = Boolean(await e.until(async () => first.isDestroyed() && !(await listed()))) && Boolean(await areOut(e, [b]));
  e.report.stays = !e.main.isDestroyed() && !second.isDestroyed();           // nothing else closed
  e.report.found = JSON.parse(await e.js(`${SEND}('history', {}).then((r) => JSON.stringify(r.result))`))  // the history
    .filter((one) => one.name === names[0]);
  await e.js(`${SEND}('restore', ${JSON.stringify({ session_id: (e.report.found[0] || {}).session_id })})`);  // its \u21b5
  e.report.back = Boolean(await e.until(listed)) && Boolean(await areOut(e, [b]));  // in the list, in the main window
  e.report.again = Boolean(await out(e, a, 700, 500)) && Boolean(await areOut(e, [b, a]));
}

/** Files that fail: in each window, then at every load of one. */
async function files(e) {
  const cut = { id: 0, left: 0 };                                            // whose files; how many more
  session.defaultSession.webRequest.onBeforeRequest((d, answer) => {         // Electron's one listener of its kind
    const hit = cut.left > 0 && d.webContentsId === cut.id && MODULE.test(new URL(d.url).pathname);
    if (hit) cut.left -= 1;                                                  // one fewer
    answer(hit ? { cancel: true } : {});
  });
  const loads = (win) => { const n = { n: 0 }; win.webContents.on('did-navigate', () => { n.n += 1; }); return n; };
  const again = async (win) => {                                             // reloaded, one file failing
    const n = loads(win);                                                    // from here
    Object.assign(cut, { id: win.webContents.id, left: 1 });
    win.webContents.reload();
    const ready = await e.until(async () => cut.left === 0 && n.n === 2 && (await e.stateOf(win)) === 'ready');
    return [Boolean(ready), n.n];
  };
  const own = await out(e, e.keys[0], 800, 500);
  e.report.own = await again(own);                                           // heard for the own window
  e.report.main = await again(e.main);                                       // and for the main one
  e.report.kept = !own.isDestroyed() && Boolean(await areOut(e, [e.keys[0]]));  // the other window untouched
  Object.assign(cut, { id: own.webContents.id, left: Infinity });            // from now on, every file
  own.webContents.reload();
  e.report.gone = Boolean(await e.until(async () => own.isDestroyed()));     // given up
  e.report.home = Boolean(await areOut(e, []));                              // its session is the main window's
  e.report.stays = !e.main.isDestroyed() && (await e.stateOf(e.main)) === 'ready';
}

const STEPS = { 'apart-two': two, 'apart-files': files,                      // by the runner's word
  'apart-drag': (e) => drag(Object.assign(e, { SEND, others })) };           // with a person's own hand

module.exports = { seen };                                                   // for entry.js
