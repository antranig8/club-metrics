// What stands behind each feature in the mockup. The README explains the four groups and repeats this list.
const GROUPS = {
  ready: ['Supported', 'The private application already shows this, or it follows directly from what it shows.'],
  data: ['Waits for data', 'EA’s data cannot support this reliably yet.'],
  decision: ['Waits for a decision', 'Needs the owner’s decision or an approved judging method.'],
  art: ['Illustration only', 'Invented for the concept. Nothing supplies it or defines it.'],
};
const STATUS = [
  ['club', 'Club overview', [
    ['Results, goals, form, latest matches, possible gaps', 'ready', 'Built. Results stay apart for league, playoff and friendly matches. Form shows the latest 15 of any kind, as history only.'],
    ['Clean sheets for the club', 'ready', 'Built. Counts only matches with a stored score.'],
    ['Season leaders', 'decision', 'Player totals, decision 3.'],
    ['Tackles won', 'data', 'No reliable cross-check.'],
    ['Award plates', 'decision', 'Scoring prerequisites and a release.'],
    ['Who appears in the header', 'decision', 'No rule for choosing people. Minutes are only the concept’s choice.'],
  ]],
  ['match', 'Match center and match page', [
    ['Score, opponent, date, competition', 'ready', 'Results can be uncertain or missing. The concept always knows them.'],
    ['Month, competition and result filters', 'ready', 'Built.'],
    ['Goals, assists, shots and passes for each player', 'ready', 'EA’s two sources can be compared. Whose actions they were is unverified.'],
    ['Recorded time', 'ready', 'Where available. The mockup assumes known minutes.'],
    ['EA’s rating and man of the match', 'decision', 'Already displayed on synthetic data. Real use awaits decision 4. Never average ratings or infer the award from them.'],
    ['Tackles and saves', 'data', 'Tackles have no working cross-check. The evidence on saves conflicts.'],
    ['Team numbers for both sides', 'data', 'Teammates controlled by the game have no rows, so sums of players miss their actions.'],
    ['AI teammate goals and unattributed goals', 'data', 'A gap between the score and the players’ goals has several possible causes.'],
    ['Line-up and “Played as”', 'data', 'EA gives a broad role, not a place on the pitch.'],
    ['Headline and written match report', 'art', 'Sentences made from invented numbers. No rules exist for what a report may claim.'],
    ['Opponent crests', 'art', 'Drawn for the concept.'],
  ]],
  ['player', 'Players and profiles', [
    ['Name, appearances, recorded time, match log', 'ready', 'The same limits as the match page.'],
    ['Share of appearances by broad role', 'ready', 'Built with four areas. The concept draws exact positions, which wait for data.'],
    ['Shirt number', 'ready', 'Built. The owner supplies it.'],
    ['Exact position, separate in-game name', 'data', 'Need a squad list kept by the owner.'],
    ['Season totals, rates, monthly trend, squad comparison', 'decision', 'Player totals, decision 3. Tackles and saves also wait for data.'],
    ['Tackles, tackle success and saves', 'data', 'As on the match page.'],
    ['Award history', 'decision', 'Scoring prerequisites and a release.'],
    ['Earlier seasons in the career table', 'art', 'Made by scaling this season. Collection began in December 2026.'],
  ]],
  ['statistics', 'Statistics, leaderboards and comparison', [
    ['Squad table, rates, scatter chart', 'decision', 'Player totals, decision 3. The application does not sort people by a statistic.'],
    ['Leaderboards', 'decision', 'Player totals, decision 3.'],
    ['Side-by-side comparison, results together', 'decision', 'Player totals, decision 3. The application excludes comparisons today.'],
    ['Tackles, tackle success and saves', 'data', 'As on the match page.'],
    ['Minimum of ten or three appearances, 15 shots or tackles', 'art', 'Placeholder limits. Nobody has approved a number.'],
  ]],
  ['ballon-dor', 'Ballon d’Or', [
    ['The page, without standings', 'ready', 'Built. The board, month strip, chart and monthly cards are empty. It shows the current squad on equal plates, and says why nobody is ranked, what was approved and what is missing.'],
    ['Standings, movement, history', 'decision', 'The look is approved. The placings are invented. Scoring prerequisites and a release.'],
    ['Share graphics', 'decision', 'Sharing names outside the application needs its own decision. Export is not designed.'],
    ['A season from January to December', 'art', 'The start and cutoff of the annual window are open.'],
  ]],
  ['potm', 'Player of the Month', [
    ['The chosen player, or no award', 'decision', 'Scoring prerequisites and a release. Sharing, release date and the length of a deferral are open.'],
    ['Figures, comparison with other months', 'decision', 'Player totals, decision 3. Only league and playoff matches appear here. Figures do not determine merit.'],
    ['Tackles and saves', 'data', 'As on the match page.'],
    ['“Also considered” and selection narrative', 'art', 'No rule says which contenders or reasons may be shown.'],
  ]],
  ['design', 'Whole application', [
    ['Evidence marks', 'ready', 'Real evidence has more states. Counted only marks inclusion in mock totals.'],
    ['Loading, empty and error states', 'ready', 'Drawn as examples. The application has its own.'],
    ['Shot maps, heat maps, passing networks', 'data', 'EA does not supply them. Left out on purpose.'],
    ['Hosted use', 'ready', 'Approved for the owner only, behind Vercel’s login.'],
    ['Sign-in page', 'ready', 'Exists for APP_LOGIN=key. Not designed.'],
  ]],
];
const statusTag = (g) => `<b class="st st-${g}">${GROUPS[g][0]}</b>`;
const statusRows = (list) => `<ul class="status">${each(list, ([name, g, note]) => `<li>${statusTag(g)}<span><strong>${name}</strong> ${note}</span></li>`)}</ul>`;
