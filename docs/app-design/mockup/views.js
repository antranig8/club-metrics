// One function per page. Each returns the page's HTML for the current filters in S.
const evidence = 'Counted means included in mock totals. Only goals, assists, shots and passes have cross-checks, which cannot prove personal credit. Tackles lack a check and evidence on saves conflicts.';
const S = { month: 5, kind: 'all', result: 'all', per: 'p90', period: 'all', line: 'all', sort: 'ga', dir: -1, sx: 'tackles', sy: 'passes', board: 'ga', lbPeriod: 'all', a: 'quillon', b: 'fenwarden', cmp: 'p90', trend: 'ga', potm: 5 };
const LAST = MATCHES.at(-1);
const V = {};

/* Club overview */
V.club = () => {
  const all = record(MATCHES), lately = record(MATCHES.slice(-15)), key = inPeriod(5);
  const trio = PLAYERS.map((p) => totals(p.id, key)).sort((a, b) => b.allMin - a.allMin).slice(0, 3).map((t) => P[t.id]);
  const recent = MATCHES.slice(-15), most = Math.max(...recent.map((m) => Math.max(m.gf, m.ga)));
  const lead = P[STANDINGS[5][0]], pom = P[MONTHLY[5].id];
  const top = (metric) => PLAYERS.map((p) => [p, value(metric, totals(p.id))]).sort((a, b) => b[1] - a[1]).slice(0, 5);
  return `<section class="hero"><img src="stadium.webp" alt=""><div class="wrap">
<div>${crest(CLUB.crest, 74)}<h1 style="margin-top:22px">${CLUB.name.replace(' ', '<br>')}</h1><div class="se it gilt big">${YEAR} so far</div>
<p class="soft" style="font-size:18px;margin-top:10px;max-width:400px">${cap(count(lately.W, 'win'))} in the last 15 matches. ${LAST.res === 'W' ? `The latest was a ${LAST.gf}–${LAST.ga} win over ${LAST.opp.name}.` : ''}</p></div>
<div class="trio"><div>${shirt(trio[1], 'a')}${shirt(trio[0], 'a')}${shirt(trio[2], 'a')}</div><p>Most minutes played in June</p></div>
</div></section>
<div class="band" style="padding-top:20px"><div class="wrap stack">
<div>${figures([['Played', all.n], ['Won', all.W], ['Drawn', all.D], ['Lost', all.L], ['Goals for', all.gf], ['Goals against', all.ga], ['Clean sheets', all.clean]])}</div>
<div class="cols">
<section class="plate panel"><div class="sec" style="margin-bottom:10px"><div><h2 style="font-size:30px">Recent form</h2></div>${keys(['var(--us)', 'Scored'], ['var(--them)', 'Conceded'])}</div>
<div class="form" style="--c:15">${each(recent, (m) => `<a href="#match-${m.n}" aria-label="${m.gf}–${m.ga} against ${m.opp.name}, ${when(m)}" ${tip(`${m.gf}–${m.ga} ${m.opp.name}\n${when(m)}, ${m.kind.toLowerCase()}`)}><span class="u"><i style="--h:${m.gf / most * 100}%"></i></span><span class="d"><i style="--h:${m.ga / most * 100}%"></i></span>${res(m.res)}</a>`)}</div></section>
<section style="align-content:stretch"><a class="plate latest" href="#match-${LAST.n}" style="--fill:linear-gradient(95deg,#34608c,#1a3a62 45%,#102240)"><span class="soft">Latest match, ${when(LAST)}</span>
<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin:22px 0 16px">${crest(CLUB.crest, 62)}<span class="sc">${LAST.gf} – ${LAST.ga}</span>${crest(LAST.opp.crest, 62)}</div>
<h2 style="font-size:28px">${headline(LAST)}</h2><p class="soft" style="margin-top:10px">${LAST.kind}. ${scorers(LAST)}</p><span class="link" style="margin-top:8px">Read the match report</span></a></section>
</div>
<section><div class="sec"><div><h2>Awards after June</h2><p>Two separate awards. One follows the whole year, the other looks at a single month.</p></div><a class="link" href="#ballon-dor">Open the awards center</a></div>
<div class="crown">
<a class="plate goldplate" href="#ballon-dor"><span class="g"><span class="cut">${shirt(lead)}</span><span><b>Ballon d’Or leader</b><span class="se it" style="display:block;font-size:19px">${lead.ign}</span><span class="se nm" style="display:block">${lead.name}</span>${lead.pos}</span></span></a>
<a class="plate silverplate" href="#player-of-the-month"><span class="g"><span class="cut">${shirt(pom)}</span><span><b>Player of the Month, June</b><span class="se it" style="display:block;font-size:19px">${pom.ign}</span><span class="se nm" style="display:block">${pom.name}</span>${pom.pos}</span></span></a>
</div></section>
</div></div>
<div class="band pale"><div class="wrap stack">
${section('Season leaders', `<div class="minis">${each([['goals', 'Goals'], ['assists', 'Assists'], ['tackles', 'Tackles won']], ([k, name]) => `<div><h3 style="margin-bottom:10px">${name}</h3><ol>${each(top(k), ([p, v], i) => `<li><span class="se it">${i + 1}</span>${personCell(p)}<b ${tip(coverage(totals(p.id)))}>${fmt(v)}</b></li>`)}</ol></div>`)}</div>`, 'All competitions, including friendlies. Coverage varies by player. Tackles are illustrative only.', '<a class="link" href="#leaderboards">All leaderboards</a>')}
${section('Latest results', each(MATCHES.slice(-8).reverse(), (m) => fixture(m)), '', '<a class="link" href="#matches">All matches</a>')}
<div class="notice"><span>Last match stored ${when(LAST)}, ${clock(LAST)}</span><span>One possible gap, 12 to 14 May</span><span>${fmt(PLAYERS.reduce((a, p) => a + totals(p.id).counted, 0))} of ${fmt(MATCHES.reduce((a, m) => a + m.rows.length, 0))} appearances counted</span></div>
</div></div>`;
};

/* Matches */
const scorers = (m) => {
  const by = m.rows.filter((x) => x.goals && x.state === 'counted').map((x) => `${P[x.id].name}${x.goals > 1 ? ' ' + x.goals : ''}`);
  return by.length ? `Goals: ${by.join(', ')}.` : '';
};
function headline(m) {
  const best = m.rows.filter((x) => x.state === 'counted').sort((a, b) => b.goals - a.goals)[0], who = P[best.id].name, o = m.opp.name;
  if (m.res === 'W') return best.goals > 2 ? `${who} hits ${count(best.goals, 'goal').split(' ')[0]} past ${o}` : best.goals === 2 ? `${who} scores twice to beat ${o}` : m.ga === 0 ? `A clean sheet and a win over ${o}` : `${CLUB.short} beat ${o}`;
  if (m.res === 'D') return m.gf ? `${o} hold ${CLUB.short} to a draw` : `No way through ${o}`;
  return m.ga - m.gf > 1 ? `${o} pull away from ${CLUB.short}` : `${CLUB.short} edged out by ${o}`;
}
V.matches = () => {
  const list = MATCHES.filter((m) => inPeriod(S.month)(m) && (S.kind === 'all' || m.kind === S.kind) && (S.result === 'all' || m.res === S.result));
  const r = record(list), nights = [];
  for (const m of list.slice().reverse()) { const k = m.m * 100 + m.day; if (nights.at(-1)?.k !== k) nights.push({ k, list: [] }); nights.at(-1).list.push(m); }
  return `<div class="head rules"><div class="wrap"><div><h1>Match center</h1><div class="se it gilt big">${S.month === 'all' ? 'Season' : MONTHS[S.month]} ${YEAR}</div></div>
<div class="controls">${select('kind', [['all', 'All'], ['League', 'League'], ['Playoff', 'Playoff'], ['Friendly', 'Friendly']], 'Competition')}${select('result', [['all', 'All'], ['W', 'Won'], ['D', 'Drawn'], ['L', 'Lost']], 'Result')}</div></div>
<div class="wrap" style="display:block;padding-block:0 26px">${months('month', (v) => count(MATCHES.filter(inPeriod(v)).length, 'match', 'matches').replace(/^\D+ /, (x) => x), true)}</div>
<div class="wrap" style="padding-top:0">${figures([['Played', r.n], ['Won', r.W], ['Drawn', r.D], ['Lost', r.L], ['Goals for', r.gf], ['Goals against', r.ga]])}</div></div>
<div class="band pale" style="padding-top:18px"><div class="wrap">${list.length ? each(nights, (n) => { const q = record(n.list); return `<section><div class="night"><h3>${weekday(n.list[0])} ${n.list[0].day} ${MONTHS[n.list[0].m]}</h3><span class="quiet small">${[q.W && q.W + ' won', q.D && q.D + ' drawn', q.L && q.L + ' lost'].filter(Boolean).join(', ')}</span></div>${each(n.list, (m) => fixture(m, false))}</section>`; }) : `<div class="blank"><p class="se">No matches here</p><p class="soft">Nothing was stored for this combination. Try another month or competition.</p><button type="button" class="link" id="clear" data-set="kind:all;result:all">Clear the filters</button></div>`}</div></div>`;
};

function report(m) {
  const on = m.rows.filter((x) => x.state === 'counted'), out = [], name = (x) => P[x.id].name;
  const verb = { W: 'beat', D: 'drew with', L: 'lost to' }[m.res], score = m.res === 'L' ? `${m.ga}–${m.gf}` : `${m.gf}–${m.ga}`;
  out.push(`${CLUB.name} ${verb} ${m.opp.name} ${score} ${m.kind === 'Friendly' ? 'in a friendly' : m.kind === 'Playoff' ? 'in the playoffs' : 'in the league'} on ${weekday(m)} night, with ${count(m.rows.length, 'person', 'people')} on the pitch${m.rows.length < 11 ? ` and the game filling the other ${count(11 - m.rows.length, 'place').split(' ')[0]}` : ''}.`);
  const g = on.filter((x) => x.goals), a = on.filter((x) => x.assists);
  let s = g.length ? `${listing(g.map((x) => `${name(x)} scored ${x.goals === 1 ? 'once' : x.goals === 2 ? 'twice' : count(x.goals, '').trim()}`))}.` : '';
  if (a.length) s += ` ${listing(a.map((x) => name(x)))} ${a.length > 1 ? 'were credited with assists' : `was credited with ${count(a[0].assists, 'assist').replace('one', 'an')}`}.`;
  if (m.ai) s += ` ${cap(count(m.ai, 'goal'))} came from a teammate controlled by the game.`;
  if (s) out.push(s);
  const t = on.slice().sort((x, y) => y.tackles - x.tackles)[0], p = on.slice().sort((x, y) => y.passes - x.passes)[0], d = m.us.shots - m.them.shots;
  s = `${CLUB.short} had ${m.us.shots} shots to ${m.them.shots}${d > 5 && m.res !== 'W' ? ', but could not turn them into a win' : d < -3 && m.res === 'W' ? ' and still came out ahead' : ''}. ${name(p)} completed ${p.passes} of ${p.passTry}`;
  s += t.tackles ? `, and ${name(t)} won ${count(t.tackles, 'tackle')}.` : '.';
  const k = on.find((x) => x.slot === 'GK'); if (k?.saves) s += ` ${name(k)} made ${count(k.saves, 'save')}.`;
  out.push(s);
  return out;
}
const matchTable = (m) => `<div class="scroll"><table><caption class="vh">Our players in this match</caption><thead><tr><th scope="col">Player</th><th class="l" scope="col">Played as</th>${each(['Minutes', 'Goals', 'Assists', 'Shots', 'Passes', 'Tackles', 'Saves'], (h) => `<th scope="col">${h}</th>`)}<th class="l" scope="col">Evidence</th><th scope="col">EA rating</th></tr></thead><tbody>${each(m.rows, (x) => { const c = x.state !== 'withheld', f = (v) => (c ? v : '–'); return `<tr><td class="name">${personCell(P[x.id])}</td><td class="l">${SLOTS[x.slot][0]}</td><td>${x.min}</td><td>${f(x.goals)}</td><td>${f(x.assists)}</td><td>${f(x.shots)}</td><td>${f(`${x.passes} of ${x.passTry}`)}</td><td>${f(`${x.tackles} of ${x.tackleTry}`)}</td><td>${x.slot === 'GK' ? f(x.saves) : ''}</td><td class="l">${state(x.state)}</td><td class="quiet">${fmt(x.rating, 1)}</td></tr>`; })}</tbody></table></div>`;
V.match = (id) => {
  const m = MATCHES[+id - 1]; if (!m) return V.matches();
  const prev = MATCHES[m.n - 2], next = MATCHES[m.n], pct = (t) => t.passes / t.passTry * 100;
  const duel = [['Shots', m.us.shots, m.them.shots], ['Passes completed', m.us.passes, m.them.passes], ['Pass completion', pct(m.us), pct(m.them), '%'], ['Tackles won', m.us.tackles, m.them.tackles], ['Saves', m.us.saves, m.them.saves]];
  const goals = m.rows.filter((x) => x.goals && x.state === 'counted'), unknown = m.gf - m.ai - goals.reduce((a, x) => a + x.goals, 0);
  const link = (o, text) => (o ? `<a class="link" href="#match-${o.n}">${text}</a>` : '<span></span>');
  const uncertain = m.rows.filter((x) => x.state !== 'counted');
  return `<section class="board"><img src="stadium.webp" alt=""><div class="wrap">
<div class="pager">${link(prev, 'Previous match')}${link(next, 'Next match')}</div>
<h1 class="vh">${CLUB.name} ${m.gf}, ${m.opp.name} ${m.ga}</h1>
<p class="meta">${m.kind}, ${weekday(m)} ${m.day} ${MONTHS[m.m]} ${YEAR}, ${clock(m)}</p>
<div class="teams"><div class="side">${crest(CLUB.crest, 104)}<span class="se">${CLUB.name}</span><ul class="soft">${each(goals, (x) => `<li>${P[x.id].name}${x.goals > 1 ? ' ' + x.goals : ''}</li>`)}${m.ai ? `<li>AI teammate${m.ai > 1 ? ' ' + m.ai : ''}</li>` : ''}${unknown ? `<li>${cap(count(unknown, 'goal'))} not credited</li>` : ''}</ul></div>
<div class="score" aria-hidden="true">${m.gf} – ${m.ga}</div>
<div class="side">${crest(m.opp.crest, 104)}<span class="se">${m.opp.name}</span></div></div></div></section>
<div class="band" style="padding-top:14px"><div class="wrap stack">
<div class="cols even" style="gap:56px"><section class="report"><p class="quiet small">Illustration only · Report, team figures, AI credits and exact positions are invented.</p><h2>${headline(m)}</h2>${each(report(m), (p) => `<p>${p}</p>`)}</section>
<section><div class="sec" style="margin-bottom:12px"><h2 style="font-size:30px">Team numbers</h2>${keys(['var(--us)', CLUB.short], ['var(--them)', m.opp.name])}</div>${each(duel, ([n, a, b, u = '']) => { const max = Math.max(a, b, 1); return `<div class="duo"><b class="${a > b ? 'hi' : ''}">${fmt(a)}${u}</b><i style="--w:${a / max * 100}%"></i><span>${n}</span><i class="b" style="--w:${b / max * 100}%"></i><b class="${b > a ? 'hi' : ''}">${fmt(b)}${u}</b></div>`; })}</section></div>
${section('Line-up', `<div class="pitch tall">${pitchLines()}${pitchLines(true)}${each(Object.entries(SLOTS), ([slot, [label, , x, y]]) => { const r = m.rows.find((q) => q.slot === slot), at = `--x:${x}%;--y:${y}%`; return r ? `<div class="spot" style="${at}">${shirt({ ...P[r.id], ab: slot.replace(/\d/, ''), pos: label }, 'a')}</div>` : `<div class="spot ai" style="${at}" ${tip(`${label}, controlled by the game`)}><span class="ghost">AI</span></div>`; })}</div>`, m.rows.length < 11 ? 'Shirts are people. Circles are teammates controlled by the game.' : 'Every place was filled by a person.')}
</div></div>
<div class="band pale"><div class="wrap">${section('Individual performances', matchTable(m), uncertain.length ? 'Disputed numbers appear here but stay out of season totals. Withheld numbers are not shown.' : 'Every appearance here contributes to the mock season totals.')}
<p class="quiet small" style="margin-top:16px">${evidence} EA opinions are simulated here. The highest mock rating stands in for the separate man of the match field (${P[m.top].name}).</p></div></div>`;
};

/* Players */
V.players = () => `<div class="head rules"><div class="wrap"><div><h1>Players</h1><div class="se it gilt big">The squad</div></div><p>Everyone who has played for ${CLUB.short} in ${YEAR}. Choose a shirt to open a profile.</p></div></div>
<div class="band" style="padding-top:0;background:#11233f"><div class="wrap">${each(LINES, (line, i) => `<section class="group"><h2>${line}</h2><div class="squad">${each(PLAYERS.filter((p) => p.line === i), (p) => { const t = totals(p.id); return `<a href="#player-${p.id}">${shirt(p)}<div class="se it soft" style="font-size:17px;margin-top:10px">${p.ign}</div><div class="se nm">${p.name}</div><div class="soft">${p.pos}</div><div class="quiet small">${t.apps} appearances</div></a>`; })}</div></section>`)}</div></div>`;

const PROFILE = [['goals', 'assists', 'shots', 'passes', 'passPct', 'tackles', 'tacklePct'], ['saves', 'passes', 'passPct']];
const EARLIER = [[2030, .82, .86], [2029, .55, .74]];
V.player = (id) => {
  const p = P[id]; if (!p) return V.players();
  const t = totals(id), i = PLAYERS.indexOf(p), next = PLAYERS[(i + 1) % PLAYERS.length], prev = PLAYERS.at(i - 1), gk = p.ab === 'GK';
  const others = PLAYERS.map((q) => [q, totals(q.id)]);
  const trendKeys = gk ? ['saves', 'passes', 'passPct'] : ['ga', 'goals', 'assists', 'shots', 'passes', 'tackles'], trend = trendKeys.includes(S.trend) ? S.trend : trendKeys[0];
  const by = MONTHS.slice(0, 6).map((_, m) => totals(id, inPeriod(m))), v = by.map((x) => value(trend, x)), top = Math.max(...v, 1);
  const places = STANDINGS.map((_, m) => placing(id, m)), wins = MONTHLY.map((x, m) => x?.id === id && MONTHS[m]).filter(Boolean);
  const mine = MATCHES.filter((m) => m.rows.some((x) => x.id === id)).slice(-10).reverse();
  const strip = (k) => { const pool = others.filter(([q]) => !METRICS[k].only || METRICS[k].only(q)).map(([q, z]) => [q, value(k, z, true), METRICS[k].least?.(z) ?? true]).filter(([, x, ok]) => x !== null && ok); const me = pool.find(([q]) => q === p); if (!me) return ''; const lo = Math.min(...pool.map((x) => x[1])), hi = Math.max(...pool.map((x) => x[1])); return `<div class="strip"><span>${METRICS[k].name}</span><div class="track"${pool.length > 1 ? '' : ' style="visibility:hidden"'}>${pool.length > 1 ? each(pool, ([q, x]) => `<span class="dot ${q === p ? 'me' : ''}" style="--x:${(x - lo) / (hi - lo || 1) * 100}%" ${tip(`${q.name}\n${show(k, x, true)}`)}></span>`) : ''}</div><span class="v">${show(k, me[1], true)}</span></div>`; };
  const old = (f, g) => { const o = { apps: Math.round(t.apps * f), goals: Math.round(t.goals * f * g), assists: Math.round(t.assists * f * g), passes: Math.round(t.passes * f), tackles: Math.round(t.tackles * f * g), saves: Math.round(t.saves * f * g) }; return o; };
  const seasons = [[YEAR + ' so far', t], ...EARLIER.map(([y, f, g]) => [y, old(f, g)])], sum = (k) => seasons.reduce((a, [, x]) => a + x[k], 0), ck = ['apps', 'goals', 'assists', 'passes', 'tackles', ...(gk ? ['saves'] : [])];
  return `<section class="ident"><div class="no" aria-hidden="true">${p.no}</div><div class="wrap">${shirt(p)}
<div><div class="pager"><a class="link" href="#player-${prev.id}">${prev.name}</a><a class="link" href="#player-${next.id}">${next.name}</a></div>
<div class="se it ign" style="margin-top:14px">${p.ign}</div><h1>${p.name}</h1><p class="soft" style="font-size:18px;margin-top:8px">${p.pos}, number ${p.no}</p>
${figures([['Appearances', t.apps], ['Minutes', fmt(t.allMin)], ...(gk ? [['Saves', t.saves], ['Assists', t.assists]] : [['Goals', t.goals], ['Assists', t.assists]]), ['Matches won', fmt(t.wins / t.apps * 100) + '%']])}</div></div></section>
<div class="band"><div class="wrap stack">
<div class="cols even"><section class="plate panel"><h2 style="font-size:30px;margin-bottom:18px">Where they played</h2><div class="pitch">${pitchLines()}<div class="zones">${each(t.lines, (n, j) => `<div style="--a:${(n / t.apps * .62).toFixed(2)}" ${tip(`${LINES[j]}\n${count(n, 'appearance')}`)}>${n ? `<b>${n / t.apps < .01 ? '<1' : fmt(n / t.apps * 100)}%</b>${['Goal', 'Defence', 'Midfield', 'Attack'][j]}` : ''}</div>`)}</div></div><p class="quiet small" style="margin-top:14px">Share of ${t.apps} appearances by area, attacking left to right.</p></section>
<section class="plate panel"><h2 style="font-size:30px;margin-bottom:12px">Against the squad</h2><div>${each(PROFILE[+gk], strip)}</div><p class="quiet small" style="margin-top:14px">${evidence} Counts per 90 minutes. The gold dot is ${p.name}, the others are the rest of the squad. Roles differ, so a low mark is not a fault.</p></section></div>
<div class="cols"><section class="plate panel"><div class="sec" style="margin-bottom:0"><h2 style="font-size:30px">Month by month</h2>${select('trend', trendKeys.map((k) => [k, METRICS[k].name]), 'Statistic')}</div>
<div class="colchart" role="img" aria-label="${METRICS[trend].name}: ${MONTHS.slice(0, 6).map((n, m) => `${n} ${show(trend, v[m])}, ${coverage(by[m])}`).join(', ')}">${each(v, (x, m) => `<div ${tip(`${MONTHS[m]}: ${show(trend, x)}\n${coverage(by[m])}`)}><span>${show(trend, x)}</span><i style="--h:${(x || 0) / top * 78}%"></i></div>`)}</div><div class="colfoot" aria-hidden="true">${each(by, (x, m) => `<div>${MONTHS[m].slice(0, 3)}<br><span class="quiet">${x.counted}/${x.apps} <em>counted</em></span></div>`)}</div></section>
<section class="plate panel"><h2 style="font-size:30px">Awards</h2><h3 style="margin-top:18px">Ballon d’Or monthly rankings</h3><div class="trail">${each(places, (n, m) => `<div ${tip(STANDINGS[m] ? (n ? `${ord(n)} after ${MONTHS[m]}` : `Outside the top ten after ${MONTHS[m]}`) : 'No update was released for March')}><small>${MONTHS[m].slice(0, 3)}</small><b class="${n === 1 ? 'gilt' : ''}" style="margin-inline:auto">${n || '–'}</b></div>`)}</div><p class="quiet small">${places.some((n) => !n) ? 'A dash means outside the top ten, or no update in March.' : ''}</p>
<h3 style="margin-top:22px">Player of the Month</h3><p class="soft" style="margin-top:4px">${wins.length ? listing(wins) + ' ' + YEAR : `Not yet in ${YEAR}`}</p><a class="link" href="#ballon-dor">Open the awards center</a></section></div>
</div></div>
<div class="band pale"><div class="wrap stack">
${section('Career', `<div class="scroll"><table><thead><tr><th scope="col">Season</th>${each(ck, (k) => `<th scope="col">${{ apps: 'Appearances', passes: 'Passes completed', tackles: 'Tackles won' }[k] || cap(k)}</th>`)}</tr></thead><tbody>${each(seasons, ([y, x]) => `<tr><td class="name">${y}</td>${each(ck, (k) => `<td>${fmt(x[k])}</td>`)}</tr>`)}<tr style="font-weight:700"><td class="name">Total</td>${each(ck, (k) => `<td>${fmt(sum(k))}</td>`)}</tr></tbody></table></div>`, `${YEAR} rests on ${coverage(t)}. Earlier seasons are invented.`)}
${section('Recent matches', `<div class="scroll"><table><thead><tr><th scope="col">Match</th><th scope="col">Result</th><th class="l" scope="col">Played as</th>${each(gk ? ['Saves', 'Passes'] : ['Goals', 'Assists', 'Shots', 'Passes', 'Tackles'], (h) => `<th scope="col">${h}</th>`)}<th class="l" scope="col">Evidence</th></tr></thead><tbody>${each(mine, (m) => { const x = m.rows.find((y) => y.id === id), f = (a) => (x.state === 'withheld' ? '–' : a); return `<tr><td class="name"><a class="pn" href="#match-${m.n}">${crest(m.opp.crest, 24)}<span>${m.opp.name}<br><span class="quiet small">${when(m)}</span></span></a></td><td><span style="display:inline-flex;gap:12px;align-items:center">${m.gf}–${m.ga} ${res(m.res)}</span></td><td class="l">${SLOTS[x.slot][0]}</td>${each(gk ? [x.saves, `${x.passes} of ${x.passTry}`] : [x.goals, x.assists, x.shots, `${x.passes} of ${x.passTry}`, `${x.tackles} of ${x.tackleTry}`], (a) => `<td>${f(a)}</td>`)}<td class="l">${state(x.state)}</td></tr>`; })}</tbody></table></div>`)}
</div></div>`;
};

/* Statistics */
const PER = [['total', 'Totals'], ['p90', 'Per 90 minutes']];
V.statistics = () => {
  const per = S.per === 'p90', cols = ['goals', 'assists', 'ga', 'shots', 'conv', 'passes', 'passPct', 'tackles', 'tacklePct', 'saves'];
  const rows = PLAYERS.filter((p) => S.line === 'all' || p.line === +S.line).map((p) => ({ p, t: totals(p.id, inPeriod(S.period)) })).filter((r) => r.t.apps);
  const val = (r, k) => (k === 'name' ? r.p.name : k === 'apps' ? r.t.apps : k === 'min' ? r.t.allMin : METRICS[k].only && !METRICS[k].only(r.p) ? null : value(k, r.t, per));
  rows.sort((a, b) => { const x = val(a, S.sort), y = val(b, S.sort); return x === null ? 1 : y === null ? -1 : (x < y ? -1 : x > y ? 1 : 0) * S.dir; });
  const best = Math.max(...rows.map((r) => +val(r, S.sort) || 0));
  const th = (k, n) => `<th scope="col"${S.sort === k ? ` aria-sort="${S.dir < 0 ? 'descending' : 'ascending'}"` : ''}><button type="button" id="h-${k}" data-sort="${k}">${n}</button></th>`;
  const td = (r, k, text) => `<td${S.sort === k ? ` class="on" style="--w:${(+val(r, k) || 0) / best * 100}%"` : ''}>${text}</td>`;
  const opts = ['goals', 'assists', 'shots', 'passes', 'passPct', 'tackles', 'tacklePct'].map((k) => [k, METRICS[k].name]);
  return `<div class="head rules"><div class="wrap"><div><h1>Statistics</h1><div class="se it gilt big">${S.period === 'all' ? 'Season' : MONTHS[S.period]} ${YEAR}</div></div><div class="controls">${chips('per', PER, 'Totals or rates')}${select('period', PERIODS, 'Period')}${select('line', [['all', 'All positions'], ...LINES.map((n, i) => [i, n])], 'Usual position')}</div></div></div>
<div class="band pale" style="padding-top:40px"><div class="wrap stack">
<section><div class="scroll"><table><caption class="vh">Squad statistics. Choose a column heading to sort.</caption><thead><tr>${th('name', 'Player')}${th('apps', 'Played')}${th('min', 'Minutes')}${each(cols, (k) => th(k, { ga: 'G + A', conv: 'Shot %', passes: 'Passes', passPct: 'Pass %', tackles: 'Tackles', tacklePct: 'Tackle %' }[k] || METRICS[k].name))}<th scope="col">Counted</th></tr></thead><tbody>${each(rows, (r) => `<tr><td class="name">${personCell(r.p)}</td>${td(r, 'apps', r.t.apps)}${td(r, 'min', fmt(r.t.allMin))}${each(cols, (k) => td(r, k, METRICS[k].only && !METRICS[k].only(r.p) ? '' : show(k, val(r, k), per)))}<td class="quiet">${r.t.counted} of ${r.t.apps}</td></tr>`)}</tbody></table></div>
<p class="quiet small" style="margin-top:16px;max-width:680px">Played and minutes include every appearance. Action totals and rates use only the counted subset shown at right. Passes and tackles are the successful ones. Shot % is the share of shots scored. ${evidence}</p></section>
${section('How the squad plays', scatter(opts), 'Whole squad for this period, regardless of table filters. Counts per 90 minutes and percentages.', `<div class="controls">${select('sy', opts, 'Up')}${select('sx', opts, 'Across')}</div>`)}
</div></div>`;
};
const ticks = (max) => { const raw = max / 4, mag = 10 ** Math.floor(Math.log10(raw || 1)), step = [1, 2, 2.5, 5, 10].map((x) => x * mag).find((x) => x >= raw); return { step, top: Math.ceil(max / step) * step }; };
function scatter() {
  const pts = PLAYERS.map((p) => { const t = totals(p.id, inPeriod(S.period)); return { p, x: value(S.sx, t, true), y: value(S.sy, t, true) }; }).filter((q) => q.x !== null && q.y !== null);
  const X = ticks(Math.max(...pts.map((q) => q.x), .1)), Y = ticks(Math.max(...pts.map((q) => q.y), .1)), u = (k) => (METRICS[k].rate ? '%' : '');
  const grid = (T, k, f) => each(Array.from({ length: Math.round(T.top / T.step) + 1 }, (_, i) => i * T.step), (v) => f(v / T.top * 100, +v.toFixed(2) + u(k)));
  return `<figure><figcaption class="small soft">${METRICS[S.sy].name}</figcaption><div class="plot" id="plot">${grid(Y, S.sy, (a, n) => `<span class="g h" style="bottom:${a}%"></span><span class="tk" style="right:calc(100% + 9px);bottom:calc(${a}% - 9px)">${n}</span>`)}${grid(X, S.sx, (a, n) => `<span class="g v" style="left:${a}%"></span><span class="tk" style="left:${a}%;top:calc(100% + 8px);translate:-50%">${n}</span>`)}
${each(pts, (q) => `<a class="pt" href="#player-${q.p.id}" aria-label="${q.p.name}: ${METRICS[S.sx].name} ${show(S.sx, q.x, true)}, ${METRICS[S.sy].name} ${show(S.sy, q.y, true)}" style="left:${q.x / X.top * 100}%;bottom:calc(${q.y / Y.top * 100}% - 8px)" ${tip(`${q.p.name}, ${q.p.pos.toLowerCase()}\n${METRICS[S.sx].name}: ${show(S.sx, q.x, true)}\n${METRICS[S.sy].name}: ${show(S.sy, q.y, true)}`)}></a>`)}${each(pts, (q) => `<span class="lb" aria-hidden="true" data-x="${q.x / X.top}" data-y="${q.y / Y.top}">${q.p.name}</span>`)}</div><div class="small soft" style="text-align:right;margin-top:-20px">${METRICS[S.sx].name}</div></figure>`;
}

/* Leaderboards */
V.leaderboards = () => {
  const k = S.board, per = S.cmp === 'p90' && !METRICS[k].rate, q = METRICS[k];
  const rows = PLAYERS.filter((p) => !q.only || q.only(p)).map((p) => ({ p, t: totals(p.id, inPeriod(S.lbPeriod)) })).filter((r) => r.t.counted >= (S.lbPeriod === 'all' ? 10 : 3) && (S.lbPeriod !== 'all' || (q.least?.(r.t) ?? true)))
    .map((r) => ({ ...r, v: value(k, r.t, per) })).filter((r) => r.v !== null).sort((a, b) => b.v - a.v).slice(0, 10);
  const shown = rows.map((r) => show(k, r.v, per)), max = rows[0]?.v || 1;
  return `<div class="head rules"><div class="wrap"><div><h1>Leaderboards</h1><div class="se it gilt big">${q.name}</div><p>These example filters do not decide award eligibility. Uneven coverage can distort the order. ${evidence}</p></div>
<div class="controls">${chips('cmp', PER, 'Totals or rates')}${select('lbPeriod', PERIODS, 'Period')}</div></div>
<div class="wrap" style="padding-top:0">${chips('board', Object.entries(METRICS).filter(([x]) => x !== 'saves').map(([x, m]) => [x, m.name]), 'Statistic')}</div></div>
<div class="band"><div class="wrap">${rows.length ? `<ol class="ranks">${each(rows, (r, i) => { const rank = shown.indexOf(shown[i]) + 1, tie = shown.filter((x) => x === shown[i]).length > 1; return `<li class="plate ${i ? '' : 'first'}"><div class="g"><div class="cut">${shirt(r.p)}</div><div class="rk" aria-label="Rank ${rank}${tie ? ', shared' : ''}">${rank}</div><div><div class="se it soft">${r.p.ign}</div><a class="se nm" href="#player-${r.p.id}">${r.p.name}</a><div class="quiet small">${tie ? 'Level, ' : ''}${r.t.counted} of ${r.t.apps} counted</div></div><div class="meter" ${tip(`${r.p.name}: ${shown[i]}`)}><i style="--w:${r.v / max * 100}%"></i></div><div class="val">${shown[i]}</div></div></li>`; })}</ol>` : '<div class="plate panel blank"><p class="se">Not enough appearances</p><p class="soft">Nobody meets this example’s filters.</p></div>'}
<p class="quiet small" style="margin-top:22px">This example uses at least ${S.lbPeriod === 'all' ? 'ten' : 'three'} counted appearances.${q.note && S.lbPeriod === 'all' ? ` ${q.note}.` : ''}</p></div></div>`;
};

/* Compare */
V.compare = () => {
  const [a, b] = [P[S.a], P[S.b]], [x, y] = [totals(a.id), totals(b.id)], per = S.cmp === 'p90';
  const ks = ['goals', 'assists', 'shots', 'conv', 'passes', 'passPct', 'tackles', 'tacklePct', ...(a.ab === 'GK' || b.ab === 'GK' ? ['saves'] : [])];
  const who = (list, n) => list.filter((m) => [S.a, S.b].filter((id) => m.rows.some((r) => r.id === id)).length === n), both = record(who(MATCHES, 2)), all = record(MATCHES);
  const pickers = (key, not) => select(key, PLAYERS.filter((p) => p.id !== not).map((p) => [p.id, p.name]), 'Player');
  const side = (p, key, not) => `<div class="side">${shirt(p, 'a')}<div><div class="se it soft" style="font-size:21px">${p.ign}</div><div class="se nm">${p.name}</div><div class="soft">${p.pos}</div><span class="bar-k"></span>${pickers(key, not)}</div></div>`;
  const row = (n, p, q, f) => { const max = Math.max(p || 0, q || 0) || 1; return `<div class="duo"><b class="${q !== null && p > q ? 'hi' : ''}">${f(p)}</b><i style="--w:${(p || 0) / max * 100}%"></i><span>${n}</span><i class="b" style="--w:${(q || 0) / max * 100}%"></i><b class="${p !== null && q > p ? 'hi' : ''}">${f(q)}</b></div>`; };
  const mm = MONTHS.slice(0, 6).map((_, m) => [value('ga', totals(a.id, inPeriod(m))), value('ga', totals(b.id, inPeriod(m)))]), top = Math.max(...mm.flat(), 1);
  return `<div class="head rules"><div class="wrap" style="display:block"><h1 style="margin-bottom:18px">Compare players</h1><div class="versus">${side(a, 'a', S.b)}<div class="mid"><span class="gilt" style="margin:auto">v</span><button type="button" id="swap" data-swap>Swap sides</button></div>${side(b, 'b', S.a)}</div></div></div>
<div class="band"><div class="wrap stack"><section class="plate panel"><div class="sec"><h2 style="font-size:30px">Side by side</h2>${chips('cmp', PER, 'Totals or rates')}</div>
${row('Appearances', x.apps, y.apps, fmt)}${row('Minutes', x.allMin, y.allMin, fmt)}${each(ks, (k) => row(METRICS[k].name, value(k, x, per), value(k, y, per), (v) => show(k, v, per)))}
<p class="quiet small" style="margin-top:16px">${a.line === b.line ? '' : `${a.name} and ${b.name} usually play in different parts of the team, so expect different numbers. `}${a.name}: ${coverage(x)}. ${b.name}: ${coverage(y)}. ${evidence}</p></section>
<div class="cols even"><section class="plate panel"><h2 style="font-size:30px">Goals and assists by month</h2><div style="margin-top:12px">${keys(['var(--us)', a.name], ['var(--them)', b.name])}</div><div class="colchart">${each(mm, ([p, q], m) => `<div ${tip(`${MONTHS[m]}\n${a.name}: ${show('ga', p)}\n${b.name}: ${show('ga', q)}`)}><span style="display:flex;gap:2px;align-items:flex-end;height:100%;width:100%;justify-content:center"><i style="--h:${(p || 0) / top * 94}%;width:18px"></i><i style="--h:${(q || 0) / top * 94}%;width:18px;background:var(--them)"></i></span></div>`)}</div><div class="colfoot">${each(MONTHS.slice(0, 6), (n) => `<div>${n.slice(0, 3)}</div>`)}</div></section>
<section class="plate panel"><h2 style="font-size:30px;margin-bottom:20px">On the pitch together</h2>${figures([['Matches', both.n], ['Won', both.n ? fmt(both.W / both.n * 100) + '%' : '–'], ['Goals for', both.gf], ['Against', both.ga]])}<p class="soft" style="margin-top:24px">${CLUB.short} have won ${fmt(all.W / all.n * 100)}% of all their matches this season. Who else played, and against whom, also shapes these results.</p></section></div></div></div>`;
};

/* Player of the Month */
// Illustrative competitive appearances only. This does not determine award eligibility.
const competitive = (q) => q.kind === 'League' || q.kind === 'Playoff';
V.potm = () => {
  const m = +S.potm, w = MONTHLY[m], nav = months('potm', (v) => (MONTHLY[v] ? P[MONTHLY[v].id].name : 'Not awarded'));
  const past = `<div class="band pale"><div class="wrap">${section(`The year so far`, `<div class="past">${each(MONTHLY, (x, i) => `<button type="button" id="past-${i}" class="plate ${x ? 'silverplate' : 'none'}" data-set="potm:${i}" data-top><span class="g"><span class="cut">${x ? shirt(P[x.id]) : ''}</span><span><span class="se it" style="display:block;font-size:19px">${MONTHS[i]}</span><span class="se" style="display:block;font-size:25px;line-height:1.15;font-weight:500;${x ? 'text-transform:uppercase' : ''}">${x ? P[x.id].name : 'Not awarded'}</span></span></span></button>`)}</div>`, 'Choose a month to open it. March illustrates a month without an award.')}</div></div>`;
  if (!w) return `<section class="month"><div class="wrap">${nav}<div class="stage" style="min-height:440px"><div><h1>Player of the Month</h1><div class="se it gilt big">${MONTHS[m]} ${YEAR}</div><h2 style="margin-top:34px">Not awarded</h2><p class="soft" style="font-size:18px;max-width:460px;margin-top:12px">In this illustration, the leading performances in ${MONTHS[m]} could not be separated with confidence, so no one was chosen. This example leaves the timing of a final decision open.</p></div></div></div></section>${past}`;
  const month = (q) => competitive(q) && q.m === m;
  const p = P[w.id], t = totals(p.id, month), rest = totals(p.id, (q) => competitive(q) && q.m !== m && q.m < 6), gk = p.ab === 'GK';
  const ks = p.line === 1 ? ['tackles', 'tacklePct', 'passes', 'passPct'] : p.line === 2 ? ['ga', 'passes', 'passPct', 'tackles'] : ['goals', 'assists', 'shots', 'conv'];
  const lead = p.line === 1 ? `${p.name} recorded ${t.tackles} illustrative tackle wins in ${count(t.counted, 'counted match', 'counted matches')} and completed ${fmt(value('passPct', t))}% of passes.` : `${p.name} scored ${count(t.goals, 'goal')} and set up ${count(t.assists, 'more', 'more')} in ${count(t.counted, 'counted match', 'counted matches')}.`;
  const place = placing(p.id, m);
  return `<section class="month"><div class="wrap">${nav}<div class="stage"><div><h1 style="margin-top:30px">Player of the Month</h1><div class="se it gilt big">${MONTHS[m]} ${YEAR}</div>
<div><a class="se nm" href="#player-${p.id}">${p.name}</a><div class="se it ign">${p.ign}</div><p style="font-size:18px;margin-top:4px">${p.pos}</p></div>
<p class="soft" style="font-size:18px;max-width:460px;margin-top:22px">Fictional selection. These figures describe play, not why anyone won. ${lead}</p></div>
<div class="prize"><img src="pentagon.webp" alt="">${shirt(p)}</div></div>
<p class="soft small" style="margin-top:24px">League and playoffs only. Actions use ${coverage(t)} this month and ${coverage(rest)} in other months. Tackles lack a cross-check and evidence on saves conflicts.</p><div style="margin-top:20px">${figures([['Appearances', t.apps], ['Minutes', fmt(t.allMin)], ...(gk ? [['Saves', t.saves]] : [['Goals', t.goals], ['Assists', t.assists]]), ['Tackles won', t.tackles], ['Pass completion', fmt(value('passPct', t)) + '%']])}</div></div></section>
<div class="band" style="--band:#33101c"><div class="wrap"><div class="cols even" style="gap:44px">
<section><h2 style="font-size:34px;margin-bottom:22px">${MONTHS[m]} against the rest of the season</h2><div class="pairs">${each(ks, (k) => { const u = value(k, t, true), v = value(k, rest, true), max = Math.max(u, v) || 1; return `<div><h3>${METRICS[k].name}${METRICS[k].rate ? '' : ' per 90'}</h3><div class="ln now"><span>${MONTHS[m]}</span><i style="--w:${u / max * 100}%"></i><b>${show(k, u, true)}</b></div><div class="ln"><span>Other months</span><i style="--w:${v / max * 100}%"></i><b>${show(k, v, true)}</b></div></div>`; })}</div></section>
<section><h2 style="font-size:34px;margin-bottom:22px">Also considered</h2><div class="short">${each(w.others, (id) => { const o = P[id], z = totals(id, month); return `<a class="plate" href="#player-${id}"><span class="g"><span class="cut">${shirt(o)}</span><span><span class="se" style="font-size:25px;font-weight:500;text-transform:uppercase;display:block;line-height:1.15">${o.name}</span><span class="soft">${o.ab === 'GK' ? `${z.saves} saves` : o.line === 1 ? `${z.tackles} tackles won` : `${count(z.goals, 'goal')}, ${count(z.assists, 'assist')}`} · ${z.counted} of ${z.apps} counted</span></span></span></a>`; })}</div>
<p class="soft" style="margin-top:22px;max-width:520px">The fictional shortlist covers only ${MONTHS[m]}. ${place === 1 ? `${p.name} also leads the Ballon d’Or rankings, which follow the whole year.` : place ? `${p.name} stands ${ord(place)} in the Ballon d’Or rankings, which follow the whole year.` : `The Ballon d’Or rankings follow the whole year.`}</p><a class="link" href="#ballon-dor">Open the rankings</a></section></div></div></div>${past}`;
};

/* Design system */
V.design = () => {
  const sw = (list) => `<div class="sw">${each(list, ([k, n, u]) => `<div><i style="--k:${k}"></i><b>${n}</b><br><span class="soft">${u}</span></div>`)}</div>`;
  const long = { id: 'rook', name: 'Featherstonehaugh', no: 21, ab: 'LB', pos: 'Left back', kit: 'kit' }, blank = { id: 'rook', name: 'Marrow', no: 0, ab: '', pos: '', kit: 'kit' };
  const plate = (cls, a, b) => `<div class="plate ${cls}" style="--pt:40px;height:104px;width:100%;display:block"><div style="display:grid;align-content:center;height:100%;padding-left:58px"><span class="se" style="font-size:25px;font-weight:500">${a}</span><span class="small">${b}</span></div></div>`;
  return `<div class="head rules"><div class="wrap"><div><h1>ClubMetrics</h1><div class="se it gilt big">Design system</div><p>The approved awards look, extended to every page. Decoration fades as the numbers take over.</p></div></div></div>
<div class="band"><div class="wrap stack">
${section('Three levels of decoration', `<div class="tier">${each([['Awards', 'Gold ball or silver pentagon, filled metal plates, very large italic numerals, a full page of atmosphere.', 'ballon-dor', 'Ballon d’Or, Player of the Month'], ['Headers', 'A stadium or a shirt, one line of gold italic, thin side lines. One screen at most.', 'club', 'Club, player, match, section titles'], ['Working areas', 'Flat panels and pale tables in a plain sans. Gold marks one thing: the sorted column, our club or the chosen player.', 'statistics', 'Tables, charts, filters']], ([n, d, h, u]) => `<a class="plate panel" href="#${h}"><h3 class="se" style="font-size:27px;font-weight:400">${n}</h3><p class="soft" style="margin:10px 0 14px">${d}</p><span class="small" style="color:var(--gold-ink)">${u}</span></a>`)}</div>`)}
${section('Color', sw([['#081222', 'Night', 'App frame'], ['#0a162b', 'Navy', 'Page headers'], ['#11233f', 'Navy, middle', 'Panels'], ['#1d3b63', 'Navy, light', 'Plates'], ['linear-gradient(100deg,#fff4d8,#e3c288 38%,#b98d4c 72%,#f0d9a8)', 'Champagne gold', 'One line per page'], ['#f1f1ee', 'Pale ground', 'Long tables'], ['#7d2640', 'Claret', 'Player of the Month only'], ['linear-gradient(100deg,#fff,#cfd3dc 36%,#8f95a5 70%,#e9ebf0)', 'Silver', 'Player of the Month only'], ['#c4923f', 'Chart gold', 'Our club, first player'], ['#4f8fd0', 'Chart blue', 'Opponent, second player'], ['#8fdcb8', 'Up', 'Wins, rises'], ['#f7a08c', 'Down', 'Losses, falls']]), 'The gold and blue pair stays apart for color-blind readers. Results always carry a letter, and movement always has an arrow.')}
${section('Type', `<div class="cols even"><div class="plate panel"><div class="se caps" style="font-size:clamp(38px,5vw,54px);line-height:1.1;font-weight:500">Thornhall</div><div class="se it" style="font-size:26px;color:var(--gold-ink)">ThornhallTwice</div><p class="soft" style="margin-top:14px">Bodoni Moda for names, titles, scores and large figures. The in-game name is always the loudest thing about a person.</p></div><div class="plate panel"><div style="font-size:24px;font-weight:600">Passes completed, per 90 minutes</div><div class="n" style="font-size:24px">31.4 &nbsp; 28.9 &nbsp; 11.7</div><p class="soft" style="margin-top:14px">Hanken Grotesk for everything people read or compare. Table digits share one width so columns line up. Nothing is smaller than 13 pixels.</p></div></div>`)}
${section('Plates', `<div class="cols even" style="row-gap:20px">${plate('goldplate', 'Gold plate', 'Ballon d’Or rank 1, and links to it')}${plate('silverplate', 'Silver plate', 'Player of the Month')}${plate('', 'Navy plate', 'A ranked person or a result')}<div class="plate panel" style="display:grid;align-content:center;height:104px;padding-block:0"><span class="se" style="font-size:25px">Square panel</span><span class="small soft">Charts and working areas</span></div></div>`, 'A point on the left means a person or a result. Clipped right corners tie everything together.')}
${section('Shirts', `<div class="demo" style="gap:32px">${each([[P.rook, 'Outfield'], [P.hallgate, 'Goalkeeper'], [long, 'Long name'], [blank, 'Facts unknown']], ([p, n]) => `<figure style="width:170px">${shirt(p)}<figcaption class="small soft" style="text-align:center">${n}</figcaption></figure>`)}<figure style="width:170px"><span class="ghost" style="display:grid;place-items:center;width:74px;height:74px;margin:48px auto;border:1.5px dashed #a9c4c8;border-radius:50%">AI</span><figcaption class="small soft" style="text-align:center">AI teammate</figcaption></figure></div>`, 'A shirt stands for a person. Long names shrink to fit. Missing facts stay visibly blank.')}
${section('When data is missing', `<div class="tier"><div class="plate panel"><h3>Evidence marks</h3><div style="display:grid;gap:12px;margin-top:14px">${each([['counted', 'Included in mock totals. Personal credit is unverified.'], ['disputed', 'Sources differ. Shown for the match only.'], ['withheld', 'No reliable counts. Shown as a dash.']], ([s, d]) => `<div>${state(s)}<div class="small quiet">${d}</div></div>`)}</div></div><div class="plate panel"><h3>Loading</h3><div class="sk" style="width:55%;height:26px"></div><div class="sk"></div><div class="sk" style="width:82%"></div><div class="sk" style="width:68%"></div><p class="small quiet" style="margin-top:18px">Keeps the shape of what is coming.</p></div><div class="plate panel"><h3>Nothing, or an error</h3><p class="soft" style="margin-top:14px">No matches are stored for March yet.</p><p class="soft" style="margin-top:14px">The club’s data could not be loaded. Try again.</p><p class="small quiet" style="margin-top:18px">Say what happened and what still works.</p></div></div>`)}
</div></div>
<div class="band pale"><div class="wrap">${section('What is real', `<dl class="groups">${each(Object.keys(GROUPS), (g) => `<div><dt>${statusTag(g)}</dt><dd>${GROUPS[g][1]}</dd></div>`)}</dl>${each(STATUS, ([, name, list]) => `<h3 class="st-page">${name}</h3>${statusRows(list)}`)}`, 'The look is approved. Building any of it is a separate decision, and every name and number is invented.')}</div></div>`;
};
