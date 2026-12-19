import { useState } from "react";
import { ChatCircleDots, ListChecks } from "@phosphor-icons/react";
import { api, type QueueItem } from "../api";
import { useAsync, useDebounced } from "../useAsync";
import { Card, Empty, ErrorState, Loading, RiskPill, Tag, ui } from "../components/ui";
import Reasons from "../components/Reasons";
import s from "./pages.module.css";

export function formatPosted(iso: string) {
  const d = new Date(iso.endsWith("Z") ? iso : `${iso}Z`);
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
  }) + " UTC";
}

export default function Queue() {
  const [tag, setTag] = useState("");
  const [riskLevel, setRiskLevel] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [selected, setSelected] = useState<QueueItem | null>(null);

  const debouncedTag = useDebounced(tag.trim().toLowerCase());
  const { data, error, loading, retry } = useAsync(
    () => api.queue({ tag: debouncedTag, risk_level: riskLevel, date_from: from, date_to: to, limit: "100" }),
    [debouncedTag, riskLevel, from, to],
  );

  const current = selected ?? data?.[0] ?? null;

  return (
    <>
      <div className={s.head}>
        <span className={s.kicker}>Needs attention</span>
        <h1>Triage queue</h1>
        <p className={s.lede}>
          Real questions from the held-out test period, sorted by how likely they were to go 24
          hours without an answer. Start at the top.
        </p>
      </div>

      <div className={s.filters}>
        <div>
          <label className={ui.label} htmlFor="f-tag">Tag</label>
          <input id="f-tag" className={ui.input} placeholder="e.g. postgresql" value={tag}
            onChange={(e) => setTag(e.target.value)} />
        </div>
        <div>
          <label className={ui.label} htmlFor="f-risk">Risk level</label>
          <select id="f-risk" className={ui.select} value={riskLevel}
            onChange={(e) => setRiskLevel(e.target.value)}>
            <option value="">All</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
        <div>
          <label className={ui.label} htmlFor="f-from">Posted from</label>
          <input id="f-from" type="date" className={ui.input} value={from}
            onChange={(e) => setFrom(e.target.value)} />
        </div>
        <div>
          <label className={ui.label} htmlFor="f-to">Posted to</label>
          <input id="f-to" type="date" className={ui.input} value={to}
            onChange={(e) => setTo(e.target.value)} />
        </div>
      </div>

      <div className={s.split}>
        <div>
          {loading && <Card><Loading what="Loading the queue" /></Card>}
          {error && <Card><ErrorState error={error} onRetry={retry} /></Card>}
          {data && !loading && data.length === 0 && (
            <Card><Empty message="No questions match these filters. Try clearing one." /></Card>
          )}
          {data && !loading && data.length > 0 && (
            <ul className={s.queueList} aria-label="Questions sorted by risk">
              {data.map((q) => (
                <li key={q.id}>
                  <button className={s.queueItem} aria-pressed={current?.id === q.id}
                    onClick={() => setSelected(q)}>
                    <div className={s.queueTop}>
                      <span className={s.queueTitle}>{q.title}</span>
                      <RiskPill level={q.risk_level} score={q.risk} />
                    </div>
                    <div className={s.meta}>
                      {q.tags.map((t) => <Tag key={t} name={t} />)}
                      <span>{formatPosted(q.posted_at)}</span>
                    </div>
                  </button>
                  {current?.id === q.id && (
                    <div className={s.inlineDetail}>
                      <Reasons reasons={q.reasons} />
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>

        <aside className={`${s.sticky} ${s.desktopOnly}`} aria-live="polite">
          {current ? (
            <Card title="Why this score" icon={<ChatCircleDots size={22} aria-hidden />}>
              <h3>{current.title}</h3>
              <div className={s.meta} style={{ marginBottom: 16 }}>
                <RiskPill level={current.risk_level} score={current.risk} />
              </div>
              <Reasons reasons={current.reasons} />
              <p className={s.excerpt} style={{ marginTop: 24 }}>{current.excerpt}</p>
              {current.actual_unanswered !== null && (
                <span className={s.outcome}>
                  What really happened:{" "}
                  <strong>{current.actual_unanswered ? "no answer in 24h" : "answered in 24h"}</strong>
                </span>
              )}
              <p style={{ marginTop: 16 }}>
                <a href={`https://dba.stackexchange.com/q/${current.id}`} target="_blank" rel="noreferrer">
                  Open on Stack Exchange
                </a>
              </p>
            </Card>
          ) : (
            !loading && !error && (
              <Card title="Why this score" icon={<ListChecks size={22} aria-hidden />}>
                <p className="muted">Pick a question to see its top reasons.</p>
              </Card>
            )
          )}
        </aside>
      </div>
    </>
  );
}
