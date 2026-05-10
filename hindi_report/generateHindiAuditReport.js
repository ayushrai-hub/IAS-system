#!/usr/bin/env node
/**
 * IAS Hindi audit DOCX — uses ONLY payload.selected_checks (supervisor-ticked rows).
 * Splits क (FAIL) vs ख (CANNOT_VERIFY | INSUFFICIENT_DATA). PASS rows are omitted from body.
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

const FONT = "Mangal";
/** docx sizes are half-points */
const SZ_BODY = 22; // 11pt
const SZ_SECTION = 26; // 13pt
const SZ_HEADER_MAIN = 28; // 14pt
const SZ_HEADER_SUB = 26; // 13pt
const SZ_NOTE = 18; // 9pt

const AFTER_PT6 = 120; // 6pt in twentieths of point... docx after is in twentieths of pt; 6pt = 6*20 = 120
/** ~1.15 line spacing (multiple of single line) */
const LINE_115 = 276;

const MARGIN_TOP = Math.round(2.5 * 567); // 2.5 cm twips
const MARGIN_BOT = Math.round(2 * 567); // 2 cm
const MARGIN_LEFT = Math.round(3 * 567); // 3 cm
const MARGIN_RIGHT = Math.round(2 * 567); // 2 cm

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

function v(x) {
  if (x === null || x === undefined) return "अज्ञात";
  const s = String(x).trim();
  if (!s || s === "—" || s === "-" || s.toLowerCase() === "unknown") {
    return "अज्ञात";
  }
  return s;
}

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

function sopLabel(c) {
  const n = c.sop_number != null ? String(c.sop_number).trim() : "";
  return n ? `SOP-${n}` : "SOP-अज्ञात";
}

function bulletBlock(titleLine, errorLabel, errorText, fixText) {
  const bullet = "• ";
  return [
    p(
      [
        new TextRun({ text: bullet, font: FONT, size: SZ_BODY }),
        new TextRun({
          text: titleLine,
          font: FONT,
          bold: true,
          size: SZ_BODY,
        }),
      ],
      { after: 60 }
    ),
    p(
      [
        new TextRun({
          text: `${errorLabel} `,
          font: FONT,
          bold: true,
          size: SZ_BODY,
        }),
        new TextRun({ text: errorText, font: FONT, size: SZ_BODY }),
      ],
      { after: 60, before: 0 }
    ),
    p(
      [
        new TextRun({
          text: "आवश्यक सुधार: ",
          font: FONT,
          bold: true,
          size: SZ_BODY,
        }),
        new TextRun({
          text: fixText || "आवश्यक सुधार करें।",
          font: FONT,
          size: SZ_BODY,
        }),
      ],
      { after: AFTER_PT6 + 40, before: 0 }
    ),
  ];
}

async function generateHindiAuditReport(auditData) {
  const data = auditData || {};
  const selected = Array.isArray(data.selected_checks) ? data.selected_checks : [];

  if (selected.length === 0) {
    throw new Error("selected_checks required and must be non-empty");
  }

  const fir = v(data.fir);
  const station = v(data.station);
  const district = v(data.district);
  const score = Number(data.score);
  const confidence = Number(data.confidence);
  const reportDate = data.date ? v(data.date) : todayHindi();

  const failItems = selected.filter((c) => c.outcome === "FAIL");
  const uncertainItems = selected.filter(
    (c) => c.outcome === "CANNOT_VERIFY" || c.outcome === "INSUFFICIENT_DATA"
  );

  const scoreTxt = Number.isNaN(score) ? "अज्ञात" : String(score);
  const confTxt = Number.isNaN(confidence) ? "अज्ञात" : `${confidence}%`;

  const subjectText =
    `विषय: प्र.सू.रि.क्र. ${fir} के संबंध में — चालान/केस डायरी में पाई गई SOP त्रुटियों के सुधार हेतु।`;

  const opening = `उपरोक्त संदर्भ में अवगत कराया जाता है कि इंटेलिजेंट ऑडिट सिस्टम (IAS) द्वारा थाना ${station}, जिला ${district} के चालान/अभिलेख का AI-सहायक ऑडिट किया गया। पर्यवेक्षण हेतु चयनित ${selected.length} बिंदुओं में से ${failItems.length} असफल (FAIL) एवं ${uncertainItems.length} अनिश्चित/अपूर्ण (अनुपलब्ध सत्यापन) श्रेणी के बिंदु निम्नानुसार दर्ज हैं। अनुपालन स्कोर ${scoreTxt}/100 तथा AI विश्वसनीयता ${confTxt} है।`;

  const closing = `उपरोक्त चयनित बिंदुओं के अनुसार अभिलेखों में तत्काल सुधार सुनिश्चित करें। विवेचना अधिकारी इस संदेश की प्राप्ति की तिथि से सात कार्य दिवसों के भीतर सुधार कर पर्यवेक्षण अधिकारी को अवगत कराएँ।`;

  const metaTable = new Table({
    columnWidths: [3200, 8000],
    rows: [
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
      trRuns("अनुपालन स्कोर:", [
        new TextRun({
          text: `${scoreTxt}/100 (AI विश्वसनीयता: ${confTxt})`,
          font: FONT,
          size: SZ_BODY,
        }),
      ]),
    ],
  });

  const sectionFailHeading = p(
    [
      new TextRun({
        text: "क. असफल बिंदु (FAIL)",
        font: FONT,
        bold: true,
        size: SZ_SECTION,
        underline: { type: UnderlineType.SINGLE },
      }),
    ],
    { before: 160, after: 120 }
  );

  const sectionUncHeading = p(
    [
      new TextRun({
        text: "ख. अनिश्चित बिंदु (असत्यापित / अपूर्ण डेटा)",
        font: FONT,
        bold: true,
        size: SZ_SECTION,
        underline: { type: UnderlineType.SINGLE },
      }),
    ],
    { before: 200, after: 120 }
  );

  const failParas = [];
  if (failItems.length === 0) {
    failParas.push(
      p(
        [
          new TextRun({
            text: "चयनित बिंदुओं में कोई FAIL श्रेणी का बिंदु नहीं है।",
            font: FONT,
            size: SZ_BODY,
          }),
        ],
        { after: AFTER_PT6 }
      )
    );
  } else {
    for (const c of failItems) {
      const title = v(c.title_hi || c.title || c.title_en);
      const sid = v(c.check_id);
      const sop = sopLabel(c);
      const err = v(c.reason_hi || c.reason || "विवरण अनुपलब्ध");
      const fix = (c.suggestion_hi || c.suggestion || "").trim() || "आवश्यक सुधार करें।";
      failParas.push(
        ...bulletBlock(`${title} [${sop}, ${sid}]`, "त्रुटि:", err, fix)
      );
    }
  }

  const uncParas = [];
  if (uncertainItems.length === 0) {
    uncParas.push(
      p(
        [
          new TextRun({
            text: "चयनित बिंदुओं में कोई अनिश्चित/अपूर्ण डेटा श्रेणी का बिंदु नहीं है।",
            font: FONT,
            size: SZ_BODY,
          }),
        ],
        { after: AFTER_PT6 }
      )
    );
  } else {
    for (const c of uncertainItems) {
      const title = v(c.title_hi || c.title || c.title_en);
      const sid = v(c.check_id);
      const sop = sopLabel(c);
      const err = v(c.reason_hi || c.reason || "सत्यापन हेतु जानकारी अनुपलब्ध");
      const fix = (c.suggestion_hi || c.suggestion || "").trim() || "संबंधित विवरण अभिलेख में सम्मिलित करें।";
      uncParas.push(
        ...bulletBlock(`${title} [${sop}, ${sid}]`, "त्रुटि:", err, fix)
      );
    }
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
          text: "केस ऑडिट अनुपालन रिपोर्ट एवं सुधार अधिसूचना",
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
    sectionFailHeading,
    ...failParas,
    sectionUncHeading,
    ...uncParas,
    p([new TextRun({ text: closing, font: FONT, size: SZ_BODY })], {
      before: 200,
      after: 200,
    }),
    p([new TextRun({ text: "धन्यवाद,", font: FONT, size: SZ_BODY })], { after: 60 }),
    p([new TextRun({ text: "भवदीय,", font: FONT, size: SZ_BODY })], { after: 120 }),
    p(
      [
        new TextRun({
          text: "(सिस्टम जनरेटेड ऑडिट रिपोर्ट)",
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
            "नोट: यह अधिसूचना स्वचालित AI प्रणाली द्वारा उत्पन्न की गई है। किसी विसंगति की स्थिति में मूल अभिलेख एवं वरिष्ठ अधिकारी का निर्णय मान्य होगा।",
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
    path.join(__dirname, `IAS_Audit_Report_${Date.now()}.docx`);
  const resolvedOut = path.resolve(outputPath);
  fs.mkdirSync(path.dirname(resolvedOut), { recursive: true });
  fs.writeFileSync(resolvedOut, buffer);
  console.error(`DOCX generated: ${resolvedOut}`);
  return resolvedOut;
}

function readInputJson() {
  const arg = process.argv[2];
  if (arg) {
    const pth = path.resolve(arg);
    if (fs.existsSync(pth) && fs.statSync(pth).isFile()) {
      return JSON.parse(fs.readFileSync(pth, "utf8"));
    }
    return JSON.parse(arg);
  }
  return null;
}

if (require.main === module) {
  const fromArg = readInputJson();
  if (fromArg) {
    generateHindiAuditReport(fromArg)
      .then((p) => console.log(`OUTPUT_PATH:${p}`))
      .catch((e) => {
        console.error(`ERROR:${e.message}`);
        process.exit(1);
      });
  } else {
    let inputData = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (c) => {
      inputData += c;
    });
    process.stdin.on("end", async () => {
      try {
        const out = await generateHindiAuditReport(JSON.parse(inputData || "{}"));
        console.log(`OUTPUT_PATH:${out}`);
      } catch (err) {
        console.error(`ERROR:${err.message}`);
        process.exit(1);
      }
    });
    if (process.stdin.isTTY) {
      console.error("Usage: cat payload.json | node generateHindiAuditReport.js");
      process.exit(0);
    }
  }
}

module.exports = { generateHindiAuditReport, v };
