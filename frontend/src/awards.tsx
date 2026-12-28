import { type Schema, useApi } from "./api";
import goldball from "./art/goldball.webp";
import { Figures, Load, Section } from "./parts";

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

export function BallonDor() {
  const overview = useApi<Schema["Overview"]>("/api/overview");
  return (
    <>
      <section className="award">
        <img className="ball" src={goldball} alt="" />
        <div className="wrap">
          <h1 tabIndex={-1}>Ballon d’Or monthly rankings</h1>
          <div className="big gilt">FC 27</div>
          <p>One award for the whole game year, planned for August or September 2027.</p>
          <div className="plate reason">
            <h2>No standings yet</h2>
            <p>
              The scoring rules are not approved, so nobody is ranked. Once they are, the standings
              will be updated every month, and the top place is called Leader until the award is final.
            </p>
          </div>
        </div>
      </section>
      <div className="band pale">
        <div className="wrap stack">
          <Section title="How it will be judged" note="The principles are approved. The numbers behind them are not.">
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
