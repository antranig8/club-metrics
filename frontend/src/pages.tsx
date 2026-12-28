import { type Schema, useApi } from "./api";
import {
  Conclusion,
  Evidence,
  EvidenceTable,
  Legend,
  Load,
  Pages,
  STATISTIC_NAMES,
  Score,
  StatisticCells,
  Table,
} from "./parts";
import { ATTENTION, DEFINITION_STATUS, STATISTICS, count, date, minutes, name, time } from "./text";

const SIZE = 25;
const CATEGORIES = ["league", "playoff", "friendly"];

export function Overview() {
  const overview = useApi<Schema["Overview"]>("/api/overview");
  return (
    <Load from={overview}>
      {({ club, coverage, records, season, evidence }) => {
        const league = records.find((r) => r.category === "league");
        return (
          <>
            <h1 tabIndex={-1}>{club}</h1>
            <p className="lead">
              {count(records.reduce((n, r) => n + r.matches, 0), "match", "matches")} stored.{" "}
              {coverage.last_sync
                ? `Last complete sync ${time(coverage.last_sync)}.`
                : "Never synced completely."}{" "}
              {coverage.unattended_authorized
                ? "Unattended collection is authorized locally. Schedule status is unknown."
                : "Unattended collection is disabled in this configuration."}
            </p>
            {coverage.attention.length > 0 && (
              <ul className="notice" aria-label="Needs attention">
                {coverage.attention.map((code) => (
                  <li key={code}>{ATTENTION[code] ?? name(code)}</li>
                ))}
              </ul>
            )}

            <h2>Results in the archive</h2>
            {records.length ? (
              <Table
                caption="Stored matches only"
                head={["EA endpoint", "Matches", "Won", "Drawn", "Lost", "Unknown", "Goals", "Period"]}
              >
                {records.map((r) => (
                  <tr key={r.category}>
                    <th scope="row">
                      <a href={`#/matches?category=${r.category}`}>{name(r.category)}</a>
                    </th>
                    <td className="number">{r.matches}</td>
                    <td className="number">{r.wins}</td>
                    <td className="number">{r.draws}</td>
                    <td className="number">{r.losses}</td>
                    <td className="number">{r.unknown}</td>
                    <td className="number">
                      {r.matches_with_score ? <Score of={r} /> : "Unknown"}
                      {r.matches_with_score > 0 && r.matches_with_score < r.matches && ` in ${r.matches_with_score}`}
                    </td>
                    <td>
                      {date(r.first)} to {date(r.last)}
                    </td>
                  </tr>
                ))}
              </Table>
            ) : (
              <p>No matches are stored yet.</p>
            )}

            <h2>What is missing</h2>
            {season && (
              <p>
                EA’s last season reading counted {count(season.games, "league match", "league matches")} as of{" "}
                {time(season.last_confirmed)}. The archive holds {league?.matches ?? 0} league
                matches, which may span more than one season.
              </p>
            )}
            <Missing of={coverage} />

            <h2>How far the numbers can be trusted</h2>
            <EvidenceTable of={evidence} caption="All appearances of our players" />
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

export function Matches({ query }: { query: URLSearchParams }) {
  const offset = Number(query.get("offset")) || 0;
  const category = query.get("category") ?? "";
  const filter = category && `&category=${encodeURIComponent(category)}`;
  const page = useApi<Schema["MatchPage"]>(`/api/matches?offset=${offset}&limit=${SIZE}${filter}`);
  return (
    <>
      <h1 tabIndex={-1}>Matches</h1>
      <nav className="filter" aria-label="Category">
        {["", ...CATEGORIES].map((c) => (
          <a
            key={c}
            href={c ? `#/matches?category=${c}` : "#/matches"}
            aria-current={c === category ? "true" : undefined}
          >
            {c ? name(c) : "All"}
          </a>
        ))}
      </nav>
      <Load from={page}>
        {({ matches, total }) =>
          matches.length === 0 ? (
            <p>No stored matches here.</p>
          ) : (
            <>
              <Table
                caption="Newest first"
                head={["Played", "Opponent", "Score", "Result", "Category", "Phase", "People", "Notes"]}
              >
                {matches.map((m) => (
                  <tr key={m.id}>
                    <td>
                      <a href={`#/matches/${encodeURIComponent(m.id)}`}>{time(m.played_at)}</a>
                    </td>
                    <td>{m.opponent ?? "Unknown"}</td>
                    <td className="number">
                      <Score of={m} />
                    </td>
                    <td>{m.result ? name(m.result) : "Unknown"}</td>
                    <td>
                      <Conclusion of={m.category} />
                    </td>
                    <td>
                      <Conclusion of={m.phase} />
                    </td>
                    <td className="number">{m.people ?? "?"}</td>
                    <td>{notes(m).join(", ")}</td>
                  </tr>
                ))}
              </Table>
              <Pages
                offset={offset}
                size={SIZE}
                total={total}
                link={(to) => `#/matches?offset=${to}${filter}`}
              />
            </>
          )
        }
      </Load>
    </>
  );
}

function notes(m: Schema["MatchSummary"]) {
  const { inflated = 0, conflicting = 0, withheld = 0 } = m.evidence.states;
  const uncertain = inflated + conflicting + withheld;
  return [
    m.completion.value && m.completion.value !== "completed" && name(m.completion.value),
    m.result_from_score && "result from score",
    m.corrections > 0 && "corrected by EA",
    uncertain > 0 && `${uncertain} disputed`,
    m.evidence.held > 0 && `${m.evidence.held} held back`,
  ].filter((note) => typeof note === "string" && note !== "");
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
      {({ match, appearances, corrected_at, technical_pilot, shows_rating }) => (
        <>
          <h1 tabIndex={-1}>
            <Score of={match} /> against {match.opponent ?? "an unknown club"}
          </h1>
          <p className="lead">
            {time(match.played_at)}. {match.result ? name(match.result) : "Result unknown"}
            {match.result_from_score && ", worked out from the score"}.
          </p>
          <dl>
            <dt>Category</dt>
            <dd>
              <Conclusion of={match.category} />
            </dd>
            <dt>Phase</dt>
            <dd>
              <Conclusion of={match.phase} />
            </dd>
            <dt>Finish</dt>
            <dd>
              <Conclusion of={match.completion} />
            </dd>
            <dt>Our people</dt>
            <dd>{match.people ?? "Unknown"}, by recorded time</dd>
          </dl>
          {technical_pilot && <p className="notice">Technical pilot. Kept for research only.</p>}
          {corrected_at.length > 0 && (
            <p>EA changed this match later: {corrected_at.map(time).join(", ")}.</p>
          )}
          <h2>Our players</h2>
          <Legend />
          <Table caption="In alphabetical order" head={["Player", ...appearanceHead(shows_rating)]}>
            {appearances.map((a) => (
              <tr key={a.player_id}>
                <th scope="row">
                  <a href={`#/players/${encodeURIComponent(a.player_id)}`}>{a.player}</a>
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
        </>
      )}
    </Load>
  );
}

export function Players() {
  const players = useApi<Schema["PlayerSummary"][]>("/api/players");
  return (
    <>
      <h1 tabIndex={-1}>Players</h1>
      <p className="quiet">Membership is a name match only. Names can change or be shared.</p>
      <Load from={players}>
        {(found) =>
          found.length === 0 ? (
            <p>No players are stored yet.</p>
          ) : (
            <Table
              caption="In alphabetical order"
              head={["Player", "Stored appearances", "First", "Latest", "Name on last roster"]}
            >
              {found.map((p) => (
                <tr key={p.id}>
                  <th scope="row">
                    <a href={`#/players/${encodeURIComponent(p.id)}`}>{p.name}</a>
                  </th>
                  <td className="number">{p.appearances}</td>
                  <td>{date(p.first)}</td>
                  <td>{date(p.last)}</td>
                  <td>{p.current_member === null ? "Unknown" : p.current_member ? "Yes" : "No"}</td>
                </tr>
              ))}
            </Table>
          )
        }
      </Load>
    </>
  );
}

export function Player({ id, query }: { id: string; query: URLSearchParams }) {
  const offset = Number(query.get("offset")) || 0;
  const path = `/api/players/${encodeURIComponent(id)}?offset=${offset}&limit=${SIZE}`;
  const profile = useApi<Schema["PlayerProfile"]>(path);
  return (
    <Load from={profile}>
      {({ player, positions, recorded_seconds, evidence, appearances, shows_rating }) => (
        <>
          <h1 tabIndex={-1}>{player.name}</h1>
          <p className="lead">
            {count(player.appearances, "stored appearance")}, {date(player.first)} to{" "}
            {date(player.last)}.{" "}
            {recorded_seconds == null
              ? "No playing time available."
              : `${minutes(recorded_seconds)} across visible rows with recorded time.`}
          </p>
          <h2>Positions in visible appearances with playing time</h2>
          {Object.keys(positions).length ? (
            <ul className="inline">
              {Object.entries(positions).map(([position, n]) => (
                <li key={position}>
                  {name(position)} <b>{n}</b>
                </li>
              ))}
            </ul>
          ) : (
            <p>None can be shown yet.</p>
          )}
          <h2>Appearances</h2>
          <Legend />
          <Table caption="Newest first" head={["Played", "Opponent", "Score", ...appearanceHead(shows_rating)]}>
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
          <h2>Evidence behind these numbers</h2>
          <EvidenceTable of={evidence} caption="This player's appearances" />
        </>
      )}
    </Load>
  );
}

export function Statistics() {
  const catalogue = useApi<Schema["Catalogue"]>("/api/statistics");
  return (
    <>
      <h1 tabIndex={-1}>What the numbers mean</h1>
      <p className="lead">
        Match pages show counts we can cross-check and fields EA names directly. Individual credit remains unverified.
      </p>
      <Load from={catalogue}>
        {({ statistics }) => (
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
        )}
      </Load>
    </>
  );
}
