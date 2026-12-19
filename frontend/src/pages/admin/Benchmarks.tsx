import { useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { lab, type BenchmarkResult, type Experiment } from "../../api";
import { Button, Card, ErrorCallout, Field, Loading, PageHeader, Segmented, Tabs, useAsync } from "../../components/ui";

const COLORS = ["var(--data-semantic)", "var(--data-gap)", "var(--data-coverage)", "var(--data-experience)", "var(--data-keyword)"];

export default function Benchmarks() {
  const { data: experiments, error, loading } = useAsync(lab.experiments, []);
  const [selected, setSelected] = useState<string | null>(null);
  const exp = experiments?.find((e) => e.id === (selected ?? experiments[0]?.id));
  return (
    <>
      <PageHeader
        crumbs={[{ label: "Simulation Lab" }, { label: "Benchmarks" }]}
        title="Performance experiments"
        description="Measured runtime and counted operations against input size, compared with the theoretical complexity."
      />
      <ErrorCallout error={error} />
      {loading && <Loading />}
      {experiments && exp && (
        <>
          <Tabs value={exp.id} onChange={setSelected} tabs={experiments.map((e) => ({ value: e.id, label: e.title }))} />
          <ExperimentView key={exp.id} exp={exp} />
        </>
      )}
    </>
  );
}

function ExperimentView({ exp }: { exp: Experiment }) {
  const [sizes, setSizes] = useState(exp.default_sizes.join(", "));
  const [repeats, setRepeats] = useState(3);
  const [result, setResult] = useState<BenchmarkResult | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [metric, setMetric] = useState<"time_ms" | "ops">("time_ms");
  const [log, setLog] = useState(false);

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      const list = sizes.split(",").map((s) => Number(s.trim())).filter((n) => n > 0);
      setResult(await lab.runBenchmark(exp.id, list, repeats));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  const rows = result
    ? result.sizes.map((x) => {
        const row: Record<string, number> = { x };
        for (const s of result.series) {
          const p = s.points.find((pt) => pt.x === x);
          if (p) row[s.name] = Math.max(metric === "time_ms" ? p.time_ms : p.ops, log ? 0.001 : 0);
        }
        return row;
      })
    : [];

  return (
    <div className="stack">
      <Card title={exp.title} subtitle={exp.description}>
        <div className="stack">
          <p className="t-small">
            <b>Expected:</b> <span className="secondary">{exp.expected}</span>
          </p>
          <div className="row-12" style={{ alignItems: "flex-end" }}>
            <Field label={`Sizes (${exp.x_label}, up to ${exp.max_size})`} className="spacer">
              <input className="input mono" value={sizes} onChange={(e) => setSizes(e.target.value)} />
            </Field>
            <Field label="Repeats">
              <input className="input" type="number" min={1} max={10} value={repeats} onChange={(e) => setRepeats(Number(e.target.value))} style={{ width: 90 }} />
            </Field>
            <Button variant="primary" icon="play" busy={busy} onClick={run}>
              {busy ? "Running" : "Run experiment"}
            </Button>
          </div>
          <ErrorCallout error={error} />
        </div>
      </Card>
      {result && (
        <Card
          title="Results"
          actions={
            <div className="row-12">
              <label className="check t-small">
                <input type="checkbox" checked={log} onChange={(e) => setLog(e.target.checked)} /> Log scale
              </label>
              <Segmented
                value={metric}
                onChange={setMetric}
                options={[
                  { value: "time_ms", label: "Time (ms, median)" },
                  { value: "ops", label: "Operations" },
                ]}
              />
            </div>
          }
        >
          <ResponsiveContainer width="100%" height={340}>
            <LineChart data={rows} margin={{ top: 10, right: 24, left: 8, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-default)" />
              <XAxis dataKey="x" type="number" domain={["dataMin", "dataMax"]} tick={{ fontSize: 12 }} label={{ value: exp.x_label, position: "insideBottom", offset: -10, fontSize: 12 }} />
              <YAxis scale={log ? "log" : "auto"} domain={log ? ["auto", "auto"] : [0, "auto"]} allowDataOverflow tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend verticalAlign="top" wrapperStyle={{ fontSize: 12 }} />
              {result.series.map((s, i) => (
                <Line key={s.name} type="monotone" dataKey={s.name} stroke={COLORS[i % COLORS.length]} strokeWidth={2} dot />
              ))}
            </LineChart>
          </ResponsiveContainer>
          <div className="table-wrap" style={{ marginTop: 16 }}>
            <table className="table">
              <thead>
                <tr>
                  <th>{exp.x_label}</th>
                  {result.series.map((s) => (
                    <th key={s.name}>{s.name}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.sizes.map((x) => (
                  <tr key={x}>
                    <td className="mono">{x}</td>
                    {result.series.map((s) => {
                      const p = s.points.find((pt) => pt.x === x);
                      return (
                        <td key={s.name} className="t-small">
                          {p ? `${p.time_ms.toFixed(2)} ms · ${p.ops.toLocaleString()} ops` : "–"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="t-caption muted" style={{ marginTop: 12 }}>
            Timing depends on hardware and Python overhead, so compare the growth of the operation counts as well.
          </p>
        </Card>
      )}
    </div>
  );
}
