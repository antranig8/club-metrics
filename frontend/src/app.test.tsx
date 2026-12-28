import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Schema } from "./api";
import { App } from "./App";

const at = "2026-12-01T20:00:00Z";
const known = (value: string) => ({ value, certainty: "verified" as const });
const none = { states: {}, held: 0, withdrawn: 0 };

const summary: Schema["MatchSummary"] = {
  id: "9", played_at: at, opponent: "<b>Rivals</b>", goals_for: 3, goals_against: 1, result: "win",
  result_from_score: false, category: known("league"), completion: known("completed"),
  phase: { value: null, certainty: "ambiguous" }, corrections: 1, people: 7,
  evidence: { states: { inflated: 1 }, held: 1, withdrawn: 1 },
};
const statistic = (name: string, rest: Partial<Schema["Statistic"]>): Schema["Statistic"] => ({
  name, state: "agreed", value: null, named: null, events: null, attribution: "unverified", ...rest,
});
const match: Schema["MatchDetail"] = {
  match: summary, corrected_at: [at], technical_pilot: false,
  appearances: [
    {
      player_id: "1", player: "Ada", held: false, evidence: "inflated", position: "midfielder",
      recorded_seconds: 5400, ea_rating: 8.25,
      statistics: [
        statistic("goals", { value: 0, named: 0, events: 0 }),
        statistic("passes_completed", { state: "disputed", named: 15, events: 10 }),
        statistic("tackles_completed", { state: "one_source", named: 4 }),
        statistic("shots", { state: "missing" }),
      ],
    },
    { player_id: "2", player: "Bo", held: true, statistics: [] },
  ],
};
const overview: Schema["Overview"] = {
  club: "Example FC", records: [], season: null, evidence: none,
  coverage: {
    last_sync: null, first_sync: null, up_to_date: false, unattended_authorized: false, waiting_until: null,
    attention: ["no_recent_sync"], window_gaps: [], interruptions: [], rejected_matches: 0,
    league_shortfalls: [{ start: at, end: at, missing: 2 }],
  },
};

let answers: Record<string, unknown>;

beforeEach(() => {
  answers = {};
  vi.stubGlobal("scrollTo", vi.fn());
  vi.stubGlobal("fetch", async (path: string) => {
    const found = answers[path.split("?")[0]!];
    if (found instanceof Error) throw found;
    return found === undefined
      ? new Response('{"detail":"no such match"}', { status: 404 })
      : new Response(JSON.stringify(found));
  });
});
afterEach(() => {
  cleanup();
  location.hash = "";
});

function open(hash: string) {
  location.hash = hash;
  render(<App />);
}

test("every number carries its evidence", async () => {
  answers["/api/matches/9"] = match;
  open("#/matches/9");
  const row = (await screen.findByRole("link", { name: "Ada" })).closest("tr")!;
  const cells = within(row).getAllByRole("cell").map((cell) => cell.textContent);
  // Position, time, goals, assists, shots, passes completed and attempted, tackles.
  expect(cells.slice(0, 9)).toEqual(
    ["Midfielder", "90 min", "0", "–", "–", "15 | 10", "–", "4*", "–"],
  );
  expect(within(row).getByText("Surplus")).toBeTruthy();
  expect(screen.getByText(/EA's opinion/)).toBeTruthy();
});

test("held players show nothing but their name", async () => {
  answers["/api/matches/9"] = match;
  open("#/matches/9");
  const row = (await screen.findByRole("link", { name: "Bo" })).closest("tr")!;
  expect(row.textContent).toBe("BoHidden until the in-game screens are readHeld back");
});

test("names are text, never markup", async () => {
  answers["/api/matches/9"] = match;
  open("#/matches/9");
  expect((await screen.findByRole("heading", { level: 1 })).textContent).toContain("<b>Rivals</b>");
});

test("match history flags what is uncertain", async () => {
  answers["/api/matches"] = { total: 60, offset: 25, matches: [summary] };
  open("#/matches?offset=25");
  expect(await screen.findByText("corrected by EA, 1 disputed, 1 held back")).toBeTruthy();
  expect(screen.getByText("Ambiguous")).toBeTruthy();
  expect(screen.getByRole("link", { name: "Older" }).getAttribute("href")).toBe("#/matches?offset=50");
  expect(screen.getByRole("link", { name: "Newer" }).getAttribute("href")).toBe("#/matches?offset=0");
});

test("an empty archive is explained and losses are stated", async () => {
  answers["/api/overview"] = overview;
  open("");
  expect(await screen.findByText("No matches are stored yet.")).toBeTruthy();
  expect(screen.getByText(/No complete sync recently/)).toBeTruthy();
  expect(screen.getByText("2 league matches possibly missing based on EA’s counter")).toBeTruthy();
});

test("a failure says what happened and can be retried", async () => {
  answers["/api/players"] = new TypeError("failed to fetch");
  open("#/players");
  expect(await screen.findByText("The application's server is not running.")).toBeTruthy();
  answers["/api/players"] = [];
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("No players are stored yet.")).toBeTruthy();
});

test("an unknown match gives the server's reason", async () => {
  open("#/matches/404");
  expect(await screen.findByText("The server answered: no such match.")).toBeTruthy();
});


test("a held profile makes no claim of zero time", async () => {
  answers["/api/players/2"] = {
    player: { id: "2", name: "Bo", appearances: 1, first: at, last: at, current_member: null },
    positions: {}, recorded_seconds: null, appearances: [], offset: 0, evidence: { ...none, held: 1 },
  } satisfies Schema["PlayerProfile"];
  open("#/players/2");
  expect(await screen.findByText(/No playing time available/)).toBeTruthy();
  expect(screen.getByText(/EA's opinion/)).toBeTruthy();
});
