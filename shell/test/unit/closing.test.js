'use strict';
// `shell/closing.js`: the question before a person's closing, over a clock moved by the check. Each test's first comment
// line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const closing = require('../../closing');                                    // under test
const { FakeClock } = require('./fakes');                                    // a clock moved by the check

/** A question over fakes: `r.lost` whether something would be lost; `r.asked` how often the page was asked; `r.press()`
 *  a person's closing, whether it goes on now; `r.closed` how often it was closed later. */
function rig(ms = closing.PAGE_MS) {
  const r = { lost: true, asked: 0, closed: 0, clock: new FakeClock() };     // something to lose, nothing asked yet
  r.q = closing.create({ losing: () => r.lost, ask: () => { r.asked += 1; return ms; }, timers: r.clock });
  r.press = () => r.q.may(() => { r.closed += 1; });                         // the close control
  return r;                                                                  // for the check
}

test('nothing to lose: it closes at once, nobody asked, no timer', () => {
  // Catches: a question or a wait at every close.
  const r = rig();
  r.lost = false;
  assert.equal(r.press(), true);
  r.clock.advance(60000);                                                    // whatever was started
  assert.deepEqual([r.asked, r.closed], [0, 0]);
});

test('something to lose: held back, asked once; a page that does not show it in its time closes', () => {
  // Catches: a window that a page which hangs keeps open for ever.
  const r = rig();
  assert.equal(r.press(), false);
  r.clock.advance(closing.PAGE_MS - 1);                                      // still its time
  assert.deepEqual([r.asked, r.closed], [1, 0]);
  r.clock.advance(1);
  assert.equal(r.closed, 1);
  assert.equal(r.press(), true);                                             // the close that follows is not asked again
});

test('shown: it waits as long as the person likes; kept: asked anew the next time; go: closed once', () => {
  // Catches: a question that closes by itself under the person's eyes; one that is asked only the first time.
  const r = rig();
  r.press(); r.q.heard('shown'); r.clock.advance(3600000);                   // an hour
  assert.equal(r.closed, 0);
  r.q.heard('stay'); r.clock.advance(60000);
  assert.deepEqual([r.press(), r.asked, r.closed], [false, 2, 0]);           // a new question
  r.q.heard('shown'); r.q.heard('go'); r.q.heard('go');
  assert.equal(r.closed, 1);
});

test('a second press closes, but not the second half of a double click, nor before the question is there', () => {
  // Catches: work ended by a double click on the close control, with a question nobody could read.
  const r = rig();
  assert.deepEqual([r.press(), r.press()], [false, false]);                  // both before the page showed it
  r.q.heard('shown'); r.clock.advance(closing.READ_MS - 1);
  assert.equal(r.press(), false);
  r.clock.advance(1);
  assert.deepEqual([r.press(), r.press(), r.asked, r.closed], [true, true, 1, 0]);  // it goes on by itself
  r.clock.advance(60000);
  assert.equal(r.closed, 0);                                                 // and is not closed once more
});

test('what goes meanwhile closes; with no question it is nothing; a page that comes is asked', () => {
  // Catches: a window kept open by a question that nobody can answer; one that closes because its page was loaded again.
  const r = rig(closing.MADE_MS);                                            // a window that is being made
  assert.equal(r.q.lost(), false);                                           // nobody has asked
  r.q.loaded(); r.q.heard('go'); r.q.heard('shown'); r.clock.advance(60000);  // answers to nothing
  assert.deepEqual([r.asked, r.closed], [0, 0]);
  r.press(); r.clock.advance(closing.PAGE_MS); r.q.loaded();                 // it took longer than a page may
  assert.deepEqual([r.asked, r.closed], [2, 0]);
  assert.deepEqual([r.q.lost(), r.closed, r.q.lost()], [true, 1, false]);    // once
});
