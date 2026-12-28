import { useEffect, useRef, useState } from "react";
import { Match, Matches, Overview, Player, Players, Statistics } from "./pages";

const LINKS = [
  ["", "Overview"],
  ["matches", "Matches"],
  ["players", "Players"],
  ["statistics", "What the numbers mean"],
] as const;

function page(section: string, id: string | undefined, query: URLSearchParams) {
  if (section === "") return <Overview />;
  if (section === "matches") return id ? <Match id={id} /> : <Matches query={query} />;
  if (section === "players") return id ? <Player id={id} query={query} /> : <Players />;
  if (section === "statistics") return <Statistics />;
  return <h1 tabIndex={-1}>There is no such page</h1>;
}

export function App() {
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

  return (
    <>
      <header>
        <span className="brand">ClubMetrics</span>
        <nav aria-label="Main">
          {LINKS.map(([link, label]) => (
            <a key={link} href={`#/${link}`} aria-current={link === section ? "page" : undefined}>
              {label}
            </a>
          ))}
        </nav>
      </header>
      <main ref={main} tabIndex={-1}>
        {page(section, id && decodeURIComponent(id), new URLSearchParams(query))}
      </main>
      <footer>Private archive. It describes and does not rate anyone. Numbers come from EA.</footer>
    </>
  );
}
