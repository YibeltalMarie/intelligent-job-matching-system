import type { GraphPanel, GridPanel, KvPanel, ListPanel, Panel, TextPanel, Tone } from "../api";

const STROKE: Record<Tone, string> = {
  default: "var(--border-strong)",
  active: "var(--warning-solid)",
  done: "var(--success-solid)",
  frontier: "var(--info-solid)",
  highlight: "var(--highlight-solid)",
  danger: "var(--danger-solid)",
  muted: "var(--border-default)",
};
const FILL: Record<Tone, string> = {
  default: "var(--bg-surface)",
  active: "var(--warning-subtle)",
  done: "var(--success-subtle)",
  frontier: "var(--info-subtle)",
  highlight: "var(--highlight-subtle)",
  danger: "var(--danger-subtle)",
  muted: "var(--bg-subtle)",
};
const TEXT: Record<Tone, string> = {
  default: "var(--text-primary)",
  active: "var(--warning-text)",
  done: "var(--success-text)",
  frontier: "var(--info-text)",
  highlight: "var(--highlight-text)",
  danger: "var(--danger-text)",
  muted: "var(--text-tertiary)",
};

const toneClass = (t: Tone | null | undefined) => (t && t !== "default" ? `tone-${t}` : "");

export function PanelView({ panel }: { panel: Panel }) {
  return (
    <section className="card">
      <div className="panel-title">{panel.title}</div>
      {panel.type === "graph" && <GraphView panel={panel} />}
      {panel.type === "grid" && <GridView panel={panel} />}
      {panel.type === "text" && <TextView panel={panel} />}
      {panel.type === "list" && <ListView panel={panel} />}
      {panel.type === "kv" && <KvView panel={panel} />}
    </section>
  );
}

/** Nodes at the backend's abstract coordinates, scaled into the viewport. */
function GraphView({ panel }: { panel: GraphPanel }) {
  const { nodes, edges } = panel;
  if (!nodes.length) return <div className="muted t-small">Empty</div>;
  const xs = nodes.map((n) => n.x);
  const ys = nodes.map((n) => n.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const unitX = 76;
  const unitY = 90;
  const pad = 46;
  const width = Math.max(320, (maxX - minX) * unitX + pad * 2);
  const height = Math.max(160, (maxY - minY) * unitY + pad * 2);
  const px = (x: number) => pad + (x - minX) * unitX;
  const py = (y: number) => pad + (y - minY) * unitY;
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const r = 22;
  const tones = new Set(edges.map((e) => e.tone));

  return (
    <svg className="graph" viewBox={`0 0 ${width} ${height}`} style={{ maxHeight: nodes.length > 10 ? 760 : 520 }} role="img" aria-label={panel.title}>
      <defs>
        {[...tones].map((tone) => (
          <marker key={tone} id={`arrow-${tone}`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill={STROKE[tone]} />
          </marker>
        ))}
      </defs>
      {edges.map((e, i) => {
        const a = byId.get(e.source);
        const b = byId.get(e.target);
        if (!a || !b) return null;
        const x1 = px(a.x);
        const y1 = py(a.y);
        const x2 = px(b.x);
        const y2 = py(b.y);
        const len = Math.hypot(x2 - x1, y2 - y1) || 1;
        const ux = (x2 - x1) / len;
        const uy = (y2 - y1) / len;
        const sx = x1 + ux * r;
        const sy = y1 + uy * r;
        const ex = x2 - ux * (r + (panel.directed ? 3 : 0));
        const ey = y2 - uy * (r + (panel.directed ? 3 : 0));
        // dashed edges (failure links) curve so they do not hide tree edges
        const curve = e.dashed ? `Q ${(sx + ex) / 2 + uy * 30} ${(sy + ey) / 2 - ux * 30} ${ex} ${ey}` : `L ${ex} ${ey}`;
        const strong = e.tone !== "default" && e.tone !== "muted";
        return (
          <g key={i}>
            <path
              d={`M ${sx} ${sy} ${curve}`}
              fill="none"
              stroke={STROKE[e.tone]}
              strokeWidth={strong ? 3 : 1.5}
              strokeLinecap="round"
              strokeDasharray={e.dashed ? "6 5" : undefined}
              markerEnd={panel.directed ? `url(#arrow-${e.tone})` : undefined}
            />
            {e.label && (
              <text x={(sx + ex) / 2} y={(sy + ey) / 2 - 5} fontSize="11" fontFamily="var(--font-mono)" textAnchor="middle" fill="var(--text-secondary)" stroke="var(--bg-surface)" strokeWidth="4" paintOrder="stroke">
                {e.label}
              </text>
            )}
          </g>
        );
      })}
      {nodes.map((n) => (
        <g key={n.id}>
          <circle cx={px(n.x)} cy={py(n.y)} r={r} fill={FILL[n.tone]} stroke={STROKE[n.tone]} strokeWidth={n.tone === "default" ? 1.5 : 2.5} />
          <text x={px(n.x)} y={py(n.y) + 4} fontSize={n.label.length > 5 ? 10 : 12} fontWeight={600} textAnchor="middle" fill={TEXT[n.tone]}>
            {n.label.length > 8 ? n.label.slice(0, 7) + "…" : n.label}
          </text>
          <title>{n.label}</title>
          {n.sub && (
            <text x={px(n.x)} y={py(n.y) + r + 14} fontSize="10.5" fontFamily="var(--font-mono)" textAnchor="middle" fill="var(--text-secondary)">
              {n.sub}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

function GridView({ panel }: { panel: GridPanel }) {
  const hasHeader = panel.columns.some((c) => c !== "");
  return (
    <div className="table-wrap">
      <table className="lab-grid">
        {hasHeader && (
          <thead>
            <tr>
              {panel.row_labels && <th />}
              {panel.columns.map((c, i) => (
                <th key={i}>{c}</th>
              ))}
            </tr>
          </thead>
        )}
        <tbody>
          {panel.rows.map((row, ri) => (
            <tr key={ri}>
              {panel.row_labels && <th>{panel.row_labels[ri]}</th>}
              {row.map((c, ci) => (
                <td key={ci} className={toneClass(c.tone)} style={{ textAlign: c.v.length > 8 ? "left" : "center" }}>
                  {c.v}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TextView({ panel }: { panel: TextPanel }) {
  // later marks win, so the active window shows above earlier matches
  const tones: (Tone | null)[] = Array.from(panel.text, () => null);
  for (const m of panel.marks) for (let i = Math.max(0, m.start); i < Math.min(m.end, tones.length); i++) tones[i] = m.tone;
  return (
    <div className="text-view">
      {Array.from(panel.text).map((ch, i) => (
        <span key={i} className={`${toneClass(tones[i])} ${panel.pointer === i ? "ptr" : ""}`}>
          {ch === " " ? "\u00a0" : ch}
        </span>
      ))}
    </div>
  );
}

function ListView({ panel }: { panel: ListPanel }) {
  if (!panel.items.length) return <div className="muted t-small">Empty</div>;
  return (
    <div className="list-view">
      {panel.items.map((it, i) => (
        <span key={i} className={toneClass(it.tone)}>
          {it.label}
        </span>
      ))}
    </div>
  );
}

function KvView({ panel }: { panel: KvPanel }) {
  return (
    <div className="kv">
      {panel.items.map(([k, v]) => (
        <span key={k} style={{ display: "contents" }}>
          <span>{k}</span>
          <b className="right">{v}</b>
        </span>
      ))}
    </div>
  );
}
