'use strict';
/**
 * Sessions of every state taken out of the list by a person's own hand, driven inside Electron for `apart.js`
 * (`E2E_MODE=apart-drag`) with the browser's own input events: one that runs, one that its CLI lists with no process,
 * one in the app's record alone, one of another CLI whose terminal is not open. Each goes out by a drag past the list
 * and by its row's menu, and its window has its terminal. Then two that slept, out at once, and one of them closed by
 * its person: in the history, and started again from there. `apart_run.js` judges what each saw.
 */
const ROWS = `JSON.stringify(window.__ade.state().rows.map((r) => ({ key: r.key, pid: r.pid, talk: r.session_id,
  recorded: r.recorded, attachable: r.attachable })))`;                      // as pushed
const SPOT = (key) => `(async () => {
  const el = document.querySelector('#sessions .row[data-key=${JSON.stringify(key)}]'); if (!el) return null;
  el.scrollIntoView({ block: 'center' }); await new Promise((done) => setTimeout(done, 200));
  const r = el.querySelector('.name').getBoundingClientRect();
  return [Math.round(r.left + 12), Math.round(r.top + 6)]; })()`;            // a point on its name, brought into sight
const ENTRY = `(() => { const el = [...document.querySelectorAll('.popup-menu .popup-line')]
  .find((one) => one.textContent.includes('Open in its own window')); if (!el) return null;
  const r = el.getBoundingClientRect(); return [Math.round(r.left + 12), Math.round(r.top + r.height / 2)]; })()`;
const HAS = '(t => t.kind === "attach" && t.alive && !t.card)(window.__ade.state().terminal)';  // a terminal of its own

/** @returns {Promise<object[]>} the rows, as the main page has them now */
const rows = async (e) => JSON.parse(await e.js(ROWS));

/** One event of the mouse on the main page. */
const hand = (e, type, [x, y], more = {}) => e.main.webContents.sendInputEvent({ type, x, y, button: 'left', ...more });

/** A button pressed and released on a point. */
function press(e, at, button = 'left') {
  hand(e, 'mouseMove', at);
  for (const type of ['mouseDown', 'mouseUp']) hand(e, type, at, { button, clickCount: 1 });
}

/** Whether a window that is not one of `before` came, with its session's terminal in it. */
async function came(e, before) {
  const win = await e.until(async () => e.others(e).find((one) => !before.includes(one)));  // a new one
  if (win && await e.until(() => e.js(HAS, win).catch(() => false))) return true;
  e.report.instead = win ? await e.js('JSON.stringify(window.__ade.state().terminal)', win) : 'no window';  // what is there
  return false;
}

/** The session's row pressed, carried past the list and let go there. */
async function dragged(e, key) {
  const before = e.others(e), at = await e.until(() => e.js(SPOT(key)));
  hand(e, 'mouseMove', at); hand(e, 'mouseDown', at, { clickCount: 1 });
  for (let n = 1; n <= 12; n += 1) {                                         // 600 px, as a hand goes
    hand(e, 'mouseMove', [at[0] + n * 50, at[1] + n * 4], { modifiers: ['leftButtonDown'] }); await e.wait(25);
  }
  hand(e, 'mouseUp', [at[0] + 600, at[1] + 48], { clickCount: 1 });
  return came(e, before);
}

/** The line of its row's menu pressed. */
async function chosen(e, key) {
  const before = e.others(e);
  press(e, await e.until(() => e.js(SPOT(key))), 'right');
  press(e, await e.until(() => e.js(ENTRY)));
  return came(e, before);
}

/** Its window closed by the app: the session is the main window's again. */
async function back(e, key) {
  const many = e.others(e).length;
  await e.js(`${e.SEND}('back', ${JSON.stringify({ session: key })})`);
  await e.until(async () => e.others(e).length < many);
}

/** A window closed by its person: in the history, and started again from there. */
async function closed(e, win, { key, talk }) {
  win.close(); await e.wait(800); if (!win.isDestroyed()) win.close();       // asked when it works, then closed
  e.report.gone = Boolean(await e.until(async () => win.isDestroyed() && !(await rows(e)).some((r) => r.key === key)));
  const kept = JSON.parse(await e.js(`${e.SEND}('history', {}).then((r) => JSON.stringify(r.result))`));
  await e.js(`${e.SEND}('restore', ${JSON.stringify({ session_id: talk })})`);
  const runs = await e.until(async () => (await rows(e)).some((r) => r.talk === talk && r.pid));  // listed, running
  e.report.again = [kept.some((one) => one.session_id === talk), Boolean(runs)];
}

/** @param {object} e `apart.js`'s parts, with `others`, `SEND` */
async function drag(e) {
  const keeper = (r) => r.key.startsWith('keeper/');                         // the scene `both`'s, whose terminal is shut
  await e.until(async () => (await rows(e)).some(keeper) && (await rows(e)).some((r) => r.recorded));  // all were read
  for (const type of ['keyDown', 'keyUp']) {
    e.main.webContents.sendInputEvent({ type, keyCode: 'q', modifiers: ['control'] });
  }
  await e.until(() => e.js("!document.getElementById('bar').hidden"));       // the list, unfolded
  const all = await rows(e), quiet = all.filter((r) => r.key.startsWith('000000e'));  // the scene `asleep`
  const runs = all.find((r) => r.pid && r.attachable && !r.key.includes('/')), other = all.find(keeper);
  const asleep = quiet.filter((r) => !r.recorded), kept = quiet.filter((r) => r.recorded);
  const pids = (them) => them.map((r) => r.pid);
  e.report.states = { runs: Boolean(runs), asleep: pids(asleep), kept: pids(kept), other: other.pid };
  e.report.went = {};
  for (const [name, first, second] of [['runs', runs, runs], ['other', other, other], ['asleep', ...asleep],
    ['kept', ...kept]]) {                                                    // by a drag; by its menu
    const byHand = await dragged(e, first.key);
    await back(e, first.key);
    e.report.went[name] = [byHand, await chosen(e, second.key)];
    if (first === second) await back(e, first.key);                          // the last two stay out
  }
  e.report.both = await Promise.all(e.others(e).map((win) => e.js(HAS, win)));  // two that slept, at once
  await closed(e, e.others(e)[1], kept[1]);                                  // the last made
}

module.exports = { drag };                                                   // for apart.js
