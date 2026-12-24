import { useEffect, useMemo } from "react";
import { useApp } from "../../app/controller";
import { records } from "../../app/helpers";
import type { Generator, Line, Switch, Transformer2W } from "../../model/voltgrid";
import { CableLineEditor } from "../CableLineEditor";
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
    case "transformer":
      return <TransformerEditor key={item.id} transformer={item as Transformer2W} />;
    case "line":
      return <CableLineEditor key={item.id} line={item as Line} />;
    case "switch":
      return <SwitchEditor key={item.id} item={item as Switch} />;
    case "generator":
      return <GeneratorEditor key={item.id} item={item as Generator} />;
    default:
      return null;
  }
}
