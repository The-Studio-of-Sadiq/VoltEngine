import type { Overlays } from "../store";
import type { Grid } from "./flow";
import { modelKey } from "./modelKey";
import type { StudyResults } from "./voltgrid";

/** The network with the results on screen, for exports that print them.
 *  Results of an older version of the network are left out rather than printed as current. */
export function withResults(grid: Grid, overlays: Overlays): Grid {
  const key = modelKey(grid);
  const results: Record<string, StudyResults> = {};
  for (const study of ["load_flow", "short_circuit"] as const) {
    const solved = overlays[study];
    if (solved?.key === key) results[study] = printable(solved.data);
  }
  return { ...grid, results };
}

/** Leave out equipment without a result, such as a busbar with no supply: the file format has no empty number. */
function printable(data: StudyResults): StudyResults {
  const next = { ...data } as Record<string, unknown>;
  for (const table of ["buses", "lines", "transformers", "transformers3w", "short_circuit"]) {
    const rows = next[table];
    if (!rows || typeof rows !== "object") continue;
    next[table] = Object.fromEntries(Object.entries(rows as Record<string, Record<string, unknown>>)
      .filter(([, row]) => ["vm_pu", "va_degree", "loading_percent", "i_ka", "ikss_ka"].every((field) => row[field] !== null)));
  }
  return next as unknown as StudyResults;
}
