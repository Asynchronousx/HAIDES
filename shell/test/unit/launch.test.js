'use strict';
// `shell/launch.js`: the launch page, the window's first frame: the kept colours, the mark always in the middle, its
// breath, the words of a failed start as text, and nothing that runs or reaches out. Each test's first comment line
// says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const launch = require('../../launch');                                      // under test

const LOOK = { ground: '#112233', accent: '#445566', dim: '#778899', text: '#99aabb' };  // four kept colours
const html = (o) => decodeURIComponent(launch.page({ name: 'HAIDES', look: LOOK, ...o }).replace(/^data:text\/html;charset=utf-8,/, ''));

test('a data: page in the kept colours, titled with the product\'s name', () => {
  // Catches: a white first frame, a mark or a name in the default palette after another was chosen, a title that is not
  // the product's name, or a name with no colour after an older build kept the look.
  const url = launch.page({ name: 'HAIDES', look: LOOK });                   // built
  assert.ok(url.startsWith('data:text/html;charset=utf-8,'));                // from memory
  const text = html();                                                       // the page
  assert.ok(text.includes('background:#112233'));                            // the ground
  assert.ok(text.includes('fill="#778899"'));                                // the rest parts in dim
  assert.ok(text.includes('fill="#445566"'));                                // the lit square in the accent
  assert.ok(/<svg class="name"[^>]* fill="#99aabb">/.test(text));            // the name in the text's colour
  const { text: _, ...older } = LOOK;                                        // what an older build kept
  assert.ok(/<svg class="name"[^>]* fill="#778899">/.test(html({ look: older }))); // in the mark's grey
  assert.ok(text.includes('<title>HAIDES</title>'));                         // the name
  assert.ok(html({ name: '<b>&' }).includes('<title>&lt;b&gt;&amp;</title>'));  // a name as text, always
});

test('the mark: in the window\'s middle, at the kept size when there is one, else at 128 px, the name under it', () => {
  // Catches: the mark or the name jumping when the page takes over, or a drawing that differs from the page's own.
  const kept = html({ look: { ...LOOK, mark: { x: 100, y: 120, size: 48 } } });  // a kept rectangle
  assert.ok(kept.includes('left:calc(50% - 24px);top:calc(50% - 24px);width:48px;height:48px'));  // the middle, its size
  assert.ok(kept.includes('.name{position:absolute;left:50%;top:calc(50% + 32px);height:22px;' // the name, 8 px away,
    + 'transform:translateX(-50%)}'));                                       // 22 px high, in the middle
  assert.ok(kept.includes('top:calc(50% + 78px)'));                          // a failure's words under that (54+24)
  const centred = html();                                                    // none kept
  assert.ok(centred.includes('left:calc(50% - 64px);top:calc(50% - 64px);width:128px;height:128px'));  // the middle
  assert.ok(centred.includes('viewBox="-6 -6 48 48"'));                      // the 36-unit drawing's box
  assert.ok(centred.includes('<rect x="24" y="0" width="12" height="14" rx="1.5" class="lit"'));  // the lit square
  assert.ok(centred.includes('stdDeviation="2.2"') && centred.includes('slope="0.75"'));  // the glow of the card's mark
  assert.ok(centred.includes('filter="url(#aura)"'));                         // on the lit square
  assert.ok(centred.includes('<svg class="name" viewBox="-6 -112 627.43 124"')); // the name's outlines' box
  assert.ok(centred.includes('top:calc(50% + 72px);height:22px'));           // under the larger mark (64+8)
  const larger = html({ look: { ...LOOK, bar: 50 } });                       // the bar as the page has it at zoom 140
  assert.ok(larger.includes('top:calc(50% + 75px);height:31px'));            // the name larger too, and farther (64+11)
});

test('a mark with its viewport: still the middle, at its size, in any window; a size that is no size: 128 px', () => {
  // Catches: the mark drawn at a place measured before (in another window size, or where a clamp moved the card), or at
  // a size of nothing; the one place the start card's mark stands on (centre.css) left by the first frame.
  const text = html({ look: { ...LOOK, mark: { x: 1250, y: 400, size: 70, w: 1440, h: 868 } } });  // a kept rectangle
  assert.ok(text.includes('.mark{position:absolute;overflow:visible;left:calc(50% - 35px);top:calc(50% - 35px);'
    + 'width:70px;height:70px}'));                                           // the middle, at the kept size
  assert.ok(text.includes('top:calc(50% + 89px)'));                          // the words under both (35+8+22+24)
  for (const size of [0, -4, NaN, undefined]) {                              // no size to draw at
    assert.ok(html({ look: { ...LOOK, mark: { x: 1, y: 2, size } } }).includes(
      'left:calc(50% - 64px);top:calc(50% - 64px);width:128px;height:128px'), String(size));  // the first start's
  }
  const pages = [text, html({ look: { ...LOOK, mark: { x: 100, y: 120, size: 48 } } }), html()];  // three kept looks
  for (const page of pages) assert.ok(!page.includes('@media (min-width'));  // no viewport rule: one place
  for (const page of pages) assert.ok(!/<script/i.test(page));               // still no script
});

test('the breath: 0.4 to 1 and back every 2.4 s; still at 1 under reduced motion', () => {
  // Catches: a start that looks stuck (nothing moves), or motion forced on a person who asked for none.
  const text = html();                                                       // breathing
  assert.ok(text.includes('animation:breath 2.4s ease-in-out infinite'));    // one breath every 2.4 s
  assert.ok(text.includes('@keyframes breath{0%,100%{opacity:0.4}50%{opacity:1}}'));  // its two opacities
  assert.ok(text.includes('@media (prefers-reduced-motion: reduce){.lit{animation:none;opacity:1}}'));  // still
});

test('with the clock: the breath\'s phase is minus now modulo 2.4 s, in a declaration of its own; none when still', () => {
  // Catches: the launch page and the page's launch layer breathing out of step (the square's brightness jumping at the
  // swap), the phase written into the breath's shorthand, or a failure's still square given a phase.
  const now = 1765543212345;                                                 // a wall clock, ms since the epoch
  const text = html({ now });                                                // breathing, in phase
  assert.ok(text.includes(`.lit{animation:breath 2.4s ease-in-out infinite;animation-delay:-${now % 2400}ms}`));
  assert.ok(html({ now: 2400 * 7 + 1234 }).includes('animation-delay:-1234ms'));  // minus the clock modulo 2.4 s
  assert.equal(launch.PERIOD_MS, 2400);                                      // the period, in ms
  assert.ok(!html().includes('animation-delay'));                            // no clock given: no phase
  const still = html({ now, words: 'it ended' });                            // a failed start
  assert.ok(!still.includes('animation') && still.includes('.lit{opacity:1}'));  // still, no phase
  for (const page of [text, still]) assert.ok(!/<script/i.test(page));       // still no script
});

test('nothing runs and nothing is asked: no script, no address, the content policy', () => {
  // Catches: a launch page that could run code beside the bridge, or load something from outside.
  for (const text of [html(), html({ words: 'it ended' })]) {                // both forms
    assert.ok(!/<script/i.test(text));                                       // no script
    assert.ok(!/https?:/i.test(text) && !text.includes('xmlns'));            // no address, no namespace
    assert.ok(!/<link|src=|url\((?!#aura\))/i.test(text));                   // no link, no source, no outside url()
    assert.ok(text.includes('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'));
  }
});

test('with words: the words under the name in dim, as text; no animation', () => {
  // Catches: the backend's last lines run as markup (a script, a refresh to elsewhere), or a failure that still breathes.
  const words = 'It ended & said <script>alert(1)</script> <meta http-equiv="refresh" content="0;url=x">';  // hostile
  const text = html({ words });                                              // a failed start
  assert.ok(text.includes('<p class="words">It ended &amp; said &lt;script&gt;alert(1)&lt;/script&gt; '
    + '&lt;meta http-equiv=&quot;refresh&quot; content=&quot;0;url=x&quot;&gt;</p>'));  // as text
  assert.ok(!text.includes('<meta http-equiv="refresh"') && !text.includes('<script'));  // never as markup
  assert.ok(text.includes('color:#778899'));                                 // in dim
  assert.ok(!text.includes('animation') && !text.includes('@keyframes'));    // the square still
  assert.ok(text.includes('.lit{opacity:1}'));                               // at full
});

test('the start screen\'s picture: one script, named by its hash in the policy; none in a failure or without its files', () => {
  // Catches: a launch page that lets any script run, a picture over a failure's words, a start that fails when a file is missing.
  const { createHash } = require('node:crypto');                             // the hash, counted anew
  const art = launch.pictures({ packaged: false }), scene = { began: 1765543212345 };  // from the tree
  const text = html({ art, scene, look: { ...LOOK, bar: 40 } });             // with the picture
  const [, code] = /<script>([\s\S]*)<\/script><\/body>$/.exec(text);        // the page's last part
  const hash = createHash('sha256').update(code).digest('base64');           // of what stands between the tags
  assert.ok(text.includes(`content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-${hash}'"`));
  assert.equal(text.split('<script').length, 2);                             // the one
  for (const name of launch.SCRIPTS) assert.ok(code.includes(`globalThis.${name.replace(/_(.)/, (_, c) => c.toUpperCase()).replace('.js', '')} = {`));
  const told = '{"began":1765543212345,"ground":"#112233","accent":"#445566","bar":40}';  // and no more
  assert.ok(code.includes(`startScene.begin(${told})`));                     // the picture's own start
  assert.ok(text.includes('<svg class="mark"') && text.includes('<svg class="name"')); // both stand, picture or not
  assert.ok(text.includes('[data-scene] .lit{animation:none;opacity:1}'));   // the square still while the picture plays
  for (const none of [html({ art, scene, words: 'it ended' }), html({ art: null, scene }), html({ art })]) {
    assert.ok(!none.includes('<script') && !none.includes('script-src'));    // the mark alone
  }
  assert.equal(launch.pictures({ packaged: true, resourcesPath: '/nowhere' }), null);  // unreadable: no picture, no error
});
