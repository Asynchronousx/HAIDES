// The notice's soft tap, built live with the Web Audio API from `js/pop_recipe`'s numbers: no audio file is played.
// `js/notice` asks for it once for the lines one push drew (`play`), and `js/notify` once for the events one push
// brought to a page hidden or behind: the same tap whatever they say. It waits for the person: until a key or a press in this document
// (`navigator.userActivation.hasBeenActive`) it stays silent and asks nothing of the audio, so the browser never holds
// a context it will not start. An ask within the last accepted pop's length is dropped (recorded `skipped`), never
// queued, so that a notice is one tap and never two. The page holds one `AudioContext`, made at the
// first accepted ask and resumed at each; a pop is scheduled only once the context runs, and a little after it ends the
// pops' outputs are let go and the context suspended (an idle running context keeps the system's audio stream open).
// Nothing here throws. `plays()` gives the last records, `{state}`, to the browser checks.
import { POP } from "./pop_recipe.js";                               // the sound's numbers

const LEAD_S = 0.02;                                                 // a pop starts this long after the context runs
const REST_MS = 250;                                                 // after a pop's length, the context rests
const KEPT = 20;                                                     // records kept for the checks
const records = [];                                                  // `{state}`, oldest first
const outputs = [];                                                  // the output gains scheduled since the last rest
let context = null;                                                  // the page's one AudioContext, once asked
let timer = null;                                                    // the rest's timer
let lastAt = -Infinity;                                              // the page's clock at the last accepted ask, ms
let lastMs = 0;                                                      // that pop's length, ms

/**
 * Build a tap's graph on a context: per tone a sine through its envelope, per knock its seeded noise through its
 * low-pass and its envelope, all through the tap's low-pass chain into the output gain (the levelled gain, `trimDb`
 * under it), into the context's destination.
 * @param {BaseAudioContext} ctx an `AudioContext`, or an `OfflineAudioContext` for a render
 * @param {object} form `POP`, or a changed copy of it
 * @param {number} at where it starts on the context's clock, in seconds
 * @returns {GainNode} the output gain, connected
 */
export function graph(ctx, form, at) {
  const out = ctx.createGain();                                      // the output
  out.gain.value = form.gain * 10 ** (POP.trimDb / 20);              // levelled, then played under that
  out.connect(ctx.destination);                                      // the speakers, or the render
  let input = out;                                                   // where the parts go: the chain's head
  for (const filter of [...form.lowpass].reverse()) input = lowpass(ctx, filter, input);  // in series, built backwards
  for (const part of form.tones) tone(ctx, part, input, at);         // the partials
  for (const part of form.noises) noise(ctx, part, input, at);       // the knocks
  return out;                                                        // let go after the pop
}

/**
 * Play the tap for the lines one push drew; never throws. Silent before the person's first key or press; recorded
 * `none` without Web Audio, `skipped` inside the last accepted pop's length; else recorded with the context's state,
 * then `running` once scheduled, or the state it stayed in (never queued), or `failed`.
 */
export function play() {
  try {
    if (!navigator.userActivation?.hasBeenActive) return;            // no key nor press yet: nothing asked
    if (typeof AudioContext === "undefined") return keep("none");    // a browser without Web Audio
    const now = performance.now();                                   // the page's clock
    if (now - lastAt < lastMs) return keep("skipped");               // inside the last pop: dropped, not queued
    lastAt = now;                                                    // stamped at the ask, before any settling
    lastMs = POP.ms;                                                 // the window it opens
    if (!context) context = new AudioContext();                      // the page's one context
    const entry = keep(context.state);                               // recorded now, its state settled below
    clearTimeout(timer);                                             // no rest while this one settles
    timer = null;                                                    // until it is scheduled
    context.resume().then(() => settle(entry), () => failed(entry));  // the context asked to run
  } catch (error) { /* the page goes on, silent */ }                 // a browser that refuses a call
}

/**
 * Copies of the last records, `{state}`, oldest first: what the browser checks read.
 * @returns {object[]} the records
 */
export function plays() {
  return records.map((entry) => ({ state: entry.state }));           // copies: the page's stay its own
}

/**
 * The resume answered: schedule the pop if the context runs, else record the state it stayed in.
 * @param {object} entry the ask's record
 */
function settle(entry) {
  try {
    entry.state = context.state;                                     // as it is now
    if (context.state !== "running") return;                         // not running: nothing built, nothing queued
    outputs.push(graph(context, POP, context.currentTime + LEAD_S));  // scheduled, just ahead
    rest();                                                          // the rest after it
  } catch (error) { entry.state = "failed"; }                        // a call refused
}

/**
 * The resume refused: recorded, and the rest set as after a pop.
 * @param {object} entry the ask's record
 */
function failed(entry) {
  entry.state = "failed";                                            // said to the checks
  rest();                                                            // the context let rest all the same
}

/**
 * Set the rest's timer: a pop's length and `REST_MS` from now.
 */
function rest() {
  clearTimeout(timer);                                               // one timer at a time
  timer = setTimeout(quiet, POP.ms + REST_MS);                       // after the pop
}

/**
 * The rest: the pops' outputs disconnected, the context suspended.
 */
function quiet() {
  timer = null;                                                      // spent
  try {
    for (const out of outputs.splice(0)) out.disconnect();           // the finished pops let go
    context.suspend().catch(() => {});                               // the system's stream let go
  } catch (error) { /* the next ask resumes it */ }                  // a call refused
}

/**
 * Record one ask, keeping the last `KEPT`.
 * @param {string} state what became of it
 * @returns {object} the record, changed in place when it settles
 */
function keep(state) {
  const entry = { state };                                           // one ask
  records.push(entry);                                               // newest last
  if (records.length > KEPT) records.shift();                        // the oldest goes
  return entry;                                                      // to settle
}

/**
 * A static low-pass filter feeding `next`.
 * @param {BaseAudioContext} ctx the context
 * @param {object} filter `{hz, q}`, its Q in dB
 * @param {AudioNode} next where it feeds
 * @returns {BiquadFilterNode} the filter, the chain's new head
 */
function lowpass(ctx, filter, next) {
  const node = ctx.createBiquadFilter();                             // a biquad
  node.type = "lowpass";                                             // its kind
  node.frequency.value = filter.hz;                                  // its cut-off
  node.Q.value = filter.q;                                           // its Q, in dB for this kind
  node.connect(next);                                                // onwards
  return node;                                                       // the head
}

/**
 * One sine partial through its envelope, from `at` plus its own start, stopped at its length's end.
 * @param {BaseAudioContext} ctx the context
 * @param {object} part one of the tap's `tones`
 * @param {AudioNode} input the chain's head
 * @param {number} at the tap's start, seconds
 */
function tone(ctx, part, input, at) {
  const start = at + part.at / 1000;                                 // its start, seconds
  const length = part.length / 1000;                                 // its length, seconds
  const osc = ctx.createOscillator();                                // a sine from zero
  osc.type = "sine";                                                 // a pure partial
  osc.frequency.value = part.hz;                                     // its pitch
  osc.connect(envelope(ctx, part, input, start, length));            // through its envelope
  osc.start(start);                                                  // on time
  osc.stop(start + length);                                          // and done
}

/**
 * One knock: seeded white noise through its own low-pass and its envelope.
 * @param {BaseAudioContext} ctx the context
 * @param {object} part one of the tap's `noises`
 * @param {AudioNode} input the chain's head
 * @param {number} at the tap's start, seconds
 */
function noise(ctx, part, input, at) {
  const start = at + part.at / 1000;                                 // its start, seconds
  const length = part.length / 1000;                                 // its length, seconds
  const frames = Math.round(length * ctx.sampleRate);                // its samples
  const buffer = ctx.createBuffer(1, frames, ctx.sampleRate);        // mono
  const data = buffer.getChannelData(0);                             // its samples
  const next = mulberry32(part.seed);                                // the same noise at every play
  for (let i = 0; i < frames; i += 1) data[i] = next() * 2 - 1;      // from −1 to 1
  const source = ctx.createBufferSource();                           // the burst
  source.buffer = buffer;                                            // its noise
  source.connect(lowpass(ctx, part, envelope(ctx, part, input, start, length)));  // filtered, then shaped
  source.start(start);                                               // on time
  source.stop(start + length);                                       // and done
}

/**
 * A gain at 0 that follows the part's envelope from `start` for `length` seconds, feeding `input`.
 * @param {BaseAudioContext} ctx the context
 * @param {object} part a tone or a noise: `peak`, `attack`, `decay`, `release`
 * @param {AudioNode} input where it feeds
 * @param {number} start seconds
 * @param {number} length seconds
 * @returns {GainNode} the envelope
 */
function envelope(ctx, part, input, start, length) {
  const node = ctx.createGain();                                     // the envelope's gain
  node.gain.value = 0;                                               // silent before it
  node.gain.setValueCurveAtTime(curve(part, length), start, length); // followed, linearly between points
  node.connect(input);                                               // onwards
  return node;                                                       // fed by the part
}

/**
 * The envelope's points, `curveRate` a second plus the last: the peak times a raised-cosine rise over `attack`, an
 * exponential decay with the time constant `decay`, and a raised-cosine fade to exactly zero over `release`.
 * @param {object} part a tone or a noise
 * @param {number} length seconds
 * @returns {Float32Array} the points, from 0 to `length`
 */
function curve(part, length) {
  const n = Math.round(length * POP.curveRate) + 1;                  // both ends included
  const attack = part.attack / 1000;                                 // seconds
  const decay = part.decay / 1000;                                   // seconds
  const release = part.release / 1000;                               // seconds
  const points = new Float32Array(n);                                // as the API takes them
  for (let i = 0; i < n; i += 1) {                                   // each point
    const t = (length * i) / (n - 1);                                // its time
    const rise = t < attack ? 0.5 - 0.5 * Math.cos((Math.PI * t) / attack) : 1;  // the strike
    const fall = Math.exp(-Math.max(t - attack, 0) / decay);         // the ring dying
    const fade = t > length - release ? 0.5 + 0.5 * Math.cos((Math.PI * (t - (length - release))) / release) : 1;
    points[i] = part.peak * rise * fall * fade;                      // the three multiplied
  }
  return points;                                                     // the curve
}

/**
 * The mulberry32 generator: numbers from 0 to 1, the same sequence for the same seed.
 * @param {number} seed the knock's seed
 * @returns {function(): number} the next number
 */
function mulberry32(seed) {
  let a = seed | 0;                                                  // the state, 32 bits
  return () => {                                                     // one number per call
    a = (a + 0x6D2B79F5) | 0;                                        // the next state
    let t = Math.imul(a ^ (a >>> 15), 1 | a);                        // mixed
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;                  // mixed again
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;                    // to [0, 1)
  };
}
