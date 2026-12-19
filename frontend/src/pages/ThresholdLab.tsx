import { useState } from "react";
import { Faders } from "@phosphor-icons/react";
import {
  CartesianGrid, Line, LineChart, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { api } from "../api";
import { useAsync, useDebounced } from "../useAsync";
import { Card, ErrorState, Loading, Stat, ui } from "../components/ui";
import { chart } from "../theme";
import s from "./pages.module.css";

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

export default function ThresholdLab() {
  const report = useAsync(() => api.report(), []);
  const [mode, setMode] = useState<"threshold" | "costs">("threshold");
  const [threshold, setThreshold] = useState<number | null>(null);
  const [costFn, setCostFn] = useState(5);
  const [costFp, setCostFp] = useState(1);

  const t = threshold ?? report.data?.threshold ?? 0.5;
  const query = useDebounced(
    mode === "threshold" ? { threshold: t } : { cost_fn: costFn, cost_fp: costFp }, 150,
  );
  const sim = useAsync(
    () => (report.data ? api.simulate(query) : Promise.resolve(null)),
    [JSON.stringify(query), !!report.data],
  );

  if (report.loading) return <Card><Loading what="Loading the model report" /></Card>;
  if (report.error || !report.data)
    return <Card><ErrorState error={report.error ?? new Error("No report")} onRetry={report.retry} /></Card>;

  const r = report.data;
  const cur = sim.data;

  return (
    <>
      <div className={s.head}>
        <span className={s.kicker}>Tradeoffs</span>
        <h1>Threshold lab</h1>
        <p className={s.lede}>
          A lower threshold catches more unanswered questions but flags more that would have been
          fine. Missing one costs {r.cost_fn}, a wasted look costs {r.cost_fp}. The chosen
          threshold ({r.threshold.toFixed(2)}) had the lowest cost on validation. Numbers below are
          on the test period ({r.test_days} days).
        </p>
      </div>

      <div className={s.split}>
        <Card title="Precision vs recall" icon={<Faders size={22} aria-hidden />}>
          <div className={s.chart} aria-label="Precision-recall curve with the current threshold marked" role="img">
            <ResponsiveContainer>
              <LineChart data={r.pr_curve} margin={{ top: 8, right: 16, bottom: 24, left: 0 }}>
                <CartesianGrid stroke={chart.grid} strokeDasharray="3 6" />
                <XAxis dataKey="recall" type="number" domain={[0, 1]} tickFormatter={(v) => `${v * 100}%`}
                  stroke={chart.axis} tick={chart.tick}
                  label={{ value: "Recall", position: "insideBottom", offset: -12, fill: chart.axis }} />
                <YAxis type="number" domain={[0, 1]} tickFormatter={(v) => `${v * 100}%`}
                  stroke={chart.axis} tick={chart.tick} />
                <Tooltip formatter={(v: number) => pct(v)} labelFormatter={(v: number) => `Recall ${pct(v)}`}
                  contentStyle={chart.tooltip} />
                <Line dataKey="precision" stroke={chart.primary} strokeWidth={2.5} dot={false}
                  isAnimationActive={false} name="Precision" />
                {cur && (
                  <ReferenceDot x={cur.recall} y={cur.precision} r={8} fill={chart.secondary}
                    stroke="#FBF5EE" strokeWidth={3} />
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <aside className={s.stack}>
          <Card>
            <div className={s.modeSwitch} role="group" aria-label="Control mode">
              <button aria-pressed={mode === "threshold"} onClick={() => setMode("threshold")}>
                Set threshold
              </button>
              <button aria-pressed={mode === "costs"} onClick={() => setMode("costs")}>
                Set costs
              </button>
            </div>

            {mode === "threshold" ? (
              <div>
                <div className={s.sliderLabel}>
                  <label className={ui.label} htmlFor="thr">Threshold</label>
                  <span className="mono">{t.toFixed(2)}</span>
                </div>
                <input id="thr" className={s.slider} type="range" min={0.01} max={0.99} step={0.01}
                  value={t} onChange={(e) => setThreshold(Number(e.target.value))}
                  aria-valuetext={`${Math.round(t * 100)} percent`} />
                <span className="muted" style={{ fontSize: "0.85rem" }}>
                  Arrow keys move it by 0.01.
                </span>
              </div>
            ) : (
              <div className={s.costs}>
                <div>
                  <label className={ui.label} htmlFor="cfn">Cost of a miss</label>
                  <input id="cfn" className={ui.input} type="number" min={0.1} step={0.5}
                    value={costFn} onChange={(e) => setCostFn(Math.max(0.1, Number(e.target.value)))} />
                </div>
                <div>
                  <label className={ui.label} htmlFor="cfp">Cost of a false flag</label>
                  <input id="cfp" className={ui.input} type="number" min={0.1} step={0.5}
                    value={costFp} onChange={(e) => setCostFp(Math.max(0.1, Number(e.target.value)))} />
                </div>
              </div>
            )}
          </Card>

          <Card>
            {sim.error && <ErrorState error={sim.error} onRetry={sim.retry} />}
            {!sim.error && !cur && <Loading what="Simulating" />}
            {!sim.error && cur && (
              <div className={s.stats} aria-live="polite">
                <Stat label="Precision" value={pct(cur.precision)} />
                <Stat label="Recall" value={pct(cur.recall)} />
                <Stat label="Flagged per day" value={cur.flagged_per_day.toFixed(1)} />
                <Stat label={`Total cost (miss ${cur.cost_fn}, flag ${cur.cost_fp})`}
                  value={Math.round(cur.total_cost).toLocaleString()} />
                {mode === "costs" && <Stat label="Threshold picked on validation" value={cur.threshold.toFixed(2)} />}
              </div>
            )}
          </Card>
        </aside>
      </div>
    </>
  );
}
