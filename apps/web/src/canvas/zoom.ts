import { create } from "zustand";

/** Zoom of the drawing, shared with the status bar. */
export const useZoom = create<{ zoom: number }>(() => ({ zoom: 1 }));
