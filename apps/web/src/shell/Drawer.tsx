import { useEffect, useRef, type ReactNode } from "react";
import { useApp, type DrawerId } from "../app/controller";
import { AiPanel } from "../panels/AiPanel";
import { GitPanel } from "../panels/GitPanel";
import { McpPanel } from "../panels/McpPanel";
import { OutputsPanel } from "../panels/OutputsPanel";
import { ProjectPanel } from "../panels/ProjectPanel";
import { ScriptPanel } from "../panels/ScriptPanel";
import { StandardsPanel } from "../panels/StandardsPanel";

const PANELS: Record<DrawerId, [string, ReactNode]> = {
  project: ["Project and versions", <><ProjectPanel /><GitPanel /></>],
  packs: ["Standards and catalogue", <StandardsPanel />],
  outputs: ["Costing and reports", <OutputsPanel />],
  ai: ["AI assistant", <AiPanel />],
  script: ["Script", <ScriptPanel />],
  mcp: ["Agent tools (MCP)", <McpPanel />],
};

/** Occasional tools, opened from the menus over the right side of the window. */
export function Drawer() {
  const { drawer, setDrawer } = useApp();
  const box = useRef<HTMLElement>(null);
  useEffect(() => { if (drawer) box.current?.focus(); }, [drawer]);
  if (!drawer) return null;
  const [title, body] = PANELS[drawer];
  return (
    <section className="tool-drawer" aria-label={title} tabIndex={-1} ref={box}>
      <header><h2>{title}</h2><button type="button" className="icon-button" aria-label="Close panel" onClick={() => setDrawer(null)}>
        <svg width="14" height="14" viewBox="0 0 14 14" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="M2 2l10 10M12 2L2 12" /></svg>
      </button></header>
      <div className="tool-drawer-body">{body}</div>
    </section>
  );
}
