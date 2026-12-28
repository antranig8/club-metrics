import { type CSSProperties, type ReactNode, createContext, useContext } from "react";
import type { Loaded, Schema } from "./api";
import kit from "./art/kit.webp";
import stadium from "./art/stadium.webp";
import { EVIDENCE, STATISTICS, clock, count, name, time } from "./text";

/** Whether the reader may open single matches and players, as the session says. */
export const Individuals = createContext(false);

/** A match that leads to its page only for a reader who may open it. */
export function MatchLink({ id, className, label, children }: {
  id: string;
  className?: string;
  label?: string;
  children: ReactNode;
}) {
  if (useContext(Individuals)) {
    return (
      <a className={className} href={`#/matches/${encodeURIComponent(id)}`} aria-label={label} title={label}>
        {children}
      </a>
    );
  }
  return (
    <div className={className} role={label && "img"} aria-label={label} title={label}>
      {children}
    </div>
  );
}

/** Loading, failure and success, the same on every page. */
export function Load<T>({ from, children }: { from: Loaded<T>; children: (data: T) => ReactNode }) {
  if (from.data !== undefined) return <>{children(from.data)}</>;
  if (from.error === undefined) {
    return (
      <div role="status" className="wrap loading">
        Loading…
        <i />
        <i />
        <i />
      </div>
    );
  }
  return (
    <div className="wrap loading">
      <div role="alert" className="notice">
        <p>{from.error}</p>
        <button type="button" className="button" onClick={from.retry}>
          Try again
        </button>
      </div>
    </div>
  );
}

/** Wide tables scroll inside their own box, which the keyboard can reach. */
export function Table({ caption, head, children }: {
  caption: string;
  head: string[];
  children: ReactNode;
}) {
  return (
    <div className="scroll" role="region" aria-label={caption} tabIndex={0}>
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            {head.map((title) => (
              <th key={title} scope="col">
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Score({ of }: {
  of: { goals_for: number | null; goals_against: number | null };
}) {
  return (
    <span className="score">
      {of.goals_for ?? "?"}–{of.goals_against ?? "?"}
    </span>
  );
}

/** Custom properties, which the content policy allows from scripts but not from markup. */
export const css = (properties: Record<string, string | number>) => properties as CSSProperties;

export function Section({ title, note, side, children }: {
  title: string;
  note?: ReactNode;
  side?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section>
      <div className="sec">
        <div>
          <h2>{title}</h2>
          {note && <p>{note}</p>}
        </div>
        {side}
      </div>
      {children}
    </section>
  );
}

type Figure = [label: string, value: ReactNode, note?: ReactNode];

export function Figures({ of, words = false }: { of: Figure[]; words?: boolean }) {
  return (
    <dl className={words ? "figs words" : "figs"}>
      {of.map(([label, value, note]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>
            {value}
            {note && <small>{note}</small>}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Results of one category. Uncertain ones are counted apart, never guessed. */
export function RecordFigures({ of }: { of: Schema["Record"] }) {
  const scored = of.matches_with_score > 0;
  const partly = scored && of.matches_with_score < of.matches && `in ${of.matches_with_score} with a score`;
  return (
    <Figures
      of={[
        ["Stored", of.matches],
        ["Won", of.wins],
        ["Drawn", of.draws],
        ["Lost", of.losses],
        ...(of.unknown ? ([["Result unknown", of.unknown]] as Figure[]) : []),
        ["Goals for", scored ? of.goals_for : "?", partly],
        ["Goals against", scored ? of.goals_against : "?", partly],
        ["Clean sheets", scored ? of.clean_sheets : "?", partly],
      ]}
    />
  );
}

export const Stadium = () => <img src={stadium} alt="" />;

/** A shirt stands for a person. Its number stays visibly blank until the squad supplies one. */
export function Shirt({ name: player, number = null }: { name: string; number?: number | null }) {
  return (
    <div className="shirt" aria-hidden="true" style={css({ "--size": `${Math.min(9.6, 88 / player.length)}cqw` })}>
      <img src={kit} alt="" />
      <span>{player}</span>
      {number === null ? <i /> : <b>{number}</b>}
    </div>
  );
}

const RESULT: Record<string, [letter: string, label: string]> = {
  win: ["W", "Won"],
  draw: ["D", "Drawn"],
  loss: ["L", "Lost"],
};

/** A letter as well as a color. */
export function Result({ of }: { of: string | null }) {
  const [letter, label] = RESULT[of ?? ""] ?? ["?", "Result unknown"];
  return (
    <span className={`res ${of ?? ""}`} role="img" aria-label={label} title={label}>
      {letter}
    </span>
  );
}

export function Fixture({ of, dated = false }: { of: Schema["MatchSummary"]; dated?: boolean }) {
  return (
    <MatchLink className="fixture" id={of.id}>
      <span className="when quiet">{dated ? time(of.played_at) : clock(of.played_at)}</span>
      <span className="who">{of.opponent ?? "Unknown opponent"}</span>
      <Score of={of} />
      <Result of={of.result} />
      <span className="kind soft">
        <Conclusion of={of.category} />
      </span>
      <span className="notes">{notes(of).join(", ")}</span>
    </MatchLink>
  );
}

function notes(m: Schema["MatchSummary"]) {
  const { inflated = 0, conflicting = 0, withheld = 0 } = m.evidence.states;
  const uncertain = inflated + conflicting + withheld;
  return [
    m.phase.value && `${name(m.phase.value)} phase${m.phase.certainty === "inferred" ? " (inferred)" : ""}`,
    m.phase.certainty === "ambiguous" && "phase ambiguous",
    m.completion.value && m.completion.value !== "completed" && name(m.completion.value),
    m.result_from_score && "result from score",
    m.corrections > 0 && "corrected by EA",
    m.people !== null && count(m.people, "person", "people"),
    uncertain > 0 && `${uncertain} disputed`,
    m.evidence.held > 0 && `${m.evidence.held} held back`,
  ].filter((note) => typeof note === "string" && note !== "");
}

/** Goals of the latest matches, oldest first. A match without a score has no bars. */
export function Form({ matches }: { matches: Schema["MatchSummary"][] }) {
  const most = Math.max(1, ...matches.flatMap((m) => [m.goals_for ?? 0, m.goals_against ?? 0]));
  const height = (goals: number | null) => css({ "--h": `${((goals ?? 0) / most) * 100}%` });
  return (
    <ul className="form" style={css({ "--c": matches.length })}>
      {matches.map((m) => {
        const label = `${m.goals_for ?? "?"}–${m.goals_against ?? "?"} against ${m.opponent ?? "an unknown club"}, ${time(m.played_at)}`;
        return (
          <li key={m.id}>
            <MatchLink id={m.id} label={label}>
              <span className="goals ours">
                <i style={height(m.goals_for)} />
              </span>
              <span className="goals">
                <i style={height(m.goals_against)} />
              </span>
              <Result of={m.result} />
            </MatchLink>
          </li>
        );
      })}
    </ul>
  );
}

const AREAS = [
  ["goalkeeper", "Goal"],
  ["defender", "Defence"],
  ["midfielder", "Midfield"],
  ["forward", "Attack"],
] as const;

/** Broad roles only, attacking left to right. EA does not say where on the pitch. */
export function Areas({ of }: { of: Record<string, number> }) {
  const total = Object.values(of).reduce((sum, n) => sum + n, 0);
  return (
    <div className="zones">
      <svg viewBox="0 0 105 62" preserveAspectRatio="none" aria-hidden="true">
        <g fill="none" stroke="#d9e8ea" strokeOpacity=".5" strokeWidth=".28">
          <path d="M2 2H103V60H2ZM52.500 2V60M2 12H18V50H2M103 12H87V50H103M2 23H7.500V39H2M103 23H97.500V39H103" />
          <circle cx="52.500" cy="31" r="9.150" />
        </g>
      </svg>
      <ul>
        {AREAS.map(([role, area]) => {
          const n = of[role] ?? 0;
          return (
            <li key={role} style={css({ "--a": ((n / total) * 0.62).toFixed(2) })}>
              {n > 0 && (
                <span>
                  <b>{Math.round((n / total) * 100)}%</b>
                  {area}, {n}
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function Conclusion({ of }: { of: Schema["Conclusion"] }) {
  if (of.value === null) return (
    <span className="quiet">{of.certainty === "ambiguous" ? "Ambiguous" : "Unknown"}</span>
  );
  return (
    <>
      {name(of.value)}
      {of.certainty === "inferred" && <span className="quiet"> (inferred)</span>}
    </>
  );
}

export function Evidence({ state }: { state: string }) {
  const [label, meaning] = EVIDENCE[state] ?? [name(state), ""];
  return (
    <span className="evidence" title={meaning}>
      <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.700">
        {state === "reconciled" ? (
          <circle cx="6" cy="6" r="3.700" fill="currentColor" />
        ) : state === "inflated" || state === "conflicting" ? (
          <path d="M6 1 11 6 6 11 1 6Z" />
        ) : (
          <path d="M1.500 6h9" />
        )}
      </svg>
      {label}
    </span>
  );
}

/** One statistic. A single number appears only where both of EA's sources give it. */
export function Statistic({ of }: { of: Schema["Statistic"] | undefined }) {
  if (!of || of.state === "missing") {
    return (
      <span className="quiet" title="No usable count">
        –
      </span>
    );
  }
  if (of.state === "agreed") return <span>{of.value}</span>;
  if (of.state === "one_source") {
    return (
      <span className="single" title="Only one source, nothing to compare with">
        {of.named ?? of.events}
        <span aria-label=" one source only">*</span>
      </span>
    );
  }
  return (
    <span className="disputed" title={`EA's total says ${of.named}, its event list ${of.events}`}>
      {of.named}
      <span aria-label=" or "> | </span>
      {of.events}
    </span>
  );
}

export const STATISTIC_NAMES = Object.keys(STATISTICS);

export function StatisticCells({ of }: { of: Schema["Appearance"] }) {
  if (of.held) {
    return (
      <td colSpan={STATISTIC_NAMES.length} className="quiet">
        Hidden until the in-game screens are read
      </td>
    );
  }
  const found = new Map(of.statistics?.map((s) => [s.name, s]));
  return STATISTIC_NAMES.map((key) => (
    <td key={key} className="number">
      <Statistic of={found.get(key)} />
    </td>
  ));
}

export function Legend() {
  return (
    <p className="legend">
      <span>
        <b>12</b> both EA sources agree
      </span>
      <span>
        <Statistic of={{ ...EXAMPLE, state: "disputed", named: 15, events: 10 }} /> counts differ or fail a consistency check
      </span>
      <span>
        <Statistic of={{ ...EXAMPLE, state: "one_source", named: 4, events: null }} /> only one source
      </span>
      <span>No number proves who performed the action.</span>
    </p>
  );
}

const EXAMPLE = { name: "", value: null, attribution: "unverified" as const };

export function EvidenceTable({ of, caption }: { of: Schema["EvidenceCounts"]; caption: string }) {
  const rows = Object.entries(of.states);
  if (of.held) rows.push(["held", of.held]);
  if (of.withdrawn) rows.push(["withdrawn", of.withdrawn]);
  if (!rows.length) return <p>No appearances are stored yet.</p>;
  return (
    <Table caption={caption} head={["Evidence", "Appearances", "Meaning"]}>
      {rows.map(([state, appearances]) => (
        <tr key={state}>
          <th scope="row">
            <Evidence state={state} />
          </th>
          <td className="number">{appearances}</td>
          <td className="prose">{EVIDENCE[state]?.[1]}</td>
        </tr>
      ))}
    </Table>
  );
}

export function Pages({ offset, size, total, link }: {
  offset: number;
  size: number;
  total: number;
  link: (offset: number) => string;
}) {
  if (total <= size && offset === 0) return null;
  return (
    <nav className="pages" aria-label="Pages">
      {offset > 0 && <a className="link" href={link(Math.max(0, offset - size))}>Newer</a>}
      <span>
        {Math.min(offset + 1, total)}–{Math.min(offset + size, total)} of {total}
      </span>
      {offset + size < total && <a className="link" href={link(offset + size)}>Older</a>}
    </nav>
  );
}
