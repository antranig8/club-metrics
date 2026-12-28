// Shared pieces. Everything here returns an HTML string built from the fictional data file.
const ART = document.querySelector('meta[name=approved-awards]').content;
const each = (list, f) => list.map(f).join('');
const fmt = (v, digits = 0) => (v === null || v === undefined || Number.isNaN(v) ? '–' : v.toLocaleString('en-GB', { minimumFractionDigits: digits, maximumFractionDigits: digits }));
const show = (key, v, per90) => (v === null ? '–' : METRICS[key].rate ? fmt(v) + '%' : per90 ? fmt(v, v < 10 ? 2 : 1) : fmt(v));
const ord = (n) => n + (['th', 'st', 'nd', 'rd'][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || 'th');
const count = (n, one, many = one + 's') => `${['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'][n] ?? n} ${n === 1 ? one : many}`;
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const listing = (a) => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a.at(-1));
const weekday = (m) => new Date(YEAR, m.m, m.day).toLocaleDateString('en-GB', { weekday: 'long' });
const when = (m) => `${m.day} ${MONTHS[m.m].slice(0, 3)}`;
const clock = (m) => `${Math.floor(m.clock / 60)}:${String(m.clock % 60).padStart(2, '0')}`;
const tip = (text) => `data-tip="${text}"`;

const MARK = (size = 34, a = '#e6c78d', b = '#0b1830') => `<svg width="${size}" height="${size}" viewBox="0 0 34 34" aria-hidden="true"><path d="M17 1 33 12.600 26.900 31.500H7.100L1 12.600Z" fill="${a}"/><path d="M9.600 25.500v-5.600h4.600v-7.400h5.600v4.400h4.600v8.600Z" fill="${b}"/></svg>`;

// tag: 'a' links to the profile, 'span' is decoration inside something already labelled.
function shirt(p, tag = 'span', style = '') {
  const size = Math.min(9.6, 88 / p.name.length);
  const label = `${p.name}, ${p.no ? 'number ' + p.no : 'number unknown'}, ${p.pos || 'position unknown'}`;
  const open = tag === 'a' ? `a href="#player-${p.id}" aria-label="${label}"` : 'span aria-hidden="true"';
  return `<${open} class="shirt" style="${style}"><img src="${ART}${p.kit}.webp" alt=""><span class="sn" style="font-size:${size}cqw">${p.name}</span>${p.no ? `<span class="sd">${p.no}</span>` : '<span class="none"></span>'}<span class="sp">${p.ab || ''}</span></${tag}>`;
}
const CREST = {
  half: 'M32 0H64V80H32Z', stripe: 'M10 0h11v80H10Zm33 0h11v80H43Z', sash: 'M-6 18 12 0 70 60 52 80Z', chevron: 'M0 50 32 22 64 50V66L32 38 0 66Z', band: 'M0 26H64V46H0Z',
};
let crests = 0;
function crest([a, b, shape], width = 34) {
  const id = 'cr' + crests++, d = 'M4 5C14 9 24 8 32 2 40 8 50 9 60 5V44C60 60 46 70 32 78 18 70 4 60 4 44Z';
  return `<svg class="crest" width="${width}" height="${width * 1.25}" viewBox="0 0 64 80" aria-hidden="true"><clipPath id="${id}"><path d="${d}"/></clipPath><g clip-path="url(#${id})"><path d="M0 0H64V80H0Z" fill="${a}"/><path d="${CREST[shape]}" fill="${b}"/><path d="M32 0H64V80H32Z" fill="#000" opacity=".12"/></g><path d="${d}" fill="none" stroke="${b}" stroke-width="3.500"/></svg>`;
}
const res = (r) => `<span class="res ${r}" role="img" aria-label="${{ W: 'Won', D: 'Drawn', L: 'Lost' }[r]}">${r}</span>`;
const STATE = {
  counted: ['Counted', '<circle cx="6" cy="6" r="4.500" fill="currentColor"/>'],
  disputed: ['Disputed', '<path d="M6 1 11 6 6 11 1 6Z" fill="none" stroke="currentColor" stroke-width="1.700"/>'],
  withheld: ['Withheld', '<path d="M1.500 6h9" stroke="currentColor" stroke-width="2.400"/>'],
};
const state = (s) => `<span class="state"><svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">${STATE[s][1]}</svg>${STATE[s][0]}</span>`;
const keys = (...items) => `<div class="keys">${each(items, ([color, text]) => `<span><i style="--k:${color}"></i>${text}</span>`)}</div>`;
const figures = (items) => `<dl class="figs">${each(items, ([label, v, note]) => `<div><dt>${label}</dt><dd>${v}${note ? `<small>${note}</small>` : ''}</dd></div>`)}</dl>`;
const section = (title, body, note = '', side = '') => `<section><div class="sec"><div><h2>${title}</h2>${note ? `<p>${note}</p>` : ''}</div>${side}</div>${body}</section>`;
const chips = (key, options, label) => `<div class="chips ${key}" role="group" aria-label="${label}">${each(options, ([v, text]) => `<button type="button" class="chip" id="c-${key}-${v}" data-set="${key}:${v}" aria-pressed="${String(S[key]) === String(v)}">${text}</button>`)}</div>`;
const select = (key, options, label) => `<label class="field" for="s-${key}">${label}<select id="s-${key}" data-key="${key}">${each(options, ([v, text]) => `<option value="${v}"${String(S[key]) === String(v) ? ' selected' : ''}>${text}</option>`)}</select></label>`;
const months = (key, note, all) => `<div class="months" style="--c:${all ? 7 : 6}" role="group" aria-label="Choose a month">${each([...(all ? [['all', 'Season']] : []), ...MONTHS.slice(0, 6).map((n, i) => [i, n.slice(0, 3)])], ([v, text]) => `<button type="button" id="m-${key}-${v}" data-set="${key}:${v}" aria-pressed="${String(S[key]) === String(v)}"><b>${text}</b><small>${note(v)}</small></button>`)}</div>`;
const PERIODS = [['all', 'Season so far'], ...MONTHS.slice(0, 6).map((n, i) => [i, n])];
const inPeriod = (v) => (v === 'all' ? () => true : (m) => m.m === +v);
const coverage = (t) => `${t.counted} of ${t.apps} appearances counted`;

function fixture(m, dated = true) {
  const by = m.rows.filter((x) => x.goals && x.state === 'counted').map((x) => P[x.id].name + (x.goals > 1 ? ' ' + x.goals : ''));
  const rest = m.gf - m.rows.reduce((a, x) => a + (x.state === 'counted' ? x.goals : 0), 0);
  if (rest && m.gf) by.push(`${rest} not credited`);
  return `<a class="fixture" href="#match-${m.n}"><span class="when quiet">${dated ? when(m) + ', ' : ''}${clock(m)}</span><span class="who">${crest(m.opp.crest, 28)}${m.opp.name}</span><span class="sc">${m.gf} – ${m.ga}</span>${res(m.res)}<span class="kd soft">${m.kind}</span><span class="sco">${by.join(', ')}</span></a>`;
}

const pitchLines = (tall) => {
  const [w, h] = tall ? [68, 105] : [105, 68], t = tall ? 'transform="translate(68 0) rotate(90)"' : '';
  return `<svg class="${tall ? 'port' : 'land'}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><g ${t} fill="none" stroke="#d9e8ea" stroke-opacity=".5" stroke-width=".28"><path d="M2 2H103V66H2ZM52.500 2V66M2 14H18V54H2M103 14H87V54H103M2 25H7.500V43H2M103 25H97.500V43H103M18 27A9 9 0 0 1 18 41M87 27A9 9 0 0 0 87 41"/><circle cx="52.500" cy="34" r="9.150"/></g></svg>`;
};
const personCell = (p) => `<a class="pn" href="#player-${p.id}">${shirt(p)}<b>${p.name}</b></a>`;
