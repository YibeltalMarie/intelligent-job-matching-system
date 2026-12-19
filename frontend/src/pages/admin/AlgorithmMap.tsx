import { Link, useNavigate } from "react-router-dom";
import { Card, PageHeader } from "../../components/ui";

interface Box {
  title: string;
  algos: string[];
  where: string;
  to: string;
}

const PIPELINE: Box[] = [
  { title: "Read the text", algos: ["Aho-Corasick", "Edit distance", "Union find"], where: "CV upload, job post", to: "/admin/walkthrough?kind=seeker" },
  { title: "Build the pool", algos: ["Hash table index"], where: "Matches, suggestions", to: "/admin/walkthrough?kind=seeker" },
  { title: "Skill gap", algos: ["Dijkstra"], where: "Every score", to: "/admin/walkthrough?kind=seeker" },
  { title: "Score", algos: ["TF-IDF", "Weighted sum"], where: "Every match", to: "/admin/walkthrough?kind=company" },
  { title: "Rank top k", algos: ["Binary heap", "Merge sort (all)"], where: "Matches, applicants", to: "/admin/walkthrough?kind=company" },
  { title: "Learning path", algos: ["Topological sort"], where: "Job and applicant pages", to: "/admin/walkthrough?kind=seeker" },
];

const AROUND: Box[] = [
  { title: "Duplicate check", algos: ["Rabin-Karp fingerprints", "Suffix array and LCP", "Union find groups"], where: "Admin · Duplicate check", to: "/admin/walkthrough?kind=duplicates" },
  { title: "Taxonomy edits", algos: ["DFS cycle check", "Union find aliases"], where: "Admin · Skill taxonomy", to: "/admin/taxonomy" },
  { title: "Scenarios (lab only)", algos: ["Gale-Shapley", "Edmonds-Karp with BFS", "Set cover, exact and greedy"], where: "Admin · Scenarios", to: "/admin/scenarios" },
  { title: "Benchmark baselines", algos: ["KMP", "Linear probing", "Python dict"], where: "Admin · Benchmarks", to: "/admin/benchmarks" },
];

const ROWS: { name: string; lab: string; role: string; where: string; walk?: string }[] = [
  { name: "Aho-Corasick", lab: "aho_corasick", role: "Finds every skill name and alias in a CV or job post in one pass", where: "CV upload, job editor", walk: "/admin/walkthrough?kind=seeker" },
  { name: "Edit distance", lab: "edit_distance", role: "Fixes misspelled skills such as Javscript", where: "CV upload, job editor", walk: "/admin/walkthrough?kind=seeker" },
  { name: "Union find", lab: "union_find", role: "Merges spellings of one skill; groups copied CVs", where: "Skill taxonomy, duplicate check", walk: "/admin/walkthrough?kind=duplicates" },
  { name: "Hash table (chaining)", lab: "hash_table", role: "Inverted index skill → jobs and skill → seekers", where: "Matches, suggested candidates", walk: "/admin/walkthrough?kind=seeker" },
  { name: "Dijkstra", lab: "dijkstra", role: "Distance from known skills to each missing skill (gap feature)", where: "Every match score", walk: "/admin/walkthrough?kind=seeker" },
  { name: "Binary heap", lab: "binary_heap", role: "Keeps the top k jobs or applicants without a full sort", where: "My matches, Applicants tab", walk: "/admin/walkthrough?kind=company" },
  { name: "Merge sort (indirect)", lab: "merge_sort", role: "Full stable ranking of all applicants", where: "Applicants tab, Full ranking" },
  { name: "Topological sort", lab: "topological_sort", role: "Orders missing skills so prerequisites come first", where: "Job page, application page", walk: "/admin/walkthrough?kind=seeker" },
  { name: "Depth first search", lab: "dfs", role: "Detects prerequisite cycles before a taxonomy edit is saved", where: "Skill taxonomy" },
  { name: "Rabin-Karp", lab: "rabin_karp", role: "Rolling hash fingerprints of word windows", where: "Duplicate check", walk: "/admin/walkthrough?kind=duplicates" },
  { name: "Suffix array and LCP", lab: "suffix_array", role: "Longest passage two CVs share", where: "Duplicate check", walk: "/admin/walkthrough?kind=duplicates" },
  { name: "Breadth first search", lab: "bfs", role: "Finds augmenting paths inside Edmonds-Karp", where: "Scenarios" },
  { name: "Gale-Shapley", lab: "gale_shapley", role: "Stable matching under stated preferences", where: "Scenarios (lab only)" },
  { name: "Edmonds-Karp", lab: "edmonds_karp", role: "Maximum matching as a flow problem", where: "Scenarios (lab only)" },
  { name: "Set cover", lab: "set_cover", role: "Smallest team covering a skill list, exact against greedy", where: "Scenarios (lab only)" },
  { name: "Knuth-Morris-Pratt", lab: "kmp", role: "Baseline for Aho-Corasick", where: "Benchmarks" },
];

const W = 164;
const GAP = 19;
const W2 = 255;
const GAP2 = 20;

function BoxView({ b, x, y, w, h, accent }: { b: Box; x: number; y: number; w: number; h: number; accent?: boolean }) {
  const navigate = useNavigate();
  return (
    <g className="box" onClick={() => navigate(b.to)} role="link" aria-label={b.title}>
      <rect x={x} y={y} width={w} height={h} rx="10" fill={accent ? "var(--brand-subtle)" : "var(--bg-surface)"} stroke={accent ? "var(--brand-subtle-border)" : "var(--border-strong)"} strokeWidth="1.25" />
      <text x={x + 14} y={y + 26} fontSize="14" fontWeight="600" fill="var(--text-primary)">
        {b.title}
      </text>
      {b.algos.map((a, i) => (
        <text key={a} x={x + 14} y={y + 52 + i * 19} fontSize="12" fill="var(--text-brand)" fontWeight="500">
          {a}
        </text>
      ))}
      <text x={x + 14} y={y + h - 14} fontSize="11" fill="var(--text-tertiary)">
        {b.where}
      </text>
    </g>
  );
}

export default function AlgorithmMap() {
  const y1 = 46;
  const h1 = 132;
  const y2 = 250;
  const h2 = 132;
  return (
    <>
      <PageHeader
        crumbs={[{ label: "Simulation Lab" }, { label: "Algorithm map" }]}
        title="Where every algorithm works"
        description="The matching pipeline runs for every match a seeker or company sees. The boxes below it run around the pipeline. Click a box to see it in action."
      />
      <div className="stack-24">
        <Card>
          <svg className="map-svg" viewBox="0 0 1120 400" role="img" aria-label="Map of the algorithms in the project">
            <defs>
              <marker id="map-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M0 0L10 5L0 10z" fill="var(--text-tertiary)" />
              </marker>
            </defs>
            <text x="20" y="26" fontSize="12" fontWeight="600" letterSpacing="0.06em" fill="var(--text-tertiary)">
              MATCHING PIPELINE · RUNS FOR EVERY MATCH
            </text>
            {PIPELINE.map((b, i) => {
              const x = 20 + i * (W + GAP);
              return (
                <g key={b.title}>
                  <BoxView b={b} x={x} y={y1} w={W} h={h1} accent />
                  {i < PIPELINE.length - 1 && (
                    <path d={`M${x + W + 2} ${y1 + h1 / 2}H${x + W + GAP - 2}`} stroke="var(--text-tertiary)" strokeWidth="1.5" markerEnd="url(#map-arrow)" />
                  )}
                </g>
              );
            })}
            <text x="20" y={y1 + h1 + 30} fontSize="12" fill="var(--text-secondary)">
              Job seeker: CV in, top k jobs out. Company: job post in, top k applicants out. Same stages, opposite direction.
            </text>
            <text x="20" y={y2 - 16} fontSize="12" fontWeight="600" letterSpacing="0.06em" fill="var(--text-tertiary)">
              AROUND THE PIPELINE
            </text>
            {AROUND.map((b, i) => (
              <BoxView key={b.title} b={b} x={20 + i * (W2 + GAP2)} y={y2} w={W2} h={h2} />
            ))}
          </svg>
        </Card>
        <Card title="Every algorithm and its job" flush>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Algorithm</th>
                  <th>What it does in the project</th>
                  <th>Where it runs</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {ROWS.map((r) => (
                  <tr key={r.name}>
                    <td className="strong nowrap">{r.name}</td>
                    <td className="t-small secondary">{r.role}</td>
                    <td className="t-small">{r.where}</td>
                    <td className="right nowrap">
                      <Link to={`/admin/lab?algo=${r.lab}`} className="btn ghost sm">
                        Lab
                      </Link>
                      {r.walk && (
                        <Link to={r.walk} className="btn ghost sm">
                          Walkthrough
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </>
  );
}
