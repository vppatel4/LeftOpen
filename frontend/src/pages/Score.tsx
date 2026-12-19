import { useState, type FormEvent } from "react";
import { Lightning, PencilSimpleLine } from "@phosphor-icons/react";
import { api, type Prediction, type QueueItem } from "../api";
import { useAsync } from "../useAsync";
import { Button, Card, ErrorState, Loading, RiskPill, ui } from "../components/ui";
import Gauge from "../components/Gauge";
import Reasons from "../components/Reasons";
import s from "./pages.module.css";

/** One real test question per risk level, pulled from the seeded queue. */
async function loadExamples(): Promise<QueueItem[]> {
  const levels = ["high", "medium", "low"] as const;
  const lists = await Promise.all(levels.map((l) => api.queue({ risk_level: l, limit: "1" })));
  return lists.flat();
}

export default function Score() {
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [tags, setTags] = useState("");
  const [result, setResult] = useState<Prediction | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  const examples = useAsync(loadExamples, []);

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const tagList = tags.split(/[\s,]+/).map((t) => t.trim()).filter(Boolean).slice(0, 5);
      setResult(await api.predict({ title, body, tags: tagList }));
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  }

  function pickExample(q: QueueItem) {
    setTitle(q.title);
    setBody(q.excerpt);
    setTags(q.tags.join(", "));
    setResult(null);
  }

  return (
    <>
      <div className={s.head}>
        <span className={s.kicker}>Try it</span>
        <h1>Score a question</h1>
        <p className={s.lede}>
          Paste a question the way it would be posted. The model only sees what is known at
          posting time: the text, its structure, the tags and the time.
        </p>
      </div>

      <div className={s.split}>
        <Card title="Question" icon={<PencilSimpleLine size={22} aria-hidden />}>
          {examples.data && examples.data.length > 0 && (
            <div className={s.examples} aria-label="Real example questions">
              {examples.data.map((q, i) => (
                <Button soft key={q.id} type="button" onClick={() => pickExample(q)}>
                  Try example {i + 1}
                </Button>
              ))}
            </div>
          )}
          <form className={s.form} onSubmit={submit}>
            <div>
              <label className={ui.label} htmlFor="q-title">Title</label>
              <input id="q-title" className={ui.input} required maxLength={300} value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Why does my query ignore the index on created_at?" />
            </div>
            <div>
              <label className={ui.label} htmlFor="q-body">Body (HTML or plain text)</label>
              <textarea id="q-body" className={ui.textarea} value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Describe the problem. Code blocks go in <pre><code>...</code></pre>." />
            </div>
            <div>
              <label className={ui.label} htmlFor="q-tags">Tags (up to 5, comma separated)</label>
              <input id="q-tags" className={ui.input} value={tags}
                onChange={(e) => setTags(e.target.value)} placeholder="postgresql, index-tuning" />
            </div>
            <div className={s.row}>
              <Button type="submit" disabled={busy || !title.trim()}>
                <Lightning size={18} weight="fill" aria-hidden /> {busy ? "Scoring..." : "Score"}
              </Button>
            </div>
          </form>
        </Card>

        <aside className={s.sticky} aria-live="polite">
          <Card title="Risk">
            {busy && <Loading what="Scoring" />}
            {error && !busy && <ErrorState error={error} onRetry={() => submit()} />}
            {!busy && !error && !result && (
              <p className="muted">
                Fill in a title (and ideally a body and tags), then press Score.
              </p>
            )}
            {!busy && !error && result && (
              <>
                <div className={s.gaugeWrap}>
                  <Gauge risk={result.risk} level={result.risk_level} threshold={result.threshold} />
                  <RiskPill level={result.risk_level} />
                  <span className="muted" style={{ fontSize: "0.85rem" }}>
                    {result.flagged
                      ? `Above the ${Math.round(result.threshold * 100)}% threshold: goes in the queue`
                      : `Below the ${Math.round(result.threshold * 100)}% threshold`}
                  </span>
                </div>
                <h3>Top reasons</h3>
                <Reasons reasons={result.reasons} />
              </>
            )}
          </Card>
        </aside>
      </div>
    </>
  );
}
