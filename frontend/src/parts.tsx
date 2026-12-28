import type { ReactNode } from "react";
import type { Loaded, Schema } from "./api";
import { EVIDENCE, STATISTICS, name } from "./text";

/** Loading, failure and success, the same on every page. */
export function Load<T>({ from, children }: { from: Loaded<T>; children: (data: T) => ReactNode }) {
  if (from.data !== undefined) return <>{children(from.data)}</>;
  if (from.error === undefined) return <p role="status">Loading…</p>;
  return (
    <div role="alert" className="notice">
      <p>{from.error}</p>
      <button type="button" onClick={from.retry}>
        Try again
      </button>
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
    <span className={`evidence ${state}`} title={meaning}>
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
      {offset > 0 && <a href={link(Math.max(0, offset - size))}>Newer</a>}
      <span>
        {Math.min(offset + 1, total)}–{Math.min(offset + size, total)} of {total}
      </span>
      {offset + size < total && <a href={link(offset + size)}>Older</a>}
    </nav>
  );
}
