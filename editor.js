// Paste into the dm editor tab with preview_evaluate (re-paste after any reload).
// Hit-area handles are SVG rect.hit-area; dm only reacts to synthetic pointer events dispatched on them.
window.__h = n => [...document.querySelectorAll('rect.hit-area')].find(e => e.classList.contains(n));
window.__geo = () => { const o = {}; document.querySelectorAll('rect.hit-area').forEach(e => { const b = e.getBoundingClientRect(); o[e.classList[1]] = [Math.round(b.x + b.width / 2), Math.round(b.y + b.height / 2)]; }); return o; };
window.__drag = (el, dx, dy, steps = 12) => {
  const r = el.getBoundingClientRect(), x0 = r.x + r.width / 2, y0 = r.y + r.height / 2;
  const ev = (t, x, y) => el.dispatchEvent(new PointerEvent(t, { bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', isPrimary: true, buttons: t === 'pointerup' ? 0 : 1, button: 0 }));
  ev('pointerdown', x0, y0); for (let i = 1; i <= steps; i++) ev('pointermove', x0 + dx * i / steps, y0 + dy * i / steps); ev('pointerup', x0 + dx, y0 + dy);
};
const wait = ms => new Promise(r => setTimeout(r, ms));
// fitBleed(): frame just created by Fotofläche + thumbnail click (selected, uncropped) -> covers the whole bleed page.
// Corner drags keep frame, image and crop in step (no crop). Never move the frame: a move re-snaps and resizes it.
// pageBox = [x, y, w, h] of the editor's page <img> element incl. bleed, e.g. the 'img [box=654,87,452,602]' in the snapshot.
window.__fitBleed = async ([px, py, pw, ph]) => {
  let g = __geo(); __drag(__h('bottomRight'), 215, 290); await wait(900);                       // grow, anchored top-left
  g = __geo(); __drag(__h('topLeft'), px - (g.topLeft[0] + 9), py - (g.topLeft[1] + 9)); await wait(900); // top-left snaps to bleed origin
  g = __geo(); __drag(__h('bottomRight'), px + pw + 9 - g.bottomRight[0], py + ph + 9 - g.bottomRight[1]); await wait(900); // shrink to bleed size
  return __geo();
};

// ---- Fewer tool calls: drive panels by DOM instead of screenshot-and-click (each snapshot costs ~20 KB of context). ----
const click = e => e && (e.scrollIntoView?.({ block: 'center' }), e.click());
window.__panel = name => click([...document.querySelectorAll('button')].find(b => b.textContent.trim() === name));          // 'Fotos' | 'Layout' | ...
window.__addFrame = () => click([...document.querySelectorAll('[title],[aria-label],div')].find(e => /Leere Fotofläche hinzufügen/.test(e.getAttribute('title') || e.getAttribute('aria-label') || '')));
window.__thumb = nameEnd => click([...document.querySelectorAll('[role=option] img')].reverse().find(i => i.alt.endsWith(nameEnd + '.')));   // e.g. __thumb('page.png'); newest duplicate wins
// Cheap verification instead of a screenshot: image box must equal page box (zoom 1, nothing cropped).
window.__check = () => { const f = e => { const b = e.getBoundingClientRect(); return [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)]; };
  return { images: [...document.querySelectorAll('image')].filter(e => e.getBoundingClientRect().width > 0).map(f), page: f(document.querySelector('svg image')?.closest('svg') || document.body) }; };
