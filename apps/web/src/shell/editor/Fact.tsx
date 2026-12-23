import type { ReactNode } from "react";

export function Fact({ label, value, unit }: { label: string; value: ReactNode; unit?: string }) {
  return (
    <div className="fact">
      <span>{label}</span>
      <span>{value}{unit && <small>{unit}</small>}</span>
    </div>
  );
}
