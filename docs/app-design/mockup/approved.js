// Shows the approved awards page exactly as it is stored. The file is fetched, not copied or edited.
// This is the small template runtime from docs/awards-center/mockup/support.js, drawing into a shadow
// root so that page and this application cannot restyle each other.
window.DCLogic = class {
  constructor(props) { this.props = props || {}; }
  setState(next) { Object.assign(this.state, next); this.redraw(); }
};
const Approved = (() => {
  const HOLE = /\{\{\s*([^}]+?)\s*\}\}/g, ONE = /^\{\{\s*([^}]+?)\s*\}\}$/;
  const read = (path, ctx) => (path === 'true' ? true : path === 'false' ? false : path.split('.').reduce((o, k) => (o == null ? o : o[k]), ctx));
  const fill = (text, ctx) => text.replace(HOLE, (_, p) => read(p, ctx) ?? '');
  const local = (v) => (/^[\w-]+\.webp$/.test(v) ? ART + v : v);
  function draw(source, ctx, out) {
    for (const n of source.childNodes) {
      if (n.nodeType === 3) { out.append(fill(n.nodeValue, ctx)); continue; }
      if (n.nodeType !== 1 || n.localName === 'helmet') continue;
      const hole = (a) => read(n.getAttribute(a).match(ONE)[1], ctx);
      if (n.localName === 'sc-for') { (hole('list') || []).forEach((x) => draw(n, { ...ctx, [n.getAttribute('as')]: x }, out)); continue; }
      if (n.localName === 'sc-if') { if (hole('value')) draw(n, ctx, out); continue; }
      const e = document.createElementNS(n.namespaceURI, n.localName);
      for (const a of n.attributes) {
        const one = a.value.match(ONE);
        if (!one) { const v = fill(a.value, ctx); e.setAttribute(a.name, a.name === 'src' ? local(v) : v); continue; }
        const v = read(one[1], ctx);
        if (a.name === 'ref') { if (v) v.current = e; }
        else if (a.name.startsWith('on')) e.addEventListener(a.name.slice(2), v);
        else if (a.name === 'disabled') { if (v) e.setAttribute('disabled', ''); }
        else e.setAttribute(a.name, a.name === 'src' ? local(v) : v);
      }
      draw(n, ctx, e); out.append(e);
    }
  }
  async function mount(file, host) {
    const doc = new DOMParser().parseFromString(await (await fetch(ART + file)).text(), 'text/html');
    // An inline script, because a published page may not allow evaluating text as code.
    const s = document.createElement('script');
    s.textContent = `window.ApprovedPart=(()=>{${doc.querySelector('[data-dc-script]').textContent};return Component})()`;
    document.head.append(s); s.remove();
    const root = host.shadowRoot || host.attachShadow({ mode: 'open' }), body = document.createElement('div');
    root.replaceChildren(...[...doc.querySelectorAll('helmet style')].map((x) => x.cloneNode(true)), body);
    const c = new window.ApprovedPart({}); c.state ||= {};
    c.redraw = () => { const y = scrollY, f = document.createDocumentFragment(); draw(doc.querySelector('x-dc'), c.renderVals(), f); body.replaceChildren(f); scrollTo({ top: y, behavior: 'instant' }); c.componentDidMount?.(); };
    c.redraw();
    body.addEventListener('click', (ev) => {
      const a = ev.target.closest('a[href]'); if (!a) return;
      const to = a.getAttribute('href'); ev.preventDefault();
      if (to.startsWith('#')) root.getElementById(to.slice(1))?.scrollIntoView({ behavior: 'smooth' });
      else share(to);
    });
  }
  const SHARE = [['ShareRanking.dc.html', 'Ranks 1–5', 1350], ['ShareRankingTwo.dc.html', 'Ranks 6–10', 1350], ['ShareLeader.dc.html', 'Leader', 1920]];
  async function share(file) {
    const d = document.getElementById('share'), h = SHARE.find((x) => x[0] === file)[2];
    d.innerHTML = `<div class="sharebar"><div class="chips">${each(SHARE, ([f, n]) => `<button type="button" class="chip" data-share="${f}" aria-pressed="${f === file}">${n}</button>`)}</div><button type="button" class="chip" data-close>Close</button></div><div class="frame" style="overflow:hidden"><div style="width:1080px;transform-origin:0 0"></div></div>`;
    if (!d.open) d.showModal();
    const frame = d.querySelector('.frame'), host = frame.firstElementChild;
    const k = Math.min(frame.clientWidth / 1080, (innerHeight * .94 - 76) / h);
    host.style.transform = `translateX(${(frame.clientWidth - 1080 * k) / 2}px) scale(${k})`; frame.style.height = h * k + 'px';
    await mount(file, host);
    d.onclick = (e) => { const b = e.target.closest('button'); if (e.target === d || b?.dataset.close !== undefined) d.close(); else if (b?.dataset.share) share(b.dataset.share); };
  }
  return { mount };
})();
