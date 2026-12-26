'use strict';
/**
 * The launch page: what the window shows from its first frame until the backend's page replaces it, ONE `data:`
 * document built here (as `message.js` builds its own). On the kept ground, the 36-unit mark as the page's
 * `js/mark.js` draws it (its numbers copied here, its rest parts in the kept `dim`, its lit square in the kept `accent`
 * with the same soft aura of its own colour, so that the mark does not change when the page takes over), ALWAYS in
 * the window's middle, at the kept `mark`'s size when one is kept (the start card's mark as last drawn, so at the
 * zoom it was drawn at), else at 128 px: the start card's mark stands on the same middle (`ade/web/centre.css`), so
 * the mark never moves when the page takes over. Of the kept rectangle only its size is read (its place and viewport
 * stay kept, unread). Under it the product's name as outlines, `js/mark.js`'s too, in the kept `text`, where the start
 * card has it: its size and its distance follow the zoom, which the kept bar's height tells. The lit square
 * breathes, opacity 0.4 to 1 and back once every 2.4 s, by a CSS animation, still at 1 when the desktop asks for
 * reduced motion; its phase is the wall clock's (`animation-delay` minus `now` modulo 2.4 s, `now` given by the
 * caller), as the page's launch layer takes it (`ade/web/js/first_paint.js`), so that the two documents breathe as one
 * across the swap.
 *
 * A start that fails before the page's address says why on the same page: the words under the name in `dim`, escaped
 * (they can carry the backend's last lines), and the square still, with no picture round it. The title is the product's
 * name. No link, no outside resource, and no script but one: the start screen's picture (`ade/web/js/start_scene.js` and
 * the two before it, the page's own files, whole), which begins here and goes on in the page; the policy names it by
 * its hash, so that no other can run. It plays round the mark and the name, which stand there all the time, the square
 * lit and still. Without it (also for a person who chose the minimal signs) the content policy is the message's
 * (`default-src 'none'; style-src 'unsafe-inline'`). The page holds four colours, a rectangle and the words, nothing
 * else of the person's.
 */
const { createHash } = require('node:crypto');                                // the one script's own mark in the policy
const { readFileSync } = require('node:fs');                                 // the picture's files
const path = require('node:path');                                           // where they lie
const { POLICY, escaped } = require('./message');                            // the message's policy and its escape

const VIEWBOX = '-6 -6 48 48';                                               // the drawing 42 units wide inside 48
const REST36 = [                                                             // the 36-unit mark: the stem, the bar, the pane
  ['rect', { x: 0, y: 0, width: 9, height: 36, rx: 1.5 }],
  ['rect', { x: 8, y: 14, width: 12, height: 8 }],
  ['path', { 'fill-rule': 'evenodd', d: 'M25.5 22H34.5A1.5 1.5 0 0 1 36 23.5V34.5A1.5 1.5 0 0 1 34.5 36H25.5A1.5 1.5 0 0 '
    + '1 24 34.5V23.5A1.5 1.5 0 0 1 25.5 22ZM27 25V33H33V25Z' }],
];
const LIT36 = { x: 24, y: 0, width: 12, height: 14, rx: 1.5 };               // its lit square
const WORDMARK = [                                                           // HAIDES as outlines
  'M70.05 -47.8V0H86.4V-100H70.05V-57.97H16.35V-100H0V0H16.35V-47.8H70.05Z M142.34 -28.3H187.24L200.42',
  '0L217.99 -0L171.42 -100H162.05L119.76 -0L130.25 0L142.34 -28.3Z M146.59 -38.32 163.8 -78.59 182.56',
  '-38.32H146.59Z M253.98 0H270.33V-100H253.98Z M319.78 0H354.95Q365.61 0 375.02 -3.71Q384.43 -7.41 391.5',
  '-14.13Q398.58 -20.85 402.65 -30.06Q406.73 -39.29 406.73 -50.27Q406.73 -60.84 402.8 -69.99Q398.86 -79.15',
  '391.77 -85.81Q384.7 -92.46 374.87 -96.23Q365.05 -100 353.3 -100H319.78Z M336.13',
  '-9.89V-90.11H349.31Q359.07 -90.11 366.54 -86.84Q373.99 -83.57 379 -78.04Q384.03 -72.48 386.65',
  '-65.21Q389.29 -57.91 389.29 -50Q389.29 -42.88 387.04 -35.67Q384.82 -28.55 379.98 -22.8Q375.17 -17.08',
  '367.65 -13.48Q360.14 -9.89 349.31 -9.89H336.13Z M445.19',
  '0H511.13V-11.4H461.54V-47.8H504.12V-57.97H461.54V-88.6H511.13V-100H445.19V0Z M539.56 -26.15Q539.86',
  '-19.77 542.91 -14.55Q545.95 -9.37 551.17 -5.77Q556.31 -2.22 563.22 -0.28Q570.06 1.65 578.16 1.65Q586.41',
  '1.65 593.07 -0.36Q599.8 -2.38 604.62 -6.18Q609.5 -10.03 612.17 -15.5Q614.84 -20.99 614.84 -27.61Q614.84',
  '-36.79 610.17 -42.74Q605.68 -48.46 598.96 -52.29Q592.41 -56.02 584.74 -58.56Q577.33 -61 571.02',
  '-63.72Q564.89 -66.35 560.85 -69.74Q557.28 -72.74 557.28 -77.75Q557.28 -80.59 558.52 -83.07Q559.76 -85.55',
  '562.22 -87.41Q564.77 -89.34 568.58 -90.54Q572.41 -91.76 577.47 -91.76Q585.87 -91.76 591.66 -88.26Q597.12',
  '-84.96 598.09 -77.76L598.32 -76.1H611.6L611.24 -78.33Q610.34 -83.85 607.2 -88.27Q604.1 -92.63 599.39',
  '-95.64Q594.74 -98.63 588.88 -100.14Q583.07 -101.65 576.79 -101.65Q570.19 -101.65 564.23 -99.92Q558.21',
  '-98.18 553.6 -94.82Q548.92 -91.4 546.17 -86.2Q543.41 -80.97 543.41 -74.31Q543.41 -65.51 547.97',
  '-60.03Q552.34 -54.8 558.92 -51.32Q565.32 -47.95 572.76 -45.56Q579.92 -43.26 586.06 -40.36Q591.99 -37.56',
  '595.87 -33.55Q599.45 -29.85 599.45 -23.49Q599.45 -15.62 593.82 -12.07Q587.77 -8.24 577.47 -8.24Q569.22',
  '-8.24 564.36 -10.35Q559.54 -12.44 557.08 -15.27Q554.62 -18.11 553.77 -21.06Q552.87 -24.23 552.74',
  '-26.35L552.64 -28.16H539.47Z',
];
const WORDBOX = '-6 -112 627.43 124';                                        // their box
const BLUR = 2.2;                                                            // the aura's deviation, the card's first mark's
const SLOPE = 0.75;                                                          // the aura at three quarters
const REGION = { x: '-80%', y: '-80%', width: '260%', height: '260%' };      // room for the glow
const CENTRED = 128;                                                         // the mark's size with no kept rectangle
const BAR = 36;                                                              // the page's top bar at zoom 100, px
const NAME = { high: 22, gap: 8 };                                           // the name there, and its distance
const GAP = 24;                                                              // between the name and the words
const BREATH = 'breath 2.4s ease-in-out infinite';                           // one breath every 2.4 s
const SCRIPTS = ['start_mist.js', 'start_gate.js', 'start_scene.js'];         // each needs the ones before it
const SCENE = '.start-scene{position:fixed;pointer-events:none;image-rendering:pixelated}'
  + '[data-scene] .lit{animation:none;opacity:1}';                            // over the page; the square lit, still
const PERIOD_MS = 2400;                                                      // the same, in ms: the phase's modulo
const LOW = 0.4;                                                             // the breath's lowest opacity

/** @param {string} name an element's name @param {object} attrs its attributes @returns {string} the element, empty */
function element(name, attrs) {
  const text = Object.entries(attrs).map(([key, value]) => ` ${key}="${escaped(value)}"`).join('');  // each attribute
  return `<${name}${text}/>`;                                                // self-closed, as SVG allows
}

/**
 * @param {{dim: string, accent: string, text?: string}} look the colours
 * @returns {string} the mark's drawing and the name's under it, inline (no namespace)
 */
function drawing(look) {
  const region = { id: 'aura', ...REGION };                                  // the aura's own filter
  const filter = `<filter${Object.entries(region).map(([k, v]) => ` ${k}="${v}"`).join('')}>`
    + element('feGaussianBlur', { in: 'SourceGraphic', stdDeviation: BLUR, result: 'b' })
    + `<feComponentTransfer in="b" result="s">${element('feFuncA', { type: 'linear', slope: SLOPE })}</feComponentTransfer>`
    + '<feMerge><feMergeNode in="s"/><feMergeNode in="SourceGraphic"/></feMerge></filter>';  // the glow under the square
  const rest = REST36.map(([name, attrs]) => element(name, attrs)).join('');  // the stem, the bar, the pane
  const lit = element('rect', { ...LIT36, class: 'lit', fill: look.accent, filter: 'url(#aura)' });  // the lit square
  return `<svg class="mark" viewBox="${VIEWBOX}" aria-hidden="true"><defs>${filter}</defs>`
    + `<g fill="${look.dim}">${rest}</g>${lit}</svg>`                        // the whole mark, then the name
    + `<svg class="name" viewBox="${WORDBOX}" aria-hidden="true" fill="${look.text || look.dim}">`
    + `${element('path', { d: WORDMARK.join(' ') })}</svg>`;
}

/**
 * @param {?{size: number}} mark the kept rectangle, or none
 * @param {number} [bar] the kept top bar's height: it tells the page's zoom (none: 100 %)
 * @returns {{box: string, name: string, under: string}} the mark's place (CSS): the window's middle at the kept size,
 *   else at 128 px; the name's, under it; and the words' top, under that
 */
function placed(mark, bar) {
  const kept = Boolean(mark) && Number.isFinite(mark.size) && mark.size > 0;  // a size to draw at
  const size = kept ? mark.size : CENTRED;                                   // the kept one, or the first start's
  const half = size / 2;                                                     // around the centre
  const [high, gap] = [NAME.high, NAME.gap].map((px) => Math.round(px * (bar || BAR) / BAR));  // at the page's zoom
  return { box: `left:calc(50% - ${half}px);top:calc(50% - ${half}px);width:${size}px;height:${size}px`,
    name: `left:50%;top:calc(50% + ${half + gap}px);height:${high}px;transform:translateX(-50%)`,
    under: `calc(50% + ${half + gap + high + GAP}px)` };                     // the window's middle, then downwards
}

/**
 * The start screen's picture, as the page's own files draw it.
 * @param {{packaged: boolean, resourcesPath?: string}} where packaged or not; the app's resources when packaged
 * @returns {?string} the three scripts one after the other; null when one cannot be read: the mark and the name alone
 */
function pictures({ packaged, resourcesPath }) {
  const web = packaged ? path.join(resourcesPath, 'backend', '_internal') : path.join(__dirname, '..');  // the backend's own copy
  try {
    return SCRIPTS.map((name) => readFileSync(path.join(web, 'ade', 'web', 'js', name), 'utf8')).join('\n');
  } catch (error) {
    return null;                                                             // a start never fails for a picture
  }
}

/**
 * The script that begins the picture, and the policy that lets it run and no other.
 * @param {{ground: string, accent: string, mark?: object, bar?: number}} look the kept colours and measures
 * @param {string} art `pictures`' text
 * @param {{began: number}} scene when it begins: the page gets the same
 * @returns {{script: string, policy: string}} the element, the policy
 */
function begun({ ground, accent, mark, bar }, art, scene) {
  const code = `${art}\nstartScene.begin(${JSON.stringify({ ...scene, ground, accent, mark, bar })});`;
  const hash = createHash('sha256').update(code).digest('base64');           // of every character between the tags
  return { script: `<script>${code}</script>`, policy: `${POLICY}; script-src 'sha256-${hash}'` };
}

/**
 * The launch page.
 * @param {object} o what it shows
 * @param {string} o.name the product's name (the title)
 * @param {{ground: string, accent: string, dim: string, text?: string, mark?: object, bar?: number}} o.look the kept
 *   colours and measures (each colour already `#rrggbb`, the rectangle whole: `window_state.js`)
 * @param {string} [o.words] a failure's words: shown under the name, the square still
 * @param {number} [o.now] the wall clock, ms since the epoch (`Date.now()`): the breath's phase; none: no phase
 * @param {?string} [o.art] the start screen's picture (`pictures`); none, or a failure: the mark alone
 * @param {{began: number}} [o.scene] when it begins
 * @returns {string} a `data:` address
 */
function page({ name, look, words, now, art, scene }) {
  const { box, name: named, under } = placed(look.mark, look.bar);           // the mark's place, the name's, the words'
  const still = typeof words === 'string';                                   // a failure: no breath
  const phase = Number.isFinite(now) ? `;animation-delay:-${Math.round(now) % PERIOD_MS}ms` : '';  // the clock's
  const lit = still ? '.lit{opacity:1}'                                      // the square still
    : `.lit{animation:${BREATH}${phase}}@keyframes breath{0%,100%{opacity:${LOW}}50%{opacity:1}}`  // or breathing,
      + '@media (prefers-reduced-motion: reduce){.lit{animation:none;opacity:1}}';  // in phase; still when asked
  const style = `html,body{margin:0;height:100%;overflow:hidden;background:${look.ground}}`
    + `.mark{position:absolute;overflow:visible;${box}}.name{position:absolute;${named}}${lit}`
    + `.words{position:absolute;left:24px;right:24px;top:${under};bottom:16px;margin:0;overflow:auto;color:${look.dim};`
    + 'font:14px/1.45 sans-serif;text-align:center;white-space:pre-wrap;overflow-wrap:anywhere}'   // plain text
    + (art ? SCENE : '');                                                    // the picture round them
  const said = still ? `<p class="words">${escaped(words)}</p>` : '';         // the words, as text
  const plays = art && scene && !still;                                      // the picture, or the mark alone
  const { script, policy } = plays ? begun(look, art, scene) : { script: '', policy: POLICY };
  const html = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${policy}">`
    + `<title>${escaped(name)}</title><style>${style}</style><body>${drawing(look)}${said}${script}</body>`;  // the whole page
  return `data:text/html;charset=utf-8,${encodeURIComponent(html)}`;         // loaded from memory
}

module.exports = { BLUR, CENTRED, LIT36, NAME, PERIOD_MS, REGION, REST36, SCRIPTS, SLOPE, VIEWBOX, WORDBOX, WORDMARK,
  page, pictures };                                                          // read by main.js and the checks
