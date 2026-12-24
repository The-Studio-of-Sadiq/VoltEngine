import { useEffect, useMemo } from "react";
import { useApp } from "../../app/controller";
import { records } from "../../app/helpers";
import type { Bus, ExternalGrid, Generator, Line, Load, Motor, StaticGenerator, Storage, Shunt, Switch, Transformer2W, Transformer3W } from "../../model/voltgrid";
import { BusEditor } from "../BusEditor";
import { CableLineEditor } from "../CableLineEditor";
import { ExternalGridEditor } from "../ExternalGridEditor";
import { LoadEditor } from "../LoadEditor";
import { MotorEditor } from "../MotorEditor";
import { PvEditor } from "../PvEditor";
import { StorageEditor } from "../StorageEditor";
import { ShuntEditor } from "../ShuntEditor";
import { Transformer3WEditor } from "../Transformer3WEditor";
import { GeneratorEditor } from "../GeneratorEditor";
import { SwitchEditor } from "../SwitchEditor";
import { TransformerEditor } from "../TransformerEditor";

export { hasEditor } from "./kinds";

export function EquipmentEditor() {
  const { closeEditor, editor, grid } = useApp();

  const item = useMemo(
    () => (editor ? records(grid, editor.kind).find((entry) => entry.id === editor.id) ?? null : null),
    [editor, grid],
  );

  useEffect(() => {
    if (editor && !item) closeEditor();
  }, [closeEditor, editor, item]);

  if (!editor || !item) return null;

  switch (editor.kind) {
    case "transformer3w":
      return <Transformer3WEditor key={item.id} transformer={item as Transformer3W} />;
    case "transformer":
      return <TransformerEditor key={item.id} transformer={item as Transformer2W} />;
    case "line":
      return <CableLineEditor key={item.id} line={item as Line} />;
    case "external_grid":
      return <ExternalGridEditor key={item.id} item={item as ExternalGrid} />;
    case "motor":
      return <MotorEditor key={item.id} item={item as Motor} />;
    case "load":
      return <LoadEditor key={item.id} item={item as Load} />;
    case "bus":
      return <BusEditor key={item.id} item={item as Bus} />;
    case "pv":
      return <PvEditor key={item.id} item={item as StaticGenerator} />;
    case "storage":
      return <StorageEditor key={item.id} item={item as Storage} />;
    case "shunt":
      return <ShuntEditor key={item.id} item={item as Shunt} />;
    case "switch":
      return <SwitchEditor key={item.id} item={item as Switch} />;
    case "generator":
      return <GeneratorEditor key={item.id} item={item as Generator} />;
    default:
      return null;
  }
}
