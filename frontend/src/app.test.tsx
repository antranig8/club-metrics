import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Schema } from "./api";
import { App } from "./App";
import { monthName, monthsBetween } from "./text";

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
  club: "Example FC", match: summary, corrected_at: [at], technical_pilot: false, shows_rating: true,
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
    last_sync: null, first_sync: null, up_to_date: false, waiting_until: null,
    attention: ["no_recent_sync"], window_gaps: [], interruptions: [], rejected_matches: 0,
    league_shortfalls: [{ start: at, end: at, missing: 2 }],
  },
};

const LOCAL: Schema["Session"] = { login: false, name: null, role: "owner", individuals: true, synthetic: false };

let answers: Record<string, unknown>;

beforeEach(() => {
  answers = { "/api/session": LOCAL };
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

test("EA's opinion leaves no trace while it is switched off", async () => {
  answers["/api/matches/9"] = { ...match, shows_rating: false };
  open("#/matches/9");
  await screen.findByRole("link", { name: "Ada" });
  expect(screen.queryByText(/EA's (rating|opinion)/)).toBeNull();
  expect(screen.queryByText(/8\.25/)).toBeNull();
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
  answers["/api/matches"] = {
    total: 60, offset: 25, matches: [summary], first: at, last: at, records: [],
  } satisfies Schema["MatchPage"];
  open("#/matches?offset=25");
  expect(
    await screen.findByText("phase ambiguous, corrected by EA, 7 people, 1 disputed, 1 held back"),
  ).toBeTruthy();
  expect(screen.getByRole("link", { name: "Older" }).getAttribute("href")).toBe("#/matches?offset=50");
  expect(screen.getByRole("link", { name: "Newer" }).getAttribute("href")).toBe("#/matches");
});

test("filters keep each other and start again at the first page", async () => {
  const asked: string[] = [];
  const answer = fetch;
  vi.stubGlobal("fetch", (path: string) => (asked.push(path), answer(path)));
  answers["/api/matches"] = {
    total: 1, offset: 0, matches: [summary], first: "2026-10-15T12:00:00Z", last: at, records: [],
  } satisfies Schema["MatchPage"];
  open("#/matches?category=league&month=2026-11&offset=25");
  const won = await screen.findByRole("link", { name: "Won" });
  expect(won.getAttribute("href")).toBe("#/matches?category=league&month=2026-11&result=win");
  const months = within(await screen.findByRole("navigation", { name: "Month" })).getAllByRole("link");
  // A month is where the reader is, so the server gets the exact moments.
  const { searchParams } = new URL(asked.at(-1)!, "http://x");
  expect(searchParams.get("start")).toBe(new Date(2026, 10, 1).toISOString());
  expect(searchParams.get("end")).toBe(new Date(2026, 11, 1).toISOString());
  expect(months.length).toBeGreaterThanOrEqual(4); // All, October, the empty November, December.
  expect(months.find((m) => m.getAttribute("aria-current"))?.getAttribute("href")).toContain("2026-11");
});

test("an unknown score is never drawn as zero", async () => {
  answers["/api/overview"] = {
    ...overview,
    records: [{
      category: "league", matches: 1, first: at, last: at, wins: 0, draws: 0, losses: 0, unknown: 1,
      goals_for: 0, goals_against: 0, matches_with_score: 0, clean_sheets: 0,
    }],
  } satisfies Schema["Overview"];
  const blank = { ...summary, opponent: null, goals_for: null, goals_against: null, result: null };
  answers["/api/matches"] = { total: 1, offset: 0, matches: [blank], first: at, last: at, records: [] };
  open("");
  expect((await screen.findAllByText("?–?")).length).toBe(2);
  expect(screen.getByText("Clean sheets").nextSibling?.textContent).toBe("?");
  expect(screen.getAllByRole("img", { name: "Result unknown" }).length).toBe(3);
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


test("a broken address shows the missing page", async () => {
  for (const address of ["#/players/%", "#/matches/%E0%A4%A", "#/nowhere"]) {
    open(address);
    expect(await screen.findByRole("heading", { name: "There is no such page" })).toBeTruthy();
    cleanup();
  }
});

test("a held profile makes no claim of zero time", async () => {
  answers["/api/players/2"] = {
    player: { id: "2", name: "Bo", appearances: 1, first: at, last: at, current_member: null, shirt: null },
    positions: {}, recorded_seconds: null, shows_rating: true, appearances: [], offset: 0, evidence: { ...none, held: 1 },
  } satisfies Schema["PlayerProfile"];
  open("#/players/2");
  expect(await screen.findByText(/No playing time available/)).toBeTruthy();
  expect(screen.getByText(/EA's opinion/)).toBeTruthy();
});

test("nothing is requested or shown before signing in", async () => {
  answers["/api/session"] = { ...LOCAL, login: true, role: null, individuals: false, synthetic: true };
  const asked: [string, RequestInit?][] = [];
  const answer = fetch;
  vi.stubGlobal("fetch", async (path: string, options?: RequestInit) => {
    asked.push([path, options]);
    if (options?.method !== "POST") return answer(path, options);
    if (!String(options.body).includes("cm_right")) return new Response("{}", { status: 401 });
    answers["/api/session"] = { ...LOCAL, login: true, name: "ada", role: "member", individuals: false };
    return new Response(null, { status: 204 });
  });
  open("#/players");
  const field = await screen.findByLabelText("Your key");
  // Inside a landmark, so that nobody skips past it.
  expect(screen.getByRole("complementary", { name: "About this data" }).textContent).toMatch(/Synthetic data/);
  await userEvent.type(field, "cm_wrong{Enter}");
  expect((await screen.findByRole("alert")).textContent).toMatch(/not valid/);
  expect(asked.every(([path]) => path === "/api/session")).toBe(true);
  await userEvent.clear(field);
  await userEvent.type(field, "cm_right{Enter}");
  expect(await screen.findByRole("button", { name: "Sign out" })).toBeTruthy();
  // Individual players are for the owner. The server enforces it.
  expect(screen.queryByRole("link", { name: "Players" })).toBeNull();
});

test("a member finds no way to pages about individuals, and none is requested", async () => {
  answers["/api/session"] = { ...LOCAL, login: true, name: "bo", role: "member", individuals: false };
  answers["/api/overview"] = {
    ...overview,
    records: [{
      category: "league", matches: 1, wins: 1, draws: 0, losses: 0, unknown: 0, matches_with_score: 1,
      goals_for: 3, goals_against: 1, clean_sheets: 0, first: at, last: at,
    }],
  };
  answers["/api/matches"] = { total: 1, offset: 0, matches: [summary], records: [], first: at, last: at };
  answers["/api/statistics"] = { statistics: [] };
  const asked: string[] = [];
  const answer = fetch;
  vi.stubGlobal("fetch", async (path: string) => {
    asked.push(path);
    return answer(path);
  });
  for (const address of ["", "#/matches", "#/ballon-dor", "#/statistics"]) {
    open(address);
    await screen.findByRole("heading", { level: 1 });
    if (address === "" || address === "#/matches") expect((await screen.findAllByText("<b>Rivals</b>")).length).toBeGreaterThan(0);
    for (const link of screen.getAllByRole("link")) {
      expect(link.getAttribute("href") ?? "").not.toMatch(/^#\/(matches\/|players)/);
    }
    cleanup();
  }
  // The chart keeps its descriptions without the links.
  open("");
  expect(await screen.findByRole("img", { name: /3–1 against <b>Rivals/ })).toBeTruthy();
  cleanup();
  for (const address of ["#/matches/9", "#/players", "#/players/2"]) {
    open(address);
    expect(await screen.findByRole("heading", { name: "Only the owner can open this page" })).toBeTruthy();
    cleanup();
  }
  expect(asked.filter((path) => /players|matches\/|squad|roster/.test(path))).toEqual([]);
});

test("an ended session returns to the sign-in page", async () => {
  answers["/api/session"] = { ...LOCAL, login: true, name: "ada", role: "owner" };
  const answer = fetch;
  vi.stubGlobal("fetch", async (path: string) => {
    if (path === "/api/session") return answer(path);
    answers["/api/session"] = { ...LOCAL, login: true, role: null, individuals: false };
    return new Response('{"detail":"sign in first"}', { status: 401 });
  });
  open("");
  expect(await screen.findByLabelText("Your key")).toBeTruthy();
});

test("month names are short, distinct and free of the year in any language", () => {
  const months = monthsBetween("2026-12-01T00:00", "2027-08-01T00:00");
  for (const locale of ["en-US", "ja-JP", "de-DE", "hu-HU"]) {
    const names = months.map((m) => monthName(m, locale));
    expect(new Set(names).size).toBe(9);
    expect(names.join()).not.toMatch(/202/);
  }
});

test("the Ballon d'Or page shows the current squad and ranks nobody", async () => {
  const asked: string[] = [];
  const answer = fetch;
  vi.stubGlobal("fetch", (path: string) => (asked.push(path), answer(path)));
  answers["/api/overview"] = overview;
  answers["/api/roster"] = {
    members: [{ id: "7", name: "Cy", shirt: 9 }, { id: null, name: "Bo", shirt: null }, { id: null, name: "Bo", shirt: null }], some_placed_last: true,
  } satisfies Schema["Squad"];
  open("#/ballon-dor");
  expect(await screen.findByRole("heading", { name: "Standings haven’t started" })).toBeTruthy();
  await screen.findByText("Playoff");
  expect(asked.toSorted()).toEqual(["/api/overview", "/api/roster", "/api/session"]);
  // The order given, a name and nothing else on each plate.
  expect([...document.querySelectorAll(".person")].map((p) => p.textContent)).toEqual(["Cy9Cy", "BoBo", "BoBo"]);
  // Without a stored match there is no page to open.
  expect([...document.querySelectorAll(".person")].map((p) => p.getAttribute("href"))).toEqual(["#/players/7", null, null]);
  // The one exception to the alphabet is explained.
  expect(screen.getByText(/a few that the owner placed last. Their place says nothing about merit/)).toBeTruthy();
  // Ten empty places. No name may ever reach the board, the chart or the monthly cards.
  const places = [...document.querySelectorAll(".board > li")];
  expect(places.map((p) => p.querySelector(".num")!.textContent)).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]);
  expect(places.every((p) => p.querySelector(".nm")!.textContent === "To be decided")).toBe(true);
  for (const part of [".board", ".chart", ".leads"]) {
    expect(document.querySelector(part)!.textContent).not.toMatch(/Cy|Bo/);
  }
  expect(document.querySelectorAll(".lead-card")).toHaveLength(9);
  // The visible words name each month, and the year is added for whoever cannot see the title.
  const strip = within(screen.getByRole("navigation", { name: "Month" })).getAllByRole("link");
  expect(strip).toHaveLength(9);
  expect(strip.every((link) => !link.hasAttribute("aria-label"))).toBe(true);
  expect(strip[0]!.textContent).toMatch(/ 2026/);
  // Approved rules alone would release nothing, and the months are not Player of the Month.
  expect(screen.getByText(/one step of several before anything is published/)).toBeTruthy();
  expect(screen.getByText(/provisional. Player of the Month is a separate award/)).toBeTruthy();
  expect(screen.queryByText(/winner/i)).toBeNull();
  location.hash = "#/ballon-dor?month=2027-08";
  await vi.waitFor(() => expect(document.querySelector(".big")!.textContent).toBe("August 2027"));
  expect(screen.getByRole("link", { name: "Next month" }).getAttribute("href")).toBeNull();
});
