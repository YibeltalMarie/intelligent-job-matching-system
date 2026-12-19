import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { lab, type LabAlgorithm, type LabRun } from "../../api";
import { PanelView } from "../../lab/Panels";
import { Badge, Button, Card, ErrorCallout, IconButton, Loading, PageHeader, useAsync } from "../../components/ui";

export default function Lab() {
  const { data: algorithms, error, loading } = useAsync(lab.algorithms, []);
  const [params, setParams] = useSearchParams();
  const selectedId = params.get("algo") ?? algorithms?.find((a) => a.id === "dijkstra")?.id ?? algorithms?.[0]?.id;
  const selected = algorithms?.find((a) => a.id === selectedId);

  const groups = useMemo(() => {
    const map = new Map<string, LabAlgorithm[]>();
    for (const a of algorithms ?? []) map.set(a.category, [...(map.get(a.category) ?? []), a]);
    return [...map.entries()];
  }, [algorithms]);

  return (
    <>
      <PageHeader
        crumbs={[{ label: "Simulation Lab" }, { label: selected?.category ?? "Algorithms" }]}
        title={
          selected ? (
            <div className="row-12">
              <h1>{selected.name}</h1>
              <Badge tone="brand">Chapter {selected.chapter}</Badge>
            </div>
          ) : (
            "Algorithms"
          )
        }
        description={selected?.summary ?? "Every run replays the trace of the same code the application uses."}
      />
      <ErrorCallout error={error} />
      {loading && <Loading />}
      {algorithms && (
        <div className="lab">
          <div className="card algo-list">
            {groups.map(([group, items]) => (
              <div key={group}>
                <div className="group t-overline">{group}</div>
                {items.map((a) => (
                  <button key={a.id} className={a.id === selectedId ? "on" : ""} onClick={() => setParams({ algo: a.id })}>
                    {a.name}
                  </button>
                ))}
              </div>
            ))}
          </div>
          {selected && <Runner key={selected.id} algo={selected} />}
        </div>
      )}
    </>
  );
}

function Runner({ algo }: { algo: LabAlgorithm }) {
  const [inputText, setInputText] = useState(() => JSON.stringify(algo.example, null, 2));
  const [run, setRun] = useState<LabRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(700);
  const timer = useRef<number | null>(null);

  const execute = async (text = inputText) => {
    setError(null);
    let input: unknown;
    try {
      input = JSON.parse(text);
    } catch (e) {
      setError(`The input is not valid JSON: ${(e as Error).message}`);
      return;
    }
    setBusy(true);
    try {
      const result = await lab.run(algo.id, input);
      setRun(result);
      setStep(0);
      setPlaying(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    void execute();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!playing || !run) return;
    timer.current = window.setTimeout(() => {
      if (step >= run.events.length - 1) setPlaying(false);
      else setStep((s) => s + 1);
    }, speed);
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
    };
  }, [playing, step, speed, run]);

  const loadDataset = async () => {
    setError(null);
    try {
      const text = JSON.stringify(await lab.datasetExample(algo.id), null, 2);
      setInputText(text);
      await execute(text);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const event = run?.events[step];
  const last = (run?.events.length ?? 1) - 1;

  return (
    <>
      <div className="stack" style={{ minWidth: 0 }}>
        <div className="card player">
          <div className="controls">
            <IconButton icon="skip-back" label="First step" disabled={!run} onClick={() => { setPlaying(false); setStep(0); }} />
            <IconButton icon="chevron-left" label="Previous step" disabled={!run || step === 0} onClick={() => setStep((s) => Math.max(0, s - 1))} />
            <Button variant="primary" icon={playing ? "pause" : "play"} disabled={!run || step >= last} onClick={() => setPlaying((p) => !p)}>
              {playing ? "Pause" : "Play"}
            </Button>
            <IconButton icon="chevron-right" label="Next step" disabled={!run || step >= last} onClick={() => setStep((s) => Math.min(last, s + 1))} />
            <IconButton icon="skip-forward" label="Last step" disabled={!run} onClick={() => { setPlaying(false); setStep(last); }} />
            <span className="t-small strong secondary" style={{ marginLeft: 8 }}>
              Step {run ? step + 1 : 0} of {run?.events.length ?? 0}
              {run?.truncated && " (trace limit reached)"}
            </span>
            <span className="spacer" />
            <span className="t-caption muted">Speed</span>
            <input className="range" type="range" min={100} max={1500} step={100} value={1600 - speed} onChange={(e) => setSpeed(1600 - Number(e.target.value))} style={{ width: 100 }} aria-label="Speed" />
          </div>
          {run && (
            <input
              className="range"
              type="range"
              min={0}
              max={last}
              value={step}
              aria-label="Step"
              onChange={(e) => {
                setPlaying(false);
                setStep(Number(e.target.value));
              }}
            />
          )}
          <div className="message">
            {event && <Badge tone={event.kind === "done" || event.kind === "result" ? "success" : "warning"}>{event.kind}</Badge>}
            <span>{event ? event.message : busy ? "Running…" : "Run the algorithm to see its steps."}</span>
          </div>
        </div>
        {event && (
          <div className="panels">
            {event.panels.map((p, i) => (
              <PanelView key={i} panel={p} />
            ))}
          </div>
        )}
        <Card
          title="Input"
          subtitle={algo.input_help}
          actions={
            <div className="row">
              <Button size="sm" variant="ghost" onClick={() => { const t = JSON.stringify(algo.example, null, 2); setInputText(t); void execute(t); }}>
                Load example
              </Button>
              {algo.dataset_example && (
                <Button size="sm" variant="ghost" onClick={loadDataset}>
                  Load from dataset
                </Button>
              )}
              <Button size="sm" variant="primary" icon="play" busy={busy} onClick={() => execute()}>
                Run
              </Button>
            </div>
          }
        >
          <div className="stack-12">
            <textarea className="textarea mono" rows={9} value={inputText} onChange={(e) => setInputText(e.target.value)} spellCheck={false} />
            {error && <ErrorCallout error={error} />}
          </div>
        </Card>
      </div>
      <div className="stack lab-right">
        <Card>
          <div className="stack-12">
            <span className="t-overline">Pseudocode</span>
            <div className="pseudocode">
              {algo.pseudocode.map((line, i) => (
                <div key={i} className={event?.line === i ? "on" : ""}>
                  {line}
                </div>
              ))}
            </div>
          </div>
        </Card>
        <Card>
          <div className="stack-12">
            <span className="t-overline">Operation counters</span>
            {event && Object.keys(event.counters).length ? (
              <div className="kv">
                {Object.entries(event.counters).map(([k, v]) => (
                  <span key={k} style={{ display: "contents" }}>
                    <span>{k.replace(/_/g, " ")}</span>
                    <b className="mono right">{v}</b>
                  </span>
                ))}
              </div>
            ) : (
              <span className="t-small muted">No operations counted yet.</span>
            )}
          </div>
        </Card>
        <Card>
          <div className="stack-12">
            <span className="t-overline">Complexity</span>
            <div className="kv">
              {Object.entries(algo.complexity).map(([k, v]) => (
                <span key={k} style={{ display: "contents" }}>
                  <span>{k}</span>
                  <span className="mono right">{v}</span>
                </span>
              ))}
            </div>
          </div>
        </Card>
        {run && step === last && (
          <Card>
            <div className="stack-12">
              <span className="t-overline">Result</span>
              <pre className="mono t-caption" style={{ whiteSpace: "pre-wrap", margin: 0, maxHeight: 280, overflow: "auto" }}>
                {JSON.stringify(run.result, null, 2)}
              </pre>
            </div>
          </Card>
        )}
      </div>
    </>
  );
}
