import type { RiskLevel } from "../api";

const COLOR: Record<RiskLevel, string> = {
  high: "var(--risk-high)",
  medium: "var(--risk-medium)",
  low: "var(--risk-low)",
};

/** Half-circle gauge: arc fills up to the risk, a small tick marks the decision threshold. */
export default function Gauge({
  risk,
  level,
  threshold,
}: {
  risk: number;
  level: RiskLevel;
  threshold: number;
}) {
  const r = 80;
  const cx = 100;
  const cy = 100;
  const point = (v: number) => {
    const a = Math.PI * (1 - v);
    return [cx + r * Math.cos(a), cy - r * Math.sin(a)];
  };
  const [ex, ey] = point(risk);
  const [tx, ty] = point(threshold);
  const [tx2, ty2] = [cx + (r + 14) * Math.cos(Math.PI * (1 - threshold)),
    cy - (r + 14) * Math.sin(Math.PI * (1 - threshold))];
  const large = risk > 0.5 ? 1 : 0;

  return (
    <svg
      viewBox="0 0 200 120"
      width="100%"
      style={{ maxWidth: 280 }}
      role="img"
      aria-label={`Risk ${Math.round(risk * 100)} percent, threshold ${Math.round(threshold * 100)} percent`}
    >
      <path
        d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
        fill="none"
        stroke="#E8DACB"
        strokeWidth="18"
        strokeLinecap="round"
      />
      {risk > 0.001 && (
        <path
          d={`M ${cx - r} ${cy} A ${r} ${r} 0 ${large} 1 ${ex} ${ey}`}
          fill="none"
          stroke={COLOR[level]}
          strokeWidth="18"
          strokeLinecap="round"
        />
      )}
      <line x1={tx} y1={ty} x2={tx2} y2={ty2} stroke="var(--plum)" strokeWidth="3" strokeLinecap="round" />
      <text x={cx} y={cy - 12} textAnchor="middle" fontFamily="var(--font-mono)" fontSize="30" fill="var(--cocoa)">
        {Math.round(risk * 100)}%
      </text>
      <text x={cx} y={cy + 12} textAnchor="middle" fontSize="10" fill="var(--cocoa-muted)">
        chance of no answer in 24h
      </text>
    </svg>
  );
}
