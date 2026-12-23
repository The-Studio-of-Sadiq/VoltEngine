/** Interface icons on a 24 unit grid, in the current text colour. Equipment uses SymbolIcon instead. */
const PATHS = {
  select: "M5 4l6.5 15 2.2-6.3L20 10.5z",
  pan: "M8 12V6.2a1.6 1.6 0 0 1 3.2 0V11M11.2 10.5V4.8a1.6 1.6 0 0 1 3.2 0V11M14.4 11V6.4a1.6 1.6 0 0 1 3.2 0V15c0 3.6-2.3 6-5.6 6-2.6 0-4-1.1-5.3-3.3L4.3 13.500a1.500 1.500 0 0 1 2.500-1.600L8 13.500",
  more: "M12 5v14M5 12h14",
  bolt: "M13 3L6 13.500h5L10 21l7.500-10.500h-5z",
  flow: "M3 12h14M12.500 7.500L17 12l-4.500 4.500M21 5v14",
  fault: "M3 17h18M12 3L8.500 10H12l-1.500 5L15.500 8H12z",
  curve: "M4 4v16h16M7 6c1 7 4 10.500 12 11.500M11 5c.8 4.500 3 7 8 8",
  flame: "M12 3c1 4 5 5.500 5 10.500A5 5 0 0 1 7 13.500C7 11 8.500 10 9 8c1.500 1 2 2 2.200 3.300C12.500 9 12.800 6 12 3z",
  list: "M9 6h11M9 12h11M9 18h11M4.500 6h.01M4.500 12h.01M4.500 18h.01",
  sheet: "M4 5h16v14H4zM4 10h16M4 14.500h16M10 10v9",
  download: "M12 4v11M7.500 11L12 15.500 16.500 11M5 20h14",
  help: "M9 9.200a3 3 0 1 1 4.500 2.600c-1 .6-1.500 1.100-1.500 2.200M12 17.500h.01",
  open: "M3 6.500V19h15.500L21 10H8l-2 6.500M3 6.500V5h6l2 2.500h7V10",
  save: "M5 4h11l3.500 3.500V20H5zM8 4v5h7V4M8 20v-6h8.500v6",
  folder: "M3 6h6.500l2 2.500H21V19H3z",
  undo: "M8 5L4 9l4 4M4 9h10a5.500 5.500 0 0 1 0 11h-3",
  redo: "M16 5l4 4-4 4M20 9H10a5.500 5.500 0 0 0 0 11h3",
  rotate: "M19 12a7 7 0 1 1-2.200-5.100M19 4v4h-4",
  trash: "M5 7h14M10 7V4.500h4V7M7 7l.8 13h8.400L17 7M10.500 11v5.500M13.500 11v5.500",
  tidy: "M9 4h6v4H9zM4 16h6v4H4zM14 16h6v4h-6zM12 8v4M7 16v-4h10v4",
  note: "M5 4h14v11l-5 5H5zM19 15h-5v5M8.500 9h7M8.500 12.500h4",
  book: "M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11",
  code: "M8.500 7L3.500 12l5 5M15.500 7l5 5-5 5",
  spark: "M12 4l1.900 6.100L20 12l-6.100 1.900L12 20l-1.900-6.100L4 12l6.100-1.900z",
  gear: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 3v3M12 18v3M3 12h3M18 12h3M5.600 5.600l2.200 2.200M16.200 16.200l2.200 2.200M18.400 5.600l-2.200 2.200M7.800 16.200l-2.200 2.200",
  search: "M10.500 5a5.500 5.500 0 1 0 0 11 5.500 5.500 0 0 0 0-11zM14.700 14.700L20 20",
  branch: "M7 7v10M7 14c7 0 10-1.500 10-5M7 3.500a1.750 1.750 0 1 0 0 3.500 1.750 1.750 0 0 0 0-3.500zM7 17a1.750 1.750 0 1 0 0 3.500A1.750 1.750 0 0 0 7 17zM17 5.500A1.750 1.750 0 1 0 17 9a1.750 1.750 0 0 0 0-3.500z",
  plug: "M9 4v5M15 4v5M6.500 9h11v3a5.500 5.500 0 0 1-11 0zM12 17.500V21",
  chevron: "M8 10l4 4 4-4",
  fit: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
} as const;
export type IconName = keyof typeof PATHS;

export const Icon = ({ name, size = 24 }: { name: IconName; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={size < 18 ? 2 : 1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>
);
