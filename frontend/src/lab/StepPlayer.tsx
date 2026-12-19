import { useEffect, useRef, useState } from "react";
import type { StageEvent } from "../api";
import { Badge, Button, IconButton } from "../components/ui";
import { PanelView } from "./Panels";

/** Replays recorded events: controls, scrubber, message, panels, and optional pseudocode and counters. */
export function StepPlayer({ events, pseudocode, side = true }: { events: StageEvent[]; pseudocode?: string[] | null; side?: boolean }) {
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(800);
  const timer = useRef<number | null>(null);
  const last = Math.max(0, events.length - 1);

  useEffect(() => {
    setStep(0);
    setPlaying(false);
  }, [events]);

  useEffect(() => {
    if (!playing) return;
    timer.current = window.setTimeout(() => {
      if (step >= last) setPlaying(false);
      else setStep((s) => s + 1);
    }, speed);
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
    };
  }, [playing, step, speed, last]);

  const event = events[step];
  if (!events.length) return <p className="t-small muted">Nothing to show for this stage.</p>;
  const showSide = side && (pseudocode?.length || Object.keys(event?.counters ?? {}).length);

  return (
    <div className="walk-player" style={{ gridTemplateColumns: showSide ? "minmax(0, 1fr) 280px" : "minmax(0, 1fr)" }}>
      <div className="stack" style={{ minWidth: 0 }}>
        <div className="card player">
          <div className="controls">
            <IconButton icon="skip-back" label="First step" onClick={() => { setPlaying(false); setStep(0); }} />
            <IconButton icon="chevron-left" label="Previous step" disabled={step === 0} onClick={() => setStep((s) => Math.max(0, s - 1))} />
            <Button variant="primary" icon={playing ? "pause" : "play"} disabled={step >= last} onClick={() => setPlaying((p) => !p)}>
              {playing ? "Pause" : "Play"}
            </Button>
            <IconButton icon="chevron-right" label="Next step" disabled={step >= last} onClick={() => setStep((s) => Math.min(last, s + 1))} />
            <IconButton icon="skip-forward" label="Last step" onClick={() => { setPlaying(false); setStep(last); }} />
            <span className="t-small strong secondary" style={{ marginLeft: 8 }}>
              Step {step + 1} of {events.length}
            </span>
            <span className="spacer" />
            <span className="t-caption muted">Speed</span>
            <input className="range" type="range" min={100} max={1500} step={100} value={1600 - speed} onChange={(e) => setSpeed(1600 - Number(e.target.value))} style={{ width: 100 }} aria-label="Speed" />
          </div>
          <input className="range" type="range" min={0} max={last} value={step} aria-label="Step" onChange={(e) => { setPlaying(false); setStep(Number(e.target.value)); }} />
          <div className="message">
            <Badge tone={["done", "match", "lcp", "passage", "compare"].includes(event.kind) ? "success" : event.kind === "cycle" || event.kind === "typo" ? "danger" : "warning"}>
              {event.kind}
            </Badge>
            <span>{event.message}</span>
          </div>
        </div>
        <div className="panels">
          {event.panels.map((p, i) => (
            <PanelView key={`${step}-${i}`} panel={p} />
          ))}
        </div>
      </div>
      {showSide ? (
        <div className="stack">
          {pseudocode && pseudocode.length > 0 && (
            <div className="card">
              <div className="stack-12">
                <span className="t-overline">Pseudocode</span>
                <div className="pseudocode">
                  {pseudocode.map((line, i) => (
                    <div key={i} className={event.line === i ? "on" : ""}>
                      {line}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
          {Object.keys(event.counters).length > 0 && (
            <div className="card">
              <div className="stack-12">
                <span className="t-overline">Operation counters</span>
                <div className="kv">
                  {Object.entries(event.counters).map(([k, v]) => (
                    <span key={k} style={{ display: "contents" }}>
                      <span>{k.replace(/_/g, " ")}</span>
                      <b className="mono right">{v}</b>
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}
