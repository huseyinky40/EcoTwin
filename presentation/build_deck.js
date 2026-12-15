// EcoTwin final presentation (Turkish, 15 minutes). Usage: node presentation/build_deck.js
// Needs PPTX_SKILL (path of the pptx skill) and NODE_PATH with pptxgenjs, react, react-dom, react-icons, sharp.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const A = (f) => path.join(__dirname, "assets", f);
const OUT = path.join(__dirname, "EcoTwin_Final_Sunum.pptx");

// Speaker notes come from the speaking script (presentation/sunum-konusma-metni.md)
const NOTES = {};
{
  const md = fs.readFileSync(path.join(__dirname, "sunum-konusma-metni.md"), "utf8");
  const re = /\n## Slayt (\d+) — ([^\n]*)\n([\s\S]*?)(?=\n## |\n---|$)/g;
  let m;
  while ((m = re.exec(md))) NOTES[+m[1]] = (m[2] + "\n\n" + m[3].trim()).replace(/\*\*/g, "");
}

const HEX = {
  ink: "14213D", navy: "2F3D7A", teal: "0F8A7E", mint: "5CC8B8", amber: "E3A733", gold: "B07D12",
  red: "C8432F", violet: "6A4C9C", bg: "F3F6F9", card: "FFFFFF", grey: "5E6B7D", line: "DCE3EA",
  white: "FFFFFF", soft: "B9C6D6",
};
const THEME = {
  name: "EcoTwin", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: HEX.ink, lt1: HEX.white, dk2: HEX.navy, lt2: HEX.bg, accent1: HEX.teal, accent2: HEX.amber,
    accent3: HEX.red, accent4: HEX.navy, accent5: HEX.violet, accent6: HEX.grey, hlink: HEX.teal, folHlink: HEX.violet },
};

async function svgPng(svg, w, h) {
  const buf = await sharp(Buffer.from(svg)).resize(w, h).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}
async function icon(Comp, color) {
  return svgPng(ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: 256 })), 256, 256);
}
// Floor-plan line art: the "digital twin" motif of the deck
function plan(x0, y0, cw, ch, cols, rows, stroke, op) {
  let s = "";
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++)
    s += `<rect x="${x0 + c * cw}" y="${y0 + r * (ch + 60)}" width="${cw - 14}" height="${ch}" rx="10" fill="none" stroke="${stroke}" stroke-opacity="${op}" stroke-width="3"/>`;
  return s;
}
const BG_DARK = `<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080">
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#101B33"/><stop offset="1" stop-color="#0B3B45"/></linearGradient>
  <radialGradient id="r" cx="0.85" cy="0.2" r="0.6"><stop offset="0" stop-color="#0F8A7E" stop-opacity="0.45"/><stop offset="1" stop-color="#0F8A7E" stop-opacity="0"/></radialGradient></defs>
  <rect width="1920" height="1080" fill="url(#g)"/><rect width="1920" height="1080" fill="url(#r)"/>
  ${plan(1080, 300, 160, 190, 5, 2, "#FFFFFF", 0.09)}
</svg>`;
const BG_LIGHT = `<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080">
  <rect width="1920" height="1080" fill="#F3F6F9"/>
  <radialGradient id="r" cx="1" cy="0" r="0.5"><stop offset="0" stop-color="#0F8A7E" stop-opacity="0.10"/><stop offset="1" stop-color="#0F8A7E" stop-opacity="0"/></radialGradient>
  <rect width="1920" height="1080" fill="url(#r)"/>
  ${plan(1560, 30, 80, 60, 4, 1, "#0F8A7E", 0.16)}
</svg>`;

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
  pres.title = "EcoTwin Final Sunumu";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  const bgDark = await svgPng(BG_DARK, 1920, 1080), bgLight = await svgPng(BG_LIGHT, 1920, 1080);
  pres.defineSlideMaster({ title: "DARK", background: { data: bgDark } });
  pres.defineSlideMaster({
    title: "CONTENT", background: { data: bgLight }, margin: [0.4, 0.5, 0.4, 0.5],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.42, w: 7.6, h: 0.6, fontSize: 26, bold: true,
          color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: "EcoTwin · Akıllı bina enerji yönetimi", options: { x: 0.5, y: 5.27, w: 5, h: 0.25, fontSize: 9, color: C.accent6, margin: 0 } } },
    ],
    slideNumber: { x: 9.05, y: 5.27, w: 0.45, h: 0.25, fontSize: 9, color: HEX.grey, align: "right" },
  });

  const I = {};
  const icons = { bulb: [fa.FaLightbulb, HEX.white], win: [fa.FaWindowMaximize, HEX.white], clock: [fa.FaClock, HEX.white],
    chip: [fa.FaMicrochip, HEX.white], net: [fa.FaNetworkWired, HEX.white], brain: [fa.FaBrain, HEX.white], screen: [fa.FaDesktop, HEX.white],
    users: [fa.FaUsers, HEX.white], sun: [fa.FaCloudSun, HEX.white], ruler: [fa.FaRulerCombined, HEX.white], plug: [fa.FaPlug, HEX.white],
    check: [fa.FaCheck, HEX.white], bolt: [fa.FaBolt, HEX.white], chart: [fa.FaChartLine, HEX.white], flask: [fa.FaFlask, HEX.white],
    bug: [fa.FaBug, HEX.white], car: [fa.FaCar, HEX.white], shield: [fa.FaShieldAlt, HEX.white], flag: [fa.FaFlagCheckered, HEX.white],
    wifi: [fa.FaWifi, HEX.white], temp: [fa.FaThermometerHalf, HEX.white], eye: [fa.FaEye, HEX.white], code: [fa.FaCode, HEX.white],
    layer: [fa.FaLayerGroup, HEX.white], search: [fa.FaSearch, HEX.white], calendar: [fa.FaCalendarAlt, HEX.white], play: [fa.FaPlay, HEX.white] };
  for (const [k, [c, col]] of Object.entries(icons)) I[k] = await icon(c, col);

  const sections = {};
  const sec = (t) => { if (!sections[t]) { pres.addSection({ title: t }); sections[t] = 1; } return t; };
  let slideNo = 0;
  const notes = (s) => s.addNotes(NOTES[++slideNo] || "");
  const shadow = () => ({ type: "outer", blur: 10, offset: 2, angle: 90, color: "1B2A44", opacity: 0.14 });
  function txt(s, text, o) { s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 14, color: HEX.ink, valign: "top" }, o)); }
  function card(s, x, y, w, h, o = {}) {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: o.r || 0.1, fill: { color: o.fill || HEX.card },
      line: { color: o.fill || HEX.card, width: 0.5 }, shadow: o.flat ? undefined : shadow(), objectName: o.name || "Kart" });
  }
  function badge(s, x, y, d, color, ic) {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color }, line: { color }, objectName: "İkon zemini" });
    s.addImage({ data: ic, x: x + d * 0.27, y: y + d * 0.27, w: d * 0.46, h: d * 0.46, altText: "ikon" });
  }
  function numDot(s, x, y, d, color, n, fs) {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color }, line: { color }, objectName: "Numara" });
    txt(s, String(n), { x, y, w: d, h: d, fontSize: fs || 13, bold: true, color: HEX.white, align: "center", valign: "middle" });
  }
  function kicker(s, label, color) { txt(s, label, { x: 0.5, y: 0.2, w: 6, h: 0.24, fontSize: 10.5, bold: true, color }); }
  function ribbon(s, x, y, w, h) {
    const cw = w / 24;
    for (let i = 0; i < 24; i++) {
      const c = i < 6 || i >= 22 ? HEX.navy : i < 17 ? HEX.amber : HEX.red;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + i * cw + 0.012, y, w: cw - 0.024, h, rectRadius: 0.03, fill: { color: c }, line: { color: c }, objectName: "Tarife saati" });
    }
  }
  const bl = (items, gap) => items.map((t, i) => ({ text: t, options: { bullet: { indent: 12 }, breakLine: i < items.length - 1, paraSpaceAfter: gap || 6 } }));
  function content(title, section, kick, kc) {
    const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec(section) });
    s.addText(title, { placeholder: "title" });
    kicker(s, kick, kc);
    return s;
  }
  function divider(n, title, sub, color, section) {
    const s = pres.addSlide({ masterName: "DARK", sectionTitle: sec(section) });
    txt(s, n, { x: 0.6, y: 1.25, w: 3, h: 1.5, fontSize: 96, bold: true, color });
    txt(s, title, { x: 0.6, y: 2.75, w: 7, h: 0.75, fontSize: 36, bold: true, color: HEX.white });
    txt(s, sub, { x: 0.6, y: 3.5, w: 6.5, h: 0.8, fontSize: 16, color: HEX.soft });
    notes(s);
    return s;
  }
  const ct = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt",
    catAxisLabelColor: HEX.grey, valAxisLabelColor: HEX.grey, catAxisLabelFontSize: 10, valAxisLabelFontSize: 9, dataLabelFontSize: 10,
    dataLabelColor: HEX.ink, titleColor: HEX.ink, titleFontSize: 12, catAxisLineShow: false, valAxisLineShow: false, catGridLine: { style: "none" } };

  const S1 = "1 · Sistem ve IoT", S2 = "2 · Karar motoru ve yapay zekâ", S3 = "3 · Optimizasyon ve sonuçlar";

  // 1 ── Cover
  {
    const s = pres.addSlide({ masterName: "DARK", sectionTitle: sec(S1) });
    ribbon(s, 0.6, 0.55, 4.6, 0.14);
    txt(s, "EcoTwin", { x: 0.6, y: 0.95, w: 6, h: 1.0, fontSize: 60, bold: true, color: HEX.white });
    txt(s, "IoT ve Yapay Zekâ Tabanlı\nAkıllı Bina Enerji Yönetim Sistemi", { x: 0.6, y: 1.95, w: 5.6, h: 0.9, fontSize: 20, color: "D6EEEA" });
    txt(s, "Mühendislikte Disiplinlerarası Proje · Final Sunumu", { x: 0.6, y: 2.95, w: 6, h: 0.3, fontSize: 13, italic: true, color: HEX.soft });
    // floor plan of the digital twin, lights and AC as on the dashboard
    const on = { 0: HEX.amber, 2: HEX.mint, 3: HEX.amber, 6: HEX.mint, 8: HEX.amber, 9: HEX.mint };
    for (let i = 0; i < 10; i++) {
      const x = 6.25 + (i % 5) * 0.66, y = 1.15 + Math.floor(i / 5) * 0.95;
      const c = on[i];
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 0.56, h: 0.78, rectRadius: 0.06, fill: { color: c || "1C2B4A", transparency: c ? 15 : 0 },
        line: { color: "5D7193", width: 0.75 }, objectName: "Oda" });
    }
    txt(s, "Sanal ofis katı · 10 oda", { x: 6.25, y: 3.05, w: 3.2, h: 0.25, fontSize: 10, color: HEX.soft });
    [["Hüseyin Kaya", HEX.mint], ["Ada Şevval Sari", "B9A3E0"], ["Burak Değirmenci", "F08A78"]].forEach(([n, c], i) => {
      txt(s, n, { x: 0.6 + i * 2.25, y: 3.8, w: 2.2, h: 0.32, fontSize: 14, bold: true, color: c });
    });
    txt(s, "Danışman: Dr. Öğr. Üyesi Mert Yağcıoğlu", { x: 0.6, y: 4.45, w: 6, h: 0.28, fontSize: 12, color: "D6EEEA" });
    txt(s, "İstanbul Arel Üniversitesi · Mühendislik Fakültesi · 16 Aralık 2026", { x: 0.6, y: 4.75, w: 7, h: 0.28, fontSize: 11, color: HEX.soft });
    notes(s);
  }

  // 2 ── Problem
  {
    const s = content("Enerji boşa gidiyor, üstelik yanlış saatte", S1, "Problem", HEX.teal);
    const items = [[I.bulb, HEX.amber, "Boş odada ışık ve klima", "Kimse yokken cihazlar çalışmaya devam ediyor"],
                   [I.win, HEX.navy, "Pencere açık, klima çalışıyor", "Isıtılan hava doğrudan dışarı gidiyor"],
                   [I.clock, HEX.red, "Pahalı saatte başlayan cihazlar", "Araç şarjı, termosifon ve bulaşık 17:00'de başlıyor"]];
    items.forEach(([ic, c, h, d], i) => {
      const x = 0.5 + i * 3.05;
      card(s, x, 1.2, 2.85, 1.65);
      badge(s, x + 0.22, 1.38, 0.55, c, ic);
      txt(s, h, { x: x + 0.22, y: 2.03, w: 2.45, h: 0.32, fontSize: 14, bold: true });
      txt(s, d, { x: x + 0.22, y: 2.35, w: 2.45, h: 0.45, fontSize: 11, color: HEX.grey });
    });
    card(s, 0.5, 3.1, 9.0, 1.95, { fill: HEX.ink, name: "Tarife kartı" });
    txt(s, "Türkiye üç zamanlı tarifesi, 2026 (TL/kWh)", { x: 0.75, y: 3.25, w: 4.5, h: 0.3, fontSize: 13, bold: true, color: HEX.white });
    ribbon(s, 0.75, 3.65, 4.4, 0.32);
    [["00", 0.75], ["06", 1.85], ["17", 3.87], ["22", 4.58]].forEach(([t, x]) => txt(s, t, { x, y: 4.02, w: 0.4, h: 0.2, fontSize: 9, color: HEX.soft }));
    [["2,94", "Gece", HEX.mint], ["4,38", "Gündüz", HEX.amber], ["6,17", "Puant", "F08A78"]].forEach(([v, l, c], i) => {
      txt(s, v, { x: 5.55 + i * 1.3, y: 3.3, w: 1.25, h: 0.6, fontSize: 30, bold: true, color: c });
      txt(s, l, { x: 5.55 + i * 1.3, y: 3.9, w: 1.25, h: 0.28, fontSize: 11, color: HEX.soft });
    });
    txt(s, "Puant, geceden iki kat pahalı: ne zaman tüketildiği, ne kadar tüketildiği kadar önemli. Binalar dünyadaki nihai enerjinin ~%30'unu kullanıyor (IEA).",
      { x: 0.75, y: 4.35, w: 8.5, h: 0.55, fontSize: 11.5, italic: true, color: "D6EEEA" });
    notes(s);
  }

  // 3 ── Question, objectives, flow
  {
    const s = content("Soru ve hedefler", S1, "Projenin amacı", HEX.teal);
    card(s, 0.5, 1.2, 3.0, 3.85, { fill: HEX.teal, name: "Soru kartı" });
    txt(s, "Araştırma sorusu", { x: 0.75, y: 1.4, w: 2.5, h: 0.3, fontSize: 12, bold: true, color: "D6EEEA" });
    txt(s, "Düşük maliyetli bir IoT ve yapay zekâ sistemi, konforu bozmadan bir ofisin enerji ve elektrik maliyetini düşürüp kararlarını açıklayabilir mi?",
      { x: 0.75, y: 1.8, w: 2.55, h: 2.2, fontSize: 16, bold: true, color: HEX.white });
    txt(s, "Ara raporda koyduğumuz altı hedefin hepsi karşılandı.", { x: 0.75, y: 4.3, w: 2.55, h: 0.6, fontSize: 11, color: "D6EEEA" });
    const obj = [["Sanal IoT test ortamı", "Wokwi + simülatör, tepki < 1 sn"], ["Doluluk tespiti ≥ %95", "%97,9 / %99,1 (gerçek veri)"],
                 ["Enerji tahmini", "Hata %74,5, basit yöntem %124,3"], ["İsrafı durdurma", "Kurallar R1–R4"],
                 ["Esnek yükleri kaydırma", "Puantta %0, termin kaçmadı"], ["Açıklanabilir panel", "Her karar nedeniyle kayıtlı"]];
    obj.forEach(([h, d], i) => {
      const x = 3.75 + (i % 2) * 2.9, y = 1.2 + Math.floor(i / 2) * 1.3;
      card(s, x, y, 2.75, 1.15);
      badge(s, x + 0.18, y + 0.2, 0.42, HEX.teal, I.check);
      txt(s, "O" + (i + 1), { x: x + 2.2, y: y + 0.15, w: 0.4, h: 0.25, fontSize: 10, bold: true, color: HEX.grey, align: "right" });
      txt(s, h, { x: x + 0.72, y: y + 0.18, w: 1.85, h: 0.45, fontSize: 12.5, bold: true });
      txt(s, d, { x: x + 0.18, y: y + 0.7, w: 2.45, h: 0.4, fontSize: 10.5, color: HEX.grey });
    });
    notes(s);
  }

  // 4 ── Divider 1
  divider("01", "Sistem ve IoT altyapısı", "Mimari, Wokwi ESP32 kartı, kaynaklı sanal bina ve canlı demo", HEX.mint, S1);

  // 5 ── Architecture
  {
    const s = content("Dört katmanlı mimari", S1, "Bölüm 1 · Sistem", HEX.teal);
    const cols = [[I.chip, HEX.navy, "Cihaz", ["Wokwi ESP32 kartı", "Sanal ofis katı\n10 oda, 1 dk adım"]],
                  [I.wifi, HEX.gold, "İletişim", ["MQTT broker\n(Mosquitto)", "Genel broker\n+ köprü"]],
                  [I.brain, HEX.teal, "Beyin", ["Kayıt (SQLite)", "Kurallar R1–R5", "Yapay zekâ", "MILP tarife planı", "Karar kaydı"]],
                  [I.screen, HEX.violet, "Uygulama", ["Dijital ikiz panel\n(Streamlit)"]]];
    const xs = [0.5, 2.85, 5.2, 7.55];
    cols.forEach(([ic, c, h, items], i) => {
      card(s, xs[i], 1.2, 1.95, 3.3);
      badge(s, xs[i] + 0.2, 1.35, 0.5, c, ic);
      txt(s, h, { x: xs[i] + 0.8, y: 1.43, w: 1.1, h: 0.35, fontSize: 15, bold: true, color: c });
      const n = items.length, ih = n > 2 ? 0.4 : 0.75, gap = 0.08;
      const y0 = 2.0 + (2.35 - (n * ih + (n - 1) * gap)) / 2;
      items.forEach((t, j) => {
        s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: xs[i] + 0.15, y: y0 + j * (ih + gap), w: 1.65, h: ih, rectRadius: 0.06,
          fill: { color: HEX.bg }, line: { color: HEX.line, width: 0.5 }, objectName: "Bileşen" });
        txt(s, t, { x: xs[i] + 0.2, y: y0 + j * (ih + gap), w: 1.55, h: ih, fontSize: 10.5, align: "center", valign: "middle" });
      });
      if (i < 3) s.addShape(pres.shapes.RIGHT_ARROW, { x: xs[i] + 2.0, y: 2.7, w: 0.3, h: 0.3, fill: { color: HEX.soft }, line: { color: HEX.soft }, objectName: "Ok" });
    });
    card(s, 0.5, 4.65, 9.0, 0.5, { fill: HEX.ink, flat: true, name: "Not" });
    txt(s, [{ text: "Beyin sadece sensörleri görür, ", options: { bold: true, color: HEX.mint } },
            { text: "simülatörün gizli gerçek doluluğunu asla görmez. Simülatör ve beyin her dakika birbirini bekler (lock-step).", options: { color: HEX.white } }],
      { x: 0.7, y: 4.65, w: 8.6, h: 0.5, fontSize: 11.5, valign: "middle" });
    notes(s);
  }

  // 6 ── Wokwi
  {
    const s = content("Wokwi ESP32 kartı: binanın gerçek bir odası", S1, "Bölüm 1 · Sistem", HEX.teal);
    card(s, 0.5, 1.2, 4.6, 3.85, { fill: "1E1E1E", name: "Devre çerçevesi" });
    s.addImage({ path: A("wokwi.png"), x: 0.65, y: 1.5, w: 4.3, h: 2.55, altText: "Wokwi ESP32 devresi" });
    txt(s, "Solda sensörlü oda · sağda 18 LED'lik oda paneli", { x: 0.7, y: 4.3, w: 4.2, h: 0.5, fontSize: 11, color: "D0D0D0", italic: true });
    const rows = [[I.temp, HEX.teal, "Sensörlü oda = Manager odası", "DHT22, PIR, LDR, pencere anahtarı, ışık ve klima için 2 röle"],
                  [I.layer, HEX.amber, "9 odanın canlı paneli", "18 LED, 3 adet 74HC595 kaydırma yazmacı ile sadece 3 pin"],
                  [I.bolt, HEX.red, "Hızlı tepki", "2 sn'de bir veri; hareketten röleye < 1 sn"],
                  [I.code, HEX.navy, "Gerçek donanıma hazır", "Normal Arduino kodu, gerçek ESP32'ye yüklenebilir"]];
    rows.forEach(([ic, c, h, d], i) => {
      const y = 1.2 + i * 0.98;
      card(s, 5.35, y, 4.15, 0.86);
      badge(s, 5.5, y + 0.17, 0.52, c, ic);
      txt(s, h, { x: 6.2, y: y + 0.1, w: 3.2, h: 0.3, fontSize: 13, bold: true });
      txt(s, d, { x: 6.2, y: y + 0.4, w: 3.2, h: 0.42, fontSize: 10.5, color: HEX.grey });
    });
    notes(s);
  }

  // 7 ── Virtual building
  {
    const s = content("Sanal binada her sayının bir kaynağı var", S1, "Bölüm 1 · Sistem", HEX.teal);
    const cards = [[I.users, HEX.teal, "İnsan davranışı", "Aalborg: 522 ofis günü\nViyana: 1 yıl pencere ve ışık"],
                   [I.sun, HEX.navy, "İstanbul iklimi", "MGM 1950–2025\nPVGIS güneş verisi"],
                   [I.ruler, HEX.gold, "Fizik ve konfor", "ISO 13790, TS 825\nEN 16798-1, EN 12464-1"],
                   [I.plug, HEX.violet, "Cihaz ve fiyat", "Daikin klima, ASHRAE\nIEC 61851, EPDK, ETKB"]];
    cards.forEach(([ic, c, h, d], i) => {
      const x = 0.5 + (i % 2) * 2.3, y = 1.2 + Math.floor(i / 2) * 1.55;
      card(s, x, y, 2.15, 1.4);
      badge(s, x + 0.16, y + 0.16, 0.44, c, ic);
      txt(s, h, { x: x + 0.7, y: y + 0.2, w: 1.4, h: 0.35, fontSize: 12.5, bold: true, color: c, valign: "middle" });
      txt(s, d, { x: x + 0.16, y: y + 0.72, w: 1.9, h: 0.62, fontSize: 10.5 });
    });
    txt(s, "Kaynağı olmayanlar varsayım olarak yazıldı ve test edildi (ör. klimayı açık unutma %5 / %10 / %15).",
      { x: 0.5, y: 4.4, w: 4.45, h: 0.6, fontSize: 10.5, italic: true, color: HEX.grey });
    card(s, 5.2, 1.2, 4.3, 2.3);
    txt(s, "Tahminden ölçüme", { x: 5.4, y: 1.32, w: 3.9, h: 0.3, fontSize: 13, bold: true });
    const rows = [[{ text: "", options: {} }, { text: "İlk sürüm", options: { bold: true, color: HEX.grey } }, { text: "Gerçek veri", options: { bold: true, color: HEX.teal } }],
      ["Işığı açık bırakma", "%25", { text: "%3", options: { bold: true } }], ["Pencere açma / saat", "0,24", { text: "0,08", options: { bold: true } }],
      ["PIR'ın oturanı kaçırması", "%8,7", { text: "%1,3", options: { bold: true } }], ["Günlük program", "11 gün", { text: "522 gün", options: { bold: true } }]];
    s.addTable(rows, { x: 5.4, y: 1.7, w: 3.9, colW: [1.9, 0.95, 1.05], fontSize: 10.5, color: HEX.ink, rowH: 0.33,
      border: [{ type: "none" }, { type: "none" }, { type: "solid", pt: 0.5, color: HEX.line }, { type: "none" }], valign: "middle", fontFace: "Calibri" });
    card(s, 5.2, 3.7, 4.3, 1.35, { fill: HEX.ink, name: "Sonuç" });
    txt(s, "%12 → %2", { x: 5.45, y: 3.8, w: 2.2, h: 0.6, fontSize: 30, bold: true, color: HEX.amber });
    txt(s, "enerji tasarrufu", { x: 7.55, y: 3.92, w: 1.8, h: 0.35, fontSize: 12, color: HEX.soft });
    txt(s, "Daha küçük ama gerçekçi. Para tasarrufu büyük kaldı.", { x: 5.45, y: 4.42, w: 3.9, h: 0.5, fontSize: 11.5, color: HEX.white });
    notes(s);
  }

  // 8 ── Demo
  {
    const s = content("Canlı demo", S1, "Bölüm 1 · Sistem", HEX.teal);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 2.75, y: 0.54, w: 0.95, h: 0.36, rectRadius: 0.18, fill: { color: HEX.red }, line: { color: HEX.red }, objectName: "Canlı" });
    txt(s, "● CANLI", { x: 2.75, y: 0.54, w: 0.95, h: 0.36, fontSize: 11, bold: true, color: HEX.white, align: "center", valign: "middle" });
    card(s, 0.5, 1.15, 4.6, 3.95, { name: "Panel çerçevesi" });
    s.addImage({ path: A("dashboard.png"), x: 0.62, y: 1.25, w: 4.36, h: 3.75, sizing: { type: "contain", w: 4.36, h: 3.75 }, altText: "EcoTwin paneli" });
    const steps = [["Tarife şeridi", "24 saat, tarife renginde; noktalar EcoTwin'in kararları"],
                   ["Kat planı", "10 oda ve yapay zekânın \"90 dk içinde gelir mi\" çubuğu"],
                   ["Karar listesi", "Her kararın kuralı ve nedeni"],
                   ["Wokwi", "Hareket → Manager odası dolu → kartta LED'ler yanar"],
                   ["17:00 planı", "Esnek yükler geceye: 199 yerine 95 TL"]];
    steps.forEach(([h, d], i) => {
      const y = 1.15 + i * 0.8;
      card(s, 5.35, y, 4.15, 0.7);
      numDot(s, 5.48, y + 0.14, 0.42, HEX.teal, i + 1);
      txt(s, h, { x: 6.05, y: y + 0.07, w: 3.35, h: 0.28, fontSize: 12.5, bold: true });
      txt(s, d, { x: 6.05, y: y + 0.36, w: 3.35, h: 0.3, fontSize: 10.5, color: HEX.grey });
    });
    notes(s);
  }

  // 9 ── Divider 2
  divider("02", "Karar motoru ve yapay zekâ", "Beş kural, üç yapay zekâ modeli ve gerçek veriyle kontrol", "B9A3E0", S2);

  // 10 ── Rules
  {
    const s = content("Beyin beş kuralla karar veriyor", S2, "Bölüm 2 · Karar motoru", HEX.violet);
    const rules = [["R1", "Boş oda", "15 dk hareket yok → ışık kapanır; 40 dk → klima kapanır", HEX.navy],
                   ["R2", "Gün ışığı", "Masada ≥ 500 lux → ışık kapanır", HEX.gold],
                   ["R3", "Pencere", "Klima açıkken pencere açılır → klima kapanır, kapanınca geri açılır", HEX.red],
                   ["R4", "Geliş", "Wokwi odasında hareket → karanlıksa ışık, soğuksa klima açılır", HEX.teal],
                   ["R5", "YZ ön ısıtma", "90 dk içinde gelme olasılığı ≥ %70 → klima önceden açılır", HEX.violet]];
    rules.forEach(([k, h, d, c], i) => {
      const x = 0.5 + i * 1.83;
      card(s, x, 1.2, 1.7, 2.6);
      numDot(s, x + 0.55, 1.38, 0.6, c, k, 15);
      txt(s, h, { x: x + 0.1, y: 2.1, w: 1.5, h: 0.3, fontSize: 13.5, bold: true, color: c, align: "center" });
      txt(s, d, { x: x + 0.14, y: 2.48, w: 1.42, h: 1.25, fontSize: 10.5, align: "center", color: HEX.ink });
    });
    card(s, 0.5, 4.0, 9.0, 1.1, { fill: HEX.ink, name: "Karar örneği" });
    badge(s, 0.7, 4.22, 0.62, HEX.violet, I.eye);
    txt(s, "Kara kutu değil: her karar nedeni ve tahmini kazancıyla kaydedilir", { x: 1.5, y: 4.14, w: 7.8, h: 0.35, fontSize: 13, bold: true, color: HEX.white });
    txt(s, "R3 Window open · Office 4: AC off · \"Pencere açık, ısıtma boşa gider\"", { x: 1.5, y: 4.55, w: 7.8, h: 0.35, fontSize: 12, color: HEX.mint, fontFace: "Consolas" });
    notes(s);
  }

  // 11 ── Pre-heat model
  {
    const s = content("Yapay zekâ 1: kim, ne zaman gelecek?", S2, "Bölüm 2 · Yapay zekâ", HEX.violet);
    card(s, 0.5, 1.2, 4.3, 2.2);
    txt(s, "Bu oda önümüzdeki 90 dakikada kullanılacak mı?", { x: 0.7, y: 1.35, w: 3.95, h: 0.55, fontSize: 13.5, bold: true, color: HEX.violet });
    txt(s, bl(["LightGBM sınıflandırıcı", "Girdiler: saat, gün, oda tipi, son hareketten beri geçen süre, dün ve geçen hafta",
               "Hafta 1–2 eğitim, 3 eşik (0,7), 4 test; 10 binanın 9'u hiç görülmedi"], 4), { x: 0.7, y: 1.95, w: 3.95, h: 1.4, fontSize: 11 });
    [["0,979", "AUC"], ["%92,4", "Doğruluk"], ["0,85", "F1"]].forEach(([b, l], i) => {
      const x = 0.5 + i * 1.47;
      card(s, x, 3.6, 1.36, 1.45, { fill: HEX.violet, name: "Metrik" });
      txt(s, b, { x, y: 3.8, w: 1.36, h: 0.6, fontSize: 26, bold: true, color: HEX.white, align: "center" });
      txt(s, l, { x, y: 4.45, w: 1.36, h: 0.3, fontSize: 11, color: "E4DAF5", align: "center" });
    });
    card(s, 5.05, 1.2, 4.45, 3.85);
    txt(s, "Model neye bakıyor?", { x: 5.25, y: 1.32, w: 4, h: 0.3, fontSize: 13, bold: true });
    s.addImage({ path: A("feature_importance.png"), x: 5.2, y: 1.7, w: 4.15, h: 1.46, altText: "Özellik önemi" });
    txt(s, "En önemlisi son hareketten beri geçen süre, saat ve gün: bir insanın da baktığı şeyler.", { x: 5.25, y: 3.3, w: 4.05, h: 0.55, fontSize: 11.5 });
    txt(s, "Neden gerekli? Kurallar boş odayı kapatıyor; insan dönünce soğuk odaya geliyor. Ön ısıtma bunu önlüyor.",
      { x: 5.25, y: 4.0, w: 4.05, h: 0.9, fontSize: 11, italic: true, color: HEX.grey });
    notes(s);
  }

  // 12 ── Second opinion, forecast, real data
  {
    const s = content("Yapay zekâ 2: ikinci görüş, tahmin, gerçek veri", S2, "Bölüm 2 · Yapay zekâ", HEX.violet);
    const cols = [[I.search, "İkinci görüş", "%19,3", "hareketsiz oturanı yakaladı",
                   ["15 dk hareket yoksa: odada kıpırdamayan biri var mı?", "Nem değişimi + hareket geçmişi", "Gerçekte çok nadir (%0,18)", "Karanlıkta kalma 8,7 → 7,9 dk/hafta"]],
                  [I.chart, "Enerji tahmini", "%74,5", "hata; basit yöntem %124,3",
                   ["Her gece yarısı 24 saatlik tahmin", "Sapma %−1,8 (ASHRAE ±%10)", "Planlayıcı güç sınırı için kullanır"]],
                  [I.flask, "Gerçek veriyle kontrol", "%98–99", "doluluk tespiti, CO₂'siz",
                   ["Ara rapor: gerçek ofis verisi (UCI)", "Simülatörün nemi 8 kat hızlıydı → düzeltildi", "Ucuz CO₂ sensörü: %66 → %88"]]];
    cols.forEach(([ic, h, big, sm, items], i) => {
      const x = 0.5 + i * 3.05;
      card(s, x, 1.2, 2.9, 3.9);
      badge(s, x + 0.2, 1.37, 0.48, HEX.violet, ic);
      txt(s, h, { x: x + 0.8, y: 1.42, w: 2.0, h: 0.38, fontSize: 13.5, bold: true, color: HEX.violet, valign: "middle" });
      txt(s, big, { x: x + 0.2, y: 1.98, w: 2.5, h: 0.55, fontSize: 28, bold: true });
      txt(s, sm, { x: x + 0.2, y: 2.52, w: 2.55, h: 0.3, fontSize: 10.5, color: HEX.grey });
      s.addShape(pres.shapes.LINE, { x: x + 0.2, y: 2.92, w: 2.5, h: 0, line: { color: HEX.line, width: 0.75 }, objectName: "Ayraç" });
      txt(s, bl(items, 5), { x: x + 0.2, y: 3.02, w: 2.55, h: 2.0, fontSize: 10.5 });
    });
    notes(s);
  }

  // 13 ── Lessons
  {
    const s = content("Geliştirirken öğrendiklerimiz", S2, "Bölüm 2 · Yapay zekâ", HEX.violet);
    const cols = [[I.flask, HEX.violet, "Denendi, kullanılmadı", ["Ön ısıtma toplantı odalarında ~%40 boşa: toplantılar rastgele saatte",
                    "Toplantı odalarında kapatmak: konfor kötüleşti", "30/60/90 dk ufuk seçimi: sadece %0,4 kazanç", "Doğru çözüm: toplantı takvimi (gelecek çalışma)"]],
                  [I.bug, HEX.red, "Bulunan ve düzeltilen hatalar", ["Kural sırası: hareketsiz oturan soğukta kalıyordu", "Gün ışığı 1 dk geç hesaplanıyordu",
                    "Cuma gecesi şarjı sayılmıyordu (982 değil 909 TL)", "İşlemci kullanımı %1200 → %7, Wokwi hızlandı"]]];
    cols.forEach(([ic, c, h, items], i) => {
      const x = 0.5 + i * 4.6;
      card(s, x, 1.2, 4.4, 3.9);
      badge(s, x + 0.25, 1.4, 0.55, c, ic);
      txt(s, h, { x: x + 0.95, y: 1.45, w: 3.3, h: 0.45, fontSize: 15, bold: true, color: c, valign: "middle" });
      items.forEach((t, j) => {
        const y = 2.2 + j * 0.7;
        s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: y + 0.04, w: 0.14, h: 0.14, fill: { color: c }, line: { color: c }, objectName: "Madde" });
        txt(s, t, { x: x + 0.6, y, w: 3.6, h: 0.6, fontSize: 12 });
      });
    });
    notes(s);
  }

  // 14 ── Divider 3
  divider("03", "Optimizasyon ve sonuçlar", "Tarife planı, 10 binalık deneyler, bütün yıl ve sınırlar", "F08A78", S3);

  // 15 ── MILP
  {
    const s = content("Esnek yükler pahalı akşamdan ucuz geceye", S3, "Bölüm 3 · Optimizasyon", HEX.red);
    const loads = [[I.car, "2 şirket aracı", "3,7 kW · 4 ve 3 sa"], [I.temp, "Termosifon", "2,0 kW · 2 sa"], [I.bolt, "Bulaşık makinesi", "1,2 kW · 2 sa, kesintisiz"]];
    loads.forEach(([ic, h, d], i) => {
      const y = 1.2 + i * 0.72;
      card(s, 0.5, y, 4.45, 0.62);
      badge(s, 0.62, y + 0.1, 0.42, HEX.red, ic);
      txt(s, h, { x: 1.2, y: y + 0.08, w: 1.9, h: 0.46, fontSize: 12.5, bold: true, valign: "middle" });
      txt(s, d, { x: 3.0, y: y + 0.08, w: 1.85, h: 0.46, fontSize: 11, color: HEX.grey, valign: "middle", align: "right" });
    });
    card(s, 0.5, 3.45, 4.45, 1.65, { fill: HEX.ink, name: "Model" });
    txt(s, "MILP · her iş günü 17:00", { x: 0.7, y: 3.55, w: 4, h: 0.3, fontSize: 13, bold: true, color: "F08A78" });
    txt(s, bl(["Amaç: toplam elektrik maliyeti en az", "Her yük talep ile sabah termini arasında yeterince çalışır", "Toplam güç ≤ 20 kW · PuLP ile < 1 sn"], 3),
      { x: 0.7, y: 3.9, w: 4.1, h: 1.15, fontSize: 11, color: HEX.white });
    card(s, 5.2, 1.2, 4.3, 3.9);
    s.addImage({ path: A("flex.png"), x: 5.32, y: 1.3, w: 4.06, h: 3.42, altText: "Esnek yük planı" });
    txt(s, "Panelden bir gece: plan 95 TL, hemen başlasaydı 199 TL", { x: 5.35, y: 4.75, w: 4.0, h: 0.28, fontSize: 10, italic: true, color: HEX.grey });
    notes(s);
  }

  // 16 ── Main result
  {
    const s = content("Ana sonuç: fatura üçte bir azaldı", S3, "Bölüm 3 · Sonuçlar", HEX.red);
    card(s, 0.5, 1.2, 4.9, 3.9);
    s.addChart(pres.charts.BAR, [{ name: "TL/hafta", labels: ["Sistem yok", "Sadece kurallar", "Kurallar + YZ", "Tam EcoTwin"], values: [1512, 1459, 1500, 979] }],
      Object.assign({ x: 0.6, y: 1.3, w: 4.7, h: 3.7, barDir: "col", chartColors: [HEX.soft, HEX.navy, HEX.violet, HEX.teal],
        showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", showLegend: false, showTitle: true,
        title: "Haftalık fatura (TL), Kasım, 10 binanın ortalaması", valAxisHidden: true, barGapWidthPct: 55, valGridLine: { style: "none" } }, ct));
    const st = [["%35,3", "faturada tasarruf", HEX.teal], ["533 TL", "haftada kazanç", HEX.teal], ["−%36", "tepe güç: 11,6 → 7,4 kW", HEX.navy], ["0", "kaçırılan termin", HEX.navy]];
    st.forEach(([b, l, c], i) => {
      const x = 5.65 + (i % 2) * 1.95, y = 1.2 + Math.floor(i / 2) * 1.35;
      card(s, x, y, 1.85, 1.2);
      txt(s, b, { x: x + 0.15, y: y + 0.15, w: 1.6, h: 0.55, fontSize: 26, bold: true, color: c });
      txt(s, l, { x: x + 0.15, y: y + 0.72, w: 1.6, h: 0.4, fontSize: 10.5, color: HEX.grey });
    });
    txt(s, "10 binanın hepsinde tasarruf var. Paranın çoğu tarife planından: enerji aynı, sadece ucuz saate kayıyor.",
      { x: 5.65, y: 4.0, w: 3.8, h: 0.9, fontSize: 11.5, italic: true });
    notes(s);
  }

  // 17 ── Energy vs comfort, year
  {
    const s = content("Para kazandırıyor, konforu da iyileştiriyor", S3, "Bölüm 3 · Sonuçlar", HEX.red);
    card(s, 0.5, 1.2, 4.35, 3.0);
    s.addChart(pres.charts.BAR, [{ name: "Saat", labels: ["Sistem yok", "Sadece kurallar", "EcoTwin"], values: [1206, 1997, 1027] }],
      Object.assign({ x: 0.6, y: 1.3, w: 4.15, h: 2.8, barDir: "col", chartColors: [HEX.soft, HEX.red, HEX.teal], showValue: true,
        dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", showLegend: false, showTitle: true,
        title: "Yılda 20–26 °C dışında geçen dolu saat", valAxisHidden: true, valGridLine: { style: "none" } }, ct));
    card(s, 5.1, 1.2, 4.4, 3.0);
    s.addChart(pres.charts.BAR, [{ name: "%", labels: ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"],
      values: [32.2, 34.4, 34.4, 39.2, 44.2, 40.8, 39.3, 40.1, 41.0, 41.7, 35.3, 32.6] }],
      Object.assign({ x: 5.2, y: 1.3, w: 4.2, h: 2.8, barDir: "col", chartColors: [HEX.teal], showValue: false, showLegend: false, showTitle: true,
        title: "Aylara göre fatura tasarrufu (%)", valAxisMinVal: 0, valAxisMaxVal: 50, valAxisMajorUnit: 10, valGridLine: { color: HEX.line, size: 0.5 } }, ct));
    txt(s, [{ text: "Sadece kurallar ", options: { bold: true, color: HEX.red } }, { text: "en çok enerjiyi kazandırıyor (%4,8) ama rahatsız saatleri %66 artırıyor. " },
            { text: "EcoTwin ", options: { bold: true, color: HEX.teal } }, { text: "konforu %15 iyileştiriyor." }],
      { x: 0.5, y: 4.35, w: 4.35, h: 0.75, fontSize: 11 });
    [["27.131 TL", "yıllık tasarruf (%37,6)"], ["265 kWh", "yıllık enerji (%2,0)"], ["0,12 t", "yıllık CO₂"]].forEach(([b, l], i) => {
      const x = 5.1 + i * 1.5;
      txt(s, b, { x, y: 4.33, w: 1.45, h: 0.42, fontSize: 19, bold: true, color: HEX.teal });
      txt(s, l, { x, y: 4.75, w: 1.45, h: 0.3, fontSize: 10, color: HEX.grey });
    });
    notes(s);
  }

  // 18 ── Robustness + limits
  {
    const s = content("Sonuçlar sağlam mı? Sınırlarımız", S3, "Bölüm 3 · Sonuçlar", HEX.red);
    card(s, 0.5, 1.2, 4.4, 3.9);
    badge(s, 0.7, 1.38, 0.5, HEX.teal, I.shield);
    txt(s, "Duyarlılık testleri", { x: 1.35, y: 1.42, w: 3.4, h: 0.4, fontSize: 15, bold: true, color: HEX.teal, valign: "middle" });
    txt(s, "%35–37", { x: 0.7, y: 2.0, w: 2, h: 0.5, fontSize: 26, bold: true });
    txt(s, "tasarruf, hangi kural ayarı seçilirse seçilsin", { x: 2.4, y: 2.08, w: 2.35, h: 0.45, fontSize: 10.5, color: HEX.grey });
    const rows = [[{ text: "Klimayı açık unutma", options: { bold: true, color: HEX.grey } }, { text: "%5", options: { bold: true, color: HEX.grey } },
                   { text: "%10", options: { bold: true, color: HEX.grey } }, { text: "%15", options: { bold: true, color: HEX.grey } }],
                  ["Fatura tasarrufu", "%35,1", { text: "%35,3", options: { bold: true } }, "%35,6"]];
    s.addTable(rows, { x: 0.7, y: 2.7, w: 4.0, colW: [1.75, 0.75, 0.75, 0.75], fontSize: 10.5, color: HEX.ink, rowH: 0.32,
      border: [{ type: "none" }, { type: "none" }, { type: "solid", pt: 0.5, color: HEX.line }, { type: "none" }], valign: "middle", fontFace: "Calibri" });
    txt(s, bl(["Işık kapatma: 5 dk → haftada 39 dk karanlık, 15 dk → 7 dk", "ETKB'nin 80 gerçek ofisiyle karşılaştırıldı: ısıtma aynı düzeyde"], 4),
      { x: 0.7, y: 3.55, w: 4.0, h: 1.45, fontSize: 10.5 });
    card(s, 5.1, 1.2, 4.4, 3.9);
    badge(s, 5.3, 1.38, 0.5, HEX.grey, I.flag);
    txt(s, "Sınırlamalar", { x: 5.95, y: 1.42, w: 3.4, h: 0.4, fontSize: 15, bold: true, color: HEX.grey, valign: "middle" });
    ["Tamamen simülasyon; gerçek binada denenmedi", "Para tasarrufunun çoğu esnek yük senaryosundan", "Gerçek faturada pay daha küçük (sunucu, asansör yok)",
     "En sıcak yaz saatlerinde 3,5 kW klima yetmiyor", "2026 tarifesi, vergisiz"].forEach((t, j) => {
      const y = 2.05 + j * 0.58;
      s.addShape(pres.shapes.OVAL, { x: 5.35, y: y + 0.03, w: 0.13, h: 0.13, fill: { color: HEX.grey }, line: { color: HEX.grey }, objectName: "Madde" });
      txt(s, t, { x: 5.62, y, w: 3.7, h: 0.5, fontSize: 11.5 });
    });
    notes(s);
  }

  // 19 ── Process, conclusion, future
  {
    const s = content("Süreç, sonuç ve gelecek", S3, "Bölüm 3 · Sonuç", HEX.red);
    const ph = [["Ekim–Kasım", "Literatür, gerçek veriyle ilk deneyler, ara rapor"], ["Kasım sonu", "Simülatör, kurallar, panel, Wokwi, ön ısıtma"],
                ["Aralık başı", "Tarife planı, ikinci görüş, 10 binalık deneyler"], ["Aralık ortası", "Kaynaklı sanal bina, Wokwi bağlantısı, final rapor"]];
    s.addShape(pres.shapes.LINE, { x: 0.75, y: 1.42, w: 8.5, h: 0, line: { color: HEX.soft, width: 2 }, objectName: "Zaman çizgisi" });
    ph.forEach(([h, d], i) => {
      const x = 0.5 + i * 2.3;
      numDot(s, x + 0.08, 1.2, 0.44, HEX.red, i + 1);
      txt(s, h, { x, y: 1.75, w: 2.15, h: 0.28, fontSize: 12.5, bold: true, color: HEX.red });
      txt(s, d, { x, y: 2.05, w: 2.1, h: 0.6, fontSize: 10.5, color: HEX.grey });
    });
    card(s, 0.5, 2.85, 5.5, 2.25, { fill: HEX.ink, name: "Sonuç" });
    txt(s, "Sonuç", { x: 0.75, y: 2.98, w: 4, h: 0.32, fontSize: 15, bold: true, color: HEX.mint });
    txt(s, bl(["Altı hedefin hepsi karşılandı", "Fatura %35 düştü, tepe güç %36 azaldı, termin kaçmadı",
               "Yapay zekâ \"enerji kazan ama üşüt\" sistemini \"para kazan, konforu iyileştir\" sistemine çevirdi"], 6),
      { x: 0.75, y: 3.38, w: 5.05, h: 1.65, fontSize: 12, color: HEX.white });
    card(s, 6.2, 2.85, 3.3, 2.25);
    badge(s, 6.38, 3.0, 0.44, HEX.teal, I.calendar);
    txt(s, "Gelecek çalışmalar", { x: 6.95, y: 3.02, w: 2.5, h: 0.4, fontSize: 13, bold: true, color: HEX.teal, valign: "middle" });
    txt(s, bl(["Kartı gerçek odaya kurmak", "Toplantı takvimi, CO₂ sensörü", "Saatlik piyasa fiyatı, güneş paneli", "Gerçek sayaç verisi"], 4),
      { x: 6.38, y: 3.58, w: 2.95, h: 1.45, fontSize: 11 });
    notes(s);
  }

  // 20 ── Thanks
  {
    const s = pres.addSlide({ masterName: "DARK", sectionTitle: sec(S3) });
    ribbon(s, 0.6, 0.55, 4.6, 0.14);
    txt(s, "Teşekkürler", { x: 0.6, y: 1.6, w: 7, h: 1.0, fontSize: 54, bold: true, color: HEX.white });
    txt(s, "Sorularınızı bekliyoruz", { x: 0.6, y: 2.6, w: 7, h: 0.5, fontSize: 20, color: "D6EEEA" });
    txt(s, "EcoTwin · İstanbul Arel Üniversitesi · 16 Aralık 2026", { x: 0.6, y: 4.75, w: 7, h: 0.3, fontSize: 11, color: HEX.soft });
    notes(s);
  }

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("written", OUT, "slides:", slideNo);
})();
