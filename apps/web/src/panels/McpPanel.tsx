import { useApp } from "../app/controller";
import { MCP_TOOLS } from "../model/tools";

export function McpPanel() {
  const { busy, runMcpTool } = useApp();

  return (
    <details className="mcp-section side-details" id="sec-mcp">
      <summary className="section-heading"><span>Automation · MCP</span><span className="eyebrow">volt-mcp</span></summary>
      <div className="tool-list">{MCP_TOOLS.map((tool) => (
        <div key={tool.name} className="tool-row">
          <div><div className="tool-name">{tool.name}</div><div className="tool-desc">{tool.description}</div></div>
          <button disabled={busy} onClick={() => void runMcpTool(tool.name)}>Run</button>
        </div>
      ))}</div>
      <div className="pack-manager-note">Same tools are exposed to external agents by the <span className="tool-inline">volt-mcp</span> stdio MCP server.</div>
    </details>
  );
}
