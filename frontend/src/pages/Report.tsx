import { ChartBar, Scales, Target, TrendUp, WarningDiamond } from "@phosphor-icons/react";
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { api } from "../api";
import { useAsync } from "../useAsync";
import { Card, ErrorState, Loading, Stat } from "../components/ui";
import { chart } from "../theme";
import s from "./pages.module.css";

const NAMES: Record<string, string> = {
  majority: "Baseline: always the same score",
  rule: "Baseline: long body or rare tag rule",
  lr_struct: "Logistic regression (structure)",
  lr_struct_balanced: "Logistic regression (structure, balanced)",
  lr_text: "Logistic regression (TF-IDF + structure)",
  lr_text_balanced: "Logistic regression (TF-IDF + structure, balanced)",
  lgbm: "LightGBM (TF-IDF + structure)",
  lgbm_balanced: "LightGBM (TF-IDF + structure, balanced)",
  distilbert: "DistilBERT (text only)",
};

const FEATURE_NAMES: Record<string, string> = {
  text: "question text (all words)",
  title_len: "title length",
  body_len: "body length",
  n_code_blocks: "code blocks",
  n_links: "links",
  n_images: "images",
  title_ends_q: "title ends with ?",
  n_tags: "number of tags",
  tag_rate_mean: "past answer rate of tags",
  tag_rate_min: "weakest tag's answer rate",
  tag_count_min: "rarest tag's past count",
  hour: "hour posted",
  day_of_week: "weekday posted",
  asker_prev_questions: "asker's earlier questions",
  asker_prev_answers: "asker's earlier answers",
  asker_account_age_days: "asker's account age",
};

const f3 = (x: number) => x.toFixed(3);
const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

export default function Report() {
  const { data: r, error, loading, retry } = useAsync(() => api.report(), []);
  if (loading) return <Card><Loading what="Loading the model report" /></Card>;
  if (error || !r) return <Card><ErrorState error={error ?? new Error("No report")} onRetry={retry} /></Card>;

  const cm = r.test.confusion;
  const importance = r.permutation_importance.slice(0, 10).map((d) => ({
    name: FEATURE_NAMES[d.feature] ?? d.feature.replace(/^tag_/, "tag: "),
    drop: d.drop,
  }));
  const calib = r.calibration.map((c) => ({ ...c, ideal: c.predicted }));

  return (
    <>
      <div className={s.head}>
        <span className={s.kicker}>Honest numbers</span>
        <h1>Model report</h1>
        <p className={s.lede}>
          Final model: <strong>{NAMES[r.model] ?? r.model}</strong>. Picked on validation, then
          scored once on {r.test_rows.toLocaleString()} test questions
          ({r.test_start.slice(0, 10)} to {r.test_end.slice(0, 10)}), of which{" "}
          {pct(r.test_positive_rate)} got no answer within 24 hours.
        </p>
      </div>

      <div className={s.split}>
        <div className={s.stack}>
          <Card title="Model comparison" icon={<Scales size={22} aria-hidden />}>
            <div className={s.tableWrap}>
              <table className={s.table}>
                <thead>
                  <tr>
                    <th scope="col">Model</th>
                    <th scope="col">Val PR-AUC</th>
                    <th scope="col">Test PR-AUC</th>
                    <th scope="col">Test ROC-AUC</th>
                  </tr>
                </thead>
                <tbody>
                  {r.comparison.map((m) => (
                    <tr key={m.model} className={m.model === r.model ? s.chosen : ""}>
                      <td>{NAMES[m.model] ?? m.model}{m.model === r.model && " (chosen)"}</td>
                      <td>{f3(m.val_pr_auc)}</td>
                      <td>{f3(m.test_pr_auc)}</td>
                      <td>{f3(m.test_roc_auc)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted" style={{ marginTop: 16, marginBottom: 0, fontSize: "0.88rem" }}>
              PR-AUC is the main metric: unanswered questions are the minority, and it measures how
              well the model ranks them above the rest. A model that guesses has PR-AUC equal to
              the share of unanswered questions ({pct(r.test_positive_rate)}).
            </p>
          </Card>

          <Card title="What the model leans on" icon={<ChartBar size={22} aria-hidden />}>
            <p className="muted" style={{ fontSize: "0.88rem" }}>
              Permutation importance on validation: shuffle one input and see how much PR-AUC drops.
            </p>
            <div className={s.chart} role="img" aria-label="Top features by permutation importance">
              <ResponsiveContainer>
                <BarChart data={importance} layout="vertical" margin={{ left: 8, right: 32 }}>
                  <CartesianGrid stroke={chart.grid} strokeDasharray="3 6" horizontal={false} />
                  <XAxis type="number" stroke={chart.axis} tick={chart.tick} tickFormatter={(v) => v.toFixed(3)} />
                  <YAxis type="category" dataKey="name" width={170} stroke={chart.axis}
                    tick={{ ...chart.tick, fontFamily: "IBM Plex Sans, sans-serif" }} />
                  <Tooltip formatter={(v: number) => [`${v.toFixed(4)} PR-AUC`, "drop"]} contentStyle={chart.tooltip} />
                  <Bar dataKey="drop" fill={chart.primary} radius={[0, 8, 8, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card title="Calibration" icon={<Target size={22} aria-hidden />}>
            <p className="muted" style={{ fontSize: "0.88rem" }}>
              Does "70% risk" really mean about 70%? Points on the dashed line are perfectly
              calibrated. Largest gap on validation: {pct(r.calibration_max_gap)}.
            </p>
            <div className={s.chart} role="img" aria-label="Reliability plot">
              <ResponsiveContainer>
                <LineChart data={calib} margin={{ top: 8, right: 16, bottom: 24, left: 0 }}>
                  <CartesianGrid stroke={chart.grid} strokeDasharray="3 6" />
                  <XAxis dataKey="predicted" type="number" domain={[0, 1]} stroke={chart.axis} tick={chart.tick}
                    tickFormatter={(v) => `${Math.round(v * 100)}%`}
                    label={{ value: "Predicted risk", position: "insideBottom", offset: -12, fill: chart.axis }} />
                  <YAxis type="number" domain={[0, 1]} stroke={chart.axis} tick={chart.tick}
                    tickFormatter={(v) => `${Math.round(v * 100)}%`} />
                  <Tooltip formatter={(v: number) => pct(v)} labelFormatter={(v: number) => `Predicted ${pct(v)}`}
                    contentStyle={chart.tooltip} />
                  <Line dataKey="ideal" stroke={chart.muted} strokeDasharray="5 5" dot={false}
                    isAnimationActive={false} name="Perfect" />
                  <Line dataKey="actual" stroke={chart.secondary} strokeWidth={2.5}
                    dot={{ r: 4, fill: chart.secondary }} isAnimationActive={false} name="Actual" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>

        <aside className={`${s.stack} ${s.sticky}`}>
          <Card title="At the chosen threshold">
            <div className={s.stats} style={{ marginBottom: 24 }}>
              <Stat label="Threshold" value={r.threshold.toFixed(2)} />
              <Stat label="F1" value={f3(r.test.f1)} />
              <Stat label="Precision" value={pct(r.test.precision)} />
              <Stat label="Recall" value={pct(r.test.recall)} />
              <Stat label={`Precision@K (top ${pct(r.review_frac)}/day)`} value={pct(r.test.precision_at_k)} />
              <Stat label="Recall@K" value={pct(r.test.recall_at_k)} />
            </div>
            <h3>Confusion matrix (test)</h3>
            <div className={s.matrix} role="table" aria-label="Confusion matrix">
              <span />
              <span className={s.axisLabel} role="columnheader">Predicted answered</span>
              <span className={s.axisLabel} role="columnheader">Predicted unanswered</span>
              <span className={s.axisLabel} role="rowheader">Answered</span>
              <div className={`${s.cell} ${s.cellGood}`} role="cell"><strong>{cm.tn.toLocaleString()}</strong>true negatives</div>
              <div className={`${s.cell} ${s.cellBad}`} role="cell"><strong>{cm.fp.toLocaleString()}</strong>false alarms</div>
              <span className={s.axisLabel} role="rowheader">Unanswered</span>
              <div className={`${s.cell} ${s.cellBad}`} role="cell"><strong>{cm.fn.toLocaleString()}</strong>missed</div>
              <div className={`${s.cell} ${s.cellGood}`} role="cell"><strong>{cm.tp.toLocaleString()}</strong>caught</div>
            </div>
          </Card>

          {r.costs && r.test_by_year && (
            <Card title="Drift, honestly" icon={<TrendUp size={22} aria-hidden />}>
              <p style={{ fontSize: "0.92rem" }}>
                The unanswered rate kept rising after training. On test, the model predicted{" "}
                {pct(r.costs.test.mean_predicted)} on average while the real rate was{" "}
                {pct(r.costs.test.actual_rate)}.
              </p>
              <div className={s.tableWrap}>
                <table className={s.table}>
                  <thead>
                    <tr>
                      <th scope="col">Year</th>
                      <th scope="col">Actual</th>
                      <th scope="col">Predicted</th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.test_by_year.map((y) => (
                      <tr key={y.year}>
                        <td>{y.year}</td>
                        <td>{pct(y.actual_rate)}</td>
                        <td>{pct(y.mean_predicted)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="muted" style={{ fontSize: "0.88rem", marginTop: 16, marginBottom: 0 }}>
                Cost on test at the chosen threshold: {Math.round(r.costs.test.model).toLocaleString()}.
                Flagging every question: {Math.round(r.costs.test.flag_all).toLocaleString()}. Once
                the base rate drifted up, the cost rule was no better than flagging everything.
                Ranking still held up: the top {pct(r.review_frac)} each day were{" "}
                {pct(r.test.precision_at_k)} unanswered.
              </p>
            </Card>
          )}

          <Card title="Limitations" icon={<WarningDiamond size={22} aria-hidden />} className={s.limitations}>
            <ul>
              <li>Trained on one site (DBA Stack Exchange). Other communities behave differently.</li>
              <li>Historical data: deleted questions and answers are not in the dump.</li>
              <li>"Unanswered" means no answer within 24 hours. Comments that solved it do not count.</li>
              <li>Behaviour drifts over time (fewer helpers, new tools), so it needs retraining and monitoring.</li>
              <li>It ranks risk. It does not say whether a question is good or bad.</li>
            </ul>
          </Card>
        </aside>
      </div>
    </>
  );
}
