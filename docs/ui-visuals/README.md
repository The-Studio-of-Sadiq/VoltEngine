# VoltEngine — UI/UX visual pack

Captured from the running VoltEngine 0.3.0 web app on **16 December 2026**, using the sample project `examples/factory_substation.volt.json` (factory substation 11/0.4 kV with rooftop PV, 50 Hz, 100 MVA base).

Ten frames at **1440 × 900**, light and dark, plus a contact sheet, a 16-page review book, and the four supplied spec mockups.

## Files

| Path | What it is |
| --- | --- |
| `screens/` | The 10 Figma-importable PNG frames |
| `VoltEngine_UI_Contact_Sheet.png` | One overview image (3400 × 1210) with all ten frames labelled |
| `VoltEngine_UI_Visual_Book.pdf` | 16-page review book: cover, Figma guide, design system, 10 frames, supplied mockups, notes |
| `reference-mockups/` | The four 1376 × 768 JPGs from `docs/ui-mockups` |
| `manifest.json` | Machine-readable frame list, tokens, layout metrics and Figma notes |

## Frames

| # | Frame | Theme | Book page |
| --- | --- | --- | --- |
| 01 | Overview | Light | 5 |
| 02 | SLD Editor — Load Flow | Light | 6 |
| 03 | SLD Editor — Short Circuit | Light | 7 |
| 04 | Results — Duty | Light | 8 |
| 05 | TCC — Coordination | Light | 9 |
| 06 | Studies — Contingency N-1 | Light | 10 |
| 07 | Data | Light | 11 |
| 08 | Overview | Dark | 12 |
| 09 | SLD Editor — Short Circuit | Dark | 13 |
| 10 | TCC — Coordination | Dark | 14 |

## Import into Figma

1. Open a new Figma file and create a page named **VoltEngine UI**.
2. Drag the PNGs from `screens/` onto the canvas — or use **File → Place image**.
3. Select each image, right-click → **Frame selection** (`Ctrl/⌘ + Alt/⌘ + G`). Each frame is 1440 × 900.
4. Rename the frames using `manifest.json`. Use the contact sheet as a single overview if you prefer one image.
5. Keep the PDF as the review copy. Figma has no native PDF import; if you need the book inside Figma, use a PDF→Figma plugin and choose image mode.

**Editability:** these are raster reference frames, not editable vectors. For the SLD itself, use the app's **SLD SVG** export to get real vectors. Rebuilding the whole UI as editable vectors is a separate, larger task.

## Design system

Source: `apps/web/src/style.css`.

- **Light:** canvas `#F7F9FB`, panel `#FFFFFF`, surface `#FCFDFE`, border `#E1E6EA`, ink `#20262D`, body `#33414D`, muted `#5E6D79`, accent `#2BB889`, accent ink `#0F6B54`, info `#2B6CB8`, purple `#7A4FC0`, teal `#0E7C86`, warning `#8A5A00`, critical `#B3261E`.
- **Dark:** canvas `#11171C`, panel `#182026`, border `#2E3E4B`, text `#E9EFF4`, body `#C9D6E1`, muted `#A9BCCC`, accent `#35C48F`.
- **Type:** Inter for UI, JetBrains Mono for IDs/values. Minimum 12 px; tabular numerals; 10–12 px uppercase eyebrows with wide tracking.
- **Layout:** 42 px titlebar, 44 px mode tabs, 98 px toolbar, workspace `310 / 1fr / 330`, 236 px bottom drawer, 28 px status bar. Minimum window width 860 px.
- **Components:** 30 px pill/ghost buttons, 6–7 px inputs, 9–10 px cards/nodes, 20 px mono result badges, hairline tables with sticky headers.

## Regenerating

The frames were captured with Playwright at 1440 × 900 from the dev server (`apps/web`, port 5173) with the API sidecar on 8765. To rebuild the book and contact sheet from the PNGs:

```bash
cd apps/web
node tools/build-visual-book.mjs
```

The build script reads `../screens/*.png` and writes the PDF and contact sheet into `docs/ui-visuals/`.

## Notes

- The live frames are the source of truth. The supplied mockups are earlier spec directions (1376 × 768) and are included for comparison.
- The centre canvas is 800 × 348 at 1440 × 900; wider viewports give the diagram more room.
- The empty Studies state and the empty DC tables in Data are known weak states; see the notes page of the book.
- Dark mode covers the canvas, drawer and main panels; a full contrast/focus audit across every scrollable panel is still worthwhile.