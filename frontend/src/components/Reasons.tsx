import { ArrowDownRight, ArrowUpRight } from "@phosphor-icons/react";
import type { Reason } from "../api";
import s from "./Reasons.module.css";

/** Top reasons as a small bar list: bar length = how strongly it pushed the score. */
export default function Reasons({ reasons }: { reasons: Reason[] }) {
  if (!reasons.length) return <p className="muted">No strong reasons for this one.</p>;
  const max = Math.max(...reasons.map((r) => Math.abs(r.effect)));
  return (
    <ul className={s.list}>
      {reasons.map((r) => {
        const up = r.direction === "raises risk";
        const Icon = up ? ArrowUpRight : ArrowDownRight;
        return (
          <li key={r.feature} className={s.item}>
            <div className={s.row}>
              <Icon size={16} weight="bold" className={up ? s.up : s.down} aria-hidden />
              <span className={s.name}>{r.feature}</span>
              <span className={`${s.dir} ${up ? s.up : s.down}`}>{r.direction}</span>
            </div>
            <div className={s.track} aria-hidden>
              <div
                className={`${s.bar} ${up ? s.barUp : s.barDown}`}
                style={{ width: `${Math.max(6, (Math.abs(r.effect) / max) * 100)}%` }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
