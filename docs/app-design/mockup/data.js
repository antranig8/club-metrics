// A fictional season. Every page adds up the same match rows, so totals agree across the mockup.
// Players, shirts and monthly placings repeat the approved awards page. Nothing here is real.

const CLUB = { name: 'Harrowmere United', short: 'Harrowmere', crest: ['#0f2a4d', '#ecd2a0', 'chevron'] };
const YEAR = 2031;
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const LINES = ['Goalkeeper', 'Defence', 'Midfield', 'Attack'];

// slot: [label, line, x, y] on a pitch drawn left to right, in percent.
const SLOTS = {
  GK: ['Goalkeeper', 0, 7, 50], RB: ['Right back', 1, 27, 86], CB1: ['Centre back', 1, 22, 63], CB2: ['Centre back', 1, 22, 37], LB: ['Left back', 1, 27, 14],
  CDM: ['Defensive midfielder', 2, 41, 62], CM: ['Central midfielder', 2, 47, 35], CAM: ['Attacking midfielder', 2, 63, 50],
  RW: ['Right winger', 3, 76, 84], LW: ['Left winger', 3, 76, 16], ST: ['Striker', 3, 88, 50],
};

const player = (id, ign, ab, no, slots, attendance) => ({
  id, name: id[0].toUpperCase() + id.slice(1), ign, ab, no, slots, attendance,
  pos: SLOTS[slots[0]][0], line: SLOTS[slots[0]][1], kit: ab === 'GK' ? 'keeper' : 'kit',
});
const PLAYERS = [
  player('hallgate', 'GateOfHall', 'GK', 1, ['GK'], .84),
  player('tarrick', 'TarrickTide', 'RB', 2, ['RB', 'CDM', 'RW'], .58),
  player('stellan', 'StellanStray', 'LB', 3, ['LB', 'CB2', 'LW'], .52),
  player('thornhall', 'ThornhallTwice', 'CB', 4, ['CB1', 'CB2', 'CDM'], .86),
  player('delacroy', 'DelacroyDusk', 'CB', 5, ['CB2', 'CB1', 'RB'], .60),
  player('brandreth', 'QuietBrandreth', 'CDM', 6, ['CDM', 'CB2', 'CM'], .78),
  player('rook', 'SlowRookery', 'CM', 8, ['CM', 'CAM', 'CDM'], .92),
  player('ashikawa', 'AshAndKawa', 'CAM', 10, ['CAM', 'CM', 'LW'], .70),
  player('valmont', 'ValmontVale', 'RW', 7, ['RW', 'ST', 'CAM'], .80),
  player('fenwarden', 'FenwardenFM', 'LW', 11, ['LW', 'LB', 'ST'], .66),
  player('quillon', 'LanternQuill', 'ST', 9, ['ST', 'CAM', 'RW'], .88),
  player('overmark', 'OvermarkOwl', 'ST', 19, ['ST', 'RW', 'LW'], .46),
];
const P = Object.fromEntries(PLAYERS.map((p) => [p.id, p]));

// Annual standings by month, as on the approved page. March was withheld.
const STANDINGS = [
  'valmont rook hallgate ashikawa quillon brandreth delacroy thornhall overmark tarrick',
  'rook valmont quillon hallgate ashikawa thornhall brandreth overmark delacroy stellan', null,
  'valmont rook quillon thornhall hallgate brandreth ashikawa stellan delacroy fenwarden',
  'rook quillon valmont thornhall brandreth hallgate fenwarden ashikawa stellan delacroy',
  'quillon rook thornhall fenwarden brandreth valmont ashikawa hallgate tarrick stellan'].map((x) => x && x.split(' '));
const placing = (id, m) => (STANDINGS[m] ? STANDINGS[m].indexOf(id) + 1 : 0);

// Player of the Month is judged on one month alone. March had no clear answer.
const MONTHLY = [
  { id: 'valmont', others: ['rook', 'hallgate'] }, { id: 'rook', others: ['quillon', 'thornhall'] }, null,
  { id: 'thornhall', others: ['valmont', 'stellan'] }, { id: 'quillon', others: ['rook', 'brandreth'] },
  { id: 'fenwarden', others: ['quillon', 'thornhall'] }];

const OPPONENTS = [
  ['Grey Harbour', '#3a4454', '#cfd8e3', 'half'], ['Ostler Green', '#1d4d3c', '#e9e4d2', 'stripe'], ['Lindenwick', '#5a1d2c', '#e8c9a4', 'sash'],
  ['Pale Moor', '#dcd6c6', '#3b2b45', 'chevron'], ['Fennimore Town', '#b5502f', '#f4ead9', 'band'], ['Nightjar FC', '#17151f', '#8f86c9', 'sash'],
  ['Old Foundry', '#6a5a4a', '#f0b45a', 'half'], ['Saltmarsh Rovers', '#2b6d80', '#f1f1ea', 'stripe'], ['Copperlane', '#8a4a24', '#f6dcc0', 'chevron'],
  ['Tidewrack', '#123c5c', '#79c7c4', 'band'], ['Quarrystone', '#6c6f73', '#f3f3ef', 'stripe'], ['Blackthorn XI', '#0f0f12', '#c23b4a', 'half'],
  ['Wren Valley', '#7a6a1f', '#fbf6dd', 'sash'], ['Northgate Athletic', '#26365f', '#e0e6ef', 'band'],
].map(([name, ...crest]) => ({ name, crest }));

// Expected counts over 90 minutes: shots, passes tried, share completed, tackles tried, share won.
const RATES = {
  GK: [0, 9, .84, .2, .5], RB: [.5, 24, .82, 6.2, .52], CB1: [.3, 21, .87, 7.4, .58], CB2: [.3, 21, .87, 7.0, .57], LB: [.5, 24, .82, 6.0, .52],
  CDM: [.7, 33, .86, 8.0, .53], CM: [1.4, 37, .85, 5.6, .47], CAM: [2.1, 31, .81, 3.4, .42], RW: [2.6, 22, .77, 2.8, .40], LW: [2.6, 22, .77, 2.9, .40], ST: [3.7, 15, .74, 1.8, .34],
};
const SCORES = { GK: 0, RB: .25, CB1: .3, CB2: .3, LB: .25, CDM: .5, CM: 1.2, CAM: 2.1, RW: 3, LW: 3, ST: 5.4 };
const CREATES = { GK: .1, RB: 1.1, CB1: .3, CB2: .3, LB: 1.1, CDM: 1, CM: 2.4, CAM: 3.6, RW: 3, LW: 3, ST: 1.8 };

const MATCHES = (() => {
  let s = 20310781;
  const r = () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const poisson = (l) => { let k = 0, p = 1; const e = Math.exp(-l); do { k++; p *= r(); } while (p > e); return k - 1; };
  const pick = (weights) => { let x = r() * weights.reduce((a, [, w]) => a + w, 0); for (const [v, w] of weights) if ((x -= w) <= 0) return v; return weights.at(-1)[0]; };
  // Good months in the numbers follow the fictional placings and awards.
  const form = (id, m) => (MONTHLY[m]?.id === id ? 1.42 : 1) * (placing(id, m) ? 1.24 - placing(id, m) * .045 : .78);
  const nights = [[4, 11, 18, 25], [2, 9, 16, 22], [2, 8, 16, 29], [5, 13, 20, 27], [4, 11, 18, 30], [1, 8, 15, 21, 29]];
  const all = [];
  // Nobody meets the same club twice within four matches.
  const opponent = () => { let i = Math.floor(r() * OPPONENTS.length); while (all.slice(-4).some((m) => m.opp === OPPONENTS[i])) i = (i + 1) % OPPONENTS.length; return OPPONENTS[i]; };
  nights.forEach((days, m) => days.forEach((day, n) => {
    let clock = 20 * 60 + 5 + Math.floor(r() * 30);
    const kind = n === days.length - 1 && (m === 2 || m === 5) ? 'Playoff' : r() < .12 ? 'Friendly' : 'League';
    const games = 3 + Math.floor(r() * 2.2);
    const present = PLAYERS.filter((p) => r() < p.attendance * (p.id === 'fenwarden' && m < 2 ? .55 : m === 5 && p.id === 'fenwarden' ? 1.5 : 1));
    for (let g = 0; g < games; g++, clock += 22 + Math.floor(r() * 9)) {
      const slots = {}, last = m === 5 && n === days.length - 1 && g === games - 1;
      present.map((p) => [r(), p]).sort((a, b) => a[0] - b[0]).forEach(([, p]) => {
        const order = r() < .16 ? [p.slots[1] || p.slots[0], ...p.slots] : p.slots;
        const free = order.find((x) => !slots[x]); if (free) slots[free] = p;
      });
      const rows = Object.entries(slots).map(([slot, p]) => ({ id: p.id, slot, f: form(p.id, m), min: r() < .93 ? 90 : 20 + Math.floor(r() * 62) }));
      const quality = rows.reduce((a, x) => a + x.f, 0) / 8;
      const gf = poisson(1.35 + quality * 1.05), ga = poisson(1.85 - Math.min(quality, 1.2) * .55);
      const goals = {}, assists = {};
      for (let i = 0; i < gf; i++) {
        const weigh = (table) => Object.keys(SLOTS).map((x) => { const o = rows.find((y) => y.slot === x); return [o ? o.id : 'ai', table[x] * (o ? o.f * o.f * o.min / 90 : .28)]; });
        const by = pick(weigh(SCORES)); goals[by] = (goals[by] || 0) + 1;
        if (r() < .8) { const to = pick(weigh(CREATES).filter(([id]) => id === 'ai' || id !== by)); assists[to] = (assists[to] || 0) + 1; }
      }
      const shotsFaced = ga + poisson(3.1);
      for (const x of rows) {
        const [sh, pa, pc, ta, tc] = RATES[x.slot], share = x.min / 90, lift = .7 + x.f * .3;
        x.goals = goals[x.id] || 0; x.assists = assists[x.id] || 0;
        x.shots = x.goals + poisson(sh * share * .72 * lift);
        x.passTry = Math.max(3, Math.round(pa * share * lift * (.72 + r() * .56)));
        x.passes = Math.min(x.passTry, Math.round(x.passTry * Math.min(.98, pc + (r() - .5) * .16 + (x.f - 1) * .05)));
        x.tackleTry = poisson(ta * share * lift); x.tackles = 0;
        for (let i = 0; i < x.tackleTry; i++) if (r() < tc + (x.f - 1) * .1) x.tackles++;
        x.saves = x.slot === 'GK' ? shotsFaced - ga : 0;
        x.rating = Math.min(10, Math.max(4.2, 6.1 + x.goals * .95 + x.assists * .6 + x.tackles * .13 + x.saves * .22 + (gf - ga) * .12 + (r() - .5) * .8));
        // Counted, disputed (the two sources disagree) or withheld (no counts to show).
        const e = r(); x.state = e < .915 || last ? 'counted' : e < .965 ? 'disputed' : 'withheld'; delete x.f;
      }
      rows.sort((a, b) => Object.keys(SLOTS).indexOf(a.slot) - Object.keys(SLOTS).indexOf(b.slot));
      const sum = (k) => rows.reduce((a, x) => a + x[k], 0), ai = 11 - rows.length;
      const us = { goals: gf, shots: Math.max(gf, sum('shots') + poisson(ai * .5)), passTry: sum('passTry') + ai * 11, passes: sum('passes') + ai * 9, tackles: sum('tackles') + poisson(ai * .9), saves: 0 };
      const them = { goals: ga, shots: shotsFaced + poisson(3), passTry: 130 + Math.floor(r() * 110), tackles: 10 + Math.floor(r() * 14) };
      them.passes = Math.round(them.passTry * (.72 + r() * .14)); us.saves = shotsFaced - ga; them.saves = Math.round((us.shots - gf) * (.35 + r() * .35));
      all.push({ n: all.length + 1, m, day, clock, kind, opp: opponent(), gf, ga, rows, us, them,
        res: gf > ga ? 'W' : gf < ga ? 'L' : 'D', ai: goals.ai || 0, aiAssists: assists.ai || 0,
        top: rows.reduce((a, b) => (b.rating > a.rating ? b : a)).id });
    }
  }));
  return all;
})();

// What each number is called, how to work it out and what it rests on.
const METRICS = {
  goals: { name: 'Goals', of: (t) => t.goals },
  assists: { name: 'Assists', of: (t) => t.assists },
  ga: { name: 'Goals and assists', of: (t) => t.goals + t.assists },
  shots: { name: 'Shots', of: (t) => t.shots },
  conv: { name: 'Shots scored', rate: true, of: (t) => (t.shots ? t.goals / t.shots * 100 : null), least: (t) => t.shots >= 15, note: 'At least 15 shots' },
  passes: { name: 'Passes completed', of: (t) => t.passes },
  passPct: { name: 'Pass completion', rate: true, of: (t) => (t.passTry ? t.passes / t.passTry * 100 : null) },
  tackles: { name: 'Tackles won', of: (t) => t.tackles },
  tacklePct: { name: 'Tackle success', rate: true, of: (t) => (t.tackleTry ? t.tackles / t.tackleTry * 100 : null), least: (t) => t.tackleTry >= 15, note: 'At least 15 tackles tried' },
  saves: { name: 'Saves', of: (t) => t.saves, only: (p) => p.ab === 'GK' },
};

const KEYS = ['goals', 'assists', 'shots', 'passes', 'passTry', 'tackles', 'tackleTry', 'saves'];
// Adds up one player's rows. Only counted rows give numbers, and the coverage says how many did.
function totals(id, keep = () => true) {
  const t = { id, apps: 0, counted: 0, min: 0, allMin: 0, wins: 0, lines: [0, 0, 0, 0] };
  for (const k of KEYS) t[k] = 0;
  for (const m of MATCHES) {
    if (!keep(m)) continue;
    const x = m.rows.find((y) => y.id === id); if (!x) continue;
    t.apps++; t.allMin += x.min; t.lines[SLOTS[x.slot][1]]++; if (m.res === 'W') t.wins++;
    if (x.state !== 'counted') continue;
    t.counted++; t.min += x.min; for (const k of KEYS) t[k] += x[k];
  }
  return t;
}
const value = (key, t, per90) => {
  const q = METRICS[key]; if (!t.counted || (q.only && !q.only(P[t.id]))) return null;
  const v = q.of(t); return v === null || q.rate || !per90 ? v : v / t.min * 90;
};
const record = (list) => list.reduce((a, m) => { a[m.res]++; a.gf += m.gf; a.ga += m.ga; if (!m.ga) a.clean++; return a; }, { W: 0, D: 0, L: 0, gf: 0, ga: 0, clean: 0, n: list.length });
