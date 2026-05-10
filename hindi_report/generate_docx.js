const {
  Document, Packer, Paragraph, TextRun, AlignmentType,
  HeadingLevel, BorderStyle, TabStopPosition, TabStopType,
  Header, Footer, PageNumber, Table, TableRow, TableCell,
  WidthType, ShadingType, convertInchesToTwip
} = require('docx');
const fs = require('fs');

// Helper: create a run with Mangal font, size 24 (half-points = 24 means 12pt; 48 = 24pt)
const hindiRun = (text, options = {}) => {
  return new TextRun({
    text: text,
    font: "Mangal",
    size: options.size || 24, // 24 half-points = 12pt; user wants size 24 (in half-points that's 48)
    bold: options.bold || false,
    italics: options.italics || false,
    underline: options.underline || false,
    color: options.color || "000000",
  });
};

const hindiParagraph = (runs, options = {}) => {
  return new Paragraph({
    alignment: options.alignment || AlignmentType.JUSTIFIED,
    spacing: {
      before: options.before || 120,
      after: options.after || 120,
      line: options.line || 360,
    },
    indent: options.indent ? { firstLine: options.indent } : undefined,
    children: Array.isArray(runs) ? runs : [runs],
  });
};

const emptyLine = () => {
  return new Paragraph({
    spacing: { before: 120, after: 120 },
    children: [hindiRun(" ")],
  });
};

const separatorLine = () => {
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 200, after: 200 },
    children: [
      hindiRun("─".repeat(80), { size: 20 }),
    ],
  });
};

async function main() {
  const doc = new Document({
    title: "IAS Audit Report",
    description: "Hindi Audit Report for Chargesheet",
    styles: {
      default: {
        document: {
          run: {
            font: "Mangal",
            size: 24,
          },
          paragraph: {
            spacing: {
              line: 360,
            },
          },
        },
      },
    },
    sections: [
      {
        properties: {},
        children: [
          // ── HEADER ──
          hindiParagraph([
            hindiRun("प्रेषक:", { bold: true, size: 28 }),
          ], { alignment: AlignmentType.LEFT, before: 200 }),

          hindiParagraph([
            hindiRun("इंटेलिजेंट ऑडिट सिस्टम (IAS) / नोडल अधिकारी", { size: 24 }),
          ], { alignment: AlignmentType.LEFT }),

          hindiParagraph([
            hindiRun("[जिला: — ]", { size: 24 }),
          ], { alignment: AlignmentType.LEFT }),

          emptyLine(),

          hindiParagraph([
            hindiRun("दिनांक: 09 मई, 2026", { size: 24 }),
          ], { alignment: AlignmentType.LEFT }),

          separatorLine(),

          // ── RECIPIENT ──
          hindiParagraph([
            hindiRun("सेवा में,", { bold: true, size: 28 }),
          ], { alignment: AlignmentType.LEFT, before: 200 }),

          hindiParagraph([
            hindiRun("विवेचना अधिकारी (IO) / थाना प्रभारी", { size: 24 }),
          ], { alignment: AlignmentType.LEFT }),

          hindiParagraph([
            hindiRun("पुलिस थाना: [अज्ञात]", { size: 24 }),
          ], { alignment: AlignmentType.LEFT }),

          hindiParagraph([
            hindiRun("जिला: [अज्ञात]", { size: 24 }),
          ], { alignment: AlignmentType.LEFT }),

          separatorLine(),

          // ── SUBJECT ──
          hindiParagraph([
            hindiRun("विषय: ", { bold: true, size: 28 }),
            hindiRun("एफआईआर संख्या [अज्ञात] के संबंध में — केस डायरी/चालान में पाई गई ", { size: 24 }),
          ], { alignment: AlignmentType.LEFT, before: 200 }),

          hindiParagraph([
            hindiRun("गंभीर त्रुटियों (SOP उल्लंघन) के सुधार एवं अद्यतनीकरण हेतु।", { size: 24 }),
          ], { alignment: AlignmentType.LEFT }),

          separatorLine(),

          // ── SALUTATION ──
          hindiParagraph([
            hindiRun("महोदय,", { bold: true, size: 28 }),
          ], { alignment: AlignmentType.LEFT, before: 200 }),

          // ── INTRO ──
          hindiParagraph([
            hindiRun("इंटेलिजेंट ऑडिट सिस्टम (IAS) के माध्यम से प्रस्तुत चालान का स्वचालित एवं तकनीकी ऑडिट संपन्न किया गया। ऑडिट परिणामों के अनुसार, वर्तमान अनुपालन स्कोर शून्य (0.0/100) पाया गया है तथा केस फाइल में अत्यंत गंभीर (RED Risk) त्रुटियां एवं SOP उल्लंघन पाए गए हैं, जिनसे न्यायालय में अभियुक्त के बरी (Acquittal) होने का उच्च जोखिम उत्पन्न हो गया है।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          hindiParagraph([
            hindiRun("कुल 8 (आठ) प्रमुख त्रुटियां/अनियमितताएं चिन्हित की गई हैं, जिनमें से 4 (चार) गंभीर श्रेणी की (Critical/Red Risk) तथा 4 (चार) मुख्य श्रेणी की (Major/Yellow) हैं। इन त्रुटियों के सुधार हेतु विवेचना अधिकारी को निम्नलिखित बिंदुओं पर तत्काल आवश्यक कार्रवाई करनी होगी:", { size: 24 }),
          ], { indent: 480, before: 120 }),

          emptyLine(),

          // ── SECTION HEADER: CRITICAL ──
          hindiParagraph([
            hindiRun("भाग (क): गंभीर त्रुटियां (Critical / RED Risk)", { bold: true, size: 26, color: "CC0000" }),
          ], { alignment: AlignmentType.CENTER, before: 300, after: 200 }),

          // 1. Time limit
          hindiParagraph([
            hindiRun("1. गिरफ्तारी एवं चालान समय-सीमा — ", { bold: true, size: 24 }),
            hindiRun("आरोपी की गिरफ्तारी और चालान दाखिल करने की तिथि के मध्य का अंतराल 60/90 दिनों से कम रखा जाना अनिवार्य है। ऑडिट के दौरान इस संबंध में कोई सूचना/प्रमाण उपलब्ध नहीं हो सका। अतः निर्देशित किया जाता है कि अभियोग पत्र की समय-सीमा का स्पष्ट रूप से अनुपालन सुनिश्चित करते हुए गिरफ्तारी तिथि, चालान दाखिल तिथि एवं उनके मध्य के दिनों की गणना केस डायरी में स्पष्ट रूप से अंकित करें।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          // 2. Separate evidence analysis
          hindiParagraph([
            hindiRun("2. प्रत्येक आरोपी के विरुद्ध पृथक साक्ष्य विश्लेषण — ", { bold: true, size: 24 }),
            hindiRun("प्रत्येक आरोपी के विरुद्ध उपलब्ध साक्ष्यों का पृथक एवं विस्तृत विश्लेषण अनिवार्य रूप से चालान में संलग्न किया जाना आवश्यक है। ऑडिट में इस बिंदु पर कोई जानकारी प्राप्त नहीं हुई। निर्देशित किया जाता है कि प्रत्येक आरोपी के विरुद्ध पृथक साक्ष्य विश्लेषण अनुभाग तैयार कर चालान में स्पष्ट रूप से जोड़ें।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          // 3. Exhibit list
          hindiParagraph([
            hindiRun("3. प्रदर्श सूची का पूर्ण एवं क्रमबद्ध संलग्नीकरण — ", { bold: true, size: 24 }),
            hindiRun("प्रदर्श सूची P.I.01 से P.I.N तक पूर्ण, क्रमबद्ध एवं सत्यापित रूप में संलग्न की जानी अनिवार्य है। ऑडिट में इस संबंध में कोई जानकारी प्राप्त नहीं हुई। निर्देशित किया जाता है कि संपूर्ण प्रदर्श सूची को क्रमबद्ध रूप में तैयार कर चालान में संलग्न करें।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          // 4. Witness-Exhibit link
          hindiParagraph([
            hindiRun("4. साक्षी-प्रदर्श लिंक — ", { bold: true, size: 24 }),
            hindiRun("चालान में प्रत्येक प्रदर्श का संबंधित साक्षी से स्पष्ट लिंक अनिवार्य रूप से प्रदर्शित किया जाना चाहिए। ऑडिट में इस बिंदु पर कोई जानकारी प्राप्त नहीं हुई। निर्देशित किया जाता है कि प्रत्येक प्रदर्श के सामने उससे संबंधित साक्षी का नाम एवं साक्षी क्रमांक स्पष्ट रूप से अंकित करें तथा चालान में इस लिंक को सुस्पष्ट रूप में प्रदर्शित करें।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          // ── SECTION HEADER: MAJOR ──
          hindiParagraph([
            hindiRun("भाग (ख): मुख्य त्रुटियां (Major / YELLOW Risk)", { bold: true, size: 26, color: "CC8800" }),
          ], { alignment: AlignmentType.CENTER, before: 400, after: 200 }),

          // 5. Supervisory officer
          hindiParagraph([
            hindiRun("5. पर्यवेक्षण अधिकारी का नाम एवं पद — ", { bold: true, size: 24 }),
            hindiRun("चालान में पर्यवेक्षण अधिकारी (Supervisory Officer) का नाम, पद एवं पदनाम स्पष्ट रूप से अंकित नहीं पाया गया। निर्देशित किया जाता है कि चालान के शीर्ष भाग में पर्यवेक्षण अधिकारी का नाम, पद एवं पूर्ण पदनाम अनिवार्य रूप से अंकित करें।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          // 6. FIR to Magistrate
          hindiParagraph([
            hindiRun("6. FIR का न्यायालय को प्रेषण एवं रसीद — ", { bold: true, size: 24 }),
            hindiRun("एफआईआर को 24 घंटे के भीतर मजिस्ट्रेट को प्रेषित करने की तिथि एवं न्यायालय से प्राप्त रसीद संख्या चालान में उपलब्ध नहीं पाई गई। निर्देशित किया जाता है कि FIR प्रेषण तिथि एवं न्यायालय रसीद संख्या चालान में स्पष्ट रूप से अंकित एवं संलग्न करें।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          // 7. Seized property
          hindiParagraph([
            hindiRun("7. जप्त संपत्ति का निराकरण विवरण — ", { bold: true, size: 24 }),
            hindiRun("चालान में जप्त संपत्ति के निराकरण का पूर्ण विवरण, मालखाना रजिस्टर की प्रति सहित, संलग्न नहीं पाया गया। निर्देशित किया जाता है कि जप्त संपत्ति का निराकरण विवरण (जप्तीकरण, अभिरक्षा, निराकरण) मालखाना रजिस्टर की छायाप्रति सहित चालान में अनिवार्य रूप से संलग्न करें।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          // 8. Case diary remarks
          hindiParagraph([
            hindiRun("8. केस डायरी पर पर्यवेक्षण अधिकारी का अभिमत — ", { bold: true, size: 24 }),
            hindiRun("चालान/केस डायरी पर पर्यवेक्षण अधिकारी का अभिमत (Remarks) दर्ज नहीं पाया गया। निर्देशित किया जाता है कि केस डायरी के अंत में पर्यवेक्षण अधिकारी की टिप्पणी, अभिमत एवं आवश्यक दिशा-निर्देश स्पष्ट रूप से अंकित करवाएं।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          emptyLine(),

          // ── CONCLUSION ──
          hindiParagraph([
            hindiRun("निष्कर्ष एवं चेतावनी", { bold: true, size: 28 }),
          ], { alignment: AlignmentType.CENTER, before: 400, after: 200 }),

          hindiParagraph([
            hindiRun("उपरोक्त सभी त्रुटियां अत्यंत गंभीर प्रकृति की हैं तथा इनके निराकरण उपरांत ही चालान न्यायालय में प्रस्तुत किया जाना विधिसम्मत होगा। यदि इन त्रुटियों का समय रहते निराकरण नहीं किया गया तो न्यायालय में मामले के निर्बल होने तथा अभियुक्त के बरी (Acquittal) होने की प्रबल संभावना है, जिसकी पूर्ण जिम्मेदारी संबंधित विवेचना अधिकारी की होगी।", { size: 24 }),
          ], { indent: 480, before: 200 }),

          hindiParagraph([
            hindiRun("अतः कृपया उपरोक्त सभी बिंदुओं पर तत्काल आवश्यक सुधारात्मक कार्रवाई करते हुए अद्यतन चालान पुनः IAS ऑडिट हेतु प्रस्तुत करना सुनिश्चित करें।", { size: 24 }),
          ], { indent: 480, before: 120 }),

          emptyLine(),
          emptyLine(),

          // ── SIGN-OFF ──
          hindiParagraph([
            hindiRun("धन्यवाद,", { size: 24 }),
          ], { alignment: AlignmentType.RIGHT, before: 200 }),

          hindiParagraph([
            hindiRun("भवदीय,", { size: 24 }),
          ], { alignment: AlignmentType.RIGHT }),

          hindiParagraph([
            hindiRun("(सिस्टम जनरेटेड ऑडिट रिपोर्ट)", { italics: true, size: 22 }),
          ], { alignment: AlignmentType.RIGHT, before: 60 }),
        ],
      },
    ],
  });

  const buffer = await Packer.toBuffer(doc);
  fs.writeFileSync("IAS_Audit_Report_Hindi.docx", buffer);
  console.log("✅ DOCX file generated: IAS_Audit_Report_Hindi.docx");
}

main().catch(console.error);