import { useCallback } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed } from "../model/annotate";
import { MOTOR_FIELDS } from "../model/fields";
import { checkMotor, motorCalculated, readMotorField } from "../model/motor";
import type { Motor } from "../model/voltgrid";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Starting and short circuit", "Results"] as const;

const formatCurrent = (amps: number | null): string =>
  amps == null ? "Not calculated" : amps >= 1000 ? `${(amps / 1000).toFixed(2)} kA` : `${amps.toFixed(0)} A`;

export function MotorEditor({ item }: { item: Motor }) {
  const { grid, updateGrid } = useApp();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        motors: patchItem(model.motors, item.id, patch as Partial<Motor>),
      }));
    },
    [item.id, updateGrid],
  );

  const renderTabExtras = (tab: string, { draft }: EditorContext<Motor>) => {
    if (tab === "Starting and short circuit") {
      const kind = String(draft.values.kind ?? "induction");
      return (
        <p className="tr-note">
          {kind === "synchronous"
            ? "Synchronous motors use X''d and R/X in IEC maximum and ANSI fault studies (IEC never uses an R/X above the IEC limit of 0.15, 0.07 or 0.05; voltage regulation is assumed). X'd and Xd are stored, not read by fault studies."
            : "Induction motors use locked-rotor current and R/X. X''d, X'd and Xd are stored for synchronous machines."}
        </p>
      );
    }
    return null;
  };

  const renderResults = ({ draftItem }: EditorContext<Motor>) => {
    const motor = draftItem as unknown as Motor;
    const calc = motorCalculated(motor, grid.buses ?? []);
    const { errors, warnings } = checkMotor(motor, grid.buses ?? []);
    const synchronous = String(draftItem.kind ?? "induction") === "synchronous";
    return (
      <>
        <p className="tr-note">Rated and starting current</p>
        <div className="tr-facts">
          <Fact label="Rated current" value={formatCurrent(calc.ratedA)} />
          <Fact label="Starting current" value={formatCurrent(calc.startingA)} />
          <Fact
            label="Rated apparent power"
            value={calc.sRatedMva != null ? `${fixed(calc.sRatedMva, 3)} MVA` : "Not calculated"}
          />
          <Fact label="Motor base impedance" value={calc.baseOhm != null ? `${fixed(calc.baseOhm, 4)} Ω` : "Not calculated"} />
          <Fact label="Locked-rotor current" value={calc.lrcPu != null ? `${fixed(calc.lrcPu, 2)} × In` : "Not calculated"} />
          <Fact label="R/X" value={calc.rx != null ? fixed(calc.rx, 3) : "Not calculated"} />
          {synchronous && (
            <>
              <Fact label="X''d" value={calc.xdssOhm != null ? `${fixed(calc.xdssOhm, 4)} Ω` : "Not calculated"} />
              <Fact label="X'd" value={calc.xdpOhm != null ? `${fixed(calc.xdpOhm, 4)} Ω` : "Not calculated"} />
              <Fact label="Xd (stored)" value={calc.xdPohm != null ? `${fixed(calc.xdPohm, 4)} Ω` : "Not calculated"} />
            </>
          )}
        </div>
        {Object.entries(errors).map(([key, message]) => (
          <p key={key} className="tr-note warning">
            {message}
          </p>
        ))}
        {warnings.map((message, index) => (
          <p key={index} className="tr-note warning">
            {message}
          </p>
        ))}
        <p className="tr-note">
          The starting current is the locked-rotor current multiplied by the rated current. In IEC maximum and ANSI
          short-circuit studies, induction motors contribute from locked-rotor current and R/X, while synchronous motors
          contribute from X''d and R/X (for IEC, R/X never exceeds the IEC limit of 0.15 up to 1 kV, 0.07 below
          100 MVA, or 0.05 from 100 MVA; voltage regulation is assumed). Synchronous motors are left out of the IEC
          minimum fault case.
        </p>
        <p className="tr-note">
          Load flow treats motors as absorbing reactive power (lagging), whereas fault studies treat synchronous motors
          as overexcited. X'd and Xd are stored for reference, not read by fault studies. The ANSI size bracket uses the
          mechanical power, or the horsepower override when set.
        </p>
      </>
    );
  };

  return (
    <EditorDialog<Motor>
      key={item.id}
      item={item}
      dialogClassName="motor-dialog"
      idPrefix="motor"
      tabsLabel="Motor"
      tabs={EDIT_TABS}
      fields={MOTOR_FIELDS}
      readField={readMotorField}
      check={checkMotor}
      onSave={handleSave}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}