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
  withdrawn: ["Withdrawn", "Someone asked not to be shown."],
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

export const date = (iso: string) => day.format(new Date(iso));
export const time = (iso: string) => moment.format(new Date(iso));
export const minutes = (seconds: number) => seconds > 0 && seconds < 60 ? "<1 min" : `${Math.round(seconds / 60)} min`;
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
