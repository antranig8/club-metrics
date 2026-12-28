// Routing, filters and tooltips.
const NAV = [
  ['club', 'Club', 'M3 21V9l9-6 9 6v12h-6v-7H9v7Z'], ['matches', 'Matches', 'M3 5h18v14H3ZM12 5v14M3 9.500h3.500v5H3M21 9.500h-3.500v5H21'],
  ['players', 'Players', 'M8 3 2.500 6.500 5 11l2-1v11h10V10l2 1 2.500-4.500L16 3c-1.500 2-6.500 2-8 0Z'], ['statistics', 'Statistics', 'M4 21v-7h4v7ZM10 21V4h4v17ZM16 21V9.500h4V21Z'],
  ['ballon-dor', 'Awards', 'M7 3h10v6a5 5 0 0 1-10 0ZM7 5H3.500c0 4 1.500 5.500 4 6M17 5h3.500c0 4-1.500 5.500-4 6M12 14v4M8 21h8'],
];
const SUB = { statistics: [['statistics', 'Squad table'], ['leaderboards', 'Leaderboards'], ['compare', 'Compare players']], 'ballon-dor': [['ballon-dor', 'Ballon d’Or rankings'], ['player-of-the-month', 'Player of the Month']] };
const PAGES = { club: ['club', 'club', 'Club'], matches: ['matches', 'matches', 'Match center'], players: ['players', 'players', 'Players'], statistics: ['statistics', 'statistics', 'Statistics'], leaderboards: ['leaderboards', 'statistics', 'Leaderboards'], compare: ['compare', 'statistics', 'Compare players'], 'ballon-dor': [null, 'ballon-dor', 'Ballon d’Or monthly rankings'], 'player-of-the-month': ['potm', 'ballon-dor', 'Player of the Month'], design: ['design', '', 'Design system'] };
const $ = (id) => document.getElementById(id);
let hash = null;

function route() {
  const h = location.hash.slice(1) || 'club', one = h.match(/^(match|player)-(\w+)$/);
  if (one && (one[1] === 'match' ? MATCHES[one[2] - 1] : P[one[2]])) return { h, view: V[one[1]], arg: one[2], area: one[1] === 'match' ? 'matches' : 'players', title: one[1] === 'match' ? `${CLUB.short} v ${MATCHES[one[2] - 1].opp.name}` : P[one[2]].name };
  const [v, area, title] = PAGES[h] || PAGES.club;
  return { h: PAGES[h] ? h : 'club', view: v && V[v], area, title };
}
function render() {
  const r = route(), fresh = r.h !== hash, main = $('main'), y = scrollY, focus = document.activeElement?.id;
  if (fresh && r.h === 'player-of-the-month') S.potm = MONTHLY.length - 1;
  hash = r.h; hideTip();
  document.body.classList.toggle('potm', r.h === 'player-of-the-month');
  document.body.classList.toggle('approved', r.h === 'ballon-dor');
  document.title = `${r.title} | ClubMetrics concept`;
  const on = (id, now) => (id === now ? ' aria-current="page"' : '');
  $('bar').innerHTML = `<div class="wrap"><a class="logo" href="#club">${MARK(34, document.body.classList.contains('potm') ? '#dfe2ea' : undefined, document.body.classList.contains('potm') ? '#26070f' : undefined)}ClubMetrics</a><nav aria-label="Main">${each(NAV, ([id, n]) => `<a href="#${id}"${on(id, r.area)}>${n}</a>`)}</nav><span class="tagline">Concept, fictional data</span></div>`;
  $('tabs').innerHTML = each(NAV, ([id, n, d]) => `<a href="#${id}"${on(id, r.area)}><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.700" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>${n}</a>`);
  $('sub').innerHTML = SUB[r.area] ? `<div class="wrap">${each(SUB[r.area], ([id, n]) => `<a href="#${id}"${on(id, r.h)}>${n}</a>`)}</div>` : '';
  const own = STATUS.find(([k]) => k === ({ matches: 'match', players: 'player', 'ballon-dor': r.view ? 'potm' : '' }[r.area] ?? r.area)), open = !fresh && $('status').querySelector('details')?.open;
  $('status').innerHTML = own ? `<div class="wrap"><details${open ? ' open' : ''}><summary>What is real on this page</summary>${statusRows(own[2])}</details></div>` : '';
  if (r.view) main.innerHTML = r.view(r.arg);
  else { main.innerHTML = '<div style="min-height:100vh"></div>'; Approved.mount('Main.dc.html', main.firstChild).catch(() => { main.innerHTML = '<div class="band"><div class="wrap blank"><p class="se">The approved awards page could not be loaded</p><p class="soft">Serve the docs folder over HTTP, as the README describes.</p></div></div>'; }); }
  placeLabels();
  for (const e of document.querySelectorAll('.months')) { const b = e.querySelector('[aria-pressed=true]'); if (b) e.scrollLeft = b.offsetLeft - e.offsetLeft - (e.clientWidth - b.clientWidth) / 2; }
  scrollTo({ top: fresh ? 0 : y, behavior: 'instant' });
  if (fresh && focus !== undefined && started) main.focus({ preventScroll: true }); else if (focus) $(focus)?.focus({ preventScroll: true });
  started = true;
}
let started = false;

// Puts each scatter label where it covers no dot and no other label. Falls back to the tooltip.
function placeLabels() {
  const plot = $('plot'); if (!plot) return;
  const W = plot.clientWidth, H = plot.clientHeight, labels = [...plot.querySelectorAll('.lb')];
  const pos = labels.map((l) => [l.dataset.x * W, H - l.dataset.y * H]), taken = pos.map(([x, y]) => [x - 9, y - 9, x + 9, y + 9]);
  labels.forEach((l, i) => {
    const w = l.offsetWidth, h = 18, [x, y] = pos[i];
    const spots = [[x + 13, y - 9], [x - 13 - w, y - 9], [x - w / 2, y - 29], [x - w / 2, y + 11], [x + 9, y - 26], [x + 9, y + 8], [x - 9 - w, y - 26], [x - 9 - w, y + 8]];
    const ok = spots.find(([a, b]) => a >= 2 && a + w <= W && b >= 0 && b + h <= H && !taken.some((t) => a < t[2] && a + w > t[0] && b < t[3] && b + h > t[1]));
    l.style.display = ok ? '' : 'none'; if (!ok) return;
    l.style.left = ok[0] + 'px'; l.style.top = ok[1] + 'px'; taken.push([ok[0], ok[1], ok[0] + w, ok[1] + h]);
  });
}
addEventListener('resize', placeLabels);
document.fonts.ready.then(placeLabels);
document.fonts.addEventListener('loadingdone', placeLabels);

document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-set],[data-sort],[data-swap],[data-key-reset]'); if (!b) return;
  if (b.dataset.set) for (const part of b.dataset.set.split(';')) { const [k, v] = part.split(':'); S[k] = v; }
  if (b.dataset.sort) { const k = b.dataset.sort; S.dir = S.sort === k ? -S.dir : k === 'name' ? 1 : -1; S.sort = k; }
  if (b.dataset.swap !== undefined) [S.a, S.b] = [S.b, S.a];
  render();
  if (b.dataset.top !== undefined) scrollTo({ top: 0 });
});
document.addEventListener('change', (e) => { const k = e.target.dataset?.key; if (k) { S[k] = e.target.value; render(); } });

const tipBox = $('tip');
const hideTip = () => { tipBox.hidden = true; };
function showTip(el) {
  tipBox.textContent = el.dataset.tip; tipBox.hidden = false;
  const r = el.getBoundingClientRect(), w = tipBox.offsetWidth, h = tipBox.offsetHeight;
  tipBox.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + 'px';
  tipBox.style.top = (r.top > h + 14 ? Math.max(8, r.top - h - 8) : Math.min(innerHeight - h - 8, r.bottom + 8)) + 'px';
}
for (const [on, off] of [['pointerover', 'pointerout'], ['focusin', 'focusout']]) {
  document.addEventListener(on, (e) => { const t = e.target.closest?.('[data-tip]'); if (t) showTip(t); });
  document.addEventListener(off, hideTip);
}
addEventListener('scroll', hideTip, { passive: true });
addEventListener('hashchange', () => { if (location.hash !== '#main') render(); });
render();
