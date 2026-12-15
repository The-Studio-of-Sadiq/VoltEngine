import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = { children: ReactNode };
type State = { error: Error | null };

const CRASH_LOG_KEY = "voltengine-crash-log";
const MAX_CRASH_ENTRIES = 20;

function persistCrashLocal(entry: {
  ts: number;
  message: string;
  stack?: string;
  componentStack?: string;
}) {
  try {
    const existing = localStorage.getItem(CRASH_LOG_KEY);
    const logs: typeof entry[] = existing ? JSON.parse(existing) : [];
    logs.push(entry);
    if (logs.length > MAX_CRASH_ENTRIES) {
      logs.splice(0, logs.length - MAX_CRASH_ENTRIES);
    }
    localStorage.setItem(CRASH_LOG_KEY, JSON.stringify(logs));
  } catch {
    // best-effort
  }
}

async function postCrashToSidecar(entry: {
  ts: number;
  message: string;
  stack?: string;
  componentStack?: string;
}) {
  try {
    const apiBase = (window as any).__voltengineApiBase;
    if (!apiBase) return;
    await fetch(`${apiBase}/diagnostics/crash`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source: "web",
        message: entry.message,
        stack: entry.stack,
        context: { componentStack: entry.componentStack },
      }),
    });
  } catch {
    // best-effort, ignore network errors
  }
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("VoltEngine UI error", error, info.componentStack);
    const entry = {
      ts: Date.now(),
      message: error.message,
      stack: error.stack,
      componentStack: info.componentStack ?? undefined,
    };
    persistCrashLocal(entry);
    postCrashToSidecar(entry);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="fatal-error" role="alert">
        <h1>VoltEngine hit an unexpected error</h1>
        <p>The interface stopped to avoid losing your work. Reload to continue.</p>
        <pre>{this.state.error.message}</pre>
        <div style={{ marginTop: "1rem", display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button type="button" onClick={() => window.location.reload()}>Reload VoltEngine</button>
          <button
            type="button"
            onClick={() => {
              const entry = {
                ts: Date.now(),
                message: this.state.error!.message,
                stack: this.state.error!.stack,
                componentStack: (this.state.error as any).__componentStack,
              };
              const text = JSON.stringify(entry, null, 2);
              navigator.clipboard.writeText(text).then(
                () => alert("Crash report copied to clipboard"),
                () => alert("Failed to copy crash report")
              );
            }}
          >
            Copy crash report
          </button>
        </div>
      </div>
    );
  }
}
