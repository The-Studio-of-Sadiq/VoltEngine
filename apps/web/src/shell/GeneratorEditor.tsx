import { useCallback } from "react";
import { useApp } from "../app/controller";
import { patchItem } from "../app/helpers";
import { fixed } from "../model/annotate";
import { GENERATOR_FIELDS } from "../model/fields";
import {
  checkGenerator,
  generatorCalculated,
  generatorTypicalPatch,
  readGeneratorField,
} from "../model/generator";
import type { Generator } from "../model/voltgrid";
import { useFresh } from "./Inspector";
import { EditorDialog } from "./editor/EditorDialog";
import { Fact } from "./editor/Fact";
import type { EditorContext } from "./editor/types";

const EDIT_TABS = ["Rating", "Reactive limits", "Short circuit", "Dynamics", "Stored data", "Reliability"] as const;

export function GeneratorEditor({ item }: { item: Generator }) {
  const { grid, updateGrid } = useApp();
  const { lf, faults } = useFresh();

  const handleSave = useCallback(
    (patch: Record<string, unknown>) => {
      updateGrid((model) => ({
        ...model,
        generators: patchItem(model.generators, item.id, patch as Partial<Generator>),
      }));
    },
    [item.id, updateGrid],
  );

  const renderTabExtras = (tab: string, ctx: EditorContext<Generator>) => {
    if (tab === "Short circuit") {
      const typical = generatorTypicalPatch();
      return (
        <>
          <button
            type="button"
            className="toolbar-btn"
            onClick={() => {
              ctx.setField("p_mw", String(typical.p_mw));
              ctx.setField("sn_mva", String(typical.sn_mva));
              ctx.setField("xdss_pu", String(typical.xdss_pu));
              ctx.setField("cos_phi", String(typical.cos_phi));
            }}
          >
            Use typical defaults
          </button>
          <p className="tr-note">
            Typical starting values used for a new generator: 0.1 MW active power, 0.2 MVA, X''d 0.15 p.u.
            and 0.8 power factor.
          </p>
        </>
      );
    }
    if (tab === "Reactive limits") {
      return (
        <p className="tr-note">
          Reactive limits are checked by load flow; they are enforced when "Enforce limits" is on in the load-flow
          options.
        </p>
      );
    }
    if (tab === "Stored data") {
      return <p className="tr-note">These stored values are not read by any solver yet.</p>;
    }
    return null;
  };

  const renderResults = ({ draftItem }: EditorContext<Generator>) => {
    const gen = draftItem as unknown as Generator;
    const calc = generatorCalculated(gen, grid.buses ?? []);
    const { errors, warnings } = checkGenerator(gen, grid.buses ?? [], grid);
    const typical = generatorTypicalPatch();
    const isTypical = ["p_mw", "sn_mva", "xdss_pu", "cos_phi"].every(
      (key) => String(gen[key as keyof Generator]) === String(typical[key as keyof typeof typical]),
    );
    return (
      <>
        <p className="tr-note">Calculated values</p>
        <div className="tr-facts">
          <Fact label="Rated current" value={calc.baseIkA != null ? `${fixed(calc.baseIkA * 1000, 0)} A` : "Not calculated"} />
          <Fact label="Base impedance" value={calc.baseOhm != null ? `${fixed(calc.baseOhm, 3)} Ω` : "Not calculated"} />
          <Fact label="X''d" value={calc.xdssOhm != null ? `${fixed(calc.xdssOhm, 3)} Ω` : "Not calculated"} />
          <Fact label="X'd" value={calc.xdpOhm != null ? `${fixed(calc.xdpOhm, 3)} Ω` : "Not calculated"} />
          <Fact label="Xd" value={calc.xdPohm != null ? `${fixed(calc.xdPohm, 3)} Ω` : "Not calculated"} />
          <Fact label="X2" value={calc.x2Ohm != null ? `${fixed(calc.x2Ohm, 3)} Ω` : "Not calculated"} />
          <Fact label="X0" value={calc.x0Ohm != null ? `${fixed(calc.x0Ohm, 3)} Ω` : "Not calculated"} />
          <Fact
            label="R''d"
            value={
              calc.rdssOhm != null
                ? `${fixed(calc.rdssOhm, 4)} Ω`
                : calc.assumedRdssOhm != null
                  ? `assumed ${fixed(calc.assumedRdssOhm, 4)} Ω (IEC; ANSI uses X/R 80)`
                  : "Not calculated"
            }
          />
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
          Reactive limits are checked by load flow; they are enforced when "Enforce limits" is on in the load-flow
          options.
        </p>
        <p className="tr-note">Stored zero/negative-sequence and earthing values are not read by any solver yet.</p>
        {gen.neutral_earthing != null && gen.neutral_earthing !== "isolated" && (
          <p className="tr-note">Neutral earthing is stored, but not used in studies yet.</p>
        )}
        {isTypical && (
          <p className="tr-note">
            Typical data: these values match the defaults used for a new generator. Check them against the
            nameplate.
          </p>
        )}
      </>
    );
  };

  const tabs = lf || faults ? [...EDIT_TABS, "Results"] : [...EDIT_TABS];

  return (
    <EditorDialog
      key={item.id}
      item={item}
      idPrefix="gen"
      tabsLabel="Generator"
      tabs={tabs}
      fields={GENERATOR_FIELDS}
      readField={readGeneratorField}
      check={checkGenerator}
      onSave={handleSave}
      renderTabExtras={renderTabExtras}
      renderResults={renderResults}
    />
  );
}