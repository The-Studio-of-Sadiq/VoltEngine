import { useEffect, useId, useRef, useState, type FormEventHandler, type ReactNode } from "react";

export function isBlockedBrowserShortcut(event: React.KeyboardEvent): boolean {
  if (event.key === "F5" || event.key === "F6") return true;
  if (!(event.ctrlKey || event.metaKey)) return false;
  const key = event.key.toLowerCase();
  return key === "s" || key === "o" || key === "k";
}

export function DiagramDialog({
  title,
  className = "diagram-dialog",
  onClose,
  onSubmit,
  footer,
  children,
}: {
  title: string;
  className?: string;
  onClose: () => void;
  onSubmit: FormEventHandler<HTMLFormElement>;
  footer: ReactNode;
  children: ReactNode;
}) {
  const titleId = useId();
  const dialogRef = useRef<HTMLFormElement>(null);
  const [opener] = useState<HTMLElement | null>(() =>
    document.activeElement instanceof HTMLElement ? document.activeElement : null,
  );

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.contains(document.activeElement)) {
      const first = el.querySelector<HTMLElement>(
        'input:not(:disabled), select:not(:disabled), textarea:not([disabled]), button:not(:disabled)',
      );
      (first ?? el).focus();
    }
    return () => {
      if (opener && opener.isConnected && opener !== document.body) {
        opener.focus();
      }
    };
  }, [opener]);

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    event.stopPropagation();
    event.nativeEvent.stopPropagation();
    if (isBlockedBrowserShortcut(event)) {
      event.preventDefault();
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
      return;
    }
    if (event.key === "Tab" && dialogRef.current) {
      const focusables = [
        ...dialogRef.current.querySelectorAll<HTMLElement>(
          'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ].filter((el) => el.offsetParent !== null || el === document.activeElement);
      if (!focusables.length) {
        event.preventDefault();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey) {
        if (
          document.activeElement === first ||
          document.activeElement === dialogRef.current ||
          !dialogRef.current.contains(document.activeElement)
        ) {
          event.preventDefault();
          last.focus();
        }
      } else if (document.activeElement === last || !dialogRef.current.contains(document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
    }
  };

  return (
    <div
      className="modal-backdrop tr-backdrop"
      onMouseDown={(event) => {
        if (event.target !== event.currentTarget) return;
        event.preventDefault();
        onClose();
      }}
      onKeyDown={handleKeyDown}
    >
      <form
        ref={dialogRef}
        className={className}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onSubmit={onSubmit}
      >
        <header className="diagram-dialog-head">
          <h2 id={titleId}>{title}</h2>
        </header>
        <div className="diagram-dialog-body">{children}</div>
        <footer className="tr-foot">{footer}</footer>
      </form>
    </div>
  );
}
