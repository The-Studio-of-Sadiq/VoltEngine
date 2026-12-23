import { useMemo } from "react";
import { annotate, type Annotations } from "../model/annotate";
import { useEditor } from "../store";

/** What the study on screen says about each element; same source as the drawing. */
export function useNotes(): Annotations {
  const grid = useEditor((state) => state.grid);
  const mode = useEditor((state) => state.mode);
  const overlays = useEditor((state) => state.overlays);
  const faultBus = useEditor((state) => state.faultBus);
  return useMemo(() => annotate(grid, overlays, mode, faultBus ?? grid.buses?.[0]?.id ?? null), [faultBus, grid, mode, overlays]);
}
