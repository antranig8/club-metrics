import { useEffect, useRef } from "react";
import { type Schema, useApi } from "./api";
import goldball from "./art/goldball.webp";
import rock from "./art/rock.webp";
import { css, Figures, Load, Section, Shirt } from "./parts";
import { monthsBetween } from "./text";

/** Approved policy in plain words. docs/judging-methodology.md decides, this only explains. */
const PRINCIPLES = [
  ["Your own play comes first", "What you do for the team in the matches you play decides most of it."],
  ["Missing matches never costs you", "Playing more does not add merit. Playing little can leave too little evidence to judge."],
  ["Every position can win", "You are judged in the role you played. Covering another position well earns a little extra."],
  ["Steady quality leads", "One bad night does little harm. Great performances in big matches add to a strong year."],
  ["League and playoff matches count", "Friendlies stay in the history and out of the award."],
  ["Team success is a small extra", "It counts through what you did for it. A lost match is never held against you by itself."],
] as const;

const NEEDED = [
  ["Approved scoring rules", "How much each kind of contribution counts. Nobody is compared before that is settled."],
  ["Numbers that belong to the player", "EA’s counts can include actions by AI teammates. They must be told apart first."],
  ["A fair way to judge defending and goalkeeping", "EA’s data says little about either."],
  ["Enough evidence", "If the leaders cannot be told apart reliably, there is no update that month."],
] as const;

/** The planned year. Its first and last day are still the owner's to decide. */
const MONTHS = monthsBetween("2026-12-01T00:00", "2027-08-01T00:00").map((m) => ({ ...m, short: m.long.slice(0, 3) }));
const PLACES = Array.from({ length: 10 }, (_, i) => i + 1);

export function BallonDor({ query }: { query: URLSearchParams }) {
  const now = new Date();
  const latest = Math.max(0, MONTHS.findLastIndex((m) => new Date(m.start) <= now));
  const asked = MONTHS.findIndex((m) => m.key === query.get("month"));
  const chosen = asked < 0 ? latest : asked;
  const strip = useRef<HTMLElement>(null);
  useEffect(() => {
    // Keeps the chosen month in sight where the strip scrolls sideways.
    const at = strip.current?.children[chosen] as HTMLElement | undefined;
    if (at) strip.current!.scrollLeft = at.offsetLeft - strip.current!.offsetLeft - (strip.current!.clientWidth - at.clientWidth) / 2;
  }, [chosen]);
  const overview = useApi<Schema["Overview"]>("/api/overview");
  const squad = useApi<Schema["SquadMember"][]>("/api/squad");
  return (
    <>
      <section className="award">
        <img className="ball" src={goldball} alt="" />
        <img className="rock" src={rock} alt="" />
        <div className="wrap">
          <h1 tabIndex={-1}>Ballon d’Or monthly rankings</h1>
          <div className="titled">
            <div className="big gilt">{MONTHS[chosen]!.long}</div>
            <nav className="steps" aria-label="Previous and next month">
              <Step to={chosen - 1} label="Previous month" path="M11.5 3 5.5 9l6 6" />
              <Step to={chosen + 1} label="Next month" path="m6.5 3 6 6-6 6" />
            </nav>
          </div>
          <p>One award for the whole FC 27 year, planned for August or September 2027.</p>
          <nav className="months" aria-label="Month" ref={strip}>
            {MONTHS.map((m, i) => (
              <a key={m.key} href={`#/ballon-dor?month=${m.key}`} aria-current={i === chosen ? "true" : undefined} aria-label={`${m.long}, ${i > latest ? "upcoming" : "no standings"}`}>
                {m.short}
                <small>{i > latest ? "Upcoming" : "No standings"}</small>
              </a>
            ))}
          </nav>
          <div className="unstarted">
            <h2>Standings haven’t started</h2>
            <p>The scoring rules are not approved, so nobody is ranked. Every place below is empty on purpose.</p>
          </div>
          <Board months={MONTHS.slice(Math.max(0, chosen - 5), Math.max(6, chosen + 1))} />
          <Load from={squad}>{(found) => <Squad of={found} />}</Load>
        </div>
      </section>
      <div className="band pale">
        <div className="wrap stack">
          <Section
            title="Standings through the year"
            note="Once the rules are approved, every monthly update adds a point to each player’s line. The dates of the season are not final."
          >
            <EmptyChart chosen={chosen} />
          </Section>
          <Section title="Leader after each month" note="The top place is called Leader until the award is final.">
            <ul className="leads">
              {MONTHS.map((m, i) => (
                <li key={m.key} className="plate lead-card">
                  <div className="se">{m.long}</div>
                  <h3 className="se">{i > latest ? "Upcoming" : "Not released"}</h3>
                </li>
              ))}
            </ul>
          </Section>
          <Section title="How it will be judged">
            <Points of={PRINCIPLES} />
          </Section>
          <Section title="Before the first standings">
            <Points of={NEEDED} />
          </Section>
          <Section title="Matches stored so far" note="Being stored does not mean a match is ready to count.">
            <Load from={overview}>
              {({ records }) => {
                const stored = (category: string) => records.find((r) => r.category === category)?.matches ?? 0;
                return <Figures of={[["League", stored("league")], ["Playoff", stored("playoff")]]} />;
              }}
            </Load>
          </Section>
        </div>
      </div>
    </>
  );
}

function Step({ to, label, path }: { to: number; label: string; path: string }) {
  const month = MONTHS[to];
  return (
    <a href={month && `#/ballon-dor?month=${month.key}`} aria-label={label} aria-disabled={month ? undefined : true} role={month ? undefined : "link"}>
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <path d={path} />
      </svg>
    </a>
  );
}

/** The approved board with every place empty. It must never receive a player before scoring is approved. */
function Board({ months }: { months: typeof MONTHS }) {
  return (
    <div className="lineup">
      <div className="vert gilt" aria-hidden="true">RANKING</div>
      <ol className="plates board">
        {PLACES.map((place) => (
          <li key={place} className={`plate place p${place}`}>
            <div className="cut"><Shirt name="" /></div>
            <div className="num se" aria-hidden="true">{place}</div>
            <div>
              {place === 1 && <b>Leader</b>}
              <div className="nm">To be decided</div>
            </div>
            {place > 3 && (
              <div className="trail" aria-hidden="true">
                {months.map((m) => <span key={m.key}>{m.short}<i className="se">–</i></span>)}
              </div>
            )}
            <span className="move" aria-hidden="true">–</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function EmptyChart({ chosen }: { chosen: number }) {
  return (
    <div className="chart" role="img" aria-label="An empty chart with ten places for each month. No standings have been released.">
      <div className="axis">{PLACES.map((place) => <span key={place} className="se">{place}</span>)}</div>
      <div className="plot">
        {MONTHS.map((m, i) => <span key={m.key} className={i === chosen ? "on" : undefined}>{m.short}</span>)}
        <p className="se">No standings yet</p>
      </div>
    </div>
  );
}

/** The approved plates without rank, movement or Leader. Equal plates, in the server's order. */
function Squad({ of }: { of: Schema["SquadMember"][] }) {
  if (of.length === 0) return null;
  return (
    <section className="lineup">
      <div className="vert gilt" aria-hidden="true">SQUAD</div>
      <div>
        <h2>The squad</h2>
        <p>This is not a ranking.</p>
        <ul className="plates">
          {of.map((p) => (
            <li key={p.name}>
              <a className="plate person" href={p.id === null ? undefined : `#/players/${encodeURIComponent(p.id)}`}>
                <div className="cut"><Shirt name={p.name} number={p.shirt} /></div>
                <div className="fit"><div className="nm" style={css({ "--size": `${130 / p.name.length}cqw` })}>{p.name}</div></div>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function Points({ of }: { of: readonly (readonly [string, string])[] }) {
  return (
    <ul className="points">
      {of.map(([title, text]) => (
        <li key={title}>
          <h3>{title}</h3>
          <p>{text}</p>
        </li>
      ))}
    </ul>
  );
}
