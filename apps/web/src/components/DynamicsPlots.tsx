import {
  dynamicsSeries,
  plotSeries,
  DYN_PLOT_HEIGHT,
  DYN_PLOT_WIDTH,
  type DynamicsSeries,
  type SeriesPlot,
} from "../model/studies";
import { TCC_PLOT_COLORS } from "../model/tcc";

const PAD = { left: 56, right: 12, top: 12, bottom: 28 };

function fmtTick(value: number): string {
  const abs = Math.abs(value);
  if (abs !== 0 && abs < 0.01) return value.toExponential(1);
  return abs >= 100 ? value.toFixed(0) : value.toFixed(2);
}

function PlotFigure({
  title,
  yLabel,
  series,
  caption,
}: {
  title: string;
  yLabel: string;
  series: SeriesPlot;
  caption: string;
}) {
  const ids = Object.keys(series.points).sort();
  const yTicks = [series.yMin, (series.yMin + series.yMax) / 2, series.yMax];
  const innerH = DYN_PLOT_HEIGHT - PAD.top - PAD.bottom;
  return (
    <figure className="dyn-plot">
      <figcaption>
        <b>{title}</b> <span className="dyn-caption">{caption}</span>
      </figcaption>
      <svg
        className="dyn-svg"
        viewBox={`0 0 ${DYN_PLOT_WIDTH} ${DYN_PLOT_HEIGHT}`}
        role="img"
        aria-label={title}
      >
        {yTicks.map((tick) => {
          const y = PAD.top + (1 - (tick - series.yMin) / (series.yMax - series.yMin)) * innerH;
          return (
            <g key={tick}>
              <line x1={PAD.left} y1={y} x2={DYN_PLOT_WIDTH - PAD.right} y2={y} className="tcc-gridline" />
              <text x={PAD.left - 6} y={y + 4} textAnchor="end" className="tcc-axis-label">
                {fmtTick(tick)}
              </text>
            </g>
          );
        })}
        <text x={PAD.left} y={DYN_PLOT_HEIGHT - 6} className="tcc-axis-label">
          {fmtTick(series.xMin)} s
        </text>
        <text
          x={DYN_PLOT_WIDTH - PAD.right}
          y={DYN_PLOT_HEIGHT - 6}
          textAnchor="end"
          className="tcc-axis-label"
        >
          {fmtTick(series.xMax)} s
        </text>
        <text x={14} y={DYN_PLOT_HEIGHT / 2} textAnchor="middle" className="tcc-axis-title" transform={`rotate(-90 14 ${DYN_PLOT_HEIGHT / 2})`}>
          {yLabel}
        </text>
        {ids.map((id, index) => (
          <polyline
            key={id}
            points={series.points[id]}
            fill="none"
            stroke={TCC_PLOT_COLORS[index % TCC_PLOT_COLORS.length]}
            strokeWidth={1.8}
          />
        ))}
      </svg>
      <div className="dyn-legend">
        {ids.map((id, index) => (
          <span key={id}>
            <i style={{ background: TCC_PLOT_COLORS[index % TCC_PLOT_COLORS.length] }} />
            <b className="mono">{id}</b>
          </span>
        ))}
      </div>
    </figure>
  );
}

function chartFor(series: DynamicsSeries, key: "angle" | "speed" | "voltage"): SeriesPlot | null {
  const byId = series[key];
  if (!Object.keys(byId).length) return null;
  return plotSeries(series.t, byId);
}

/** Rotor angle / speed / bus-voltage plots for transient-stability results. */
export function DynamicsPlots({ action, payload }: { action: string; payload: unknown }) {
  if (action !== "run_dynamics" && action !== "dynamics_andes" && action !== "emt_smib") return null;
  const series = dynamicsSeries(payload);
  if (!series) return null;
  const angle = chartFor(series, "angle");
  const speed = chartFor(series, "speed");
  const voltage = chartFor(series, "voltage");
  const va = series.va && series.va.length >= 2 ? plotSeries(series.t, { "va": series.va }) : null;
  const ia = series.ia && series.ia.length >= 2 ? plotSeries(series.t, { "ia": series.ia }) : null;
  if (!angle && !speed && !voltage && !va && !ia) return null;
  return (
    <section className="dyn-plots">
      <h4>Transient stability — time series</h4>
      {angle && <PlotFigure title="Rotor angle" yLabel="Angle (°)" series={angle} caption="machine angle vs time" />}
      {speed && <PlotFigure title="Speed" yLabel={series.speedLabel} series={speed} caption={series.speedLabel} />}
      {voltage && <PlotFigure title="Bus voltage" yLabel="Voltage (p.u.)" series={voltage} caption="bus voltage magnitude vs time" />}
      {va && <PlotFigure title="Terminal voltage waveform" yLabel="va (p.u.)" series={va} caption="instantaneous phase-a voltage" />}
      {ia && <PlotFigure title="Machine current waveform" yLabel="ia (p.u.)" series={ia} caption="instantaneous phase-a current" />}
    </section>
  );
}
