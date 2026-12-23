import type { ReactNode } from "react";

/** A button that drops a list of commands. Closes on choice, on Escape and when focus leaves. */
export function Menu({ label, className = "app-menu", title, children }: { label: ReactNode; className?: string; title?: string; children: ReactNode }) {
  return (
    <details
      className={className}
      name="app-menu"
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) event.currentTarget.open = false; }}
      onKeyDown={(event) => { if (event.key === "Escape") { event.currentTarget.open = false; event.currentTarget.querySelector("summary")?.focus(); } }}
      onClick={(event) => { if ((event.target as HTMLElement).closest(".menu-dropdown button")) event.currentTarget.open = false; }}
    >
      <summary aria-label={title} title={title}>{label}</summary>
      <div className="menu-dropdown">{children}</div>
    </details>
  );
}

export const Item = ({ onClick, keys, disabled, checked, children }: { onClick: () => void; keys?: string; disabled?: boolean; checked?: boolean; children: ReactNode }) => (
  <button type="button" disabled={disabled} aria-pressed={checked} onClick={onClick}><span>{children}</span>{keys && <kbd>{keys}</kbd>}</button>
);
