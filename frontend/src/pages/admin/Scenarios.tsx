import { useState } from "react";
import { lab, type MatchingScenario, type SkillRef, type TeamScenario } from "../../api";
import { Badge, Button, Callout, Card, ErrorCallout, Field, PageHeader, SkillPicker } from "../../components/ui";

export default function Scenarios() {
  return (
    <>
      <PageHeader
        crumbs={[{ label: "Simulation Lab" }, { label: "Scenarios" }]}
        title="Scenario analyses"
        description="What an assignment or a team would look like on the current data, for teaching and comparison."
      />
      <div className="stack">
        <Callout>Lab only. The application ranks candidates and never assigns them to vacancies or makes hiring decisions.</Callout>
        <MatchingCard />
        <TeamCard />
      </div>
    </>
  );
}

function MatchingCard() {
  const [threshold, setThreshold] = useState(0.4);
  const [result, setResult] = useState<MatchingScenario | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      setResult(await lab.matchingScenario({ threshold, max_vacancies: 6, max_candidates: 12 }));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card title="Stable matching against maximum matching" subtitle="Pairs scoring at least the threshold are acceptable. Gale-Shapley leaves no blocking pair; Edmonds-Karp places as many people as possible.">
      <div className="stack">
        <div className="row-12" style={{ alignItems: "flex-end" }}>
          <Field label="Acceptability threshold">
            <input className="input" type="number" step={0.05} min={0} max={1} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} style={{ width: 120 }} />
          </Field>
          <Button variant="primary" icon="play" busy={busy} onClick={run}>
            Compare
          </Button>
        </div>
        <ErrorCallout error={error} />
        {result && (
          <>
            <div className="grid-2">
              {(["stable", "maximum"] as const).map((kind) => (
                <div key={kind} className="card" style={{ boxShadow: "none" }}>
                  <div className="row-between" style={{ marginBottom: 12 }}>
                    <span className="strong">{kind === "stable" ? "Gale-Shapley (stable)" : "Edmonds-Karp (maximum)"}</span>
                    <div className="row">
                      <Badge tone="brand">{result[kind].size} placed</Badge>
                      <Badge tone={result[kind].blocking_pairs.length ? "danger" : "success"}>{result[kind].blocking_pairs.length} blocking</Badge>
                    </div>
                  </div>
                  <table className="lab-grid" style={{ width: "100%" }}>
                    <tbody>
                      {Object.entries(result[kind].matching).map(([v, cs]) => (
                        <tr key={v}>
                          <th style={{ width: 90 }}>
                            {v} <span className="muted">({result.capacity[v]})</span>
                          </th>
                          <td style={{ textAlign: "left" }}>{cs.join(", ") || <span className="muted">none</span>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>
            <p className="t-caption muted">{result.note} C is a candidate id, V a vacancy id, (n) its openings.</p>
          </>
        )}
      </div>
    </Card>
  );
}

function TeamCard() {
  const [skills, setSkills] = useState<SkillRef[]>([
    { id: "python", name: "Python" },
    { id: "react", name: "React" },
    { id: "docker", name: "Docker" },
    { id: "postgresql", name: "PostgreSQL" },
  ]);
  const [result, setResult] = useState<TeamScenario | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      setResult(await lab.teamScenario(skills.map((s) => s.id)));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card title="Team formation (set cover, NP hard)" subtitle="The fewest candidates who together cover every skill: exact search against the greedy approximation.">
      <div className="stack">
        <Field label="Skills the team needs">
          <SkillPicker value={skills} onChange={setSkills} />
        </Field>
        <div>
          <Button variant="primary" icon="users" busy={busy} disabled={!skills.length} onClick={run}>
            Find team
          </Button>
        </div>
        <ErrorCallout error={error} />
        {result &&
          (result.error ? (
            <Callout tone="warning">{result.error}</Callout>
          ) : (
            <>
              <div className="grid-2">
                {(["greedy", "exact"] as const).map((kind) => (
                  <div key={kind} className="card" style={{ boxShadow: "none" }}>
                    <div className="row-between" style={{ marginBottom: 12 }}>
                      <span className="strong">{kind === "greedy" ? "Greedy approximation" : "Exact search"}</span>
                      <Badge tone="brand">{result[kind] ? `${result[kind]!.length} members` : "skipped"}</Badge>
                    </div>
                    <div className="stack-8">
                      {result[kind]?.map((c) => (
                        <div key={c} className="t-small">
                          <b className="mono">{c}</b> <span className="muted">{result.sets?.[c]?.join(", ")}</span>
                        </div>
                      ))}
                      {kind === "exact" && result.note && <span className="t-caption muted">{result.note}</span>}
                    </div>
                  </div>
                ))}
              </div>
              <p className="t-caption muted">{result.candidates_considered} candidates considered after removing dominated skill sets.</p>
            </>
          ))}
      </div>
    </Card>
  );
}
