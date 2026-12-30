# Application design system

**2026-12-27 · Look approved by the owner. Building the Supported features is authorized.**
This is the visual foundation for all of ClubMetrics. It extends the approved
[awards center](../awards-center/README.md), whose Ballon d'Or page stays as approved, and adds the
distinct Player of the Month page. Approval covers the look, not the features shown.
The mockup is separate. It reads no database and calls no API. The Supported features are
[built into the application](#what-is-built).
Every name, club, shirt, result and number is fictional.

## Open the mockup

From the repository root:

```powershell
python -m http.server 8792 --bind 127.0.0.1 --directory docs
```

Open <http://127.0.0.1:8792/app-design/mockup/>. Fonts load from Google Fonts, so the preview
needs a connection for the right lettering.

| Section | Address | Shows |
|---|---|---|
| Club overview | `#club` | Stadium header, season figures, form, latest results, trends |
| Match center | `#matches`, `#match-99` | Months and filters, then a scoreboard, line-up, player numbers and comparison |
| Player profiles | `#players`, `#player-quillon` | Shirt header, positions, charts, season and match log |
| Statistics | `#statistics` | Sortable table with filters and coverage |
| Leaderboards | `#leaderboards` | One measure at a time, with the counted appearances behind it |
| Comparison | `#compare` | Two players side by side |
| Ballon d'Or | `#ballon-dor` | The approved page, loaded from its own file and not edited |
| Player of the Month | `#player-of-the-month` | Claret and silver, one player or none each month |
| Design system | `#design` | Colors, type, plates, shirts, missing-data states, what the data supports |

[data.js](mockup/data.js) invents one season of 99 matches from a fixed seed. Current season totals use
those rows. Earlier seasons, standings and award choices are invented. [approved.js](mockup/approved.js)
fetches the approved page into an isolated part of the document. A change to the approved file
shows up here without copying it.

## Rules

**Decoration fades as the numbers take over.**

| Level | Where | Allowed |
|---|---|---|
| Awards | Ballon d'Or, Player of the Month | Trophy artwork, metal plates, very large italic numerals |
| Headers | Club, player, match and section titles | A stadium or a shirt, one line of gold italic, thin side lines |
| Working areas | Tables, charts, filters | Flat panels and a plain sans. Gold marks the sorted column, our club or the chosen player. |

- Colors, type and shirts come from the [approved tokens](../awards-center/README.md#what-to-keep).
  New ones are at the top of [styles.css](mockup/styles.css).
- Claret and silver belong to Player of the Month only.
- A pointed plate means a ranked person or a result. Charts sit on square panels.
- Chart gold and chart blue always mean our club and the opponent, or first and second player.
- Results and movement always carry a letter or an arrow as well as a color.
- Show the appearance coverage behind totals. Counted, disputed and withheld rows look different.
- EA's rating appears per match, labelled as EA's. It is never averaged.

The stadium and the silver pentagon were drawn in code for this project, in [art/](art/). No
photo, official logo or trophy image is used.

## What is real

Nothing in this mockup is production code. Only features marked Supported may be built from stored
data without a new data source or judging decision, and building any of them still needs the owner's
go-ahead. The owner gave it for Supported features on 2026-12-27.
[Decision 2](../private-app.md#decisions-needed), telling the squad, is still open.

| Status | Meaning |
|---|---|
| Supported | The private application already shows this, or it follows directly from what it shows. |
| Waits for data | EA's data cannot support this reliably yet. See the [inventory](../data-inventory.md). |
| Waits for a decision | Needs the owner's decision or an approved judging method. |
| Illustration only | Invented for the concept. Nothing supplies it or defines it. |

Each page of the mockup has the same list at its foot, under "What is real on this page". The
Ballon d'Or page is the exception, so that it stays as approved. Its entries are on `#design`.
When a status changes, update [status.js](mockup/status.js) and this section together.

**Club overview**

| Feature | Status | Why |
|---|---|---|
| Results, goals, form, latest matches, possible gaps | Supported | Built. Results stay apart for league, playoff and friendly matches. Form shows the latest 15 of any kind, as history only. |
| Clean sheets for the club | Supported | Built. Counts only matches with a stored score. |
| Season leaders | Waits for a decision | Player totals, [decision 3](../private-app.md#decisions-needed). |
| Tackles won | Waits for data | No reliable cross-check. |
| Award plates | Waits for a decision | [Scoring prerequisites](../judging-methodology.md#prerequisites-for-scoring) and a release. |
| Who appears in the header | Waits for a decision | No rule for choosing people. Minutes are only the concept's choice. |

**Match center and match page**

| Feature | Status | Why |
|---|---|---|
| Score, opponent, date, competition | Supported | Results can be uncertain or missing. The concept always knows them. |
| Month, competition and result filters | Supported | Built. |
| Goals, assists, shots and passes for each player | Supported | EA's two sources can be compared. Whose actions they were is unverified. |
| Recorded time | Supported | Where available. The mockup assumes known minutes. |
| EA's rating and man of the match | Waits for a decision | Already displayed on synthetic data. Real use awaits [decision 4](../private-app.md#decisions-needed). Never average ratings or infer the award from them. |
| Tackles and saves | Waits for data | Tackles have no working cross-check. The evidence on saves conflicts. |
| Team numbers for both sides | Waits for data | Teammates controlled by the game have no rows, so sums of players miss their actions. |
| AI teammate goals and unattributed goals | Waits for data | A gap between the score and the players' goals has several possible causes. |
| Line-up and "Played as" | Waits for data | EA gives a broad role, not a place on the pitch. |
| Headline and written match report | Illustration only | Sentences made from invented numbers. No rules exist for what a report may claim. |
| Opponent crests | Illustration only | Drawn for the concept. |

**Players and profiles**

| Feature | Status | Why |
|---|---|---|
| Name, appearances, recorded time, match log | Supported | The same limits as the match page. |
| Share of appearances by broad role | Supported | Built with four areas. The concept draws exact positions, which wait for data. |
| Shirt number | Supported | Built. The owner supplies it. |
| Exact position, separate in-game name | Waits for data | Need a squad list kept by the owner. |
| Season totals, rates, monthly trend, squad comparison | Waits for a decision | Player totals, [decision 3](../private-app.md#decisions-needed). Tackles and saves also wait for data. |
| Tackles, tackle success and saves | Waits for data | As on the match page. |
| Award history | Waits for a decision | [Scoring prerequisites](../judging-methodology.md#prerequisites-for-scoring) and a release. |
| Earlier seasons in the career table | Illustration only | Made by scaling this season. Collection began in December 2026. |

**Statistics, leaderboards and comparison**

| Feature | Status | Why |
|---|---|---|
| Squad table, rates, scatter chart | Waits for a decision | Player totals, [decision 3](../private-app.md#decisions-needed). The application does not sort people by a statistic. |
| Leaderboards | Waits for a decision | Player totals, [decision 3](../private-app.md#decisions-needed). |
| Side-by-side comparison, results together | Waits for a decision | Player totals, [decision 3](../private-app.md#decisions-needed). The application excludes comparisons today. |
| Tackles, tackle success and saves | Waits for data | As on the match page. |
| Minimum of ten or three appearances, 15 shots or tackles | Illustration only | Placeholder limits. Nobody has approved a number. |

**Ballon d'Or**

| Feature | Status | Why |
|---|---|---|
| The page, without standings | Supported | Built. The board, month strip, chart and monthly cards are empty. It shows the current squad on equal plates, and says why nobody is ranked, what was approved and what is missing. |
| Standings, movement, history | Waits for a decision | The look is approved. The placings are invented. [Scoring prerequisites](../judging-methodology.md#prerequisites-for-scoring) and a release. |
| Share graphics | Waits for a decision | Sharing names outside the application needs its own decision. Export is not designed. |
| A season from January to December | Illustration only | The start and cutoff of the annual window are open. |

**Player of the Month**

| Feature | Status | Why |
|---|---|---|
| The chosen player, or no award | Waits for a decision | [Scoring prerequisites](../judging-methodology.md#prerequisites-for-scoring) and a release. Sharing, release date and the length of a deferral are open. |
| Figures, comparison with other months | Waits for a decision | Player totals, [decision 3](../private-app.md#decisions-needed). Only league and playoff matches appear here. Figures do not determine merit. |
| Tackles and saves | Waits for data | As on the match page. |
| "Also considered" and selection narrative | Illustration only | No rule says which contenders or reasons may be shown. |

**Whole application**

| Feature | Status | Why |
|---|---|---|
| Evidence marks | Supported | Real evidence has more states. Counted only marks inclusion in mock totals. |
| Loading, empty and error states | Supported | Drawn as examples. The application has its own. |
| Shot maps, heat maps, passing networks | Waits for data | EA does not supply them. Left out on purpose. |
| Hosted use | Supported | [Approved](../deployment.md) for the owner only, behind Vercel's login. |
| Sign-in page | Supported | Exists for `APP_LOGIN=key`. Not designed. |

### Reading the examples

- **Counted** marks a fictional subset for action totals and rates. Appearance counts, minutes
  and results include all appearances in scope. Only goals, assists, shots and passes have
  tested internal checks. Agreement cannot verify personal credit. Tackles are named fields
  without a reliable check and saves have conflicting evidence. Uneven coverage can distort
  comparisons. Decision 3 recommends waiting.
- **Player of the Month** uses league and playoff rows for the month, other months and the
  shortlist. Archive pages include friendlies. Choices are scripted before the figures are
  generated. Neither totals, per-90 projections nor attendance determine merit.
- **Real awards** require reliable participation and attribution to the player's own pro,
  actual time played, the [pilot exclusion and award windows](../judging-methodology.md#award-windows)
  and all scoring and release gates. The mockup does not implement them. Annual standings
  are cumulative examples independent of monthly prizes. March illustrates no award without
  deciding a permanent closure rule.

### What is built

The club page, match center, match page, players, profiles, the Ballon d'Or page without
standings and the page that explains each statistic. Everything marked as waiting or illustrative is left out, and nothing stands in for it.

| Left blank or out | Because |
|---|---|
| Shirt numbers | EA does not supply them. The owner sets known ones in a private setting. Other shirts show a dashed blank. |
| Club crests, people in the club header, AI teammates, reports, line-ups, team comparison | See the tables above |
| Player totals, leaderboards, comparison, awards | They wait for a decision |

### In the private application, but not drawn here

Certainty of a classification, corrections, held and withdrawn appearances, values from one source
only, missing times, possible early exits, rejected matches, collection interruptions, EA's own
season counters, and the page that explains each statistic. The built pages keep all of them in
the same style. They must not disappear for the sake of the look.

## When building more

- Add to the [client](../private-app.md). These files are a visual reference, not components to ship.
- Fonts and artwork ship with the application, so opening a page contacts nobody else.
- Test with real gaps in the data: a player with few counted appearances, an opponent without a
  name, a month without matches.
- The [name and resemblance caution](../awards-center/README.md#where-the-artwork-comes-from) for
  the awards applies here too.
