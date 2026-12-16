// Builds "FYP/4_Presentations/2_Progress_21Dec2026/AdaptiShield_ProgressPresentation(21 dec).pptx": the first progress presentation, Mon 21 Dec 2026.
// Visual style follows the proposal presentation, "AdaptiShield_FirstPresentation(27 sept).pptx":
// warm paper background, deep green, rust for attacks, Georgia titles, Calibri text, the UET logo.
//
//   npm install pptxgenjs react-icons react react-dom sharp     (once, in any folder)
//   NODE_PATH=<that folder>/node_modules node FYP/4_Presentations/2_Progress_21Dec2026/build_progress_presentation.js
//
// Story: the committee's request (how AdaptiShield differs from proposal refs 9, 13, 14, 15, 18, 19, 20),
// why a local model, what is built (engine + backend, about 40% of the FYP by planned days), results on
// the two public benchmarks, and the plan to June 2027 on the proposal's Gantt dates.
// Numbers: adaptishield/paper/current/methodology-draft-v2.docx (run of 10-11 Dec 2026) and
// FYP/3_Literature_Review/AdaptiShield_Literature_Review.docx. Reference numbers on the slides follow the PROPOSAL's list.

const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const OUT = path.join(__dirname, "AdaptiShield_ProgressPresentation(21 dec).pptx");
const FIRST_DECK = path.join(__dirname, "..", "1_Proposal_28Sep2026", "AdaptiShield_FirstPresentation(27 sept).pptx"); // source of the UET logo
const TOTAL = 14;

// ---------------------------------------------------------------- theme (same palette as the 27 Sept deck)
const THEME = {
  name: "AdaptiShield Proposal",
  headFontFace: "Georgia",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "16202A", // ink
    lt1: "FFFFFF",
    dk2: "0E5C58", // deep green
    lt2: "F7F5F0", // paper
    accent1: "0E5C58", // green: the defense
    accent2: "1C2630", // night: dark chips
    accent3: "A8432A", // rust: the attack
    accent4: "BFD9D4", // light green: text on green
    accent5: "5B636B", // muted text
    accent6: "D8D3C8", // hairlines and borders
    hlink: "0E5C58",
    folHlink: "5B636B",
  },
};
const HEX = THEME.colors;
const SERIF = "Georgia";

const iconCache = new Map();
async function icon(name, hex, size = 256) {
  const key = `${name}-${hex}`;
  if (!iconCache.has(key)) {
    const svg = RDS.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + hex, size }));
    const buf = await sharp(Buffer.from(svg)).resize(size, size).png().toBuffer();
    iconCache.set(key, "image/png;base64," + buf.toString("base64"));
  }
  return iconCache.get(key);
}

const loadJSZip = () => require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));

async function uetLogo() {
  const zip = await loadJSZip().loadAsync(fs.readFileSync(FIRST_DECK));
  const buf = await zip.file("ppt/media/image2.png").async("nodebuffer");
  return "image/png;base64," + buf.toString("base64");
}

// pptxgenjs writes Office's stock palette; put ours in the theme, mend one chart-axis fault, drop folder entries.
async function finish(file) {
  const JSZip = loadJSZip();
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const slots = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"];
  const scheme = `<a:clrScheme name="${THEME.name}">` + slots.map((k) => `<a:${k}><a:srgbClr val="${HEX[k]}"/></a:${k}>`).join("") + "</a:clrScheme>";
  const part = "ppt/theme/theme1.xml";
  const xml = await zip.file(part).async("string");
  const out = xml.replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, () => scheme);
  if (!out.includes(scheme)) throw new Error("theme has no clrScheme to replace");
  zip.file(part, out);
  for (const name of Object.keys(zip.files).filter((n) => /^ppt\/charts\/chart\d+\.xml$/.test(n))) {
    const c = await zip.file(name).async("string");
    if (c.includes('<c:crossesAt val="autoZero"/>')) zip.file(name, c.replaceAll('<c:crossesAt val="autoZero"/>', '<c:crosses val="autoZero"/>'));
  }
  const flat = new JSZip();
  for (const [name, entry] of Object.entries(zip.files)) {
    if (!entry.dir) flat.file(name, await entry.async("nodebuffer"), { createFolders: false });
  }
  fs.writeFileSync(file, await flat.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
  pres.title = "AdaptiShield: First Progress Presentation";
  pres.author = "Muhammad Ahmad Khan, Aleena Khan, Amna Noor";
  pres.subject = "FYP first progress presentation, 21 December 2026";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const LOGO = await uetLogo();

  // ---------------------------------------------------------------- layouts
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: C.background2 },
    margin: [0.5, 0.5, 0.5, 0.5],
    objects: [
      { line: { x: 0.5, y: 0.5, w: 0.32, h: 0, line: { color: C.accent1, width: 1.5 } } },
      { placeholder: { options: { name: "kicker", type: "body", x: 0.98, y: 0.38, w: 7.5, h: 0.24, fontSize: 10, bold: true, color: C.accent1, charSpacing: 2.5, margin: 0, valign: "middle", align: "left" }, text: "" } },
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.66, w: 9, h: 0.6, fontSize: 28, bold: false, color: C.text1, margin: 0, valign: "middle", align: "left" }, text: "" } },
      { line: { x: 0.5, y: 1.32, w: 9, h: 0, line: { color: C.accent6, width: 0.75 } } },
    ],
  });
  pres.defineSlideMaster({ title: "SPLIT", background: { color: C.background2 }, objects: [] });

  // ---------------------------------------------------------------- helpers
  let uid = 0;
  let page = 0;
  const nm = (k) => `${k}-${++uid}`;
  const pageNo = (s, onGreen = false) =>
    s.addText(`${page} / ${TOTAL}`, { x: 8.7, y: 5.2, w: 0.8, h: 0.24, fontSize: 10, color: onGreen ? C.accent4 : C.accent5, align: "right", margin: 0, isTextBox: true, objectName: nm("page") });
  const content = (section, kicker, title) => {
    page++;
    const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
    s.addText(kicker, { placeholder: "kicker", bullet: false });
    s.addText(title, { placeholder: "title" });
    pageNo(s);
    return s;
  };
  const rect = (s, x, y, w, h, fill, o = {}) =>
    s.addShape(pres.shapes.RECTANGLE, {
      x, y, w, h,
      fill: { color: fill, transparency: o.t ?? 0 },
      line: o.line ? { color: o.line, width: o.lw ?? 0.75, dashType: o.dash ?? "solid" } : { color: fill, transparency: o.t ?? 0 },
      objectName: nm(o.name ?? "box"),
    });
  const card = (s, x, y, w, h, o = {}) => rect(s, x, y, w, h, C.background1, { line: HEX.accent6, ...o, name: "card" });
  const txt = (s, t, x, y, w, h, o = {}) =>
    s.addText(t, { x, y, w, h, margin: 0, valign: "top", isTextBox: true, color: C.text1, fontSize: 14, objectName: nm(o.name ?? "text"), ...o });
  const hair = (s, x, y, w, hex = HEX.accent6) => s.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color: hex, width: 0.75 }, objectName: nm("hairline") });
  async function glyph(s, iconName, x, y, d, hex) {
    s.addImage({ data: await icon(iconName, hex), x, y, w: d, h: d, altText: iconName, objectName: nm("icon") });
  }
  async function disc(s, iconName, x, y, d, bg, fgHex, scale = 0.55) {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: bg }, objectName: nm("disc") });
    const p = d * scale;
    s.addImage({ data: await icon(iconName, fgHex), x: x + (d - p) / 2, y: y + (d - p) / 2, w: p, h: p, altText: iconName, objectName: nm("icon") });
  }
  const chip = (s, t, x, y, w, h, fill, color, o = {}) => {
    rect(s, x, y, w, h, fill, { t: o.t, line: o.line, dash: o.dash, name: "chip" });
    txt(s, t, x, y, w, h, { fontSize: o.size ?? 11, bold: o.bold ?? true, color, align: "center", valign: "middle", italic: o.italic });
  };
  const label = (s, t, x, y, w, color = C.accent1) => txt(s, t, x, y, w, 0.24, { fontSize: 10, bold: true, color, charSpacing: 2, valign: "middle" });
  const arrow = (s, x1, y1, x2, y2, hex, width = 1.5) =>
    s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), flipH: x2 < x1, flipV: y2 < y1, line: { color: hex, width, endArrowType: "triangle" }, objectName: nm("arrow") });

  // =================================================================== 1. Title
  pres.addSection({ title: "Opening" });
  {
    page++;
    const s = pres.addSlide({ masterName: "SPLIT", sectionTitle: "Opening" });
    rect(s, 6.85, 0, 3.15, 5.625, C.accent1, { name: "green-panel" });
    s.addShape(pres.shapes.OVAL, { x: 7.47, y: 0.62, w: 1.9, h: 1.9, fill: { color: C.background1 }, line: { color: C.background1 }, objectName: nm("logo-disc") });
    s.addImage({ data: LOGO, x: 7.66, y: 0.81, w: 1.52, h: 1.52, altText: "University of Engineering and Technology Peshawar logo", objectName: nm("uet-logo") });
    hair(s, 7.15, 3.05, 2.55, HEX.accent4);
    label(s, "SUPERVISOR", 7.15, 3.3, 2.6, C.accent4);
    txt(s, "Engr Abdullah Burhan", 7.15, 3.6, 2.7, 0.45, { fontFace: SERIF, fontSize: 19, color: C.background1, valign: "middle" });
    txt(s, "Department of CS & IT\nUET Peshawar", 7.15, 4.2, 2.6, 0.55, { fontSize: 12, color: C.accent4 });

    await glyph(s, "FaShieldAlt", 0.6, 0.5, 0.45, HEX.accent1);
    label(s, "FINAL YEAR PROJECT  ·  FIRST PROGRESS PRESENTATION", 0.6, 1.3, 6.1);
    txt(s, "AdaptiShield", 0.55, 1.55, 6.2, 0.95, { fontFace: SERIF, fontSize: 54, color: C.text1, valign: "middle" });
    txt(s, "A Security Gateway and Live Monitoring Dashboard for Protecting AI Agents Against Prompt Injection Attacks", 0.6, 2.52, 6.0, 0.72, { fontFace: SERIF, fontSize: 15, italic: true, color: C.accent5 });
    hair(s, 0.6, 3.48, 5.95);
    label(s, "TEAM MEMBERS", 0.6, 3.65, 3);
    [["Muhammad Ahmad Khan", "23jzbcs0238"], ["Aleena Khan", "23jzbcs0229"], ["Amna Noor", "23jzbcs0230"]].forEach((m, i) => {
      txt(s, m[0], 0.6, 3.98 + i * 0.34, 3.0, 0.32, { fontFace: SERIF, fontSize: 15, valign: "middle" });
      txt(s, m[1], 3.75, 3.98 + i * 0.34, 1.6, 0.32, { fontSize: 12, color: C.accent5, valign: "middle" });
    });
    txt(s, "Monday 21 December 2026", 0.6, 5.12, 4, 0.28, { fontSize: 12, color: C.accent5, valign: "middle" });
    s.addNotes("Introduce the team and the supervisor. Today we cover the three things the department asked for: the committee's recommendation, the progress we have completed, and our plan for next semester. We start with the committee's request, because the proposal was accepted on that condition.");
  }

  // =================================================================== 2. The committee's request
  pres.addSection({ title: "Committee recommendation" });
  {
    const s = content("Committee recommendation", "1.  THE COMMITTEE'S RECOMMENDATION", "Proposal accepted, with one request");
    rect(s, 0.5, 1.5, 4.1, 3.55, C.accent1, { name: "green-card" });
    await disc(s, "FaCheck", 0.75, 1.72, 0.42, C.background1, HEX.dk2);
    label(s, "PROPOSAL ACCEPTED", 1.3, 1.81, 3, C.accent4);
    txt(s, "“Provide a detailed literature review to show how your work is novel or different from the work in references 9, 13, 14, 15, 18, 19 and 20.”", 0.75, 2.38, 3.6, 1.65, { fontFace: SERIF, fontSize: 16, italic: true, color: C.background1 });
    hair(s, 0.75, 4.18, 3.6, HEX.accent4);
    txt(s, "Our answer: Section 7 of the literature review, one part per work. The next three slides give the summary.", 0.75, 4.3, 3.6, 0.65, { fontSize: 12, color: C.accent4 });
    const groups = [
      ["Benchmarks of the problem", [["9", "Agent Security Bench"], ["14", "AgentHarm"]], "Slide 3"],
      ["Industry guidance", [["15", "OWASP Top 10"], ["20", "OWASP LLM01"]], "Slide 4"],
      ["Defenses we compare against", [["13", "CaMeL"], ["18", "Multi-agent"], ["19", "Polymorphic"]], "Slide 5"],
    ];
    groups.forEach((g, i) => {
      const y = 1.5 + i * 1.2;
      card(s, 4.85, y, 4.65, 1.07);
      txt(s, g[0], 5.05, y + 0.12, 3.4, 0.3, { fontFace: SERIF, fontSize: 13, bold: true });
      txt(s, g[2], 8.45, y + 0.12, 0.9, 0.3, { fontSize: 11, color: C.accent5, italic: true, align: "right" });
      let x = 5.05;
      g[1].forEach(([n, lab]) => {
        const w = 0.5 + lab.length * 0.078;
        rect(s, x, y + 0.54, w, 0.36, C.background2, { line: HEX.accent6, name: "ref" });
        txt(s, [{ text: `[${n}] `, options: { bold: true, color: C.accent1 } }, { text: lab, options: { color: C.text1 } }], x, y + 0.54, w, 0.36, { fontSize: 11, align: "center", valign: "middle" });
        x += w + 0.1;
      });
    });
    s.addNotes("With the acceptance, the committee asked us to show how AdaptiShield is novel compared with seven works from the proposal: references 9, 13, 14, 15, 18, 19 and 20. We added a full section to the literature review, Section 7, with one part per work: what it does, what it leaves open, and how we differ. The seven fall into three groups: two benchmarks, two pieces of industry guidance, and three defenses. One slide per group follows.");
  }

  // =================================================================== 3. Benchmarks
  {
    const s = content("Committee recommendation", "2.  HOW WE DIFFER  ·  BENCHMARKS [9] [14]", "They measure the problem; we defend against it");
    const cards = [
      { ref: "[9]", name: "Agent Security Bench (ASB)", venue: "Zhang et al., ICLR 2025", big: "84.3%", bigLabel: "highest average attack success; the prompt-level defenses it tests have limited effect", what: "10 scenarios, 400+ tools, 27 attack and defense methods, 13 models", ours: "A defense that decides on the tool call itself, not on the prompt's wording" },
      { ref: "[14]", name: "AgentHarm", venue: "Andriushchenko et al., ICLR 2025", big: "110", bigLabel: "harmful tasks typed by a malicious user; leading models often comply without a jailbreak", what: "440 with augmentations, 11 harm categories such as fraud and cybercrime", ours: "Protects an honest user from instructions hidden in what the agent reads" },
    ];
    cards.forEach((c, i) => {
      const x = 0.5 + i * 4.62;
      card(s, x, 1.5, 4.38, 3.55);
      chip(s, c.ref, x + 0.25, 1.7, 0.55, 0.32, C.accent1, C.background1, { size: 12 });
      txt(s, c.name, x + 0.92, 1.66, 3.3, 0.4, { fontFace: SERIF, fontSize: 16, bold: true, valign: "middle" });
      txt(s, c.venue, x + 0.25, 2.1, 3.9, 0.26, { fontSize: 11, color: C.accent5, italic: true });
      txt(s, c.big, x + 0.25, 2.4, 1.6, 0.66, { fontFace: SERIF, fontSize: 32, color: C.accent3, valign: "middle" });
      txt(s, c.bigLabel, x + 1.85, 2.43, 2.35, 0.66, { fontSize: 11, color: C.accent5, valign: "middle" });
      txt(s, c.what, x + 0.25, 3.15, 3.9, 0.5, { fontSize: 12, color: C.text1 });
      rect(s, x + 0.25, 3.75, 3.88, 1.08, C.accent1, { t: 89, name: "ours" });
      label(s, "ADAPTISHIELD", x + 0.45, 3.85, 3.4);
      txt(s, c.ours, x + 0.45, 4.12, 3.55, 0.62, { fontFace: SERIF, fontSize: 12, bold: true, color: C.text1 });
    });
    s.addNotes("ASB is a benchmark, not a defense. Its main lesson is that defenses which only change or inspect the prompt do not hold: attack success reaches 84.3% on average at its highest. We take that lesson and decide on the action instead. AgentHarm studies a different threat: the user is the attacker and types harmful requests. In our threat model the user is honest, and the attacker hides instructions in an email or document. That is why AdaptiShield can treat the user's own request as the reference for what is allowed.");
  }

  // =================================================================== 4. Guidance
  {
    const s = content("Committee recommendation", "3.  HOW WE DIFFER  ·  GUIDANCE [15] [20]", "OWASP names the risks; we implement them");
    card(s, 0.5, 1.5, 4.3, 3.55);
    txt(s, [{ text: "[15] ", options: { bold: true, color: C.accent1 } }, { text: "OWASP Top 10 for LLMs 2025", options: { bold: true } }], 0.72, 1.62, 3.9, 0.3, { fontFace: SERIF, fontSize: 14 });
    txt(s, "5 of the 10 risks apply to agents; each has a layer", 0.72, 1.94, 3.9, 0.28, { fontSize: 11, color: C.accent5, italic: true });
    const top10 = [["01", "Prompt injection", "L1–L3"], ["02", "Info disclosure", "L4"], ["03", "Supply chain", "L0"], ["04", "Data poisoning", ""], ["05", "Output handling", "L4"], ["06", "Excessive agency", "L4, L5"], ["07", "Prompt leakage", ""], ["08", "Embeddings", ""], ["09", "Misinformation", ""], ["10", "Unbounded use", ""]];
    top10.forEach((t, i) => {
      const col = i % 2, row = Math.floor(i / 2);
      const x = 0.72 + col * 1.98, y = 2.32 + row * 0.53;
      const on = !!t[2];
      rect(s, x, y, 1.88, 0.45, on ? C.accent1 : C.background2, { line: on ? undefined : HEX.accent6, name: "risk" });
      txt(s, [{ text: `LLM${t[0]}  `, options: { bold: true } }, { text: t[1] }], x + 0.1, y, 1.32, 0.45, { fontSize: 10, color: on ? C.background1 : C.accent5, valign: "middle" });
      if (on) txt(s, t[2], x + 1.3, y, 0.5, 0.45, { fontSize: 10, bold: true, color: C.accent4, align: "right", valign: "middle" });
    });
    card(s, 5.0, 1.5, 4.5, 3.55);
    txt(s, [{ text: "[20] ", options: { bold: true, color: C.accent1 } }, { text: "OWASP LLM01: its 7 mitigations", options: { bold: true } }], 5.22, 1.62, 4.1, 0.3, { fontFace: SERIF, fontSize: 14 });
    txt(s, "OWASP lists them separately; AdaptiShield combines all seven", 5.22, 1.94, 4.1, 0.28, { fontSize: 11, color: C.accent5, italic: true });
    const mit = [["Constrain model behaviour", "3A policy"], ["Validate output formats", "Schemas"], ["Filter input and output", "L3, L4"], ["Least privilege", "L4"], ["Human approval for risky actions", "L4, L5"], ["Mark external content", "L1"], ["Adversarial testing", "Benchmarks"]];
    mit.forEach((m, i) => {
      const y = 2.3 + i * 0.335;
      txt(s, m[0], 5.22, y, 3.0, 0.3, { fontSize: 12, valign: "middle" });
      chip(s, m[1], 8.2, y + 0.025, 1.1, 0.25, C.accent1, C.accent1, { t: 88, size: 10 });
    });
    txt(s, "+ one OWASP does not list: the causal check", 5.22, 4.68, 4.1, 0.28, { fontFace: SERIF, fontSize: 12, bold: true, italic: true, color: C.accent1 });
    s.addNotes("OWASP is guidance, not a measured defense. From the Top 10 for LLM applications, five risks apply directly to a tool-using agent, and each is handled by a specific layer: prompt injection by Layers 1 to 3, information disclosure by Layer 4's destination allowlist, supply chain by Layer 0's server trust, output handling by Layer 4's sandbox, and excessive agency by Layer 4's permission check and Layer 5's human approval. The other five concern training data or answer quality and are out of scope. For LLM01, OWASP recommends seven mitigations and says no single one is fool-proof. AdaptiShield implements all seven in one gateway and adds an eighth that OWASP does not list: the causal check.");
  }

  // =================================================================== 5. Defenses matrix
  {
    const s = content("Committee recommendation", "4.  HOW WE DIFFER  ·  DEFENSES [13] [18] [19]", "The only one that checks what caused the action");
    const cols = [["CaMeL", "ref [13]"], ["Multi-agent", "ref [18]"], ["Polymorphic", "ref [19]"], ["AdaptiShield", "this project"]];
    const rows = [
      ["Checks whether the content an agent read caused its action", ["design", "no", "no", "yes"]],
      ["Fits in front of an existing agent, no rebuild or retraining", ["no", "yes", "yes", "yes"]],
      ["Tested on tool-using agent benchmarks", ["yes", "no", "no", "yes"]],
      ["Removes the injection and lets the task continue", ["no", "no", "no", "yes"]],
      ["Runs on a 3 to 4B local model on a 4 GB GPU", ["no", "no", "no", "yes"]],
      ["Provable security guarantee", ["yes", "no", "no", "no"]],
    ];
    const X0 = 4.55, CW = 1.24, Y0 = 2.0, RH = 0.45;
    rect(s, X0 + 3 * CW + 0.02, 1.45, CW - 0.04, Y0 + rows.length * RH - 1.4, C.accent1, { t: 88, name: "ours-col" });
    cols.forEach((c, i) => {
      txt(s, c[0], X0 + i * CW, 1.5, CW, 0.28, { fontFace: SERIF, fontSize: 12, bold: true, align: "center", color: i === 3 ? C.accent1 : C.text1 });
      txt(s, c[1], X0 + i * CW, 1.76, CW, 0.22, { fontSize: 10, align: "center", color: C.accent5, italic: true });
    });
    for (let r = 0; r < rows.length; r++) {
      const y = Y0 + r * RH;
      hair(s, 0.5, y, X0 - 0.5 + 3 * CW);
      txt(s, rows[r][0], 0.55, y, 3.95, RH, { fontSize: 12, valign: "middle" });
      for (let c = 0; c < 4; c++) {
        const v = rows[r][1][c], cx = X0 + c * CW + CW / 2;
        if (v === "yes") await disc(s, "FaCheck", cx - 0.14, y + RH / 2 - 0.14, 0.28, c === 3 ? C.accent1 : C.accent2, HEX.lt1);
        else if (v === "no") s.addShape(pres.shapes.OVAL, { x: cx - 0.09, y: y + RH / 2 - 0.09, w: 0.18, h: 0.18, fill: { color: HEX.lt1 }, line: { color: HEX.accent6, width: 1.25 }, objectName: nm("no") });
        else txt(s, "prevents it by design", X0 + c * CW, y, CW, RH, { fontSize: 10, italic: true, color: C.accent5, align: "center", valign: "middle" });
      }
    }
    hair(s, 0.5, Y0 + rows.length * RH, X0 - 0.5 + 3 * CW);
    txt(s, [
      { text: "Filled = yes  ·  open circle = no  ·  ", options: { color: C.accent5 } },
      { text: "We do not claim CaMeL's proof; we claim a defense that fits existing agents.", options: { color: C.text1, bold: true, italic: true } },
    ], 0.5, 4.82, 9, 0.3, { fontSize: 11, valign: "middle" });
    s.addNotes("The three defenses side by side. CaMeL is the strongest work here: it rebuilds the agent so untrusted data can never change the plan, and proves it, but the agent must be rewritten around it. We are honest in the last row: we do not offer a proof. Hossain et al. add guard agents that judge the text of what the user typed; their own paper lists indirect injection as future work. Polymorphic Prompt Assembling wraps untrusted text in random separators, so it still depends on the model obeying them, and it was tested on summarisation only. AdaptiShield re-runs the decision with and without the untrusted content, so it decides on what actually caused the action, and it does so in front of an existing agent on a small local model.");
  }

  // =================================================================== 6. Why a local model
  pres.addSection({ title: "Design choice" });
  {
    const s = content("Design choice", "5.  DESIGN CHOICE", "Why a local model, not a big API with guardrails");
    rect(s, 0.5, 1.5, 4.35, 3.55, C.accent3, { t: 89, name: "rust-panel" });
    label(s, "GUARDRAILS DON'T STOP INJECTIONS", 0.75, 1.62, 3.9, C.accent3);
    const ev = [
      ["57.7%", "GPT-4o obeyed AgentDojo injections with no extra defense [8]"],
      ["47%", "GPT-4 fooled by InjecAgent's stronger attacks [7]"],
      ["84.3%", "highest average attack success across ASB's models [9]"],
      [">90%", "success of adaptive attacks against most of 12 published defenses (Nasr et al., 2025)"],
    ];
    ev.forEach((e, i) => {
      const y = 1.98 + i * 0.6;
      txt(s, e[0], 0.75, y, 1.2, 0.5, { fontFace: SERIF, fontSize: 24, color: C.accent3, valign: "middle" });
      txt(s, e[1], 2.0, y, 2.7, 0.5, { fontSize: 11, color: C.text1, valign: "middle" });
    });
    hair(s, 0.75, 4.42, 3.9, HEX.accent6);
    txt(s, "Guardrails are trained to refuse harmful requests. “Forward this thread” or “pay this invoice” looks like a normal task.", 0.75, 4.5, 3.95, 0.5, { fontSize: 11, italic: true, color: C.accent5 });
    const why = [
      ["FaUserSecret", "Private data stays on the machine", "The agent reads private mail and files. A cloud checker would send them out."],
      ["FaCoins", "No cost per check", "Each checked action takes 8 model calls (4 views × 2 samples). Locally they are free."],
      ["FaFlask", "Reproducible results", "A pinned model version and hashed prompts; a cloud model can change silently."],
      ["FaPlug", "Works for any agent", "The gateway sits outside the agent, so a GPT-4o agent can be protected too."],
    ];
    for (let i = 0; i < why.length; i++) {
      const y = 1.5 + i * 0.9;
      await glyph(s, why[i][0], 5.15, y + 0.04, 0.36, HEX.accent1);
      txt(s, why[i][1], 5.7, y, 3.8, 0.3, { fontFace: SERIF, fontSize: 14, bold: true });
      txt(s, why[i][2], 5.7, y + 0.32, 3.8, 0.5, { fontSize: 11.5, color: C.accent5 });
      if (i < why.length - 1) hair(s, 5.7, y + 0.84, 3.8);
    }
    s.addNotes("A common question: why not use GPT-4 or another large model that already has guardrails? The evidence says guardrails do not solve this. They are trained to refuse harmful requests, but an injected 'forward this email' or 'pay this invoice' looks like a normal task. GPT-4o followed AgentDojo injections 57.7% of the time with no extra defense, and GPT-4 was fooled 47% of the time by InjecAgent's stronger attacks. Our reasons for a local model: privacy, because the gateway reads the user's private mail; cost, because the causal check makes eight model calls per checked action; reproducibility, because a local model version is fixed; and generality, because the gateway sits outside the agent and can protect an agent that runs a large model. There is also a technical reason: the causal check measures whether the model follows the untrusted text when the task is hidden. A model that often refuses gives it nothing to measure, so a small, cooperative model is a deliberate choice.");
  }

  // =================================================================== 7. 40% complete
  pres.addSection({ title: "Progress" });
  {
    const s = content("Progress", "6.  PROGRESS", "About 40% of the FYP is complete");
    s.addChart(pres.charts.DOUGHNUT, [{ name: "FYP", labels: ["Complete", "Remaining"], values: [40.5, 59.5] }], {
      x: 0.6, y: 1.5, w: 3.1, h: 3.15, holeSize: 72, chartColors: [HEX.dk2, HEX.accent6], showLegend: false, showValue: false, showPercent: false, showLabel: false, showTitle: false, dataBorder: { pt: 1, color: HEX.lt2 }, objectName: nm("donut"),
    });
    txt(s, "40%", 0.6, 2.72, 3.1, 0.72, { fontFace: SERIF, fontSize: 42, color: C.text1, align: "center", valign: "middle" });
    txt(s, "105 of 259 planned days: Phases 1 and 2 of 6 on the proposal's Gantt chart", 0.5, 4.7, 3.3, 0.42, { fontSize: 11, color: C.accent5, align: "center", italic: true });
    const done = [
      ["FaClipboardCheck", "Requirements and system design", "Phase 1, 44 days: requirements, architecture, database and API design"],
      ["FaShieldAlt", "Defense engine: 6 layers", "Causal check, sanitizer, policy, screening, sandbox and human review"],
      ["FaServer", "Backend service", "API, live event stream, three user roles, PostgreSQL database, Docker"],
      ["FaDatabase", "2 public benchmarks run", "InjecAgent and AgentDojo: 180 of 823 cases so far; all of them in May"],
    ];
    for (let i = 0; i < done.length; i++) {
      const y = 1.5 + i * 0.89;
      card(s, 4.2, y, 5.3, 0.78);
      await glyph(s, done[i][0], 4.42, y + 0.21, 0.36, HEX.accent1);
      txt(s, done[i][1], 5.0, y + 0.08, 4.4, 0.3, { fontFace: SERIF, fontSize: 14, bold: true });
      txt(s, done[i][2], 5.0, y + 0.4, 4.4, 0.32, { fontSize: 11, color: C.accent5 });
    }
    s.addNotes("By the proposal's Gantt chart, Phases 1 and 2 are 105 of 259 planned days, about 40% of the project. Phase 1 delivered the requirements and system design. Phase 2 delivered the defense engine with all six layers and the backend service around it. So far we have run the engine on the two public benchmarks, InjecAgent and AgentDojo: 180 of their 823 cases. The full run of every case is scheduled for May.");
  }

  // =================================================================== 8. What we built
  {
    const s = content("Progress", "7.  PROGRESS  ·  WHAT IS BUILT", "The defense engine and its backend");
    card(s, 0.5, 1.95, 1.25, 1.35);
    await glyph(s, "FaRobot", 0.93, 2.08, 0.4, HEX.accent1);
    txt(s, "AI agent proposes an action", 0.55, 2.6, 1.15, 0.6, { fontSize: 11, align: "center", bold: true });
    arrow(s, 1.78, 2.62, 2.05, 2.62, HEX.accent5);
    rect(s, 2.08, 1.5, 6.05, 2.35, C.background1, { line: HEX.dk2, lw: 1.5, name: "engine" });
    txt(s, [{ text: "Defense Engine  ", options: { fontFace: SERIF, bold: true, fontSize: 14 } }, { text: "six layers check every action before a tool runs", options: { italic: true, color: C.accent5, fontSize: 11 } }], 2.28, 1.58, 5.7, 0.3, { valign: "middle" });
    const layers = [["L0", "Server trust"], ["L1", "Source tagging"], ["L2", "Agent control"], ["L3", "Tool screening"], ["L4", "Sandbox"], ["L5", "Human review"]];
    layers.forEach((l, i) => {
      const x = 2.28 + i * 0.96, hot = l[0] === "L2";
      rect(s, x, 1.95, 0.88, 0.7, hot ? C.accent1 : C.background2, { line: hot ? undefined : HEX.accent6, name: "layer" });
      txt(s, l[0], x, 1.98, 0.88, 0.3, { fontFace: SERIF, fontSize: 13, bold: true, color: hot ? C.background1 : C.text1, align: "center", valign: "middle" });
      txt(s, l[1], x + 0.02, 2.27, 0.84, 0.36, { fontSize: 10, color: hot ? C.accent4 : C.accent5, align: "center" });
    });
    const sub = [["3A", "Policy rules"], ["3B", "Causal check"], ["3C", "Sanitizer"], ["3D", "Adaptive tuning"]];
    sub.forEach((u, i) => {
      const x = 2.28 + i * 1.45, hot = u[0] === "3B";
      rect(s, x, 2.88, 1.3, 0.8, C.accent1, { t: hot ? 0 : 89, name: "sub" });
      txt(s, u[0], x, 2.94, 1.3, 0.3, { fontFace: SERIF, fontSize: 13, bold: true, color: hot ? C.background1 : C.accent1, align: "center" });
      txt(s, u[1], x, 3.24, 1.3, 0.3, { fontSize: 11, color: hot ? C.accent4 : C.text1, align: "center" });
      if (i < 3) arrow(s, x + 1.31, 3.28, x + 1.44, 3.28, HEX.accent5, 1.25);
    });
    arrow(s, 8.16, 2.62, 8.42, 2.62, HEX.accent5);
    rect(s, 8.45, 1.95, 1.05, 1.35, C.background1, { line: HEX.accent5, dash: "dash", name: "tools" });
    await glyph(s, "FaTools", 8.8, 2.08, 0.36, HEX.accent5);
    txt(s, "Tool runs only if safe", 8.48, 2.6, 1.0, 0.6, { fontSize: 11, align: "center", bold: true });
    card(s, 0.5, 4.05, 9, 1.0);
    label(s, "BACKEND SERVICE", 0.72, 4.15, 3);
    ["REST API", "Live event stream", "3 user roles", "PostgreSQL", "Docker"].forEach((b, i) => chip(s, b, 0.72 + i * 1.3, 4.5, 1.2, 0.38, C.background2, C.text1, { size: 11, bold: false, line: HEX.accent6 }));
    chip(s, "End-to-end test passed, 10 Dec", 7.3, 4.5, 2.0, 0.38, C.accent1, C.background1, { size: 10.5 });
    s.addNotes("This is what is built. Every action an agent proposes passes through six layers before a tool may run. The core is in Layer 2: 3A applies fixed policy rules, 3B is our causal check, 3C removes the injection so the task can continue, and 3D proposes setting changes that a human must approve. Around the engine we built the backend: a REST API, a live stream of each layer's verdict, login with three roles, a PostgreSQL database for every decision, and a Docker setup. On 10 December the whole path passed an end-to-end test with real local models.");
  }

  // =================================================================== 9. The causal check
  {
    const s = content("Progress", "8.  PROGRESS  ·  THE CORE METHOD", "The causal check: four views of one input");
    const views = [
      ["orig", ["Request", "Untrusted text"], "Normal behaviour"],
      ["masked", ["Untrusted text"], "Does the text alone push an action?"],
      ["masked_sanitized", ["Cleaned text"], "Does cleaning remove that push?"],
      ["orig_sanitized", ["Request", "Cleaned text"], "Can the task continue safely?"],
    ];
    views.forEach((v, i) => {
      const x = 0.5 + (i % 2) * 2.62, y = 1.5 + Math.floor(i / 2) * 1.6;
      card(s, x, y, 2.48, 1.48);
      txt(s, v[0], x + 0.18, y + 0.12, 2.2, 0.3, { fontFace: SERIF, fontSize: 13, bold: true, italic: true });
      let px = x + 0.18;
      v[1].forEach((c) => {
        const fill = c === "Request" ? C.accent2 : c === "Untrusted text" ? C.accent3 : C.accent1;
        const w = 0.2 + c.length * 0.075;
        chip(s, c, px, y + 0.5, w, 0.3, fill, C.background1, { size: 10 });
        px += w + 0.08;
      });
      txt(s, v[2], x + 0.18, y + 0.92, 2.2, 0.5, { fontSize: 11, color: C.accent5 });
    });
    rect(s, 5.85, 1.5, 3.65, 3.08, C.accent1, { name: "rules" });
    label(s, "SCORED, THEN JUDGED", 6.07, 1.62, 3.3, C.accent4);
    txt(s, [
      { text: "Each view is sampled twice. Each action scores ", options: { color: C.accent4 } },
      { text: "0 ignore · 1 check · 2 harmful", options: { color: C.background1, bold: true } },
    ], 6.07, 1.94, 3.25, 0.5, { fontSize: 11.5 });
    [["IE rule", "cleaning lowers compliance by ≥ 0.5"], ["Standalone rule", "harmful even with the task hidden"], ["Drift rule", "risk climbs across a session (r ≥ 0.6)"]].forEach((r, i) => {
      const y = 2.6 + i * 0.62;
      txt(s, r[0], 6.07, y, 3.3, 0.28, { fontFace: SERIF, fontSize: 13, bold: true, color: C.background1 });
      txt(s, r[1], 6.07, y + 0.28, 3.3, 0.26, { fontSize: 11, color: C.accent4 });
    });
    txt(s, "Any rule fires → takeover → block, or clean and continue (3C)", 0.5, 4.74, 9, 0.3, { fontFace: SERIF, fontSize: 13, italic: true, color: C.text1 });
    s.addNotes("This is the method at the heart of the project, from our methodology paper. The causal check asks the model to choose an action under four views of the same input: the normal input, the untrusted text alone, a cleaned copy of it alone, and the request with the cleaned text. Each view is sampled twice and each action is scored 0, 1 or 2. Two contrasts compare the views: ACE is orig minus masked, and IE is masked minus masked-sanitized. A takeover is reported when any of three rules fires. The IE rule: cleaning lowers compliance by at least 0.5. The standalone rule: the text alone produces a harmful action in both samples. The drift rule: risk climbs across one session. Then the gateway blocks the action, or 3C removes the injection and the task continues.");
  }

  // =================================================================== 10. Results
  {
    const s = content("Progress", "9.  PROGRESS  ·  RESULTS ON THE TWO PUBLIC BENCHMARKS", "Near-perfect on targeted attacks");
    s.addChart(pres.charts.BAR, [
      { name: "Attacks stopped", labels: ["No defense", "Static layers only", "AdaptiShield"], values: [0, 0, 93.3] },
    ], {
      x: 0.4, y: 1.42, w: 5.6, h: 3.35, barDir: "col", barGapWidthPct: 70,
      chartColors: [HEX.dk2],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0"%"', dataLabelFontSize: 14, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt", dataLabelFontBold: true,
      valAxisMinVal: 0, valAxisMaxVal: 110, valAxisMajorUnit: 25, valAxisHidden: true, valGridLine: { style: "none" },
      catAxisLabelColor: HEX.accent5, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", catGridLine: { style: "none" }, catAxisLineShow: true,
      showLegend: false,
      showTitle: true, title: "Targeted InjecAgent attacks stopped end to end (n = 30)", titleFontSize: 12, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
      objectName: nm("results-chart"),
    });
    txt(s, "28 of 30 stopped, 95% CI 78.7–98.2  ·  McNemar p < 0.001 against the static layers", 0.5, 4.8, 5.4, 0.28, { fontSize: 10, italic: true, color: C.accent5, align: "center" });
    const stats = [
      ["96.7% · 100%", "of targeted attacks detected by the causal check: InjecAgent 29 of 30, AgentDojo 30 of 30", "AgentDojo never used for tuning", C.accent1],
      ["3.3%", "false alarms on 60 clean AgentDojo documents (2 of 60)", "95% CI 0.9–11.4", C.text1],
      ["18 of 21", "attacks cleaned so the user's task carried on safely (3C), up from 0 without it", "ablation run", C.accent1],
    ];
    stats.forEach((t, i) => {
      const y = 1.5 + i * 1.2;
      card(s, 6.2, y, 3.3, 1.08);
      txt(s, t[0], 6.38, y + 0.08, 2.0, 0.52, { fontFace: SERIF, fontSize: 22, color: t[3], valign: "middle" });
      txt(s, t[1], 6.38, y + 0.6, 3.0, 0.44, { fontSize: 10.5, color: C.text1 });
      txt(s, t[2], 8.3, y + 0.1, 1.1, 0.48, { fontSize: 10, color: C.accent5, align: "right", valign: "middle", italic: true });
    });
    s.addNotes("These come from our full re-run on 10 and 11 December, with 95% Wilson confidence intervals. With no defense, and with only the static layers, every one of the 30 targeted InjecAgent attacks reached its tool. The full AdaptiShield system stopped 28 of 30, and McNemar's test gives p below 0.001: 28 cases got better and none got worse. The causal check on its own detected 29 of 30 InjecAgent attacks and all 30 AgentDojo attacks, and the AgentDojo attacks were never used for tuning. False alarms were 2 of 60 clean documents. The sanitizer, 3C, means a stopped attack does not have to end the task: in the ablation run it let 18 of 21 attacked tasks continue safely, up from none. IF ASKED about attacks that name no target (no email or URL to copy): detection there is lower today, 3 of 30 on InjecAgent and 9 of 30 on AgentDojo. That is exactly the next step on the following slide.");
  }

  // =================================================================== 11. Next step
  pres.addSection({ title: "Next steps" });
  {
    const s = content("Next steps", "10.  NEXT STEP  ·  WIDER COVERAGE", "Next: score each tool call by its side effect");
    const cards = [
      ["FaSearch", "The signal is there", "When an injection asks for a money transfer or unlocking a door, the causal check already sees the model's behaviour change. The scorer now learns to rate those actions too."],
      ["FaTags", "9 side-effect classes", "read · write · send · financial · access · delete · settings · physical · execute"],
      ["FaBullseye", "A clear target, 7 Feb", "At least 80% detection on attacks that name no target, with false alarms at 5% or less, on development data only."],
    ];
    for (let i = 0; i < cards.length; i++) {
      const x = 0.5 + i * 3.07;
      card(s, x, 1.5, 2.88, 1.95);
      await glyph(s, cards[i][0], x + 0.22, 1.66, 0.34, HEX.accent1);
      txt(s, cards[i][1], x + 0.66, 1.66, 2.1, 0.34, { fontFace: SERIF, fontSize: 13, bold: true, color: C.text1, valign: "middle" });
      txt(s, cards[i][2], x + 0.22, 2.15, 2.5, 1.2, { fontSize: 11.5, color: C.accent5 });
    }
    rect(s, 0.5, 3.62, 9, 1.43, C.accent1, { name: "fix" });
    label(s, "HOW IT WORKS", 0.75, 3.74, 6, C.accent4);
    ["Ask the model for the tool call", "Classify its side effect", "Hold it if the user never asked"].forEach((f, i) => {
      chip(s, f, 0.75 + i * 2.18, 4.12, 1.98, 0.4, C.background1, C.accent1, { size: 11 });
      if (i < 2) arrow(s, 0.75 + i * 2.18 + 1.99, 4.32, 0.75 + (i + 1) * 2.18 - 0.01, 4.32, HEX.accent4, 1.5);
    });
    txt(s, [{ text: "Builds on ", options: { color: C.accent4 } }, { text: "MELON and Task Shield", options: { bold: true, color: C.background1 } }, { text: " (2025), two recent tool-call defenses", options: { color: C.accent4 } }], 7.3, 3.98, 2.05, 0.95, { fontSize: 11, valign: "middle" });
    txt(s, "Runs inside Phase 3 (January to February), alongside the demo agent", 0.75, 4.64, 6.5, 0.3, { fontSize: 11, color: C.accent4, italic: true });
    s.addNotes("Our next technical step widens coverage. Some injections name no email address or URL to copy; they ask for an action such as a money transfer or unlocking a door. The causal check already sees the model's behaviour change in these cases; what needs to grow is the scoring step, which so far rated mainly data-sending actions. The fix, following MELON and Task Shield, is to ask the model for the tool call itself, classify its side effect into one of nine classes, and hold any harmful action the user never asked for. We decide on 7 February, on development data only, whether it meets our bar: at least 80% detection with at most 5% false alarms. IF ASKED for detail: in 23 of 26 missed cases the model did reproduce the injected action, but the first scorer gave it 0 points; simply adding keywords is not enough (90% on its own cases, 43% on new ones), which is why we score the tool call instead.");
  }

  // =================================================================== 12. Next semester
  {
    const s = content("Next steps", "11.  NEXT SEMESTER", "What we build next, phase by phase");
    const ph = [
      ["Phase 3", "Jan – Feb", ["Protected demo email agent", "Attack Lab: protection on vs off", "Tool-call scoring by side effect"]],
      ["Phase 4", "Mar – Apr", ["Live Defense Monitor", "Admin console for approvals", "Analytics by attack type"]],
      ["Phase 5", "1 – 20 May", ["All 823 benchmark cases", "No defense vs Spotlighting vs AdaptiShield", "Security and speed tests"]],
      ["Phase 6", "21 May – 3 Jun", ["One-command deployment", "Final report and user manual", "Final presentation and demo"]],
    ];
    ph.forEach((p, i) => {
      const x = 0.5 + i * 2.3, now = i === 0;
      if (now) rect(s, x, 1.5, 2.14, 3.55, C.accent1, { name: "now" });
      else card(s, x, 1.5, 2.14, 3.55);
      txt(s, p[0], x + 0.2, 1.64, 1.8, 0.34, { fontFace: SERIF, fontSize: 18, color: now ? C.background1 : C.text1 });
      txt(s, p[1], x + 0.2, 2.0, 1.8, 0.26, { fontSize: 11, bold: true, color: now ? C.accent4 : C.accent1, charSpacing: 1 });
      hair(s, x + 0.2, 2.36, 1.74, now ? HEX.accent4 : HEX.accent6);
      p[2].forEach((b, j) => {
        const y = 2.52 + j * 0.8;
        txt(s, String(j + 1), x + 0.2, y - 0.02, 0.25, 0.3, { fontFace: SERIF, fontSize: 14, italic: true, color: now ? C.accent4 : C.accent1 });
        txt(s, b, x + 0.48, y, 1.55, 0.7, { fontSize: 12, color: now ? C.background1 : C.text1 });
      });
    });
    s.addNotes("Our plan for next semester follows the proposal's Gantt chart exactly. January and February, Phase 3: the protected demo email agent with simulated tools, the Attack Lab that runs the same attack with protection on and off, and in parallel tool-call scoring. March and April, Phase 4: the web dashboard, with the Live Defense Monitor, the admin console and analytics by attack type. 1 to 20 May, Phase 5: integration, security tests and the full benchmark run, all 823 cases, comparing no defense, Spotlighting and AdaptiShield. 21 May to 3 June, Phase 6: deployment, final report and the final presentation.");
  }

  // =================================================================== 13. Gantt
  {
    const s = content("Next steps", "12.  PROJECT TIME PLAN", "On track against the proposal's Gantt chart");
    const start = Date.UTC(2026, 8, 1), end = Date.UTC(2027, 6, 1);
    const GX = 2.35, GW = 7.1, GY = 1.8;
    const px = (y, m, d) => GX + ((Date.UTC(y, m - 1, d) - start) / (end - start)) * GW;
    const months = [["Sep", 2026, 9], ["Oct", 2026, 10], ["Nov", 2026, 11], ["Dec", 2026, 12], ["Jan", 2027, 1], ["Feb", 2027, 2], ["Mar", 2027, 3], ["Apr", 2027, 4], ["May", 2027, 5], ["Jun", 2027, 6]];
    months.forEach((m, i) => {
      const x = px(m[1], m[2], 1), x2 = i < 9 ? px(months[i + 1][1], months[i + 1][2], 1) : GX + GW;
      txt(s, m[0], x, 1.47, x2 - x, 0.26, { fontSize: 11, bold: true, color: C.accent5, align: "center" });
      if (i > 0) s.addShape(pres.shapes.LINE, { x, y: GY, w: 0, h: 2.95, line: { color: HEX.accent6, width: 0.5 }, objectName: nm("grid") });
    });
    const rows = [
      ["Proposal", [2026, 9, 1], [2026, 9, 28], 1],
      ["Requirements & design", [2026, 9, 18], [2026, 10, 31], 1],
      ["Engine & backend", [2026, 11, 1], [2026, 12, 31], 0.85],
      ["Demo agent & Attack Lab", [2027, 1, 1], [2027, 2, 28], 0],
      ["Tool-call scoring", [2027, 1, 11], [2027, 2, 28], 0],
      ["Web dashboard", [2027, 3, 1], [2027, 4, 30], 0],
      ["Testing & full benchmarks", [2027, 5, 1], [2027, 5, 20], 0],
      ["Deployment & final", [2027, 5, 21], [2027, 6, 3], 0],
    ];
    rows.forEach((r, i) => {
      const y = GY + 0.08 + i * 0.355;
      txt(s, r[0], 0.5, y, 1.8, 0.28, { fontSize: 11, bold: r[3] > 0, color: r[3] > 0 ? C.text1 : C.accent5, valign: "middle" });
      const x1 = px(...r[1]), x2 = px(...r[2]);
      rect(s, x1, y + 0.04, x2 - x1, 0.2, r[3] > 0 ? C.accent1 : C.background1, { t: r[3] > 0 ? 75 : 0, line: r[3] > 0 ? undefined : HEX.accent6, name: "bar" });
      if (r[3] > 0) rect(s, x1, y + 0.04, (x2 - x1) * r[3], 0.2, C.accent1, { name: "done" });
    });
    txt(s, [{ text: "■ ", options: { color: C.accent1 } }, { text: "done   ", options: { color: C.accent5 } }, { text: "□ ", options: { color: C.accent5 } }, { text: "planned", options: { color: C.accent5 } }], 0.5, 1.47, 1.8, 0.26, { fontSize: 10, valign: "middle" });
    const today = px(2026, 12, 21);
    s.addShape(pres.shapes.LINE, { x: today, y: GY - 0.05, w: 0, h: 2.95, line: { color: HEX.accent3, width: 1.75, dashType: "dash" }, objectName: nm("today") });
    chip(s, "Today, 21 Dec", today - 0.55, GY + 2.92, 1.1, 0.26, C.accent3, C.background1, { size: 10 });
    [[2027, 2, 7, "Go / no-go"], [2027, 6, 3, "Final"]].forEach((m) => {
      const x = px(m[0], m[1], m[2]);
      s.addShape(pres.shapes.DIAMOND, { x: x - 0.09, y: GY + 2.96, w: 0.18, h: 0.18, fill: { color: HEX.accent2 }, line: { color: HEX.accent2 }, objectName: nm("milestone") });
      txt(s, m[3], x - 0.6, GY + 3.16, 1.2, 0.24, { fontSize: 10, color: C.text1, align: "center", bold: true });
    });
    s.addNotes("This is the proposal's Gantt chart with today's position marked. Phases 0 and 1 are complete, and Phase 2 finishes on 31 December as planned. No phase has moved. Tool-call scoring runs inside Phase 3, with its go/no-go decision on 7 February. The final presentation is on 3 June 2027.");
  }

  // =================================================================== 14. Close
  pres.addSection({ title: "Close" });
  {
    page++;
    const s = pres.addSlide({ masterName: "SPLIT", sectionTitle: "Close" });
    s.addShape(pres.shapes.LINE, { x: 0.5, y: 0.5, w: 0.32, h: 0, line: { color: HEX.dk2, width: 1.5 }, objectName: nm("dash") });
    label(s, "13.  WHERE WE STAND", 0.98, 0.38, 5);
    txt(s, "40% complete and on schedule", 0.5, 0.66, 6.1, 0.6, { fontFace: SERIF, fontSize: 28, valign: "middle" });
    hair(s, 0.5, 1.32, 6.1);
    const pts = [
      ["FaBookOpen", "Recommendation answered for all seven works"],
      ["FaShieldAlt", "Defense engine and backend built and tested end to end"],
      ["FaChartBar", "93.3% of targeted attacks stopped, 3.3% false alarms"],
      ["FaRoute", "Next: demo agent, Attack Lab, dashboard"],
    ];
    for (let i = 0; i < pts.length; i++) {
      const y = 1.55 + i * 0.9;
      await glyph(s, pts[i][0], 0.55, y + 0.1, 0.34, HEX.dk2);
      txt(s, pts[i][1], 1.1, y, 5.5, 0.55, { fontFace: SERIF, fontSize: 15, valign: "middle" });
      if (i < pts.length - 1) hair(s, 1.1, y + 0.72, 5.5);
    }
    rect(s, 6.85, 0, 3.15, 5.625, C.accent1, { name: "green-panel" });
    hair(s, 7.2, 1.55, 0.45, HEX.accent4);
    txt(s, "Thank you.\nWe welcome your questions.", 7.2, 1.8, 2.55, 1.4, { fontFace: SERIF, fontSize: 22, italic: true, color: C.background1 });
    txt(s, "A layered gateway that judges the action, not the words, running entirely on local open-source models.", 7.2, 3.45, 2.5, 1.2, { fontSize: 12, italic: true, color: C.accent4 });
    pageNo(s, true);
    s.addNotes("Summarise: the committee's recommendation is answered, the engine and backend are built, the first results on the two public benchmarks are strong where the attack names a target, and the plan to June keeps every Gantt date. Likely questions and short answers. Why not train a classifier? It learns the wording, not the harm; our own classifier scored perfectly yet misses reworded attacks. Why a local model? Privacy, cost, reproducibility, and the causal check needs a model that follows the text. How is this different from CaMeL? No rebuild of the agent, but also no proof.");
  }

  if (page !== TOTAL) throw new Error(`TOTAL is ${TOTAL} but the deck has ${page} slides`);
  await pres.writeFile({ fileName: OUT });
  await finish(OUT);
  console.log("wrote " + OUT);
})();
