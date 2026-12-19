import type { ButtonHTMLAttributes, ReactNode } from "react";
import { ArrowsClockwise, CloudSlash, Tray, Warning, WarningCircle, CheckCircle } from "@phosphor-icons/react";
import s from "./ui.module.css";
import type { RiskLevel } from "../api";

export function Card({
  title,
  icon,
  tight,
  children,
  className = "",
}: {
  title?: string;
  icon?: ReactNode;
  tight?: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`${s.card} ${tight ? s.cardTight : ""} ${className}`}>
      {title && (
        <div className={s.cardTitle}>
          {icon}
          <h2>{title}</h2>
        </div>
      )}
      {children}
    </section>
  );
}

export function Button({
  soft,
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { soft?: boolean }) {
  return <button className={`${s.button} ${soft ? s.buttonSoft : ""} ${className}`} {...rest} />;
}

const RISK_ICON = { high: WarningCircle, medium: Warning, low: CheckCircle } as const;
const RISK_TEXT = { high: "High risk", medium: "Medium risk", low: "Low risk" } as const;

/** Risk is always shown as icon + words, never color alone. */
export function RiskPill({ level, score }: { level: RiskLevel; score?: number }) {
  const Icon = RISK_ICON[level];
  return (
    <span className={`${s.pill} ${s[level]}`}>
      <Icon size={16} weight="bold" aria-hidden />
      {RISK_TEXT[level]}
      {score !== undefined && <span className="mono">{Math.round(score * 100)}%</span>}
    </span>
  );
}

export function Tag({ name }: { name: string }) {
  return <span className={s.tag}>{name}</span>;
}

export function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className={s.stat}>
      <span className={s.statValue}>{value}</span>
      <span className={s.statLabel}>{label}</span>
    </div>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return (
    <div className={s.state} role="status" aria-live="polite">
      <div className={s.spinner} aria-hidden />
      <span>{what}...</span>
    </div>
  );
}

export function Empty({ message }: { message: string }) {
  return (
    <div className={s.state}>
      <Tray size={36} className={s.stateIcon} aria-hidden />
      <span>{message}</span>
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const down = error.message.includes("Failed to fetch") || error.message.includes("NetworkError");
  return (
    <div className={s.state} role="alert">
      <CloudSlash size={40} className={s.stateIcon} aria-hidden />
      <strong>{down ? "The API is down" : "Something went wrong"}</strong>
      <span>{down ? "Start it with docker compose up, then try again." : error.message}</span>
      {onRetry && (
        <Button soft onClick={onRetry}>
          <ArrowsClockwise size={18} aria-hidden /> Try again
        </Button>
      )}
    </div>
  );
}

export const ui = s;
