import type { Match, SkillRef } from "../api";
import { Icon } from "./icons";
import { ScoreBar, SkillChips } from "./ui";

export const FEATURES: { key: string; label: string; color: string; help: string }[] = [
  { key: "semantic", label: "Semantic", color: "var(--data-semantic)", help: "How close the texts are in meaning" },
  { key: "keyword", label: "Keywords", color: "var(--data-keyword)", help: "TF-IDF similarity of the full texts" },
  { key: "coverage", label: "Coverage", color: "var(--data-coverage)", help: "Share of required skills already held" },
  { key: "gap", label: "Skill gap", color: "var(--data-gap)", help: "Dijkstra distance to missing skills (smaller is better)" },
  { key: "experience", label: "Experience", color: "var(--data-experience)", help: "Years against the years asked for" },
];

/** Score, the weighted contribution of each feature, matched and missing skills. */
export function MatchExplain({ match, learningPath, compact }: { match: Match; learningPath?: SkillRef[] | null; compact?: boolean }) {
  const total = Object.values(match.contributions).reduce((a, b) => a + b, 0) || 1;
  return (
    <div className="stack">
      <div className="stack-8">
        <div className="row-between">
          <span className="t-overline">Match score</span>
        </div>
        <ScoreBar score={match.score} />
      </div>
      <div className="stack-8">
        <span className="t-overline">What makes up the score</span>
        <div className="contrib" aria-label="Score contributions">
          {FEATURES.map((f) => (
            <span key={f.key} title={`${f.label}: ${(match.contributions[f.key] * 100).toFixed(1)} points`} style={{ width: `${(match.contributions[f.key] / total) * match.score * 100}%`, background: f.color }} />
          ))}
        </div>
        {!compact && (
          <div className="stack-8" style={{ marginTop: 4 }}>
            {FEATURES.map((f) => {
              const raw = match.features[f.key] ?? 0;
              const shown = f.key === "gap" ? 1 - raw : raw;
              return (
                <div key={f.key} className="feature-row" title={f.help}>
                  <span className="secondary row" style={{ gap: 6 }}>
                    <i style={{ width: 8, height: 8, borderRadius: "50%", background: f.color, display: "inline-block" }} />
                    {f.label}
                  </span>
                  <div className="bar">
                    <span style={{ width: `${Math.round(shown * 100)}%`, background: f.color }} />
                  </div>
                  <span className="right t-small strong">+{(match.contributions[f.key] * 100).toFixed(1)}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>
      <div className="stack-8">
        <span className="t-overline">Matched skills ({match.matched_skills.length})</span>
        <SkillChips skills={match.matched_skills} tone="success" empty="No required skill matched yet" />
      </div>
      <div className="stack-8">
        <span className="t-overline">Missing skills ({match.missing_skills.length})</span>
        {match.gap_details.length ? (
          <div className="stack-8">
            {match.gap_details.map((g) => (
              <div key={g.skill.id} className="row" style={{ alignItems: "flex-start" }}>
                <span className="badge danger">{g.skill.name}</span>
                <span className="t-small muted" style={{ paddingTop: 2 }}>
                  {g.nearest_known ? (
                    <>
                      {g.distance} step{g.distance === 1 ? "" : "s"} from {g.nearest_known.name}
                      {g.path.length > 2 && <> via {g.path.slice(1, -1).join(", ")}</>}
                    </>
                  ) : (
                    "not connected to any skill you have"
                  )}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <span className="t-small muted">Nothing missing</span>
        )}
      </div>
      {learningPath && learningPath.length > 0 && (
        <div className="stack-8">
          <span className="t-overline row" style={{ gap: 6 }}>
            <Icon name="route" size={14} /> Learning path
          </span>
          <ol className="t-small" style={{ margin: 0, paddingLeft: 20, lineHeight: "22px" }}>
            {learningPath.map((s) => (
              <li key={s.id}>{s.name}</li>
            ))}
          </ol>
          <span className="t-caption muted">Ordered by topological sort over prerequisites, so each skill comes after what it builds on.</span>
        </div>
      )}
    </div>
  );
}

export function ContribLegend() {
  return (
    <div className="legend">
      {FEATURES.map((f) => (
        <span key={f.key}>
          <i style={{ background: f.color }} />
          {f.label}
        </span>
      ))}
    </div>
  );
}
