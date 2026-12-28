/** Every label in one place, so that no page describes evidence in its own way. */

export const STATISTICS: Record<string, string> = {
  goals: "Goals",
  assists: "Assists",
  shots: "Shots",
  passes_completed: "Passes completed",
  passes_attempted: "Passes attempted",
  tackles_completed: "Tackles completed",
  tackles_attempted: "Tackles attempted",
};

export const EVIDENCE: Record<string, [label: string, meaning: string]> = {
  reconciled: ["Within tolerance", "Comparable counts match or differ by up to two passes. Check each pair."],
  inflated: [
    "Surplus",
    "One of EA's counts is higher, passes included. The cause is unknown. It may include AI teammates.",
  ],
  conflicting: ["Sources differ", "EA's two counts disagree in some other way."],
  withheld: ["Zeroed by EA", "EA reports zeros although its event list shows activity."],
  unchecked: ["Not checkable", "There was nothing to compare, or a count is missing."],
  unrecorded: ["No time recorded", "EA recorded zero seconds. The person may still have played."],
  unknown: ["Time unknown", "EA sent no usable playing time."],
  removed_by_correction: [
    "Removed by EA",
    "EA later changed the match and no longer lists this person.",
  ],
  held: ["Held back", "Waiting for the in-game screens to be read before EA's values are shown."],
  withdrawn: ["Not shown", "Someone withdrew, or has not been told about this archive yet."],
};

export const ATTENTION: Record<string, string> = {
  no_recent_sync: "No complete sync recently. Recent matches may be missing.",
  incomplete_run: "The last update was incomplete.",
  refused_by_ea: "EA refused a request. Collection is paused.",
  repeatedly_refused_by_ea: "EA refused several updates in a row.",
  low_window_overlap: "Matches came close to dropping out of EA’s list before they were stored.",
  classification_behind: "Some stored matches are not classified yet.",
  authorization_ends_soon: "The approval for scheduled updates ends soon.",
  new_window_gap: "A recent window had no overlap. Matches may be missing.",
  new_league_shortfall: "EA’s counter suggests a recent league shortfall.",
  rejected_matches: "Some matches could not be read. They are kept and retried.",
  stale_snapshots: "Some of the season and member totals are out of date.",
};

export const DEFINITION_STATUS: Record<string, string> = {
  verified: "Two EA sources can be compared. Neither proves who did it.",
  named_only: "EA reports it once. Nothing to compare it with.",
  inferred: "The meaning passed a test but was never confirmed in game.",
  experimental: "The meaning is a community guess.",
  contradictory: "The evidence conflicts.",
};

export const name = (value: string) => {
  const words = value.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
};

const day = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" });
const moment = new Intl.DateTimeFormat(undefined, {
  year: "numeric",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

const hours = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" });
const weekday = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });

export const clock = (iso: string) => hours.format(new Date(iso));
export const fullDate = (iso: string) => weekday.format(new Date(iso));
export const date = (iso: string) => day.format(new Date(iso));
export const time = (iso: string) => moment.format(new Date(iso));
export const minutes = (seconds: number) => seconds > 0 && seconds < 60 ? "<1 min" : `${Math.round(seconds / 60)} min`;
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** A calendar month where the reader is, written as 2026-12 in addresses. */
export type Month = { key: string; short: string; long: string; start: string; end: string };

const short = new Intl.DateTimeFormat(undefined, { month: "short", year: "numeric" });
const long = new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" });

export function month(key: string): Month | undefined {
  const [, year, number] = /^(\d{4})-(0[1-9]|1[0-2])$/.exec(key) ?? [];
  if (!year || !number) return undefined;
  const start = new Date(+year, +number - 1);
  const end = new Date(+year, +number);
  return { key, short: short.format(start), long: long.format(start), start: start.toISOString(), end: end.toISOString() };
}

/** The name alone. Cutting it out of a longer date fails where the year comes first. */
export const monthName = (of: Month, locale?: string) =>
  new Intl.DateTimeFormat(locale, { month: "short" }).format(new Date(of.start));

/** Every month between two moments, including those without matches. */
export function monthsBetween(first: string, last: string): Month[] {
  const until = new Date(last);
  const found: Month[] = [];
  for (let at = new Date(first); ; ) {
    at = new Date(at.getFullYear(), at.getMonth());
    if (at > until) return found;
    found.push(month(`${at.getFullYear()}-${String(at.getMonth() + 1).padStart(2, "0")}`)!);
    at.setMonth(at.getMonth() + 1);
  }
}
