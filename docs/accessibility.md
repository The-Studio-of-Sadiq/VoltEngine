# Accessibility audit (H6)

Status: **partial** (`remaining_task.md` item H6). This records an audit of
the current web UI (`apps/web`) against WCAG 2.2 principles, what already
works, and the gaps that remain. It is based on code inspection of the
shipped UI, not on a certifying WCAG conformance run; no claim of WCAG
conformance is made.

## What works today

### Keyboard operation (non-canvas UI)

All toolbar, menu, inspector and Data-tab controls are native buttons,
inputs and selects, so they are reachable and operable by keyboard in
tab order. Verified global shortcuts (from the app's key handlers;
Ctrl works as Cmd on macOS):

| Shortcut | Action |
|---|---|
| Ctrl+O / Ctrl+S / Ctrl+Shift+S | Open / Save / Save as |
| Ctrl+K | Command palette (also a labelled icon button, “Search and commands”) |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| F5 / F6 | Run load flow / short circuit |
| Delete, R | Delete / rotate selected element (ignored while typing) |
| Esc | Close palette; cancel annotation editing |
| Enter / Esc in annotation text | Commit / cancel |

F5/F6/Delete/R are suppressed while focus is in a text field, so they never
fight the inspector or Data tab.

### Names, roles and live regions

- Landmarks and labelled regions: application menus (`nav aria-label`),
  mode tabs, toolbar groups (Tools / Equipment / Analysis / Export / Help),
  project-section stepper.
- Icon-only controls carry `aria-label`s (settings, minimise/maximise/close,
  import, save, undo, redo, language toggle, symbol-style toggle with
  `aria-pressed`).
- Solver status uses `role="status"` (polite live region); the fatal error
  screen uses `role="alert"`.
- Diagram plots expose `role="img"` with a descriptive `aria-label`, and the
  canvas wrapper is labelled “Single-line diagram canvas”.
- Breaker on/off markers on the canvas are real `<button>`s with dynamic
  labels (“Open/Close switch …”), so they are focusable and operable.
- Inspector fields are `<label>`-wrapped; repeated sub-table inputs
  (Kt curve, duty-cycle steps) carry per-field `aria-label`s.
- The command palette search button and project-element search are labelled
  inputs/buttons.

### Non-visual equivalents

Every canvas study result is also available as text/tables: the Data tab is
a spreadsheet editor for the same model, and study results render as
numeric tables/panels next to plots. A keyboard/screen-reader user can
build and inspect a project without the canvas (see limitations below).

### Motion and zoom

There are no auto-playing animations or parallax effects to disable. Browser
zoom works on the surrounding UI; the SLD canvas itself pans/zooms with the
mouse wheel and React Flow controls.

## Known gaps (honest status)

1. **Canvas nodes are not fully keyboard/screen-reader operable.** The SLD
   is a React Flow canvas: selecting elements, dragging them, and routing
   wires are primarily pointer operations. Keyboard equivalents exist only
   for delete/rotate of the *current* selection and for editing values in
   the inspector/Data tab. There is no list-based node selection or
   arrow-key positioning, and screen readers announce the canvas as a
   single labelled image rather than per-element semantics.
2. **Canvas-only feedback.** Selection outlines, drag previews and
   convergence-error highlighting on the diagram have no text equivalent at
   the point of interaction (the same information *is* in the results
   tables and messages panel).
3. **Plots** are labelled images, but their numeric data requires reading
   the adjacent result tables; there is no data-table view toggled from the
   plot itself.
4. **Contrast/forced-colors** have not been audited with tooling; the
   dark/light themes are hand-set colours (`style.css`) and have not had a
   measured WCAG contrast pass, nor a Windows high-contrast/forced-colors
   check in the packaged WebView2 shell.
5. **Focus visibility** relies on browser defaults plus theme outlines; a
   systematic `:focus-visible` audit has not been done.

## Recommended next steps (in order)

1. Add a keyboard-operable element list (e.g. in the project explorer) that
   selects canvas elements and opens their inspector — this closes gap 1
   for selection/editing without reworking the canvas.
2. Measure and fix text contrast ratios in both themes; add explicit
   `:focus-visible` outlines.
3. Run the packaged app with a screen reader (e.g. NVDA + WebView2) and a
   keyboard-only pass, then update this file with results.

Until then H6 stays `[~]` partial in `remaining_task.md`, not `[x]`.
