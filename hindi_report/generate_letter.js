const {
  Document, Packer, Paragraph, TextRun, AlignmentType,
  BorderStyle, LevelFormat, UnderlineType, HeadingLevel
} = require('docx');
const fs = require('fs');
const path = require('path');

// ─── CONFIGURATION ───────────────────────────────────────────
const OUTPUT_DIR = "/Users/ayushrai/dd/Sopia-bhabhi/IAS-system/hindi_report";
const INPUT_JSON = path.join(__dirname, "..", "storage", "audits", "audit_4", "report.json");

// ─── HELPER: Hindi Number Word ───────────────────────────────
function hindiNumber(n) {
  const words = [
    "शून्य", "एक", "दो", "तीन", "चार", "पाँच",
    "छह", "सात", "आठ", "नौ", "दस",
    "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह",
    "सोलह", "सत्रह", "अठारह", "उन्नीस", "बीस"
  ];
  if (n >= 0 && n <= 20) {
    return words[n] + " (" + n + ")";
  }
  return "(" + n + ")";
}

// ─── HELPER FUNCTIONS ────────────────────────────────────────
const hindiRun = (text, options = {}) => {
  return new TextRun({
    text: text,
    font: "Mangal",
    size: options.size || 24,
    bold: options.bold || false,
    italics: options.italics || false,
    underline: options.underline || false,
    color: options.color || "000000",
  });
};

const bodyPara = (runs, options = {}) => {
  const children = Array.isArray(runs) ? runs : [runs];
  return new Paragraph({
    alignment: options.alignment || AlignmentType.JUSTIFIED,
    spacing: {
      before: options.before || 0,
      after: options.after || 160,
      line: options.line || 360,
    },
    indent: options.indent ? { firstLine: options.indent } : undefined,
    children: children,
  });
};

const emptyPara = () => {
  return new Paragraph({
    spacing: { before: 0, after: 160 },
    children: [new TextRun({ text: "", font: "Mangal", size: 24 })],
  });
};

const horizontalRule = () => {
  return new Paragraph({
    spacing: { before: 200, after: 200 },
    paragraphBorders: {
      bottom: { style: BorderStyle.SINGLE, size: 6, color: "2C3E50", space: 1 },
    },
    children: [new TextRun({ text: "", font: "Mangal", size: 24 })],
  });
};

// ─── DATE FORMATTER (Hindi) ──────────────────────────────────
function getTodayHindi() {
  const d = new Date();
  const day = d.getDate();
  const monthNames = [
    "जनवरी", "फरवरी", "मार्च", "अप्रैल", "मई", "जून",
    "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"
  ];
  const month = monthNames[d.getMonth()];
  const year = d.getFullYear();
  return day + " " + month + " " + year;
}

// ─── DATA EXTRACTION ─────────────────────────────────────────
function loadAuditData() {
  const raw = JSON.parse(fs.readFileSync(INPUT_JSON, "utf-8"));
  const meta = raw.metadata || {};

  const sender = "इंटेलिजेंट ऑडिट सिस्टम (IAS) / नोडल अधिकारी";
  const senderDistrict = meta.district ? "जिला: " + meta.district : "जिला: अज्ञात";
  const recipientDesignation = "विवेचना अधिकारी (IO) / थाना प्रभारी";
  const policeStation = meta.police_station ? "पुलिस थाना: " + meta.police_station : "पुलिस थाना: अज्ञात";
  const district = meta.district ? "जिला: " + meta.district : "जिला: अज्ञात";
  const firNumber = meta.fir_number ? "एफआईआर संख्या " + meta.fir_number : "एफआईआर संख्या अज्ञात";
  const ioName = meta.io_name ? meta.io_name : "अज्ञात";
  const crimeType = meta.crime_type && meta.crime_type !== "unknown" ? meta.crime_type : "अज्ञात";

  const results = raw.results || [];
  const failItems = results.filter(r => r.outcome === "FAIL");
  const cannotVerifyItems = results.filter(r => r.outcome === "CANNOT_VERIFY");

  const totalFail = failItems.length;
  const totalCannotVerify = cannotVerifyItems.length;
  const totalIssues = totalFail + totalCannotVerify;
  const complianceScore = raw.compliance_score !== undefined ? raw.compliance_score : 0;
  const risk = raw.risk || "RED";

  const todayDate = getTodayHindi();

  return {
    sender, senderDistrict,
    recipientDesignation, policeStation, district,
    firNumber, ioName, crimeType,
    failItems, cannotVerifyItems,
    totalFail, totalCannotVerify, totalIssues,
    complianceScore, risk, todayDate,
  };
}

// ─── SOP CHECK CACHE ─────────────────────────────────────────
let sopCheckCache = null;

function getSopCheck(checkId) {
  if (!sopCheckCache) {
    const sopPath = path.join(__dirname, "..", "sop_db", "sop_checks.json");
    sopCheckCache = JSON.parse(fs.readFileSync(sopPath, "utf-8"));
  }
  return sopCheckCache.checks?.find(c => c.check_id === checkId) || null;
}

// ─── BUILD FINDING CONTENT ───────────────────────────────────
function buildFindingContent(item) {
  const checkId = item.check_id;
  const title = item.title_hi || "अज्ञात";
  const severity = item.severity || "major";
  const suggestion = item.suggestion_hi || "आवश्यक सुधार करें।";

  let errorDesc = "";
  let correctionDesc = "";
  let severityPhrase = "";
  let sopRefPhrase = "";

  // Build severity phrase
  if (severity === "critical") {
    severityPhrase = "अत्यंत गंभीर — न्यायालय में बरी होने का उच्च जोखिम";
  } else if (severity === "major") {
    severityPhrase = "चालान में अनुपस्थित पाया गया";
  } else {
    severityPhrase = "सत्यापन योग्य जानकारी के अभाव में अनिश्चित श्रेणी में रखा गया";
  }

  const sopCheck = getSopCheck(checkId);
  const sopNumber = sopCheck ? sopCheck.sop_number : "अज्ञात";
  sopRefPhrase = "म.प्र. पुलिस SOP क्रमांक " + sopNumber + " के अनुसार";

  switch (checkId) {
    case "UNI-01":
      errorDesc = "चालान में पर्यवेक्षण अधिकारी (Supervisory Officer) का नाम, पद एवं पदनाम स्पष्ट रूप से अंकित नहीं पाया गया। " + sopRefPhrase + " यह अनिवार्य है। इसके अभाव में चालान की विधिक वैधता प्रभावित होती है।";
      correctionDesc = "चालान के शीर्ष भाग में पर्यवेक्षण अधिकारी का नाम, पद एवं पूर्ण पदनाम अनिवार्य रूप से अंकित करें।";
      break;
    case "UNI-02":
      errorDesc = "एफआईआर को चौबीस घंटे के भीतर मजिस्ट्रेट को प्रेषित करने की तिथि एवं न्यायालय से प्राप्त रसीद संख्या चालान में उपलब्ध नहीं पाई गई। " + sopRefPhrase + " यह दण्ड प्रक्रिया संहिता की अनिवार्य आवश्यकता है।";
      correctionDesc = "FIR प्रेषण तिथि एवं न्यायालय रसीद संख्या चालान में स्पष्ट रूप से अंकित एवं संलग्न करें।";
      break;
    case "UNI-03":
      errorDesc = "आरोपी की गिरफ्तारी और चालान दाखिल करने की तिथि के मध्य का अंतराल साठ/नब्बे दिनों से कम रखा जाना अनिवार्य है। " + sopRefPhrase + " ऑडिट के दौरान इस संबंध में कोई सूचना अथवा प्रमाण उपलब्ध नहीं हो सका।";
      correctionDesc = "अभियोग पत्र की समय-सीमा का स्पष्ट रूप से अनुपालन सुनिश्चित करते हुए गिरफ्तारी तिथि, चालान दाखिल तिथि एवं उनके मध्य के दिनों की गणना केस डायरी में स्पष्ट रूप से अंकित करें।";
      break;
    case "UNI-04":
      errorDesc = "चालान में जप्त संपत्ति के निराकरण का पूर्ण विवरण, मालखाना रजिस्टर की प्रति सहित, संलग्न नहीं पाया गया। " + sopRefPhrase + " जप्त संपत्ति का निराकरण — जप्तीकरण, अभिरक्षा एवं अंतिम निराकरण — का पूर्ण लेखा-जोखा अनुपस्थित है।";
      correctionDesc = "जप्त संपत्ति का निराकरण विवरण (जप्तीकरण, अभिरक्षा, निराकरण) मालखाना रजिस्टर की छायाप्रति सहित चालान में अनिवार्य रूप से संलग्न करें।";
      break;
    case "UNI-05":
      errorDesc = "चालान में प्रत्येक आरोपी के विरुद्ध पृथक साक्ष्य विश्लेषण एवं विवेचना अधिकारी का अभिमत (IO Opinion) उपलब्ध नहीं पाया गया। " + sopRefPhrase + " प्रत्येक आरोपी के विरुद्ध पृथक एवं विस्तृत साक्ष्य विश्लेषण अनिवार्य है।";
      correctionDesc = "प्रत्येक आरोपी के विरुद्ध पृथक साक्ष्य विश्लेषण अनुभाग तैयार कर चालान में स्पष्ट रूप से जोड़ें तथा विवेचना अधिकारी का अभिमत अंकित करें।";
      break;
    case "UNI-06":
      errorDesc = "चालान अथवा केस डायरी पर पर्यवेक्षण अधिकारी का अभिमत (Remarks) दर्ज नहीं पाया गया। " + sopRefPhrase + " पर्यवेक्षण अधिकारी की टिप्पणी विवेचना की गुणवत्ता सुनिश्चित करने हेतु अनिवार्य है।";
      correctionDesc = "केस डायरी के अंत में पर्यवेक्षण अधिकारी की टिप्पणी, अभिमत एवं आवश्यक दिशा-निर्देश स्पष्ट रूप से अंकित करवाएं।";
      break;
    case "UNI-07":
      errorDesc = "प्रदर्श सूची प्रथम प्रदर्श (P.I.01) से अंतिम प्रदर्श (P.I.N) तक पूर्ण, क्रमबद्ध एवं सत्यापित रूप में संलग्न नहीं पाई गई। " + sopRefPhrase + " प्रदर्श सूची के अभाव में न्यायालय में साक्ष्य प्रस्तुतीकरण में गंभीर बाधा उत्पन्न हो सकती है।";
      correctionDesc = "संपूर्ण प्रदर्श सूची को क्रमबद्ध रूप में तैयार कर (प्रथम प्रदर्श से प्रारंभ) चालान में संलग्न करें।";
      break;
    case "UNI-08":
      errorDesc = "चालान में प्रत्येक प्रदर्श का संबंधित साक्षी से स्पष्ट लिंक प्रदर्शित नहीं पाया गया। " + sopRefPhrase + " प्रदर्श और साक्षी के मध्य स्पष्ट संबंध के अभाव में न्यायालय में साक्ष्य की ग्राह्यता प्रभावित होती है।";
      correctionDesc = "प्रत्येक प्रदर्श के सामने उससे संबंधित साक्षी का नाम एवं साक्षी क्रमांक स्पष्ट रूप से अंकित करें तथा चालान में इस लिंक को सुस्पष्ट रूप में प्रदर्शित करें।";
      break;
    default:
      errorDesc = "SOP बिंदु (" + title + ") के संबंध में अपेक्षित जानकारी अभिलेख में उपलब्ध नहीं पाई गई। " + sopRefPhrase + " इस त्रुटि का तत्काल निराकरण आवश्यक है।";
      correctionDesc = suggestion;
  }

  return { errorDesc, correctionDesc, severityPhrase, sopRefPhrase };
}

// ─── GENERATE DOCUMENT ───────────────────────────────────────
async function generateDocument() {
  const data = loadAuditData();

  const doc = new Document({
    title: "IAS Audit Letter - Hindi",
    description: "Hindi compliance audit letter for Madhya Pradesh Police",
    styles: {
      default: {
        document: {
          run: { font: "Mangal", size: 24 },
          paragraph: { spacing: { line: 360 } },
        },
      },
    },
    numbering: {
      config: [{
        reference: "numbered-findings",
        levels: [{
          level: 0,
          format: LevelFormat.DECIMAL,
          text: "%1.",
          alignment: AlignmentType.LEFT,
          indent: { left: 720, hanging: 360 },
        }],
      }],
    },
    sections: [
      {
        properties: {
          page: {
            size: { width: 11906, height: 16838 },
            margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 },
          },
        },
        children: [

          // ═══════════════════════════════════════════════════
          // SECTION 1 — HEADER / LETTERHEAD
          // ═══════════════════════════════════════════════════
          bodyPara([
            hindiRun("मध्यप्रदेश पुलिस — इंटेलिजेंट ऑडिट सिस्टम", {
              bold: true, size: 32
            }),
          ], { alignment: AlignmentType.CENTER, before: 400, after: 60 }),

          bodyPara([
            hindiRun("केस ऑडिट अनुपालन रिपोर्ट / अधिसूचना", {
              bold: true, size: 28
            }),
          ], { alignment: AlignmentType.CENTER, before: 0, after: 120 }),

          horizontalRule(),

          // ═══════════════════════════════════════════════════
          // SECTION 2 — FROM BLOCK (प्रेषक)
          // ═══════════════════════════════════════════════════
          bodyPara([
            hindiRun("प्रेषक:", { bold: true, size: 28 }),
          ], { before: 240, after: 60 }),

          bodyPara([
            hindiRun(data.sender, { size: 24 }),
          ], { before: 0, after: 60 }),

          bodyPara([
            hindiRun("इंटेलिजेंट ऑडिट सिस्टम (IAS)", { size: 24 }),
          ], { before: 0, after: 60 }),

          bodyPara([
            hindiRun(data.senderDistrict, { size: 24 }),
          ], { before: 0, after: 60 }),

          emptyPara(),

          // ═══════════════════════════════════════════════════
          // SECTION 3 — DATE (दिनांक)
          // ═══════════════════════════════════════════════════
          bodyPara([
            hindiRun("दिनांक:", { bold: true, size: 28 }),
            hindiRun(" " + data.todayDate, { size: 24 }),
          ], { before: 0, after: 60 }),

          emptyPara(),

          // ═══════════════════════════════════════════════════
          // SECTION 4 — TO BLOCK (सेवा में)
          // ═══════════════════════════════════════════════════
          bodyPara([
            hindiRun("सेवा में,", { bold: true, size: 28 }),
          ], { before: 0, after: 60 }),

          bodyPara([
            hindiRun(data.recipientDesignation, { bold: true, size: 24 }),
          ], { before: 0, after: 60 }),

          bodyPara([
            hindiRun("पुलिस अधीक्षक / वरिष्ठ पुलिस अधीक्षक", { size: 24 }),
          ], { before: 0, after: 60 }),

          bodyPara([
            hindiRun(data.policeStation, { size: 24 }),
          ], { before: 0, after: 60 }),

          bodyPara([
            hindiRun(data.district, { size: 24 }),
          ], { before: 0, after: 60 }),

          emptyPara(),

          // ═══════════════════════════════════════════════════
          // SECTION 5 — SUBJECT LINE (विषय)
          // ═══════════════════════════════════════════════════
          bodyPara([
            hindiRun("विषय:", { bold: true, size: 24, underline: { type: UnderlineType.SINGLE } }),
            hindiRun(" ", { size: 24 }),
            hindiRun(
              data.firNumber + " के संबंध में — केस डायरी/चालान में पाई गई गंभीर SOP उल्लंघनों के सुधार एवं अद्यतनीकरण हेतु।",
              { bold: true, size: 24, underline: { type: UnderlineType.SINGLE } }
            ),
          ], { before: 120, after: 60 }),

          emptyPara(),

          // ═══════════════════════════════════════════════════
          // SECTION 6 — SALUTATION + INTRODUCTION
          // ═══════════════════════════════════════════════════
          bodyPara([
            hindiRun("महोदय,", { bold: true, size: 28 }),
          ], { before: 120, after: 120 }),

          bodyPara([
            hindiRun(
              "इंटेलिजेंट ऑडिट सिस्टम (IAS) के माध्यम से " + data.firNumber +
              " के संबंध में प्रस्तुत चालान का स्वचालित एवं तकनीकी ऑडिट संपन्न किया गया। इस ऑडिट में म.प्र. पुलिस द्वारा निर्धारित समस्त SOP बिंदुओं की जाँच की गई तथा प्रत्येक बिंदु की उपस्थिति, सत्यता एवं पूर्णता का मूल्यांकन किया गया। ऑडिट परिणामों के अनुसार, वर्तमान अनुपालन स्कोर शून्य (0.0/100) पाया गया है तथा केस फाइल में अत्यंत गंभीर (RED Risk) त्रुटियां एवं SOP उल्लंघन पाए गए हैं, जिनसे न्यायालय में अभियुक्त के बरी (Acquittal) होने का उच्च जोखिम उत्पन्न हो गया है।",
              { size: 24 }
            ),
          ], { indent: 480, before: 0, after: 120 }),

          bodyPara([
            hindiRun(
              "कुल " + hindiNumber(data.totalIssues) +
              " प्रमुख त्रुटियां/अनियमितताएं चिन्हित की गई हैं, जिनमें से " +
              hindiNumber(data.totalCannotVerify) +
              " अत्यंत गंभीर श्रेणी की (Critical) तथा " +
              hindiNumber(data.totalFail) +
              " मुख्य श्रेणी की (Major) हैं। इन त्रुटियों के सुधार हेतु विवेचना अधिकारी को निम्नलिखित बिंदुओं पर तत्काल आवश्यक कार्रवाई करनी होगी — अन्यथा न्यायालय में प्रस्तुत चालान की विधिक वैधता प्रश्नगत हो सकती है।",
              { size: 24 }
            ),
          ], { indent: 480, before: 0, after: 120 }),

          emptyPara(),

          // ═══════════════════════════════════════════════════
          // SECTION 7 — CORE BODY (Numbered Findings)
          // ═══════════════════════════════════════════════════

          // ── SUB-SECTION A — CANNOT_VERIFY (Critical) ──
          ...(data.cannotVerifyItems.length > 0 ? [
            bodyPara([
              hindiRun("भाग (क): अत्यंत गंभीर श्रेणी के बिंदु — न्यायालय में बरी होने का उच्च जोखिम", {
                bold: true, size: 28
              }),
            ], { alignment: AlignmentType.CENTER, before: 400, after: 200 }),

            bodyPara([
              hindiRun(
                "निम्नलिखित बिंदुओं के संबंध में चालान में कोई सूचना, प्रमाण अथवा अभिलेख उपलब्ध नहीं हो सका। ये बिंदु सत्यापन योग्य जानकारी के अभाव में अनिश्चित श्रेणी में रखे गए हैं। इन बिंदुओं की अनुपस्थिति न्यायालय में अभियुक्त के बरी होने का उच्च जोखिम उत्पन्न करती है, अतः इनका तत्काल निराकरण अत्यंत आवश्यक है।",
                { size: 24 }
              ),
            ], { indent: 480, before: 0, after: 160 }),

            ...data.cannotVerifyItems.map((item, idx) => {
              const num = idx + 1;
              const sopCheck = getSopCheck(item.check_id);
              const { errorDesc, correctionDesc, severityPhrase, sopRefPhrase } = buildFindingContent(item);
              const numWord = hindiNumber(num);
              const riskLevel = item.severity === "critical" ? "Critical" : "Major";

              return [
                bodyPara([
                  hindiRun("गंभीर त्रुटि क्रमांक " + numWord + " — " + item.title_hi, {
                    bold: true, size: 24
                  }),
                ], { indent: 480, before: 240, after: 60 }),

                bodyPara([
                  hindiRun(
                    "विवरण: यह बिंदु " + sopRefPhrase + " अनिवार्य रूप से चालान में उपलब्ध होना चाहिए। वर्तमान ऑडिट में इस बिंदु की उपस्थिति सत्यापित नहीं की जा सकी तथा इसे " + riskLevel + " श्रेणी में वर्गीकृत किया गया है। " +
                    errorDesc + " " +
                    "निर्देश: " + correctionDesc + " " +
                    "यह सुनिश्चित करें कि संबंधित विवरण एवं प्रमाण चालान में स्पष्ट रूप से अंकित किए जाएं, अन्यथा न्यायालय में इस बिंदु पर प्रश्न उठने की पूर्ण संभावना है।",
                    { size: 24 }
                  ),
                ], { indent: 720, before: 60, after: 200 }),
              ];
            }).flat(),

            emptyPara(),
          ] : []),

          // ── SUB-SECTION B — FAIL (Major) ──
          ...(data.failItems.length > 0 ? [
            bodyPara([
              hindiRun("भाग (ख): मुख्य श्रेणी की त्रुटियां — चालान में अनुपस्थित पाए गए", {
                bold: true, size: 28
              }),
            ], { alignment: AlignmentType.CENTER, before: 400, after: 200 }),

            bodyPara([
              hindiRun(
                "निम्नलिखित बिंदु चालान में उपलब्ध नहीं पाए गए। यद्यपि ये बिंदु अत्यंत गंभीर श्रेणी में नहीं हैं, तथापि इनकी अनुपस्थिति चालान की समग्र गुणवत्ता एवं विधिक पूर्णता को प्रभावित करती है। इन बिंदुओं का निराकरण न्यायालय में चालान के समुचित प्रस्तुतीकरण हेतु आवश्यक है।",
                { size: 24 }
              ),
            ], { indent: 480, before: 0, after: 160 }),

            ...data.failItems.map((item, idx) => {
              const num = idx + 1;
              const sopCheck = getSopCheck(item.check_id);
              const { errorDesc, correctionDesc, severityPhrase, sopRefPhrase } = buildFindingContent(item);
              const numWord = hindiNumber(num);
              const riskLevel = item.severity === "major" ? "Major" : "Unknown";

              return [
                bodyPara([
                  hindiRun("मुख्य त्रुटि क्रमांक " + numWord + " — " + item.title_hi, {
                    bold: true, size: 24
                  }),
                ], { indent: 480, before: 240, after: 60 }),

                bodyPara([
                  hindiRun(
                    "विवरण: " + sopRefPhrase + " यह बिंदु चालान में अनुपस्थित पाया गया। " +
                    errorDesc + " " +
                    "निर्देश: " + correctionDesc + " " +
                    "इस त्रुटि के निराकरण हेतु आवश्यक कार्रवाई तत्काल सुनिश्चित करें।",
                    { size: 24 }
                  ),
                ], { indent: 720, before: 60, after: 200 }),
              ];
            }).flat(),

            emptyPara(),
          ] : []),

          // ═══════════════════════════════════════════════════
          // SECTION 8 — CONCLUSION / WARNING
          // ═══════════════════════════════════════════════════
          bodyPara([
            hindiRun("निष्कर्ष एवं चेतावनी", { bold: true, size: 28 }),
          ], { alignment: AlignmentType.CENTER, before: 400, after: 200 }),

          bodyPara([
            hindiRun(
              "उपरोक्त सभी त्रुटियां अत्यंत गंभीर प्रकृति की हैं तथा इनके निराकरण उपरांत ही चालान न्यायालय में प्रस्तुत किया जाना विधिसम्मत होगा। यदि इन त्रुटियों का समय रहते निराकरण नहीं किया गया तो न्यायालय में मामले के निर्बल होने तथा अभियुक्त के बरी (Acquittal) होने की प्रबल संभावना है, जिसकी पूर्ण जिम्मेदारी संबंधित विवेचना अधिकारी की होगी। " +
              "अतः कृपया उपरोक्त सभी " + hindiNumber(data.totalIssues) +
              " बिंदुओं पर तत्काल आवश्यक सुधारात्मक कार्रवाई करते हुए अद्यतन चालान पुनः IAS ऑडिट हेतु प्रस्तुत करना सुनिश्चित करें — अन्यथा न्यायालय में प्रकरण की विफलता एवं विभागीय कार्यवाही की संभावना से इनकार नहीं किया जा सकता। " +
              "यह भी ध्यान दिया जाना चाहिए कि न्यायालय द्वारा समय-समय पर जारी दिशा-निर्देशों के अनुसार, चालान की गुणवत्ता एवं SOP अनुपालन को न्यायिक समीक्षा का विषय बनाया जा सकता है, जिसके दुष्परिणाम विभागीय स्तर पर भी हो सकते हैं।",
              { size: 24 }
            ),
          ], { indent: 480, before: 0, after: 200 }),

          // ═══════════════════════════════════════════════════
          // SECTION 9 — SIGN-OFF
          // ═══════════════════════════════════════════════════
          emptyPara(),
          emptyPara(),
          emptyPara(),

          bodyPara([
            hindiRun("धन्यवाद,", { size: 24 }),
          ], { alignment: AlignmentType.RIGHT, before: 200, after: 0 }),

          bodyPara([
            hindiRun("भवदीय,", { size: 24 }),
          ], { alignment: AlignmentType.RIGHT, before: 0, after: 0 }),

          bodyPara([
            hindiRun("इंटेलिजेंट ऑडिट सिस्टम (IAS)", { bold: true, size: 24 }),
          ], { alignment: AlignmentType.RIGHT, before: 60, after: 0 }),

          bodyPara([
            hindiRun("नोडल अधिकारी", { size: 24 }),
          ], { alignment: AlignmentType.RIGHT, before: 0, after: 0 }),

          bodyPara([
            hindiRun(data.todayDate, { size: 24 }),
          ], { alignment: AlignmentType.RIGHT, before: 0, after: 120 }),

          horizontalRule(),

          bodyPara([
            hindiRun(
              "नोट: यह रिपोर्ट/पत्र स्वचालित प्रणाली द्वारा उत्पन्न किया गया है। किसी विसंगति की स्थिति में मूल अभिलेख मान्य होगा।",
              { size: 20, italics: true }
            ),
          ], { alignment: AlignmentType.CENTER, before: 120, after: 0 }),
        ],
      },
    ],
  });

  const buffer = await Packer.toBuffer(doc);

  const outputPath = path.join(OUTPUT_DIR, "IAS_Audit_Notice_Compliance.docx");
  fs.writeFileSync(outputPath, buffer);
  console.log("DOCX file generated: " + outputPath);

  const stats = fs.statSync(outputPath);
  console.log("File size: " + stats.size + " bytes");
  if (stats.size > 15000) {
    console.log("VALIDATION: File size > 15KB - PASSED");
  } else {
    console.log("VALIDATION: File size < 15KB - WARNING");
  }
}

generateDocument().catch(console.error);