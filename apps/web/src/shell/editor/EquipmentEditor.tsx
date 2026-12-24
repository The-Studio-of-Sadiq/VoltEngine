import { useEffect, useMemo } from "react";
import { useApp } from "../../app/controller";
import { records } from "../../app/helpers";
import type { ExternalGrid, Line, Load, Motor, Transformer2W } from "../../model/voltgrid";
import { CableLineEditor } from "../CableLineEditor";
import { ExternalGridEditor } from "../ExternalGridEditor";
import { LoadEditor } from "../LoadEditor";
import { MotorEditor } from "../MotorEditor";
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
    case "external_grid":
      return <ExternalGridEditor key={item.id} item={item as ExternalGrid} />;
    case "motor":
      return <MotorEditor key={item.id} item={item as Motor} />;
    case "load":
      return <LoadEditor key={item.id} item={item as Load} />;
    default:
      return null;
  }
}
