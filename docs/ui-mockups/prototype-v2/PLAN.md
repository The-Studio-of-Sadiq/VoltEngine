# VoltEngine UI redesign: plan

Prototype: `index.html` in this folder. No app code changes until the owner approves it.

Reference: the owner's Figma file "VoltEngine — Power Systems IDE" (light desktop frames), viewed 2026-12-23.

## What is wrong today (web app 0.3.0, 1440 × 900)

1. **Four rows of navigation above the diagram** (menu, mode tabs, ribbon, view tabs, file tabs). Short Circuit appears in three of them. The canvas gets 800 × 348 px, about 21 % of the window.
2. **The diagram does not look like a single-line diagram.** Equipment sits in boxed cards with 7 px labels, wires cross labels, and breakers are red chips instead of switching symbols.
3. **Results are far from the network.** You read `bus-04kv` in a table and then hunt for it on the canvas. Nothing links the two.
4. **30 studies in one scrolling list**, with raw field names in the results (`MAX_LOADING_PERCENT`, `["bus-mcc"]`).
5. **Green means everything**: brand, selection, busbars, "normal", buttons. A real problem has nothing left to stand out with.

## Decisions

| Decision | Reason |
|---|---|
| Kept from the Figma: light shell, VoltEngine green, explorer / canvas / properties layout, command search, status bar | This is the direction the owner chose |
| One study bar replaces the tab rows and the ribbon | The study you pick sets the overlay, inspector, table and settings together, so there is one place to look |
| Equipment palette only appears in Build | It is useless while reading results |
| Drawn to IEC 60617: open symbols, real breaker contacts, thick busbars, no cards | Engineers read this notation already |
| Results are written on the drawing next to the equipment | The diagram is the result view; the table is for comparing |
| Selecting in the tree, drawing or table selects in all three | Ends the hunting |
| Green = the action or the selection. Amber and red = limits only. Normal has no colour | An overload is the only loud thing on screen |
| Limits are shown as position, not only as numbers | A voltage in its band, or a duty against its rating, reads at a glance |
| Edits mark results "out of date" until the next run | Stale numbers on a drawing are dangerous |
| Bahnschrift (DIN 1451) for headings, drawing text and numbers; Segoe UI Variable for the rest | DIN is the lettering of engineering drawings. For macOS and Linux, bundle an open DIN such as Barlow or D-DIN |

## Screens

1. **Build**: palette, place equipment on a busbar, model data table
2. **Load flow**: voltages, loadings and flow direction on the drawing
3. **Short circuit**: click a busbar to move the fault; breaker duty against rating
4. **Coordination**: drag a curve, the margin updates live
5. **Arc flash**: incident energy per busbar
6. **All studies**: grouped by the question each one answers, searchable. "Area summary", "Scale loads" and "Explain issues" are left out because they are tools, not studies; they move to menus

Not drawn yet: reports and BOM, Git history, AI assistant, standards pack manager, start screen, settings.

## If approved

1. Split `main.tsx` (3050 lines) into shell, canvas, inspector, dock and study modules, with no visual change. Existing tests stay green.
2. New tokens and shell.
3. New SLD symbols and labels in `diagram.tsx`, with the SVG and PDF export matching.
4. Study modes one at a time, starting with load flow and short circuit.
5. The screens listed as not drawn yet, each prototyped first.
6. Update Playwright tests, screenshots and the visual book.
