import { type FormEvent, useEffect, useRef, useState } from "react";
import { SIGNED_OUT, type Schema, signIn, signOut, useApi } from "./api";
import { BallonDor } from "./awards";
import { Match, Matches, Overview, Player, Players, Statistics } from "./pages";
import { Individuals, Load } from "./parts";

const LINKS = [
  ["", "Club", "Club"],
  ["matches", "Matches", "Matches"],
  ["players", "Players", "Players"],
  ["ballon-dor", "Ballon d’Or", "Ballon d’Or"],
  ["statistics", "What the numbers mean", "Numbers"],
] as const;

/** Nothing if the address was cut off or mistyped, such as `#/players/%`. */
function decoded(id: string | undefined): string | undefined | null {
  try {
    return id && decodeURIComponent(id);
  } catch {
    return null;
  }
}

function page(section: string, id: string | undefined | null, query: URLSearchParams, individuals: boolean) {
  if (id === null) return <Missing />;
  // The server refuses these as well. Not asking spares the reader an error message.
  if (!individuals && (section === "players" || (section === "matches" && id))) return <OwnersOnly />;
  if (section === "") return <Overview />;
  if (section === "matches") return id ? <Match id={id} /> : <Matches query={query} />;
  if (section === "players") return id ? <Player id={id} query={query} /> : <Players />;
  if (section === "ballon-dor") return <BallonDor query={query} />;
  if (section === "statistics") return <Statistics />;
  return <Missing />;
}

function Missing() {
  return (
    <div className="wrap blank">
      <h1 tabIndex={-1}>There is no such page</h1>
    </div>
  );
}

function OwnersOnly() {
  return (
    <div className="wrap blank">
      <h1 tabIndex={-1}>Only the owner can open this page</h1>
      <p>It shows individual players. Results and club records are on the other pages.</p>
    </div>
  );
}

export function App() {
  const session = useApi<Schema["Session"]>("/api/session");
  const { retry } = session;
  useEffect(() => {
    addEventListener(SIGNED_OUT, retry);
    return () => removeEventListener(SIGNED_OUT, retry);
  }, [retry]);
  return (
    <Load from={session}>
      {(who) => (
        <>
          {who.synthetic && (
            <aside className="synthetic" aria-label="About this data">
              Synthetic data. Every club, player and number is invented.
            </aside>
          )}
          {who.role ? <Pages who={who} onSignOut={retry} /> : <SignIn onSignedIn={retry} />}
        </>
      )}
    </Load>
  );
}

function SignIn({ onSignedIn }: { onSignedIn: () => void }) {
  const [problem, setProblem] = useState<string>();
  const [waiting, setWaiting] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const key = new FormData(event.currentTarget).get("key");
    setWaiting(true);
    const failed = await signIn(String(key));
    setWaiting(false);
    setProblem(failed);
    if (!failed) onSignedIn();
  }
  return (
    <main className="head wrap">
      <h1>ClubMetrics</h1>
      <p>This archive is private. Sign in with the key you were given.</p>
      <form onSubmit={submit}>
        <label htmlFor="key">Your key</label>
        <input id="key" name="key" type="password" autoComplete="current-password" required />
        <button type="submit" className="button primary" disabled={waiting}>
          Sign in
        </button>
      </form>
      {problem && <p role="alert">{problem}</p>}
    </main>
  );
}

function Pages({ who, onSignOut }: { who: Schema["Session"]; onSignOut: () => void }) {
  const [address, setAddress] = useState(location.hash);
  const main = useRef<HTMLElement>(null);
  useEffect(() => {
    const follow = () => {
      setAddress(location.hash);
      scrollTo(0, 0);
      main.current?.focus();
    };
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  const [path = "", query] = address.replace(/^#\/?/, "").split("?");
  const [section = "", id] = path.split("/");
  const title = LINKS.find(([link]) => link === section)?.[1];
  useEffect(() => {
    document.title = title ? `${title} · ClubMetrics` : "ClubMetrics";
  }, [title]);

  const links = LINKS.filter(([link]) => link !== "players" || who.individuals);
  const current = (link: string) => (link === section ? "page" : undefined);
  return (
    <>
      <a
        className="skip"
        href="#main"
        onClick={(event) => {
          event.preventDefault(); // The address belongs to the pages.
          main.current?.focus();
        }}
      >
        Skip to content
      </a>
      <header className="bar">
        <div className="wrap">
          <span className="logo">
            <img src="/icon.svg" alt="" width="34" height="34" />
            ClubMetrics
          </span>
          <nav aria-label="Main">
            {links.map(([link, label]) => (
              <a key={link} href={`#/${link}`} aria-current={current(link)}>
                {label}
              </a>
            ))}
          </nav>
          {who.login && (
            <button type="button" className="button" onClick={() => signOut().then(onSignOut)}>
              Sign out
            </button>
          )}
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1}>
        <Individuals.Provider value={who.individuals}>
          {page(section, decoded(id), new URLSearchParams(query), who.individuals)}
        </Individuals.Provider>
      </main>
      <footer className="foot">
        <div className="wrap">This site describes and does not rate anyone. Numbers come from EA.</div>
      </footer>
      {/* The same links within a thumb's reach. Only one of the two is ever displayed. */}
      <nav className="tabs" aria-label="Main">
        {links.map(([link, , label]) => (
          <a key={link} href={`#/${link}`} aria-current={current(link)}>
            {label}
          </a>
        ))}
      </nav>
    </>
  );
}
