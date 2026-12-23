import { loadingTone, voltageTone, type ResultTone } from "../model/results";

const colour: Record<ResultTone, string> = { normal: "var(--ink2)", warning: "var(--warn)", critical: "var(--bad)" };

/** Where a voltage sits against its 0.95 to 1.05 band. */
export function VoltageBand({ value, width = 150, scale = false }: { value: number; width?: number; scale?: boolean }) {
  const x = (pu: number) => ((Math.max(0.88, Math.min(1.12, pu)) - 0.88) / 0.24) * width;
  const tone = voltageTone(value);
  return (
    <svg className="gauge" width={width} height={scale ? 34 : 24} role="img" aria-label={`${value.toFixed(3)} per unit, band 0.95 to 1.05`}>
      <path d={`M0 12H${width}`} stroke="var(--line)" strokeWidth={2} />
      <path d={`M${x(0.95)} 12H${x(1.05)}`} stroke="var(--ink2)" strokeWidth={6} />
      <path d={`M${Math.max(2, Math.min(width - 2, x(value)))} 1v22`} stroke={tone === "normal" ? "var(--act)" : colour[tone]} strokeWidth={4} />
      {scale && [0.95, 1, 1.05].map((pu) => <text key={pu} className="gauge-text" x={x(pu)} y={33} textAnchor="middle">{pu.toFixed(2)}</text>)}
    </svg>
  );
}

/** Loading or duty against 100 %, marked by the vertical line. */
export function Meter({ percent, width = 150 }: { percent: number; width?: number }) {
  return (
    <svg className="gauge" width={width} height={14} role="img" aria-label={`${percent.toFixed(0)} percent of the limit`}>
      <rect y={4} width={width * 0.8} height={6} fill="var(--line2)" />
      <rect y={4} width={Math.max(0, Math.min(percent / 125, 1)) * width} height={6} fill={colour[loadingTone(percent)]} />
      <path d={`M${width * 0.8} 0v14`} stroke="var(--ink)" strokeWidth={1.5} />
    </svg>
  );
}
