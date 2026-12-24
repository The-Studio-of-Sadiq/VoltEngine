import { useRef } from "react";

/** Thin drag handle that resizes one pane of the shell. Double-click resets it. */
export function ResizeHandle({ edge, size, onResize, onReset }: {
  /** Side of the pane the handle sits on. */
  edge: "right" | "left" | "top"; size: number; onResize: (size: number) => void; onReset: () => void;
}) {
  const axis = edge === "top" ? "y" : "x";
  // Dragging away from the pane makes it larger: right for a right edge, left or up for the others.
  const sign = edge === "right" ? 1 : -1;
  const start = useRef({ size, client: 0 });
  const onMouseDown = (event: React.MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    start.current = { size, client: axis === "x" ? event.clientX : event.clientY };
    const onMove = (next: MouseEvent) => {
      const delta = axis === "x" ? next.clientX - start.current.client : next.clientY - start.current.client;
      onResize(start.current.size + sign * delta);
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      document.body.style.cursor = "";
    };
    document.body.style.cursor = axis === "x" ? "ew-resize" : "ns-resize";
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };
  const onDoubleClick = (event: React.MouseEvent) => {
    event.preventDefault();
    event.stopPropagation();
    onReset();
  };
  const klass = `resize-handle ${edge === "right" ? "e" : edge === "left" ? "w" : "s"}`;
  return <div className={klass} onMouseDown={onMouseDown} onDoubleClick={onDoubleClick} draggable={false} />;
}
