// The page's first paint in the app's window: the launch page's picture (`shell/launch.js`), drawn by the launch layer
// (`#launch`, launch.css). A classic script, loaded in the head right after launch.css: it runs before the body is
// parsed and so before the first paint. It reads the look the window was made with (`adeHost.kept`, `shell/preload.js`:
// the same object the launch page was built from) and sets the layer's variables on the root: the ground, the mark's
// dim and accent, the name's text colour, its height and its distance from the mark (the kept bar's height tells the
// zoom, as on the launch page), the breath's phase from the wall clock (minus `Date.now()` modulo 2.4 s, as the launch
// page's), and the mark's size when a usable one is kept (the launch page's rule: the window's middle, at the kept
// size, else at the first start's; the place is launch.css's alone). Then `html[data-launch]`, which shows the layer.
// With no shell, or no three colours: nothing. In a session's own window (`?apart=`) it says so first, on the root: the
// layer is then the ground alone (apart.css). Last, the picture over the layer that the launch page has begun
// (`kept.scene`, js/start_scene, the classic scripts before this one) goes on from its moment; not in a page loaded
// again long after.
(() => {
  if (/[?&]apart=/.test(location.search)) document.documentElement.dataset.apart = "";  // js/apart
  const kept = window.adeHost && window.adeHost.kept;                // the window's look, or none (a plain browser)
  const HEX = /^#[0-9a-fA-F]{6}$/;                                   // a colour as the shell keeps it
  if (!kept || ![kept.ground, kept.accent, kept.dim].every((c) => HEX.test(c || ""))) return;  // no layer
  const root = document.documentElement;                             // carries the variables and the switch
  const set = (name, value) => root.style.setProperty(name, value);  // one variable
  set("--launch-ground", kept.ground);                               // the launch page's ground
  set("--launch-dim", kept.dim);                                     // the mark's rest
  set("--launch-accent", kept.accent);                               // its lit square
  set("--launch-text", HEX.test(kept.text || "") ? kept.text : kept.dim);  // the name under it
  const zoomed = (px) => `${Math.round(px * (kept.bar || 36) / 36)}px`;  // the top bar is 36 px at zoom 100
  set("--launch-word", zoomed(22)); set("--launch-gap", zoomed(8));  // the name's height, its distance (control.css)
  set("--launch-phase", `-${Date.now() % 2400}ms`);                  // the breath in the clock's phase
  const mark = kept.mark;                                            // the kept rectangle, or none
  const sized = Boolean(mark) && Number.isFinite(mark.size) && mark.size > 0;  // a size to draw at
  if (sized) set("--launch-size", `${mark.size}px`);                 // in the middle at that size (launch.css)
  root.setAttribute("data-launch", "");                              // the layer shows
  const began = kept.scene && kept.scene.began, age = Date.now() - began;  // the launch page's own moment
  if (globalThis.startScene && !("apart" in root.dataset) && age >= 0 && age < 120000) {  // this start's, whatever it waited for
    globalThis.startScene.begin({ began, mark, bar: kept.bar, ground: kept.ground, accent: kept.accent });
  }
})();
