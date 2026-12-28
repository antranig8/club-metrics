import { type Schema, useApi } from "./api";
import {
  Areas,
  Conclusion,
  Evidence,
  EvidenceTable,
  Figures,
  Fixture,
  Form,
  Legend,
  Load,
  Pages,
  RecordFigures,
  Result,
  STATISTIC_NAMES,
  Score,
  Section,
  Shirt,
  Stadium,
  StatisticCells,
  Table,
} from "./parts";
import {
  ATTENTION,
  DEFINITION_STATUS,
  STATISTICS,
  count,
  date,
  fullDate,
  minutes,
  month,
  monthsBetween,
  name,
  time,
} from "./text";

const SIZE = 25;
const CATEGORIES = ["league", "playoff", "friendly"];
const RESULTS = [["win", "Won"], ["draw", "Drawn"], ["loss", "Lost"], ["unknown", "Unknown"]] as const;

const leagueFirst = (records: Schema["Record"][]) =>
  records.toSorted((a, b) => CATEGORIES.indexOf(a.category) - CATEGORIES.indexOf(b.category));

export function Overview() {
  const overview = useApi<Schema["Overview"]>("/api/overview");
  return (
    <Load from={overview}>
      {({ club, coverage, records, season, evidence }) => {
        const league = records.find((r) => r.category === "league");
        const stored = records.reduce((n, r) => n + r.matches, 0);
        return (
          <>
            <section className="stadium hero">
              <Stadium />
              <div className="wrap">
                <h1 tabIndex={-1}>{club}</h1>
                <div className="gilt big">{count(stored, "match", "matches")} stored</div>
                <p>
                  {coverage.last_sync
                    ? `Last complete sync ${time(coverage.last_sync)}.`
                    : "Never synced completely."}{" "}
                  {coverage.unattended_authorized
                    ? "Unattended collection is authorized locally. Schedule status is unknown."
                    : "New matches are stored only when someone runs the collector."}
                </p>
              </div>
            </section>
            <div className="band">
              <div className="wrap stack">
                {coverage.attention.length > 0 && (
                  <ul className="notice" aria-label="Needs attention">
                    {coverage.attention.map((code) => (
                      <li key={code}>{ATTENTION[code] ?? name(code)}</li>
                    ))}
                  </ul>
                )}
                {records.length ? (
                  <div>
                    {leagueFirst(records).map((r) => (
                      <div key={r.category} className="record">
                        <h2>
                          <a href={`#/matches?category=${r.category}`}>{name(r.category)}</a>,{" "}
                          <span className="soft">
                            {date(r.first)} to {date(r.last)}
                          </span>
                        </h2>
                        <RecordFigures of={r} />
                      </div>
                    ))}
                  </div>
                ) : (
                  <p>No matches are stored yet.</p>
                )}
                {records.length > 0 && <Latest />}
              </div>
            </div>
            <div className="band pale">
              <div className="wrap stack">
                <Section title="What is missing">
                  {season && (
                    <p className="prose">
                      EA’s last season reading counted {count(season.games, "league match", "league matches")} as of{" "}
                      {time(season.last_confirmed)}. The archive holds {league?.matches ?? 0} league
                      matches, which may span more than one season.
                    </p>
                  )}
                  <Missing of={coverage} />
                </Section>
                <Section title="How far the numbers can be trusted">
                  <EvidenceTable of={evidence} caption="All appearances of our players" />
                </Section>
              </div>
            </div>
          </>
        );
      }}
    </Load>
  );
}

function Latest() {
  const page = useApi<Schema["MatchPage"]>("/api/matches?limit=15");
  return (
    <Load from={page}>
      {({ matches }) => {
        const [latest] = matches;
        if (!latest) return null;
        return (
          <>
            <div className="cols">
              <section className="plate panel">
                <div className="sec">
                  <h2>Recent matches</h2>
                  <div className="keys">
                    <span>
                      <i /> Scored
                    </span>
                    <span>
                      <i className="them" /> Conceded
                    </span>
                  </div>
                </div>
                <Form matches={matches.toReversed()} />
              </section>
              <a className="plate latest" href={`#/matches/${encodeURIComponent(latest.id)}`}>
                <span className="soft">Latest match, {time(latest.played_at)}</span>
                <Score of={latest} />
                <h2>{latest.opponent ?? "Unknown opponent"}</h2>
                <span className="soft">
                  <Result of={latest.result} /> <Conclusion of={latest.category} />
                </span>
              </a>
            </div>
            <Section
              title="Latest results"
              side={
                <a className="link" href="#/matches">
                  All matches
                </a>
              }
            >
              {matches.slice(0, 6).map((m) => (
                <Fixture key={m.id} of={m} dated />
              ))}
            </Section>
          </>
        );
      }}
    </Load>
  );
}

function Missing({ of }: { of: Schema["Coverage"] }) {
  const rows = [
    ...of.league_shortfalls.map((s) => ({
      ...s,
      what: `${count(s.missing, "league match", "league matches")} possibly missing based on EA’s counter`,
    })),
    ...of.window_gaps.map((g) => ({
      ...g,
      what: `Possible gap in ${g.category} matches. The windows did not overlap.`,
    })),
  ].sort((a, b) => b.end.localeCompare(a.end));
  return (
    <>
      {rows.length > 0 && (
        <Table caption="Known and possible gaps" head={["From", "To", "What happened"]}>
          {rows.map((row) => (
            <tr key={row.what + row.start}>
              <td>{time(row.start)}</td>
              <td>{time(row.end)}</td>
              <td className="prose">{row.what}</td>
            </tr>
          ))}
        </Table>
      )}
      {of.interruptions.length > 0 && (
        <details>
          <summary>
            {count(of.interruptions.length, "long pause")} between syncs in the last 30 days
          </summary>
          <p>A pause can hide matches even when no gap was detected.</p>
          <ul>
            {of.interruptions.toReversed().map((i) => (
              <li key={i.start}>
                {time(i.start)} to {time(i.end)}
              </li>
            ))}
          </ul>
        </details>
      )}
      <p className="quiet">
        {rows.length === 0 && "No loss was detected. "}
        {of.first_sync && `Matches before ${date(of.first_sync)} were stored only if EA still listed them. `}
        Undetected losses remain possible.
      </p>
    </>
  );
}

/** The address of the match center with some of its filters changed. */
function filtered(query: URLSearchParams, changes: Record<string, string>) {
  const next = new URLSearchParams(query);
  for (const [key, value] of Object.entries(changes)) value ? next.set(key, value) : next.delete(key);
  if (!("offset" in changes)) next.delete("offset");
  return next.size ? `#/matches?${next}` : "#/matches";
}

function Choice({ label, name: key, query, options }: {
  label: string;
  name: string;
  query: URLSearchParams;
  options: (readonly [value: string, label: string])[];
}) {
  return (
    <nav aria-label={label}>
      <span aria-hidden="true">{label}</span>
      <div className="chips">
        {[["", "All"] as const, ...options].map(([value, text]) => (
          <a
            key={value}
            href={filtered(query, { [key]: value })}
            aria-current={value === (query.get(key) ?? "") ? "true" : undefined}
          >
            {text}
          </a>
        ))}
      </div>
    </nav>
  );
}

export function Matches({ query }: { query: URLSearchParams }) {
  const offset = Number(query.get("offset")) || 0;
  const chosen = month(query.get("month") ?? "");
  const asked = new URLSearchParams({ offset: String(offset), limit: String(SIZE) });
  for (const key of ["category", "result"]) if (query.get(key)) asked.set(key, query.get(key)!);
  if (chosen) {
    asked.set("start", chosen.start);
    asked.set("end", chosen.end);
  }
  const page = useApi<Schema["MatchPage"]>(`/api/matches?${asked}`);
  return (
    <>
      <div className="head">
        <div className="wrap">
          <div className="top">
            <div>
              <h1 tabIndex={-1}>Match center</h1>
              <div className="gilt big">{chosen?.long ?? "All matches"}</div>
            </div>
            <div className="filters">
              <Choice label="Category" name="category" query={query} options={CATEGORIES.map((c) => [c, name(c)])} />
              <Choice label="Result" name="result" query={query} options={[...RESULTS]} />
            </div>
          </div>
          {page.data?.first && page.data.last && (
            <nav className="months" aria-label="Month">
              <a href={filtered(query, { month: "" })} aria-current={chosen ? undefined : "true"}>
                All
              </a>
              {monthsBetween(page.data.first, page.data.last).map((m) => (
                <a
                  key={m.key}
                  href={filtered(query, { month: m.key })}
                  aria-current={m.key === chosen?.key ? "true" : undefined}
                  aria-label={m.long}
                >
                  {m.short}
                </a>
              ))}
            </nav>
          )}
        </div>
      </div>
      <Load from={page}>
        {({ matches, total, records }) => (
          <>
            {records.length > 0 && (
              <div className="band">
                <div className="wrap">
                  {leagueFirst(records).map((r) => (
                    <div key={r.category} className="record">
                      <h2>{name(r.category)}</h2>
                      <RecordFigures of={r} />
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div className="band pale">
              <div className="wrap">
                {matches.length === 0 ? (
                  <div className="blank">
                    <p className="se">No stored matches here</p>
                    <a className="link" href="#/matches">
                      Show all matches
                    </a>
                  </div>
                ) : (
                  <Days of={matches} />
                )}
                <Pages
                  offset={offset}
                  size={SIZE}
                  total={total}
                  link={(to) => filtered(query, { offset: to ? String(to) : "" })}
                />
              </div>
            </div>
          </>
        )}
      </Load>
    </>
  );
}

function Days({ of }: { of: Schema["MatchSummary"][] }) {
  const days = new Map<string, Schema["MatchSummary"][]>();
  for (const m of of) {
    const day = fullDate(m.played_at);
    days.set(day, [...(days.get(day) ?? []), m]);
  }
  return [...days].map(([day, matches]) => (
    <section key={day}>
      <h2 className="day">{day}</h2>
      {matches.map((m) => (
        <Fixture key={m.id} of={m} />
      ))}
    </section>
  ));
}

const appearanceHead = (rating: boolean) => [
  "Position",
  "Time",
  ...STATISTIC_NAMES.map((n) => STATISTICS[n]!),
  "Evidence",
  ...(rating ? ["EA's rating"] : []),
];

function AppearanceCells({ of, rating }: { of: Schema["Appearance"]; rating: boolean }) {
  return (
    <>
      <td>{of.position ? name(of.position) : ""}</td>
      <td className="number">{of.recorded_seconds != null ? minutes(of.recorded_seconds) : ""}</td>
      <StatisticCells of={of} />
      <td>
        <Evidence state={of.held ? "held" : (of.evidence ?? "unknown")} />
      </td>
      {rating && (
        <td className="number quiet">
          {of.ea_rating?.toFixed(2)}
          {of.ea_man_of_the_match && " MOTM"}
        </td>
      )}
    </>
  );
}

export function Match({ id }: { id: string }) {
  const detail = useApi<Schema["MatchDetail"]>(`/api/matches/${encodeURIComponent(id)}`);
  return (
    <Load from={detail}>
      {({ club, match, appearances, corrected_at, technical_pilot, shows_rating }) => {
        const opponent = match.opponent ?? "Unknown opponent";
        return (
          <>
            <section className="stadium board">
              <Stadium />
              <div className="wrap">
                <a className="link" href="#/matches">
                  All matches
                </a>
                <h1 className="vh" tabIndex={-1}>
                  {club} {match.goals_for ?? "?"}, {opponent} {match.goals_against ?? "?"}
                </h1>
                <p className="meta">
                  {time(match.played_at)}. {match.result ? name(match.result) : "Result unknown"}
                  {match.result_from_score && ", worked out from the score"}.
                </p>
                <div className="teams" aria-hidden="true">
                  <span className="se">{club}</span>
                  <Score of={match} />
                  <span className="se">{opponent}</span>
                </div>
              </div>
            </section>
            <div className="band">
              <div className="wrap stack">
                <Figures
                  words
                  of={[
                    ["Category", <Conclusion of={match.category} />],
                    ["Phase", <Conclusion of={match.phase} />],
                    ["Finish", <Conclusion of={match.completion} />],
                    ["Our people", match.people ?? "Unknown", "by recorded time"],
                  ]}
                />
                {(technical_pilot || corrected_at.length > 0) && (
                  <div className="notice">
                    {technical_pilot && <p>Technical pilot. Kept for research only.</p>}
                    {corrected_at.length > 0 && (
                      <p>EA changed this match later: {corrected_at.map(time).join(", ")}.</p>
                    )}
                  </div>
                )}
              </div>
            </div>
            <div className="band pale">
              <div className="wrap">
                <Section title="Our players">
                  <Legend />
                  <Table caption="In alphabetical order" head={["Player", ...appearanceHead(shows_rating)]}>
                    {appearances.map((a) => (
                      <tr key={a.player_id}>
                        <th scope="row">
                          <a className="nm" href={`#/players/${encodeURIComponent(a.player_id)}`}>
                            {a.player}
                          </a>
                        </th>
                        <AppearanceCells of={a} rating={shows_rating} />
                      </tr>
                    ))}
                  </Table>
                  {match.evidence.withdrawn > 0 && (
                    <p className="quiet">{count(match.evidence.withdrawn, "person", "people")} not shown.</p>
                  )}
                  {shows_rating && (
                    <p className="quiet">
                      The rating and MOTM, man of the match, are EA's opinion. They are not our assessment.
                    </p>
                  )}
                </Section>
              </div>
            </div>
          </>
        );
      }}
    </Load>
  );
}

export function Players() {
  const players = useApi<Schema["PlayerSummary"][]>("/api/players");
  return (
    <>
      <div className="head">
        <div className="wrap top">
          <div>
            <h1 tabIndex={-1}>Players</h1>
            <div className="gilt big">The squad</div>
          </div>
          <p>
            In alphabetical order. Shirt numbers are blank because EA does not supply them. Membership is a
            name match only. Names can change or be shared.
          </p>
        </div>
      </div>
      <Load from={players}>
        {(found) => (
          <div className="band">
            <div className="wrap">
              {found.length === 0 ? (
                <p>No players are stored yet.</p>
              ) : (
                <ul className="squad">
                  {found.map((p) => (
                    <li key={p.id}>
                      <a href={`#/players/${encodeURIComponent(p.id)}`}>
                        <Shirt name={p.name} />
                        <div className="nm">{p.name}</div>
                        <div className="soft">{count(p.appearances, "stored appearance")}</div>
                        <div className="quiet small">
                          {date(p.first)} to {date(p.last)}
                          {p.current_member === false && ". Not on the last roster"}
                          {p.current_member === null && ". Roster unknown"}
                        </div>
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </Load>
    </>
  );
}

const ROLES = ["goalkeeper", "defender", "midfielder", "forward"];

export function Player({ id, query }: { id: string; query: URLSearchParams }) {
  const offset = Number(query.get("offset")) || 0;
  const path = `/api/players/${encodeURIComponent(id)}?offset=${offset}&limit=${SIZE}`;
  const profile = useApi<Schema["PlayerProfile"]>(path);
  return (
    <Load from={profile}>
      {({ player, positions, recorded_seconds, evidence, appearances, shows_rating }) => {
        const elsewhere = Object.entries(positions).filter(([role]) => !ROLES.includes(role));
        return (
          <>
            <section className="ident">
              <div className="wrap">
                <Shirt name={player.name} />
                <div>
                  <a className="link" href="#/players">
                    All players
                  </a>
                  <h1 tabIndex={-1}>{player.name}</h1>
                  <Figures
                    of={[
                      ["Stored appearances", player.appearances, `${date(player.first)} to ${date(player.last)}`],
                      [
                        "Recorded time",
                        recorded_seconds == null ? "–" : minutes(recorded_seconds),
                        recorded_seconds == null ? "No playing time available." : "across visible appearances",
                      ],
                      [
                        "On last roster",
                        player.current_member === null ? "?" : player.current_member ? "Yes" : "No",
                        "by name only",
                      ],
                    ]}
                  />
                </div>
              </div>
            </section>
            <div className="band">
              <div className="wrap cols even">
                <section className="plate panel">
                  <h2>Where they played</h2>
                  {Object.keys(positions).length ? (
                    <>
                      <Areas of={positions} />
                      <p className="quiet small">
                        Share of visible appearances with playing time, by EA’s broad role. Attacking left to right.
                        {elsewhere.map(([role, n]) => ` ${name(role)}: ${n}.`)}
                      </p>
                    </>
                  ) : (
                    <p>None can be shown yet.</p>
                  )}
                </section>
                <section className="plate panel">
                  <h2>Evidence behind the numbers</h2>
                  <EvidenceTable of={evidence} caption="This player's appearances" />
                </section>
              </div>
            </div>
            <div className="band pale">
              <div className="wrap">
                <Section title="Appearances">
                  <Legend />
                  <Table
                    caption="Newest first"
                    head={["Played", "Opponent", "Score", ...appearanceHead(shows_rating)]}
                  >
                    {appearances.map((a) => (
                      <tr key={a.match_id}>
                        <th scope="row">
                          <a href={`#/matches/${encodeURIComponent(a.match_id)}`}>{time(a.played_at)}</a>
                        </th>
                        <td>{a.opponent ?? "Unknown"}</td>
                        <td className="number">
                          <Score of={a} />
                        </td>
                        <AppearanceCells of={a.appearance} rating={shows_rating} />
                      </tr>
                    ))}
                  </Table>
                  <Pages
                    offset={offset}
                    size={SIZE}
                    total={player.appearances}
                    link={(to) => `#/players/${encodeURIComponent(id)}?offset=${to}`}
                  />
                  {shows_rating && <p className="quiet">The rating and MOTM are EA's opinion.</p>}
                </Section>
              </div>
            </div>
          </>
        );
      }}
    </Load>
  );
}

export function Statistics() {
  const catalogue = useApi<Schema["Catalogue"]>("/api/statistics");
  return (
    <>
      <div className="head">
        <div className="wrap top">
          <div>
            <h1 tabIndex={-1}>What the numbers mean</h1>
            <div className="gilt big">Every statistic</div>
          </div>
          <p>
            Match pages show counts we can cross-check and fields EA names directly. Individual credit remains
            unverified.
          </p>
        </div>
      </div>
      <Load from={catalogue}>
        {({ statistics }) => (
          <div className="band pale">
            <div className="wrap">
              <Table
                caption="Every statistic considered"
                head={["Statistic", "Area", "On match pages", "What is known", "Counts some of the same actions as"]}
              >
                {statistics.map((s) => (
                  <tr key={s.name}>
                    <th scope="row">{name(s.name)}</th>
                    <td>{name(s.area)}</td>
                    <td>{s.shown ? "Yes" : "No"}</td>
                    <td className="prose">{DEFINITION_STATUS[s.status]}</td>
                    <td className="prose">{s.overlaps_with.map((n) => name(n).toLowerCase()).join(", ")}</td>
                  </tr>
                ))}
              </Table>
            </div>
          </div>
        )}
      </Load>
    </>
  );
}
