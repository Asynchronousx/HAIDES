'use strict';
/**
 * The question of a closing window, judged: one start of the shell for each mode of `asks.js` (what each does stands
 * there), over the fake app with Claude Code's rows and two other coding CLIs, one kept by its server, one by nothing.
 * `run.js` runs it with the rest, or alone (`E2E_RUNS=asks`), and prints what comes back.
 */
const SCENES = ['whole', 'tests.fakes.clis.both', 'parent'];                 // each kind of session; the shell's line
const TITLE = 'Close HAIDES? 1 session stops';                               // of two that work: the other goes on
const NAME = 'sort the garden photos';                                       // the one that nothing keeps
const KEEP = 'keep it open';                                                 // the button that ↵ presses
const box = (words) => [TITLE, `${NAME} ${words}`, KEEP];                    // the whole of it, read
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);              // two plain values
const PAGE_MS = 1000;                                                        // what a page has to answer
const SOON_MS = 700;                                                         // a close that waits for nothing, on a busy PC

/** Each mode's checks, over what it reported and what it said as it ended (`said`: word → milliseconds). */
const CHECKS = {
  asks: ({ report: r, said }) => [
    ...[['unsent', 'has unsent text'], ['working', 'working'], ['waits', 'needs you'], ['silent', 'open']].map(([name, words]) =>
      [`${words}: the box names the one session that ends, and its key keeps the window, the keys back in the terminal`,
        same(r[name], [true, box(words), true, true]), JSON.stringify(r[name])]),
    ['«Close», pressed, closes the window', 'closed' in said && same(r.box, box('open')), JSON.stringify([said, r.box])],
    ['Claude Code\'s sessions and one that a server keeps work meanwhile, and are not named', r.works.length >= 2
      && r.works.some((key) => key.startsWith('keeper/')) && r.works.some((key) => !key.includes('/')), JSON.stringify(r.works)],
  ],
  'asks-twice': ({ report: r, said }) => [
    ['a double click is one press: the box is there, and stays', r.stays === true && same(r.box, box('working')), JSON.stringify(r)],
    ['a second press while it is shown closes', 'closed' in said && 'again' in said, JSON.stringify(said)],
  ],
  'asks-hangs': ({ said }) => [
    ['a page that hangs is given its second, and no more', said.closed >= PAGE_MS - 50 && said.closed < PAGE_MS + 3000, JSON.stringify(said)],
  ],
  'asks-gone': ({ report: r, said }) => [
    ['the backend killed under the question: the window closes, with no message', same(r.box, box('working')) && 'closed' in said,
      JSON.stringify([r.box, said])],
  ],
  'asks-signal': ({ said }) => [
    ['the terminate signal with work running: no box', 'signal' in said && !('box' in said), JSON.stringify(said)],
  ],
  'asks-none': ({ said }) => [
    ['nothing to lose: it closes at once', said.closed < SOON_MS, JSON.stringify(said)],
  ],
};

/** @param {string} out Electron's standard output @returns {Object<string, number>} what was said as it ended */
function saidOf(out) {
  return Object.fromEntries(out.split('\n').filter((line) => line.startsWith('E2E-ASKS '))
    .map((line) => line.split(' ').slice(1)).map(([word, ms]) => [word, Number(ms)]));
}

/**
 * @param {object} t `run.js`'s tools: `PY`, `SCREEN`, `alive`, `reportOf`, `runElectron`, `runEnv`
 * @returns {Promise<{checks: Array, notes: string[], root: string}[]>} each mode's checks and what to print
 */
async function asksRuns(t) {
  const runs = [];                                                           // one after the other
  for (const mode of Object.keys(CHECKS)) {
    const { root, env } = t.runEnv();                                        // the run's own folders
    env.E2E_MODE = mode;
    env.ADE_SHELL_BACKEND = JSON.stringify([t.PY, '-m', 'tests.fakes.app', ...SCENES.flatMap((scene) => ['--scene', scene])]);
    const { code, out, err, pids } = await t.runElectron(env, [t.SCREEN]);   // with no display, of a size to press in
    await new Promise((done) => setTimeout(done, 1000));                     // reaped
    const checks = [...CHECKS[mode]({ report: t.reportOf(out), said: saidOf(out) }),
      ['ended in order: code 0, nothing of it left', code === 0 && !t.alive(pids).length, `${code}, ${t.alive(pids).length}`]];
    const failed = checks.some(([, ok]) => !ok);
    runs.push({ root, checks: checks.map(([name, ...rest]) => [`${mode}: ${name}`, ...rest]),
      notes: [`${mode}: ${JSON.stringify(saidOf(out))}`, ...(failed ? [err.slice(-1500)] : [])] });
  }
  return runs;
}

module.exports = { asksRuns };                                               // for run.js
