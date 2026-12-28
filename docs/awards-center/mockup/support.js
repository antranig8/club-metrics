// Minimal local runtime for the mockup. Preview only, not production code.
// It fills {{ holes }}, repeats <sc-for>, branches <sc-if> and mounts <dc-import>.
window.DCLogic = class {
  constructor(props) { this.props = props || {}; }
  setState(next) { Object.assign(this.state, next); this.redraw(); }
};
const HOLE = /\{\{\s*([^}]+?)\s*\}\}/g;
const ONE = /^\{\{\s*([^}]+?)\s*\}\}$/;
const read = (path, ctx) => path === 'true' ? true : path === 'false' ? false
  : path.split('.').reduce((o, k) => o == null ? o : o[k], ctx);
const fill = (text, ctx) => text.replace(HOLE, (_, p) => read(p, ctx) ?? '');

function draw(source, ctx, out) {
  for (const n of source.childNodes) {
    if (n.nodeType === 3) { out.append(fill(n.nodeValue, ctx)); continue; }
    if (n.nodeType !== 1) continue;
    const hole = (a) => read(n.getAttribute(a).match(ONE)[1], ctx);
    if (n.localName === 'helmet') {
      for (const h of n.children) {
        if (![...document.head.children].some((e) => e.outerHTML === h.outerHTML)) document.head.append(h.cloneNode(true));
      }
    } else if (n.localName === 'sc-for') {
      (hole('list') || []).forEach((x) => draw(n, { ...ctx, [n.getAttribute('as')]: x }, out));
    } else if (n.localName === 'sc-if') {
      if (hole('value')) draw(n, ctx, out);
    } else if (n.localName === 'dc-import') {
      const host = document.createElement('div');
      out.append(host);
      mount(n.getAttribute('name') + '.dc.html', host);
    } else {
      const e = document.createElementNS(n.namespaceURI, n.localName);
      for (const a of n.attributes) {
        const one = a.value.match(ONE);
        if (!one) { e.setAttribute(a.name, fill(a.value, ctx)); continue; }
        const v = read(one[1], ctx);
        if (a.name === 'ref') { if (v) v.current = e; }
        else if (a.name.startsWith('on')) e.addEventListener(a.name.slice(2), v);
        else if (a.name === 'disabled') { if (v) e.setAttribute('disabled', ''); }
        else e.setAttribute(a.name, v);
      }
      draw(n, ctx, e);
      out.append(e);
    }
  }
}

function start(doc, host) {
  const code = doc.querySelector('[data-dc-script]').textContent;
  const Component = new Function('DCLogic', code + ';return Component')(window.DCLogic);
  const c = new Component({});
  c.state ||= {};
  c.redraw = () => {
    const y = scrollY, f = document.createDocumentFragment();
    draw(doc.querySelector('x-dc'), c.renderVals(), f);
    host.replaceChildren(f);
    scrollTo(0, y);
    c.componentDidMount?.();
  };
  c.redraw();
}

async function mount(url, host) {
  start(new DOMParser().parseFromString(await (await fetch(url)).text(), 'text/html'), host);
}

addEventListener('DOMContentLoaded', () => {
  const doc = document.cloneNode(true), host = document.createElement('div');
  document.body.replaceChildren(host);
  start(doc, host);
});
