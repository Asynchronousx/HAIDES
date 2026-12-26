'use strict';
/**
 * The windows of single sessions, judged: one start of the shell for each mode of `apart.js` (what each does stands
 * there), over the fake app. `run.js` runs it with the rest, or alone (`E2E_RUNS=apart`), and prints what comes back.
 */
const { LEAST } = require('../../apart');                                    // the smallest an own window is
const SCENES = ['whole', 'stops', 'parent'];                                  // the rows; a stop that works; the link
/** The scenes of a mode that has others: sessions of every state. */
const MORE = { 'apart-drag': ['whole', 'tests.fakes.clis.both', 'stops', 'asleep', 'parent'] };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);              // two plain values

/** Each mode's checks, over what it reported. */
const CHECKS = {
  'apart-two': (r) => [
    ['two sessions out at two sizes, the second no smaller than the least', same((r.facts || []).map((f) => f.size),
      [[900, 500], [LEAST.width, LEAST.height]]), JSON.stringify(r.facts)],
    ['each window has its session\'s name', 
      same((r.facts || []).map((f) => f.title), r.names), JSON.stringify([r.names, r.facts])],
    ['each is guarded as the main window is, and its page makes no window', (r.facts || []).length === 2
      && r.facts.every((f) => f.safe && f.opened === null && f.typed === 'function' && !f.list),
      JSON.stringify(r.facts)],
    ['both are out, and one sent out again gets no second window', r.out === true && r.windows === 2,
      JSON.stringify(r)],
    ['one closed by its person while its session works: asked first, in Hide\'s words, then hidden, and the other '
      + 'windows stay', r.asked === 'again: stops it, hides it' && r.hidden === true && r.stays === true, JSON.stringify(r)],
    ['it is in the history, once, and starts again from there in the main window', (r.found || []).length === 1
      && r.back === true, JSON.stringify(r)],
    ['it goes out again', r.again === true, JSON.stringify(r)],
  ],
  'apart-files': (r) => [
    ['a file that fails in an own window: that page loads again, and is ready', same(r.own, [true, 2]),
      JSON.stringify(r)],
    ['a file that fails in the main window, an own one there: the main page loads again, the own window stays',
      same(r.main, [true, 2]) && r.kept === true, JSON.stringify(r)],
    ['files that fail at every load of an own window: it goes, its session is back, the main window stays',
      r.gone === true && r.home === true && r.stays === true, JSON.stringify(r)],
  ],
  'apart-drag': (r) => [
    ['four states in the list: one runs, two are listed asleep, two are in the record alone, one of another CLI sleeps',
      same(r.states, { runs: true, asleep: [null, null], kept: [null, null], other: null }), JSON.stringify(r.states)],
    ...['runs', 'asleep', 'kept', 'other'].map((name) => [`one that is «${name}» goes out by a drag, and by its `
      + 'row\'s menu, and its window has its terminal', same((r.went || {})[name], [true, true]),
      JSON.stringify([r.went, r.instead])]),
    ['two that slept are out at once, each with its terminal', same(r.both, [true, true]), JSON.stringify(r.both)],
    ['one closed by its person is in the history and starts again from there', 
      r.gone === true && same(r.again, [true, true]), JSON.stringify([r.gone, r.again])],
  ],
};

/**
 * @param {object} t `run.js`'s tools: `SCREEN`, `alive`, `reportOf`, `runElectron`, `runEnv`
 * @returns {Promise<{checks: Array, notes: string[], root: string}[]>} each mode's checks and what to print
 */
async function apartRuns(t) {
  const runs = [];                                                           // one after the other
  for (const mode of Object.keys(CHECKS)) {
    const { root, env } = t.runEnv();                                        // the run's own folders
    env.E2E_MODE = mode;
    const scenes = (MORE[mode] || SCENES).flatMap((scene) => ['--scene', scene]);
    env.ADE_SHELL_BACKEND = JSON.stringify([t.PY, '-m', 'tests.fakes.app', ...scenes]);
    const { code, out, err, pids } = await t.runElectron(env, [t.SCREEN]);   // a screen each fits on
    await new Promise((done) => setTimeout(done, 1000));                     // reaped
    const report = t.reportOf(out);
    const checks = [...CHECKS[mode](report),
      ['closed with its windows out, it ended in order: every step ran, code 0, nothing of it left',
        report.done === true && code === 0 && !t.alive(pids).length,
        `${code}, ${t.alive(pids).length}, ${report.error}`]];
    const failed = checks.some(([, ok]) => !ok);
    runs.push({ root, checks: checks.map(([name, ...rest]) => [`${mode}: ${name}`, ...rest]),
      notes: failed ? [`${mode}: ${err.slice(-1500)}`] : [] });
  }
  return runs;
}

module.exports = { apartRuns };                                              // for run.js
