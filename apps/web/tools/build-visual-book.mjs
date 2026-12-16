import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..", "docs", "ui-visuals");
const screens = path.join(root, "screens");
const refs = path.join(root, "reference-mockups");

const files = [
  ["01-overview-light.png", "01", "Overview", "Light", "Project dashboard: counts, solver/pack status, latest study, quick actions, benchmarks and annotations."],
  ["02-sld-loadflow-light.png", "02", "SLD Editor — Load Flow", "Light", "Single-line diagram with load-flow results on nodes and edges; Results drawer lists element, ID, value and current."],
  ["03-sld-shortcircuit-light.png", "03", "SLD Editor — Short Circuit", "Light", "Short-circuit study on the diagram: fault currents at buses and branches; the drawer holds the duty table."],
  ["04-results-duty-light.png", "04", "Results — Duty", "Light", "Short-circuit results table (IK'' / IP) with the diagram behind it; rows map back to equipment."],
  ["05-tcc-coordination-light.png", "05", "TCC — Coordination", "Light", "Time–current coordination: relay form, IEC inverse curves and the operating-time result (13,131 A → 0.802 s)."],
  ["06-studies-n1-light.png", "06", "Studies — Contingency N-1", "Light", "N-1 screening: 3 outage cases, worst loading, isolated-bus instances and a per-case results table."],
  ["07-data-light.png", "07", "Data", "Light", "Equipment sheets for buses, transformers, lines, loads and PV, plus DC/earthing tables; bulk cell edit."],
  ["08-overview-dark.png", "08", "Overview", "Dark", "The same dashboard in dark theme: inverted surfaces, re-tuned borders and accessible contrast."],
  ["09-sld-shortcircuit-dark.png", "09", "SLD Editor — Short Circuit", "Dark", "Diagram and duty table in dark: wires, badges and selection states re-tuned for the dark canvas."],
  ["10-tcc-coordination-dark.png", "10", "TCC — Coordination", "Dark", "Coordination plot and relay form in dark, with the same IEC curve semantics."],
];

const b64 = (file) => fs.readFileSync(file).toString("base64");
const img = (file) => `data:image/png;base64,${b64(path.join(screens, file))}`;
const refImg = (file) => `data:image/jpeg;base64,${b64(path.join(refs, file))}`;

const screenPages = files.map(([file, num, title, theme, note]) => {
  const isDark = theme === "Dark";
  return `
  <section class="sheet screen">
    <div class="screen-head">
      <div class="num">${num}</div>
      <div class="head-main">
        <div class="kicker">LIVE APP · ${theme.toUpperCase()} · 1440 × 900</div>
        <h1>${title}</h1>
      </div>
      <div class="spec">FRAME ${num}<br><span>${theme}</span></div>
    </div>
    <div class="shot"><img src="${img(file)}" alt="${title}"></div>
    <div class="screen-foot">
      <p>${note}</p>
      <div class="tags"><span>VoltEngine 0.3.0</span><span>examples/factory_substation.volt.json</span><span>Captured 16 Dec 2026</span></div>
    </div>
  </section>`;
}).join("");

const html = `<!doctype html>
<html><head><meta charset="utf-8">
<style>
  @page { size: 14in 9in; margin: 0; }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: #fff; }
  body { font-family: "Segoe UI", Inter, system-ui, -apple-system, sans-serif; color: #20262D; -webkit-font-smoothing: antialiased; }
  .sheet { width: 14in; height: 9in; page-break-after: always; position: relative; overflow: hidden; background: #fff; }
  .sheet:last-child { page-break-after: auto; }
  .mono { font-family: "JetBrains Mono", "Cascadia Mono", Consolas, monospace; }
  .muted { color: #5E6D79; }
  .tiny { font-size: 10px; letter-spacing: .08em; text-transform: uppercase; font-weight: 700; }
  .accent { color: #0F6B54; }

  /* cover */
  .cover { background: #11171C; color: #E9EFF4; padding: 0.85in 0.9in; display: flex; flex-direction: column; justify-content: space-between; }
  .cover .top { display: flex; justify-content: space-between; align-items: flex-start; }
  .cover .brand { display: flex; align-items: center; gap: 14px; }
  .cover .logo { width: 46px; height: 46px; border-radius: 12px; background: #2BB889; display: grid; place-items: center; color: #08241A; font-weight: 800; font-size: 22px; }
  .cover .brand b { display: block; font-size: 17px; letter-spacing: -.01em; }
  .cover .brand span { display: block; color: #97ABBB; font-size: 11px; margin-top: 3px; letter-spacing: .08em; text-transform: uppercase; }
  .cover .meta { text-align: right; color: #97ABBB; font-size: 11px; line-height: 1.7; }
  .cover .meta b { color: #E9EFF4; }
  .cover .hero { margin-top: 0.7in; }
  .cover .eyebrow { color: #35C48F; font-size: 11px; font-weight: 700; letter-spacing: .18em; text-transform: uppercase; }
  .cover h1 { margin: 18px 0 0; font-size: 76px; line-height: .98; letter-spacing: -.045em; font-weight: 750; }
  .cover .sub { margin: 22px 0 0; max-width: 9.4in; color: #C9D6E1; font-size: 19px; line-height: 1.45; }
  .cover .rule { width: 2.2in; height: 4px; background: #2BB889; margin: 34px 0 0; border-radius: 2px; }
  .cover .lower { display: flex; justify-content: space-between; align-items: flex-end; border-top: 1px solid #2E3E4B; padding-top: 22px; }
  .cover .lower .stats { display: flex; gap: 44px; }
  .cover .stat b { display: block; color: #E9EFF4; font-size: 26px; letter-spacing: -.02em; }
  .cover .stat span { display: block; color: #97ABBB; font-size: 10px; letter-spacing: .1em; text-transform: uppercase; margin-top: 5px; }
  .cover .foot { color: #7E93A3; font-size: 10.5px; line-height: 1.6; max-width: 5.2in; text-align: right; }

  /* generic page */
  .pad { padding: 0.62in 0.72in; height: 100%; display: flex; flex-direction: column; }
  .page-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 30px; padding-bottom: 18px; border-bottom: 1px solid #E1E6EA; }
  .page-head .kicker { color: #0F6B54; font-size: 10px; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }
  .page-head h2 { margin: 8px 0 0; font-size: 31px; line-height: 1.05; letter-spacing: -.03em; }
  .page-head .lead { max-width: 6.2in; color: #5E6D79; font-size: 12.5px; line-height: 1.55; text-align: right; }
  .page-body { flex: 1; min-height: 0; padding-top: 18px; }

  /* import guide */
  .guide-grid { display: grid; grid-template-columns: 1.05fr 1fr; gap: 26px; height: 100%; }
  .guide-card { border: 1px solid #E1E6EA; border-radius: 12px; padding: 22px; background: #FCFDFE; }
  .guide-card h3 { margin: 0 0 14px; font-size: 15px; letter-spacing: -.01em; }
  .steps { display: grid; gap: 14px; counter-reset: step; }
  .step { display: grid; grid-template-columns: 30px 1fr; gap: 12px; }
  .step .n { width: 26px; height: 26px; border-radius: 50%; background: #E6F7F1; color: #0F6B54; display: grid; place-items: center; font-size: 12px; font-weight: 800; }
  .step p { margin: 2px 0 0; font-size: 11.5px; line-height: 1.55; color: #33414D; }
  .step p b { color: #20262D; }
  .filelist { display: grid; gap: 7px; margin-top: 4px; }
  .filelist div { display: flex; justify-content: space-between; gap: 12px; font-size: 10.5px; padding: 6px 0; border-bottom: 1px solid #E8EDF0; }
  .filelist span:last-child { color: #5E6D79; white-space: nowrap; }
  .note { margin-top: 18px; padding: 14px 16px; background: #FFF8E8; border: 1px solid #EBD9A8; border-radius: 10px; color: #5A4300; font-size: 11px; line-height: 1.55; }
  .note b { color: #3D2C00; }

  /* design system */
  .tokens { display: grid; grid-template-columns: repeat(8, 1fr); gap: 12px; }
  .token { border: 1px solid #E1E6EA; border-radius: 10px; overflow: hidden; background: #fff; }
  .token .sw { height: 58px; }
  .token .tx { padding: 10px 12px 12px; }
  .token .tx b { display: block; font-size: 11.5px; }
  .token .tx code { display: block; margin-top: 4px; color: #5E6D79; font-size: 10.5px; }
  .type-row { display: grid; grid-template-columns: 1.4in 1fr 1.2in; gap: 18px; align-items: baseline; padding: 12px 0; border-bottom: 1px solid #E8EDF0; }
  .type-row .lab { font-size: 10.5px; color: #5E6D79; }
  .type-row .val { font-size: 20px; letter-spacing: -.02em; }
  .type-row .meta { text-align: right; font-size: 10px; color: #68737D; }
  .layout { display: grid; grid-template-columns: 1.15fr 1fr; gap: 24px; }
  .layout-box { border: 1px solid #E1E6EA; border-radius: 12px; background: #FCFDFE; padding: 18px; }
  .layout-box h3 { margin: 0 0 12px; font-size: 13px; }
  .bars { display: grid; gap: 7px; }
  .bars div { height: 26px; border-radius: 6px; background: #E6F7F1; border: 1px solid #B9E6D4; }
  .bars div:nth-child(1) { height: 22px; background: #E9EFF4; border-color: #D3DCE3; }
  .bars div:nth-child(2) { height: 30px; }
  .bars div:nth-child(3) { height: 74px; background: #FFFFFF; }
  .bars div:nth-child(4) { height: 150px; background: #FFFFFF; }
  .bars div:nth-child(5) { height: 40px; background: #E9EFF4; border-color: #D3DCE3; }
  .bars-caption { margin-top: 12px; color: #5E6D79; font-size: 10.5px; line-height: 1.6; }
  .component-list { display: grid; gap: 12px; }
  .comp { display: flex; align-items: center; gap: 14px; padding: 11px 12px; border: 1px solid #E8EDF0; border-radius: 9px; }
  .comp .demo { flex: none; }
  .comp .tx { font-size: 11px; line-height: 1.45; }
  .comp .tx b { display: block; font-size: 11.5px; }
  .comp .tx span { color: #5E6D79; }
  .btn-primary { height: 30px; padding: 0 14px; border-radius: 999px; background: #2BB889; color: #0B2B1F; font-size: 12px; font-weight: 700; border: 0; }
  .btn-ghost { height: 30px; padding: 0 12px; border-radius: 7px; border: 1px solid #E1E6EA; background: #fff; color: #33414D; font-size: 12px; }
  .input-demo { height: 30px; width: 170px; border: 1px solid #E1E6EA; border-radius: 7px; padding: 0 10px; font-size: 12px; color: #5E6D79; background: #fff; }
  .badge-demo { display: inline-flex; align-items: center; height: 20px; padding: 0 8px; border-radius: 999px; border: 1px solid #146C43; color: #146C43; font-family: "JetBrains Mono", monospace; font-size: 12px; font-weight: 600; background: #fff; }
  .node-demo { width: 150px; border: 1px solid #E1E6EA; border-radius: 9px; background: #fff; box-shadow: 0 2px 8px rgba(32,38,45,.07); padding: 10px; text-align: center; }
  .node-demo .t { font-size: 11px; font-weight: 600; }
  .node-demo .b { height: 4px; border-radius: 2px; background: #2BB889; margin: 8px auto 6px; width: 70%; }
  .node-demo .s { font-family: "JetBrains Mono", monospace; font-size: 10.5px; color: #146C43; }
  .do-dont { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 14px; }
  .dd { border-radius: 10px; padding: 16px; font-size: 11px; line-height: 1.6; }
  .dd.good { background: #F1FAF5; border: 1px solid #B9E6D4; }
  .dd.bad { background: #FDECEA; border: 1px solid #E5A49D; }
  .dd b { display: block; margin-bottom: 6px; font-size: 11.5px; }

  /* screen page */
  .screen { background: #fff; }
  .screen-head { display: flex; align-items: flex-start; gap: 22px; padding: 0.48in 0.72in 0 0.72in; }
  .screen-head .num { width: 62px; height: 62px; border-radius: 14px; background: #11171C; color: #2BB889; display: grid; place-items: center; font-size: 22px; font-weight: 800; letter-spacing: -.02em; flex: none; }
  .screen-head .head-main { flex: 1; padding-top: 4px; }
  .screen-head .kicker { color: #0F6B54; font-size: 10px; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }
  .screen-head h1 { margin: 7px 0 0; font-size: 31px; letter-spacing: -.03em; line-height: 1.05; }
  .screen-head .spec { text-align: right; color: #5E6D79; font-size: 10px; line-height: 1.6; padding-top: 6px; }
  .screen-head .spec b { color: #20262D; font-size: 12px; }
  .shot { margin: 12px auto 0; width: 11in; border: 1px solid #D8DEE3; border-radius: 10px; overflow: hidden; background: #FCFDFE; box-shadow: 0 10px 30px rgba(32,38,45,.10); }
  .shot img { display: block; width: 100%; height: auto; }
  .screen-foot { margin: 12px 0.72in 0; display: flex; align-items: flex-end; justify-content: space-between; gap: 30px; }
  .screen-foot p { margin: 0; max-width: 10.6in; font-size: 11.5px; line-height: 1.55; color: #33414D; }
  .screen-foot .tags { display: flex; gap: 8px; flex: none; }
  .tags span { border: 1px solid #E1E6EA; background: #F7F9FB; color: #5E6D79; border-radius: 999px; padding: 4px 9px; font-size: 9.5px; white-space: nowrap; }

  /* refs + notes */
  .ref-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
  .ref-card { border: 1px solid #E1E6EA; border-radius: 10px; overflow: hidden; background: #fff; }
  .ref-card img { display: block; width: 90%; height: auto; margin: 0 auto; }
  .ref-card .cap { padding: 10px 12px; font-size: 10.5px; color: #33414D; }
  .ref-card .cap code { color: #0F6B54; }
  .notes { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }
  .note-card { border: 1px solid #E1E6EA; border-radius: 12px; padding: 20px; background: #FCFDFE; }
  .note-card h3 { margin: 0 0 10px; font-size: 15px; }
  .note-card ul { margin: 0; padding-left: 16px; }
  .note-card li { font-size: 11.5px; line-height: 1.65; margin: 7px 0; color: #33414D; }
  .closing { display: flex; flex-direction: column; justify-content: center; height: 100%; }
  .closing .big { font-size: 48px; letter-spacing: -.04em; line-height: 1; margin: 20px 0 0; }
  .closing p { color: #5E6D79; font-size: 14px; line-height: 1.6; max-width: 9in; }
</style>
</head>
<body>

<section class="sheet cover">
  <div class="top">
    <div class="brand">
      <div class="logo">V</div>
      <div><b>VoltEngine</b><span>Power system design &amp; analysis</span></div>
    </div>
    <div class="meta">
      <b>UI/UX Visual Book</b><br>
      Version 0.3.0 · 16 December 2026<br>
      Reference frames 1440 × 900
    </div>
  </div>
  <div class="hero">
    <div class="eyebrow">Interface reference · light &amp; dark</div>
    <h1>The tool behind<br>the substation.</h1>
    <p class="sub">A single-pane workspace for modelling, solving, coordinating and documenting power systems — drawn as an instrument, not a dashboard.</p>
    <div class="rule"></div>
  </div>
  <div class="lower">
    <div class="stats">
      <div class="stat"><b>10</b><span>Live frames</span></div>
      <div class="stat"><b>2</b><span>Themes</span></div>
      <div class="stat"><b>6</b><span>Workflows</span></div>
    </div>
    <div class="foot">Captured from the running web app on <span class="mono">examples/factory_substation.volt.json</span><br>Factory substation 11/0.4 kV with rooftop PV · 50 Hz · 100 MVA base</div>
  </div>
</section>

<section class="sheet">
  <div class="pad">
    <div class="page-head">
      <div>
        <div class="kicker">Start here</div>
        <h2>What is in the pack, and how to bring it into Figma</h2>
      </div>
      <div class="lead">Ten frames captured from the running app, plus the supplied spec mockups for comparison. The PNGs are the importable frames; the PDF is the review copy.</div>
    </div>
    <div class="page-body">
      <div class="guide-grid">
        <div class="guide-card">
          <h3>Figma import (recommended)</h3>
          <div class="steps">
            <div class="step"><div class="n">1</div><p><b>Open a new Figma file</b> and create a page named “VoltEngine UI”.</p></div>
            <div class="step"><div class="n">2</div><p><b>Drag the PNGs from <span class="mono">screens/</span> onto the canvas</b> — or use File → Place image. Each PNG arrives as an image at 1440 × 900.</p></div>
            <div class="step"><div class="n">3</div><p><b>Make each image a frame:</b> select the image, right-click → Frame selection (Ctrl/⌘ + Alt/⌘ + G). Rename the frame to the manifest title.</p></div>
            <div class="step"><div class="n">4</div><p><b>Use the contact sheet</b> (<span class="mono">VoltEngine_UI_Contact_Sheet.png</span>) as a single overview, or import it first to see the whole set at once.</p></div>
            <div class="step"><div class="n">5</div><p><b>Keep the PDF as the review copy.</b> Figma does not natively import PDF pages; if you need the book inside Figma, use a PDF→Figma plugin and choose image mode.</p></div>
          </div>
          <div class="note"><b>Editability:</b> these are raster reference frames, not editable vectors. For the SLD itself, use the app’s <span class="mono">SLD SVG</span> export to get real vectors. Rebuilding the whole UI as editable vectors is a separate, larger task.</div>
        </div>
        <div class="guide-card">
          <h3>Contents</h3>
          <div class="filelist">
            <div><span>01 Overview — light</span><span>01-overview-light.png</span></div>
            <div><span>02 SLD Editor — Load Flow — light</span><span>02-sld-loadflow-light.png</span></div>
            <div><span>03 SLD Editor — Short Circuit — light</span><span>03-sld-shortcircuit-light.png</span></div>
            <div><span>04 Results — Duty — light</span><span>04-results-duty-light.png</span></div>
            <div><span>05 TCC — Coordination — light</span><span>05-tcc-coordination-light.png</span></div>
            <div><span>06 Studies — Contingency N-1 — light</span><span>06-studies-n1-light.png</span></div>
            <div><span>07 Data — light</span><span>07-data-light.png</span></div>
            <div><span>08 Overview — dark</span><span>08-overview-dark.png</span></div>
            <div><span>09 SLD Editor — Short Circuit — dark</span><span>09-sld-shortcircuit-dark.png</span></div>
            <div><span>10 TCC — Coordination — dark</span><span>10-tcc-coordination-dark.png</span></div>
          </div>
          <div class="note" style="margin-top:16px; background:#F1FAF5; border-color:#B9E6D4; color:#146C43;"><b>Also included:</b> <span class="mono">VoltEngine_UI_Contact_Sheet.png</span> (one overview image) and <span class="mono">reference-mockups/</span> (the four 1376 × 768 spec mockups supplied in <span class="mono">docs/ui-mockups</span>).</div>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="sheet">
  <div class="pad">
    <div class="page-head">
      <div>
        <div class="kicker">Design system · 01 / 02</div>
        <h2>Color and type</h2>
      </div>
      <div class="lead">A clean light instrument UI with a green accent used for state and primary action; the dark theme keeps the same hues on a near-black slate. All text is 12 px or larger; numbers and IDs use JetBrains Mono.</div>
    </div>
    <div class="page-body">
      <div class="tokens">
        <div class="token"><div class="sw" style="background:#F7F9FB"></div><div class="tx"><b>App canvas</b><code>#F7F9FB</code></div></div>
        <div class="token"><div class="sw" style="background:#FFFFFF; border-bottom:1px solid #E1E6EA"></div><div class="tx"><b>Panel</b><code>#FFFFFF</code></div></div>
        <div class="token"><div class="sw" style="background:#FCFDFE; border-bottom:1px solid #E1E6EA"></div><div class="tx"><b>Canvas surface</b><code>#FCFDFE</code></div></div>
        <div class="token"><div class="sw" style="background:#E1E6EA"></div><div class="tx"><b>Border / hairline</b><code>#E1E6EA</code></div></div>
        <div class="token"><div class="sw" style="background:#20262D"></div><div class="tx"><b>Ink / text</b><code>#20262D</code></div></div>
        <div class="token"><div class="sw" style="background:#33414D"></div><div class="tx"><b>Body</b><code>#33414D</code></div></div>
        <div class="token"><div class="sw" style="background:#5E6D79"></div><div class="tx"><b>Muted</b><code>#5E6D79</code></div></div>
        <div class="token"><div class="sw" style="background:#2BB889"></div><div class="tx"><b>Accent</b><code>#2BB889</code></div></div>
        <div class="token"><div class="sw" style="background:#0F6B54"></div><div class="tx"><b>Accent ink</b><code>#0F6B54</code></div></div>
        <div class="token"><div class="sw" style="background:#2B6CB8"></div><div class="tx"><b>Info / blue</b><code>#2B6CB8</code></div></div>
        <div class="token"><div class="sw" style="background:#7A4FC0"></div><div class="tx"><b>Purple / transformer</b><code>#7A4FC0</code></div></div>
        <div class="token"><div class="sw" style="background:#0E7C86"></div><div class="tx"><b>Teal / storage</b><code>#0E7C86</code></div></div>
        <div class="token"><div class="sw" style="background:#8A5A00"></div><div class="tx"><b>Warning</b><code>#8A5A00</code></div></div>
        <div class="token"><div class="sw" style="background:#B3261E"></div><div class="tx"><b>Critical / danger</b><code>#B3261E</code></div></div>
        <div class="token"><div class="sw" style="background:#11171C"></div><div class="tx"><b>Dark canvas</b><code>#11171C</code></div></div>
        <div class="token"><div class="sw" style="background:#182026; border-bottom:1px solid #2E3E4B"></div><div class="tx"><b>Dark panel</b><code>#182026</code></div></div>
      </div>

      <div style="display:grid; grid-template-columns:1.15fr 1fr; gap:28px; margin-top:24px;">
        <div>
          <div class="tiny" style="color:#5E6D79; margin-bottom:10px;">Type scale</div>
          <div class="type-row"><div class="lab">Display / home title</div><div class="val" style="font-size:30px; font-weight:700; letter-spacing:-.03em;">The tool behind the substation.</div><div class="meta">Inter 700 · 30–76 px<br>tracking −.03 to −.045 em</div></div>
          <div class="type-row"><div class="lab">Screen title</div><div class="val" style="font-size:24px; font-weight:650;">SLD Editor — Short Circuit</div><div class="meta">Inter 650 · 24–31 px</div></div>
          <div class="type-row"><div class="lab">Card / section title</div><div class="val" style="font-size:17px; font-weight:650;">Factory substation 11/0.4 kV</div><div class="meta">Inter 650 · 16–17 px</div></div>
          <div class="type-row"><div class="lab">UI / labels</div><div class="val" style="font-size:14px; font-weight:550;">Run Load Flow · F5</div><div class="meta">Inter 500–600 · 12–13 px</div></div>
          <div class="type-row"><div class="lab">Table / metadata</div><div class="val" style="font-size:13px; font-family:'JetBrains Mono', monospace;">bus-11kv · 1.015 p.u.</div><div class="meta">JetBrains Mono · 12 px<br>tabular numerals</div></div>
          <div class="type-row"><div class="lab">Eyebrow / caption</div><div class="val" style="font-size:11px; font-weight:700; letter-spacing:.12em; text-transform:uppercase; color:#5E6D79;">SOLVER &amp; STANDARDS PACK</div><div class="meta">Inter 700 · 10–12 px<br>tracking .08–.16 em</div></div>
        </div>
        <div>
          <div class="tiny" style="color:#5E6D79; margin-bottom:10px;">Rules</div>
          <div class="note-card" style="background:#fff;">
            <ul>
              <li><b>One accent.</b> Green marks the primary action and live state; red/amber stay reserved for critical/warning states.</li>
              <li><b>No gradients, no glass.</b> Surfaces are flat white or canvas grey; elevation comes from hairlines and a soft shadow only on popovers/dialogs.</li>
              <li><b>Minimum 12 px.</b> Dense utility text never goes below 12 px; mono is used for IDs and values so columns align.</li>
              <li><b>Tabular numerals</b> for every value column; left-align labels, right-align numbers.</li>
              <li><b>8 px rhythm</b> for gaps and padding; 4 px increments inside components.</li>
              <li><b>Dark is a re-tune, not an inversion.</b> Same hues, lighter ink, borders lifted to <span class="mono">#2E3E4B</span>.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="sheet">
  <div class="pad">
    <div class="page-head">
      <div>
        <div class="kicker">Design system · 02 / 02</div>
        <h2>Layout, components and notation</h2>
      </div>
      <div class="lead">A fixed 42/44/98/236/28 px frame around a 310 / fluid / 330 workspace. The canvas is the centre; the left holds project and pack context, the right holds the inspector and studies, and the bottom drawer holds results and tools.</div>
    </div>
    <div class="page-body">
      <div class="layout">
        <div class="layout-box">
          <h3>App grid (1440 × 900)</h3>
          <div class="bars">
            <div></div><div></div><div></div><div></div><div></div>
          </div>
          <div class="bars-caption">
            <b>42 px</b> titlebar · <b>44 px</b> mode tabs · <b>98 px</b> grouped toolbar · workspace <b>310 / 1fr / 330</b> · <b>236 px</b> results &amp; tools drawer · <b>28 px</b> status bar.<br>
            At ≤1200 px the side columns compress to 264 / 300 px and the search crumbles; the app has a minimum width of 860 px.
          </div>
        </div>
        <div class="layout-box">
          <h3>Components</h3>
          <div class="component-list">
            <div class="comp"><div class="demo"><button class="btn-primary">Run Load Flow</button></div><div class="tx"><b>Primary button</b><span>30 px height · 999 px pill · green fill · 12 px 700</span></div></div>
            <div class="comp"><div class="demo"><button class="btn-ghost">Auto-layout</button> <input class="input-demo" value="bus-11kv"></div><div class="tx"><b>Ghost / input</b><span>30 px · 7 px radius · 1 px border · 12 px</span></div></div>
            <div class="comp"><div class="demo"><span class="badge-demo">1.015 p.u.</span></div><div class="tx"><b>Result badge</b><span>20 px pill · mono 12 · colored border/ink</span></div></div>
            <div class="comp"><div class="demo"><div class="node-demo"><div class="t">11 kV Busbar</div><div class="b"></div><div class="s">1.00 p.u.</div></div></div><div class="tx"><b>Canvas node</b><span>Bus 180 px wide · equipment 116 × 86 · 9 px radius · 7 px shadow</span></div></div>
            <div class="comp"><div class="demo"><div class="bars" style="gap:4px; width:190px"><div style="height:14px"></div><div style="height:14px"></div><div style="height:14px; background:#E9EFF4; border:0"></div><div style="height:14px"></div></div></div><div class="tx"><b>Table / drawer</b><span>12 px · sticky header · hairline rows · 8–13 px cell padding</span></div></div>
          </div>
        </div>
      </div>

      <div class="do-dont">
        <div class="dd good"><b>Do</b>Keep the diagram readable at 100%: node labels 12 px, edges 1.6 px, one result badge per node. Use the drawer for detail, not more chrome on the canvas.</div>
        <div class="dd bad"><b>Avoid</b>Stacking multiple modals, relying on colour alone (pair status with text/icon), and putting dense tables over the diagram. The drawer is the detail layer.</div>
      </div>

      <div style="margin-top:16px; display:grid; grid-template-columns:1fr 1fr; gap:24px;">
        <div class="layout-box">
          <h3>Notation &amp; symbols</h3>
          <div style="font-size:11.5px; line-height:1.8; color:#33414D;">
            IEC 60617 is the default symbol set; IEEE 315 is a one-click toggle. Busbars are green bars; transformers use purple circles; cables/lines use the wire colour; loads, motors and PV use warning amber; storage/shunts use teal; circuit breakers carry a red marker when open. Result badges are mono pills: normal green, warning amber, critical red.
          </div>
        </div>
        <div class="layout-box">
          <h3>States &amp; feedback</h3>
          <div style="font-size:11.5px; line-height:1.8; color:#33414D;">
            Solver idle → starting (amber) → online (green). Selection is a 1 px accent border plus a halo on busbars/nodes. Hover raises the surface tint; disabled controls drop to 45–55% opacity. Errors appear in Problems, Console and the status bar rather than as a modal. The drawer shows a 40 px tab rail with the active 2 px accent underline.
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

${screenPages}

<section class="sheet">
  <div class="pad">
    <div class="page-head">
      <div>
        <div class="kicker">Reference</div>
        <h2>Supplied spec mockups</h2>
      </div>
      <div class="lead">The four JPGs from <span class="mono">docs/ui-mockups</span> (1376 × 768) are included for comparison. They are the earlier spec/visual directions; the ten live frames above are the current application.</div>
    </div>
    <div class="page-body">
      <div class="ref-grid">
        <div class="ref-card"><img src="${refImg("VoltEngine_UI_IDE_SLD_Copilot_Mockup.jpg")}" alt="IDE SLD Copilot mockup"><div class="cap"><code>VoltEngine_UI_IDE_SLD_Copilot_Mockup.jpg</code> — IDE / SLD / Copilot direction.</div></div>
        <div class="ref-card"><img src="${refImg("VoltEngine_UI_TCC_BOM_Compliance_Mockup.jpg")}" alt="TCC BOM compliance mockup"><div class="cap"><code>VoltEngine_UI_TCC_BOM_Compliance_Mockup.jpg</code> — TCC / BOM / compliance direction.</div></div>
        <div class="ref-card"><img src="${refImg("VoltEngine_UI_Global_IDE_SLD_Copilot_Mockup.jpg")}" alt="Global IDE SLD Copilot mockup"><div class="cap"><code>VoltEngine_UI_Global_IDE_SLD_Copilot_Mockup.jpg</code> — global version of the IDE / SLD direction.</div></div>
        <div class="ref-card"><img src="${refImg("VoltEngine_UI_Global_TCC_BOM_Compliance_Mockup.jpg")}" alt="Global TCC BOM compliance mockup"><div class="cap"><code>VoltEngine_UI_Global_TCC_BOM_Compliance_Mockup.jpg</code> — global version of the TCC / BOM direction.</div></div>
      </div>
    </div>
  </div>
</section>

<section class="sheet">
  <div class="pad">
    <div class="page-head">
      <div>
        <div class="kicker">Notes</div>
        <h2>What to review next</h2>
      </div>
      <div class="lead">The live frames are faithful to the current app. These are the visual/UX gaps worth a design pass before the pack is treated as final.</div>
    </div>
    <div class="page-body">
      <div class="notes">
        <div class="note-card">
          <h3>Canvas &amp; density</h3>
          <ul>
            <li>The centre canvas is 800 × 348 at 1440 × 900. It is legible, but a 1600–1800 px-wide viewport gives the diagram more room; consider responsive canvas weighting.</li>
            <li>The left and right columns are dense and scroll well below the fold. For a visual reference, add “sticky section” cues or a collapsible nav.</li>
            <li>Result badges sit at node corners; check collision at high zoom and on the 11 kV/0.4 kV bus pair.</li>
          </ul>
        </div>
        <div class="note-card">
          <h3>Contrast, text &amp; motion</h3>
          <ul>
            <li>Audit all 12 px muted text in dark mode, especially table headers and the status bar, at WCAG AA.</li>
            <li>Check focus rings and hit areas for the dense toolbar and drawer tabs; the current focus style is a 2 px accent outline.</li>
            <li>Motion is intentionally restrained (hover/focus only). Add nothing more unless the app justifies it; the tool should stay still.</li>
            <li>The supplied mockups are 1376 × 768; the live frames are 1440 × 900. Keep the live frames as the source of truth.</li>
          </ul>
        </div>
        <div class="note-card">
          <h3>Figma handoff</h3>
          <ul>
            <li>The PNGs are raster. If the team needs editable UI, rebuild the shell and key components in Figma using the tokens on the previous pages; the app’s <span class="mono">SLD SVG</span> export remains the vector source for diagrams.</li>
            <li>Add Figma variables for the light/dark tokens so the two themes stay in sync with <span class="mono">style.css</span>.</li>
            <li>Use the manifest to name frames and layers consistently; keep one frame per screen and a separate “parts” page for components.</li>
          </ul>
        </div>
        <div class="note-card">
          <h3>Recommendation</h3>
          <ul>
            <li>Adopt the light instrument look as the default; dark is a solid second theme.</li>
            <li>Prioritize canvas width, the empty Studies state, and the Data sheet’s empty DC tables before broader visual expansion.</li>
            <li>Treat the visual book as a living reference: re-capture after any layout or token change.</li>
          </ul>
        </div>
      </div>
    </div>
  </div>
</section>

</body></html>`;

const contact = `<!doctype html>
<html><head><meta charset="utf-8"><style>
  * { box-sizing: border-box; }
  body { margin: 0; width: 3400px; height: 1020px; background: #11171C; color: #E9EFF4; font-family: "Segoe UI", Inter, system-ui, sans-serif; }
  .sheet { padding: 40px 44px 34px; height: 1020px; }
  .top { display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 22px; }
  .top .kicker { color: #35C48F; font-size: 15px; font-weight: 800; letter-spacing: .18em; text-transform: uppercase; }
  .top h1 { margin: 8px 0 0; font-size: 42px; letter-spacing: -.035em; line-height: 1; }
  .top .meta { color: #97ABBB; font-size: 15px; text-align: right; line-height: 1.6; }
  .grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 22px; }
  .tile { background: #182026; border: 1px solid #2E3E4B; border-radius: 14px; overflow: hidden; }
  .tile img { display: block; width: 100%; height: 430px; object-fit: cover; object-position: top center; }
  .tile .cap { padding: 12px 14px 14px; }
  .tile .cap .n { color: #35C48F; font-size: 14px; font-weight: 800; letter-spacing: .08em; }
  .tile .cap .t { margin-top: 4px; font-size: 20px; font-weight: 650; letter-spacing: -.015em; line-height: 1.2; }
  .tile .cap .m { margin-top: 5px; color: #97ABBB; font-size: 13px; }
</style></head>
<body>
  <div class="sheet">
    <div class="top">
      <div>
        <div class="kicker">VoltEngine · UI/UX visual pack</div>
        <h1>Ten live frames, light and dark</h1>
      </div>
      <div class="meta">VoltEngine 0.3.0 · 16 Dec 2026<br>1440 × 900 per frame<br>Factory substation 11/0.4 kV with rooftop PV</div>
    </div>
    <div class="grid">
      ${files.map(([file, num, title, theme, note]) => `<div class="tile"><img src="${img(file)}" alt="${title}"><div class="cap"><div class="n">FRAME ${num} · ${theme.toUpperCase()}</div><div class="t">${title}</div><div class="m">1440 × 900</div></div></div>`).join("")}
    </div>
  </div>
</body></html>`;

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.setContent(html, { waitUntil: "load" });
await page.pdf({
  path: path.join(root, "VoltEngine_UI_Visual_Book.pdf"),
  width: "14in",
  height: "9in",
  printBackground: true,
  margin: { top: "0", right: "0", bottom: "0", left: "0" },
  preferCSSPageSize: true,
});
await page.setContent(contact, { waitUntil: "load" });
await page.waitForTimeout(500);
await page.screenshot({ path: path.join(root, "VoltEngine_UI_Contact_Sheet.png"), fullPage: true });
await browser.close();
console.log("done");