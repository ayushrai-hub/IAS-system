#!/usr/bin/env node
/**
 * IAS Hindi Samiksha DOCX — same layout/styling as generateHindiAuditReport.js
 * Uses payload.selected_failures (supervisor-ticked judgment failure rows).
 */

const {
  Document,
  Packer,
  Paragraph,
  TextRun,
  Table,
  TableRow,
  TableCell,
  AlignmentType,
  BorderStyle,
  UnderlineType,
  WidthType,
  LineRuleType,
} = require("docx");
const fs = require("fs");
const path = require("path");

const { v } = require("./generateHindiAuditReport.js");

const FONT = "Mangal";
const SZ_BODY = 22;
const SZ_SECTION = 26;
const SZ_HEADER_MAIN = 28;
const SZ_HEADER_SUB = 26;
const SZ_NOTE = 18;

const AFTER_PT6 = 120;
const LINE_115 = 276;

const MARGIN_TOP = Math.round(2.5 * 567);
const MARGIN_BOT = Math.round(2 * 567);
const MARGIN_LEFT = Math.round(3 * 567);
const MARGIN_RIGHT = Math.round(2 * 567);

const MONTHS_HI = [
  "जनवरी",
  "फरवरी",
  "मार्च",
  "अप्रैल",
  "मई",
  "जून",
  "जुलाई",
  "अगस्त",
  "सितंबर",
  "अक्टूबर",
  "नवंबर",
  "दिसंबर",
];

function todayHindi() {
  const d = new Date();
  return `${d.getDate()} ${MONTHS_HI[d.getMonth()]} ${d.getFullYear()}`;
}

function cellBorderNone() {
  return {
    top: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" },
    bottom: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" },
    left: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" },
    right: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" },
  };
}

function p(children, opts = {}) {
  return new Paragraph({
    alignment: opts.align ?? AlignmentType.LEFT,
    bidirectional: false,
    spacing: {
      after: opts.after ?? AFTER_PT6,
      before: opts.before ?? 0,
      line: LINE_115,
      lineRule: LineRuleType.AUTO,
    },
    children,
  });
}

function trRuns(leftText, rightRuns) {
  return new TableRow({
    children: [
      new TableCell({
        borders: cellBorderNone(),
        width: { size: 3200, type: WidthType.DXA },
        children: [
          p([new TextRun({ text: leftText, font: FONT, bold: true, size: SZ_BODY })], {
            after: AFTER_PT6,
          }),
        ],
      }),
      new TableCell({
        borders: cellBorderNone(),
        children: [p(rightRuns, { after: AFTER_PT6 })],
      }),
    ],
  });
}

function hrPara() {
  return new Paragraph({
    alignment: AlignmentType.LEFT,
    bidirectional: false,
    spacing: { before: 80, after: 160, line: LINE_115, lineRule: LineRuleType.AUTO },
    border: {
      bottom: { style: BorderStyle.SINGLE, size: 6, color: "2C3E50", space: 1 },
    },
    children: [new TextRun({ text: "", font: FONT, size: SZ_BODY })],
  });
}

function severityHi(sev) {
  const s = String(sev || "").toLowerCase();
  if (s === "critical") return "गंभीर";
  if (s === "major") return "उच्च";
  if (s === "minor") return "मध्यम";
  return v(sev);
}

function bulletSamiksha(titleLine, courtRef, errorText, fixText) {
  const bullet = "• ";
  const paras = [
    p(
      [
        new TextRun({ text: bullet, font: FONT, size: SZ_BODY }),
        new TextRun({ text: titleLine, font: FONT, bold: true, size: SZ_BODY }),
      ],
      { after: 60 }
    ),
  ];
  if (courtRef && String(courtRef).trim()) {
    paras.push(
      p(
        [
          new TextRun({ text: "संदर्भ (पैरा/अंश): ", font: FONT, bold: true, size: SZ_BODY }),
          new TextRun({ text: String(courtRef).trim(), font: FONT, size: SZ_BODY }),
        ],
        { after: 60, before: 0 }
      )
    );
  }
  paras.push(
    p(
      [
        new TextRun({ text: "न्यायालय का निष्कर्ष: ", font: FONT, bold: true, size: SZ_BODY }),
        new TextRun({ text: errorText, font: FONT, size: SZ_BODY }),
      ],
      { after: 60, before: 0 }
    ),
    p(
      [
        new TextRun({ text: "आवश्यक सुधार (एसओपी): ", font: FONT, bold: true, size: SZ_BODY }),
        new TextRun({
          text: fixText || "संबंधित कार्यविधि के अनुसार अभिलेख व कार्रवाई सुनिश्चित करें।",
          font: FONT,
          size: SZ_BODY,
        }),
      ],
      { after: AFTER_PT6 + 40, before: 0 }
    )
  );
  return paras;
}

async function generateHindiSamikshaReport(dataIn) {
  const data = dataIn || {};
  const selected = Array.isArray(data.selected_failures) ? data.selected_failures : [];

  const fir = v(data.fir);
  const station = v(data.station);
  const district = v(data.district);
  const caseCourt = v(data.case_id_court);
  const cnrVal = data.cnr != null && String(data.cnr).trim() ? v(data.cnr) : "";
  const courtName = data.court_name != null && String(data.court_name).trim() ? v(data.court_name) : "";
  const judgeName = data.judge_name != null && String(data.judge_name).trim() ? v(data.judge_name) : "";
  const accusedName =
    data.accused_name != null && String(data.accused_name).trim() ? v(data.accused_name) : "";
  const jdate = v(data.judgment_date);
  const verdict = v(data.verdict);
  const riskBand = v(data.risk_band);
  const conf = Number(data.confidence_score);
  const confTxt = Number.isNaN(conf) ? "अज्ञात" : `${conf}%`;
  const reportDate = data.date ? v(data.date) : todayHindi();

  const subjectText = `विषय: न्यायालय निर्णय संदर्भ ${caseCourt} — अनुसंधान / साक्ष्य / अभियोजन में न्यायालय द्वारा चिह्नित कमियों के सुधार हेतु।`;

  const opening =
    selected.length === 0
      ? `उपरोक्त संदर्भ में अवगत कराया जाता है कि इंटेलिजेंट ऑडिट सिस्टम (IAS) द्वारा न्यायालय के निर्णय पाठ का विश्लेषण किया गया है। इस डॉक्यूमेंट में कोई कमी पंक्ति चयनित नहीं है (मेटाडेटा सारांश मात्र)। जोखिम बैंड ${riskBand} तथा विश्लेषण विश्वसनीयता ${confTxt} है। यह संदेश आंतरिक पर्यवेक्षण हेतु है।`
      : `उपरोक्त संदर्भ में अवगत कराया जाता है कि इंटेलिजेंट ऑडिट सिस्टम (IAS) द्वारा न्यायालय के निर्णय पाठ का विश्लेषण किया गया है। पर्यवेक्षण हेतु चयनित ${selected.length} बिंदु निम्नानुसार दर्ज हैं। जोखिम बैंड ${riskBand} तथा विश्लेषण विश्वसनीयता ${confTxt} है। यह संदेश आंतरिक पर्यवेक्षण हेतु है; सम्मानित संबोधन का प्रयोग नहीं किया गया है।`;

  const closing =
    selected.length === 0
      ? `आवश्यकतानुसार अभिलेखों की समीक्षा करें तथा पर्यवेक्षण अधिकारी को अवगत कराएँ।`
      : `उपरोक्त चयनित बिंदुओं के अनुसार अभिलेखों में तत्काल सुधार सुनिश्चित करें। विवेचना अधिकारी इस संदेश की प्राप्ति की तिथि से सात कार्य दिवसों के भीतर सुधार कर पर्यवेक्षण अधिकारी को अवगत कराएँ।`;

  const metaRows = [
    trRuns("प्रेषक:", [
      new TextRun({
        text: `इंटेलिजेंट ऑडिट सिस्टम (IAS), नोडल अधिकारी${district !== "अज्ञात" ? `, ${district}` : ""}`,
        font: FONT,
        size: SZ_BODY,
      }),
    ]),
    trRuns("दिनांक:", [new TextRun({ text: reportDate, font: FONT, size: SZ_BODY })]),
    trRuns("सेवा में:", [
      new TextRun({
        text: "विवेचना अधिकारी / थाना प्रभारी",
        font: FONT,
        size: SZ_BODY,
      }),
    ]),
    trRuns("थाना:", [new TextRun({ text: station, font: FONT, size: SZ_BODY })]),
    trRuns("जिला:", [new TextRun({ text: district, font: FONT, size: SZ_BODY })]),
    trRuns("प्र.सू.रि.क्र.:", [new TextRun({ text: fir, font: FONT, size: SZ_BODY })]),
    trRuns("न्यायालय केस / मामला:", [new TextRun({ text: caseCourt, font: FONT, size: SZ_BODY })]),
  ];

  if (cnrVal && cnrVal !== "अज्ञात") {
    metaRows.push(trRuns("CNR:", [new TextRun({ text: cnrVal, font: FONT, size: SZ_BODY })]));
  }
  if (courtName && courtName !== "अज्ञात") {
    metaRows.push(trRuns("न्यायालय:", [new TextRun({ text: courtName, font: FONT, size: SZ_BODY })]));
  }
  if (judgeName && judgeName !== "अज्ञात") {
    metaRows.push(trRuns("न्यायाधीश:", [new TextRun({ text: judgeName, font: FONT, size: SZ_BODY })]));
  }
  if (accusedName && accusedName !== "अज्ञात") {
    metaRows.push(trRuns("अभियुक्त:", [new TextRun({ text: accusedName, font: FONT, size: SZ_BODY })]));
  }
  metaRows.push(trRuns("निर्णय दिनांक:", [new TextRun({ text: jdate, font: FONT, size: SZ_BODY })]));
  metaRows.push(trRuns("निर्णय:", [new TextRun({ text: verdict, font: FONT, size: SZ_BODY })]));
  metaRows.push(trRuns("जोखिम बैंड:", [new TextRun({ text: riskBand, font: FONT, size: SZ_BODY })]));
  metaRows.push(
    trRuns("विश्लेषण विश्वसनीयता:", [new TextRun({ text: confTxt, font: FONT, size: SZ_BODY })])
  );

  const metaTable = new Table({
    columnWidths: [3200, 8000],
    rows: metaRows,
  });

  const sectionHeading = p(
    [
      new TextRun({
        text:
          selected.length === 0
            ? "क. न्यायालय द्वारा चिह्नित कमियाँ (कोई पंक्ति चयनित नहीं)"
            : "क. न्यायालय द्वारा चिह्नित कमियाँ (चयनित)",
        font: FONT,
        bold: true,
        size: SZ_SECTION,
        underline: { type: UnderlineType.SINGLE },
      }),
    ],
    { before: 160, after: 120 }
  );

  const failParas = [];
  if (selected.length === 0) {
    failParas.push(
      p(
        [
          new TextRun({
            text:
              "इस आउटपुट में कोई कमी चयनित नहीं है। विश्लेषण में या तो न्यायालय की ओर से कोई चिह्नित कमी नहीं मिली, या जाँच सूची से पंक्तियाँ चिह्नित नहीं की गईं। आवश्यक हो तो ऊपर टूलबार से पंक्तियाँ चुनकर पुनः Hindi रिपोर्ट डाउनलोड करें।",
            font: FONT,
            size: SZ_BODY,
          }),
        ],
        { after: AFTER_PT6 }
      )
    );
  }
  for (const f of selected) {
    const code = v(f.code);
    const cat = f.category != null && String(f.category).trim() ? v(f.category) : "";
    const sev = severityHi(f.severity);
    const titleHi = v(f.title_hi || f.title_en);
    const titleLine = `${titleHi} [${code}]${cat ? ` — ${cat}` : ""} — गंभीरता: ${sev}`;
    const hint = (f.court_quote_hint || "").trim();
    const pref = (f.court_paragraph_ref || "").trim();
    const courtRef = [hint, pref].filter(Boolean).join(" · ");
    const err = v(f.description_hi || f.reason_hi || "विवरण अनुपलब्ध।");
    const actor = (f.responsible_actor || "").trim();
    const errWithActor = actor ? `${err} (संबंधित: ${actor})` : err;
    const fix = (f.suggestion_hi || "").trim() || "संबंधित एसओपी / कार्यविधि का पालन सुनिश्चित करें।";
    failParas.push(...bulletSamiksha(titleLine, courtRef || "", errWithActor, fix));
  }

  const children = [
    p(
      [
        new TextRun({
          text: "मध्यप्रदेश पुलिस — इंटेलिजेंट ऑडिट सिस्टम (IAS)",
          font: FONT,
          bold: true,
          size: SZ_HEADER_MAIN,
        }),
      ],
      { align: AlignmentType.CENTER, after: 80, before: 120 }
    ),
    p(
      [
        new TextRun({
          text: "न्यायालय निर्णय समीक्षा रिपोर्ट एवं सुधार अधिसूचना",
          font: FONT,
          bold: true,
          size: SZ_HEADER_SUB,
        }),
      ],
      { align: AlignmentType.CENTER, after: 120 }
    ),
    hrPara(),
    metaTable,
    p([], { after: 120 }),
    p(
      [
        new TextRun({
          text: subjectText,
          font: FONT,
          bold: true,
          size: SZ_BODY,
        }),
      ],
      { after: 160 }
    ),
    p([new TextRun({ text: opening, font: FONT, size: SZ_BODY })], { after: AFTER_PT6 }),
    sectionHeading,
    ...failParas,
    p([new TextRun({ text: closing, font: FONT, size: SZ_BODY })], {
      before: 200,
      after: 200,
    }),
    p([new TextRun({ text: "धन्यवाद,", font: FONT, size: SZ_BODY })], { after: 60 }),
    p([new TextRun({ text: "भवदीय,", font: FONT, size: SZ_BODY })], { after: 120 }),
    p(
      [
        new TextRun({
          text: "(सिस्टम जनरेटेड समीक्षा रिपोर्ट)",
          font: FONT,
          size: SZ_BODY,
        }),
      ],
      { after: 60 }
    ),
    p(
      [
        new TextRun({
          text: "इंटेलिजेंट ऑडिट सिस्टम — मध्यप्रदेश पुलिस",
          font: FONT,
          size: SZ_BODY,
        }),
      ],
      { after: 60 }
    ),
    p([new TextRun({ text: `दिनांक: ${reportDate}`, font: FONT, size: SZ_BODY })], {
      after: 160,
    }),
    p(
      [
        new TextRun({
          text:
            "नोट: यह अधिसूचना स्वचालित प्रणाली द्वारा न्यायालय निर्णय पाठ से उत्पन्न की गई है। मूल निर्णय प्रति एवं वरिष्ठ अधिकारी का निर्णय प्राधान्य रहेगा।",
          font: FONT,
          size: SZ_NOTE,
          italics: true,
        }),
      ],
      { after: 120 }
    ),
  ];

  const doc = new Document({
    styles: {
      default: {
        document: {
          run: { font: FONT, size: SZ_BODY },
          paragraph: {
            spacing: { line: LINE_115, lineRule: LineRuleType.AUTO, after: AFTER_PT6 },
          },
        },
      },
    },
    sections: [
      {
        properties: {
          page: {
            size: { width: 11906, height: 16838 },
            margin: {
              top: MARGIN_TOP,
              right: MARGIN_RIGHT,
              bottom: MARGIN_BOT,
              left: MARGIN_LEFT,
            },
          },
        },
        children,
      },
    ],
  });

  const buffer = await Packer.toBuffer(doc);
  const outputPath =
    data.outputPath ||
    path.join(__dirname, `IAS_Samiksha_Report_${Date.now()}.docx`);
  const resolvedOut = path.resolve(outputPath);
  fs.mkdirSync(path.dirname(resolvedOut), { recursive: true });
  fs.writeFileSync(resolvedOut, buffer);
  console.error(`DOCX generated: ${resolvedOut}`);
  return resolvedOut;
}

if (require.main === module) {
  let inputData = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (c) => {
    inputData += c;
  });
  process.stdin.on("end", async () => {
    try {
      const out = await generateHindiSamikshaReport(JSON.parse(inputData || "{}"));
      console.log(`OUTPUT_PATH:${out}`);
    } catch (err) {
      console.error(`ERROR:${err.message}`);
      process.exit(1);
    }
  });
  if (process.stdin.isTTY) {
    console.error("Usage: cat payload.json | node generateHindiSamikshaReport.js");
    process.exit(0);
  }
}

module.exports = { generateHindiSamikshaReport };
