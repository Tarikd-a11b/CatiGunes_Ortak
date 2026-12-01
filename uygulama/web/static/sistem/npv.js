// ---- 05 · NPV: hesabin ayrintisi -----------------------------------
// app.js'ten sonra yuklenir; tr, para, el, adi, TUR_AD, getir, ipucuGoster, haritayaGit, catiSec ortaktir.
// Formul proje/scripts/npv_hesabi.py ile birebir ayni (veritabanindaki npv_tl ile %0,002 icinde tutuyor).
// Taban degerler ve araliklar: model_verisi/ekonomi/npv_varsayimlar.csv; tornado: mc_tornado.csv (848 uygun cati).

const NPV_TABAN = {
  kur: 50.07, om: 0.015, evirici: 0.08, eviriciYil: 13, bozunma: 0.005, omur: 25, r: 0.08, artis: 0, oz: 1,
};
// birim maliyet kademeleri ($/kWp): [taban, MC alt, MC ust]
const KADEME = [
  { ad: dl("100 kWp altı", "under 100 kWp"), esik: 100, deger: [550, 450, 850] },
  { ad: dl("100–1.000 kWp", "100–1,000 kWp"), esik: 1000, deger: [500, 400, 750] },
  { ad: dl("1.000 kWp ve üstü", "1,000 kWp and over"), esik: Infinity, deger: [450, 380, 650] },
];
// elektrik fiyati (kr/kWh, vergi haric): [taban, MC alt, MC ust]
const FIYAT = {
  sanayi: { ad: dl("OSB sanayi tarifesi", "OIZ industrial tariff"), deger: [334.7015, 285, 405] },
  sanayi_disi: { ad: dl("OSB sanayi dışı tarifesi", "OIZ non-industrial tariff"), deger: [369.9352, 315, 445] },
  kamu: { ad: dl("Çiğli kamu tarifesi (OG)", "Çiğli public tariff (MV)"), deger: [493.0369, 420, 600] },
};
const ORNEK_CATILAR = [
  { id: 47, et: dl("Büyük sanayi", "Large industrial") },
  { id: 1053, et: dl("Ortanca sanayi", "Median industrial") },
  { id: 1443, et: dl("Okul", "School") },
  { id: 1493, et: dl("Üniversite", "University") },
];
const TORNADO = EN ? [
  ["Real discount rate", "5%", "12%", 6.697, 1.929],
  ["Unit investment cost", "$450", "$850", 5.065, 1.563],
  ["Electricity price", "2.85 TL", "4.05 TL", 2.727, 6.043],
  ["Real price growth", "−2%", "+2%", 2.784, 5.776],
  ["Self-consumption share", "71.4%", "100%", 1.457, 4.097],
  ["System lifetime", "20 yr", "30 yr", 3.461, 4.518],
  ["USD rate", "46 TL", "56 TL", 4.514, 3.489],
  ["Obstruction factor", "70%", "85%", 3.810, 4.670],
] : [ // girdi, alt uc, ust uc, NPV(alt uc), NPV(ust uc) — milyar TL
  ["Reel iskonto oranı", "%5", "%12", 6.697, 1.929],
  ["Birim yatırım maliyeti", "450 $", "850 $", 5.065, 1.563],
  ["Elektrik fiyatı", "2,85 TL", "4,05 TL", 2.727, 6.043],
  ["Reel fiyat artışı", "−%2", "+%2", 2.784, 5.776],
  ["Öz tüketim oranı", "%71,4", "%100", 1.457, 4.097],
  ["Sistem ömrü", "20 yıl", "30 yıl", 3.461, 4.518],
  ["Dolar kuru", "46 TL", "56 TL", 4.514, 3.489],
  ["Engel payı", "%70", "%85", 3.810, 4.670],
];
const NPV_TOPLAM_TABAN = 4.097;
const VARSAYIMLAR = EN ? [
  ["USD rate", "50.07 TL", "46 – 56", "CBRT, 6 November 2026"],
  ["Unit investment", "450–550 $/kWp", "380 – 850", "Turkish installer prices 2026"],
  ["Electricity price", "3.35 / 3.70 / 4.93 TL", "± 15–20%", "EPDK 4 April 2026 + OIZ distribution fee"],
  ["Operation and maintenance", "1.5% of investment / yr", "1 – 2%", "literature, assumption"],
  ["Inverter replacement", "8%, year 13", "5–12%, years 10–15", "assumption"],
  ["Degradation", "0.5% / yr", "0.4 – 0.8%", "module warranties"],
  ["System lifetime", "25 yr", "20 – 30", "module power warranty"],
  ["Real discount rate", "8%", "5 – 12%", "assumption (country risk)"],
  ["Real price growth", "0%", "−2% – +2%", "assumption"],
  ["Self-consumption", "100%", "71.4 – 100%", "hourly PVGIS, weekends"],
] : [
  ["Dolar kuru", "50,07 TL", "46 – 56", "TCMB, 6 Kasım 2026"],
  ["Birim yatırım", "450–550 $/kWp", "380 – 850", "Türkiye kurulumcu fiyatları 2026"],
  ["Elektrik fiyatı", "3,35 / 3,70 / 4,93 TL", "± %15–20", "EPDK 4 Nisan 2026 + OSB dağıtım bedeli"],
  ["Bakım-işletme", "yatırımın %1,5'i / yıl", "%1 – 2", "literatür, varsayım"],
  ["Evirici yenileme", "%8, 13. yıl", "%5–12, 10–15. yıl", "varsayım"],
  ["Verim kaybı", "%0,5 / yıl", "%0,4 – 0,8", "modül garantileri"],
  ["Sistem ömrü", "25 yıl", "20 – 30", "modül güç garantisi"],
  ["Reel iskonto", "%8", "%5 – 12", "varsayım (ülke riski)"],
  ["Reel fiyat artışı", "%0", "−%2 – +%2", "varsayım"],
  ["Öz tüketim", "%100", "%71,4 – 100", "saatlik PVGIS, hafta sonu"],
];

const fiyatGrubu = (tur) => (tur === "sanayi" ? "sanayi" : tur === "sanayi_disi" ? "sanayi_disi" : "kamu");
const kademeAl = (kwp) => KADEME.findIndex((k) => kwp < k.esik);

// 25 yillik nakit akisi: npv_hesabi.py nakit_akisi() + npv() ile ayni
function npvHesapla(c, a) {
  const c0 = c.kwp * a.maliyet * NPV_TABAN.kur;
  const yillar = [];
  let npv = -c0, birikim = -c0, geri = null;
  for (let t = 1; t <= NPV_TABAN.omur; t++) {
    const tasarruf = c.kwh_yil * Math.pow(1 - NPV_TABAN.bozunma, t - 1) * (a.fiyat / 100) * a.oz
      * Math.pow(1 + NPV_TABAN.artis, t - 1);
    const gider = c0 * NPV_TABAN.om + (t === NPV_TABAN.eviriciYil ? c0 * NPV_TABAN.evirici : 0);
    const net = tasarruf - gider, bugun = net / Math.pow(1 + a.r, t);
    npv += bugun;
    birikim += net;
    if (geri === null && birikim >= 0) geri = t;
    yillar.push({ t, net, bugun, birikimBugun: npv, evirici: t === NPV_TABAN.eviriciYil });
  }
  return { c0, npv, geri, ilkTasarruf: c.kwh_yil * (a.fiyat / 100) * a.oz, yillar };
}

let npvCati = null, npvAyar = null, npvTaban = null;
const npvCatiOnbellek = new Map();

function tabanAyar(c) {
  return { r: NPV_TABAN.r, maliyet: KADEME[kademeAl(c.kwp)].deger[0], fiyat: FIYAT[fiyatGrubu(c.tur)].deger[0], oz: 1 };
}

function npvSecimCiz() {
  const kap = document.getElementById("npv-secim");
  const ornekMi = ORNEK_CATILAR.some((o) => o.id === seciliId);
  const dugmeler = [...ORNEK_CATILAR];
  if (seciliId && !ornekMi) dugmeler.push({ id: seciliId, et: dl("Haritada seçili", "Selected on map") });
  kap.innerHTML = dugmeler.map((o) =>
    `<button type="button" data-id="${o.id}" class="${npvCati && npvCati.cati_id === o.id ? "secili" : ""}">${o.et}</button>`).join("");
  kap.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => npvCatiSec(Number(b.dataset.id))));
}

async function npvCatiSec(id) {
  let c = npvCatiOnbellek.get(id);
  if (!c) {
    c = await getir(`/api/catilar/${id}`);
    npvCatiOnbellek.set(id, c);
  }
  if (!c.kwp || !c.kwh_yil || !c.uygun) { // uygun olmayan / uretimsiz cati: ornege donulur
    if (id !== ORNEK_CATILAR[0].id) return npvCatiSec(ORNEK_CATILAR[0].id);
    return;
  }
  npvCati = c;
  npvAyar = tabanAyar(c);
  npvTaban = npvHesapla(c, npvAyar);
  const grup = FIYAT[fiyatGrubu(c.tur)];
  const bolge = BOLGE_AD[c.bolge_kod] || "";
  document.getElementById("npv-cati-ad").innerHTML =
    `<b>${kacis(adi(c))}</b> · ${bolge} · ${tr(c.kwp, 1)} kWp · ${dl(`yılda ${tr(c.kwh_yil / 1e6, 2)} GWh`, `${tr(c.kwh_yil / 1e6, 2)} GWh per year`)} · ${grup.ad} ` +
    `<button type="button" class="npv-haritada" id="npv-haritada">${dl("Haritada göster", "Show on map")}</button>`;
  document.getElementById("npv-haritada").addEventListener("click", () => haritayaGit(() => catiSec(c.cati_id, true)));
  npvSecimCiz();
  npvKaydiricilarCiz();
  npvYenile();
}

function npvKaydiricilarCiz() {
  const c = npvCati, k = KADEME[kademeAl(c.kwp)], f = FIYAT[fiyatGrubu(c.tur)];
  const tanim = [
    { ad: "r", et: dl("Reel iskonto", "Real discount rate"), min: 5, max: 12, adim: 0.5, deger: npvAyar.r * 100, yaz: (v) => yuzde(v, 1), al: (v) => v / 100 },
    { ad: "maliyet", et: dl(`Birim yatırım (${k.ad})`, `Unit investment (${k.ad})`), min: k.deger[1], max: k.deger[2], adim: 5, deger: npvAyar.maliyet, yaz: (v) => `${tr(v)} $/kWp`, al: (v) => v },
    { ad: "fiyat", et: dl("Elektrik fiyatı", "Electricity price"), min: f.deger[1], max: f.deger[2], adim: 1, deger: npvAyar.fiyat, yaz: (v) => `${tr(v / 100, 2)} TL/kWh`, al: (v) => v },
    { ad: "oz", et: dl("Öz tüketim", "Self-consumption"), min: 71.4, max: 100, adim: 0.2, deger: npvAyar.oz * 100, yaz: (v) => yuzde(v, 1), al: (v) => v / 100 },
  ];
  const tabanDeger = { r: NPV_TABAN.r * 100, maliyet: k.deger[0], fiyat: f.deger[0], oz: 100 };
  const kap = document.getElementById("npv-kaydiricilar");
  kap.innerHTML = tanim.map((d) => {
    const tabanYuzde = ((tabanDeger[d.ad] - d.min) / (d.max - d.min)) * 100;
    return `<label class="npv-kaydirici">
      <span class="nk-ust"><span>${d.et}</span><b id="nk-${d.ad}">${d.yaz(d.deger)}</b></span>
      <span class="nk-iz" style="--taban:${tabanYuzde}%">
        <input type="range" min="${d.min}" max="${d.max}" step="${d.adim}" value="${d.deger}" data-ad="${d.ad}" aria-label="${d.et}">
      </span>
      <span class="nk-alt"><span>${d.yaz(d.min)}</span><span>${dl("taban", "base")} ${d.yaz(tabanDeger[d.ad])}</span><span>${d.yaz(d.max)}</span></span>
    </label>`;
  }).join("");
  kap.querySelectorAll("input").forEach((inp) => {
    const d = tanim.find((x) => x.ad === inp.dataset.ad);
    inp.addEventListener("input", () => {
      npvAyar[d.ad] = d.al(Number(inp.value));
      document.getElementById("nk-" + d.ad).textContent = d.yaz(Number(inp.value));
      npvYenile();
    });
  });
}

function npvYenile() {
  const h = npvHesapla(npvCati, npvAyar);
  const fark = h.npv - npvTaban.npv;
  const degisti = Math.abs(fark) > 1;
  const [nS, nB] = para(h.npv), [yS, yB] = para(h.c0), [tS, tB] = para(h.ilkTasarruf);
  const farkYazi = degisti
    ? `<span class="npv-fark ${fark > 0 ? "arti" : "eksi"}">${fark > 0 ? "+" : "−"}${para(Math.abs(fark)).join(" ")} ${dl("tabana göre", "vs. base")}</span>`
    : `<span class="npv-fark">${dl("taban senaryo", "base case")}</span>`;
  document.getElementById("npv-sayilar").innerHTML = `
    <div class="ns t-yatirim"><small>${dl("Yatırım", "Investment")}</small><b>${yS}<em>${yB}</em></b></div>
    <div class="ns t-tasarruf"><small>${dl("1. yıl tasarruf", "Year-1 savings")}</small><b>${tS}<em>${tB}</em></b></div>
    <div class="ns ns-npv ${h.npv < 0 ? "negatif" : ""}"><small>${dl("NPV (25 yıl)", "NPV (25 yr)")}</small><b>${nS}<em>${nB}</em></b>${farkYazi}</div>
    <div class="ns"><small>${dl("Geri ödeme", "Payback")}</small><b>${h.geri ? h.geri : "25+"}<em>${dl("yıl", "yr")}</em></b><span class="npv-fark">${dl("iskontosuz", "undiscounted")}</span></div>`;
  npvAkisCiz(h);
  document.getElementById("npv-sifirla").disabled = !degisti;
}

// 0. yil yatirim + 25 yil: cubuk = yillik net nakit, ic cubuk = bugunku degeri, cizgi = birikimli bugunku deger
function npvAkisCiz(h) {
  const kap = document.getElementById("npv-akis");
  const dar = telefon(); // telefonda dar cizilir ki yazilar okunur kalsin
  const G = dar ? 380 : 640, Y = dar ? 250 : 290, sol = 46, sag = 10, ust = 28, alt = 30;
  const n = h.yillar.length;
  const enAz = Math.min(-h.c0, ...h.yillar.map((y) => y.birikimBugun));
  const enCok = Math.max(0, ...h.yillar.map((y) => Math.max(y.net, y.birikimBugun)));
  const adim = adimSec((enCok - enAz) / 1e6, 5) * 1e6;
  const yAlt = Math.floor(enAz / adim) * adim, yUst = Math.ceil(enCok / adim) * adim || adim;
  const y = (v) => ust + ((yUst - v) / (yUst - yAlt)) * (Y - ust - alt);
  const genis = (G - sol - sag) / (n + 1), x = (t) => sol + t * genis;
  const svg = el("svg", { viewBox: `0 0 ${G} ${Y}`, role: "img",
    "aria-label": dl(`25 yıllık nakit akışı: yatırım ${tl(h.c0)}, NPV ${tl(h.npv)}`, `25-year cash flow: investment ${tl(h.c0)}, NPV ${tl(h.npv)}`) });

  const izgara = el("g", { class: "g-izgara" }), eksen = el("g", { class: "g-eksen" });
  const [, birim] = para(Math.max(Math.abs(yAlt), Math.abs(yUst)));
  const bol = birim === BIRIM.milyar ? 1e9 : birim === BIRIM.milyon ? 1e6 : 1e3;
  for (let v = yAlt; v <= yUst + adim / 2; v += adim) {
    izgara.append(el("line", { x1: sol, x2: G - sag, y1: y(v), y2: y(v) }));
    eksen.append(el("text", { x: sol - 6, y: y(v) + 3.5, "text-anchor": "end" }, tr(v / bol, Math.abs(adim / bol) < 1 ? 1 : 0)));
  }
  eksen.append(el("text", { x: 2, y: 10 }, birim));
  (dar ? [0, 5, 10, 15, 20, 25] : [0, 5, 10, 13, 15, 20, 25]).forEach((t) =>
    eksen.append(el("text", { x: x(t) + genis / 2, y: Y - alt + 15, "text-anchor": "middle" }, t === 0 ? dl("bugün", "today") : dl(`${t}. yıl`, `yr ${t}`))));
  svg.append(izgara, eksen);
  svg.append(el("line", { class: "npv-sifir", x1: sol, x2: G - sag, y1: y(0), y2: y(0) }));

  // 0. yil: yatirim
  const w = genis * 0.7, kay = (genis - w) / 2;
  const yat = el("rect", { class: "npv-c-yatirim", x: x(0) + kay, y: y(0), width: w, height: y(-h.c0) - y(0), rx: 2 });
  yat.addEventListener("mousemove", (e) => ipucuGoster(e, `<b>${dl("Bugün: yatırım", "Today: investment")}</b><br>${tl(h.c0)}`));
  yat.addEventListener("mouseleave", ipucuGizle);
  svg.append(yat);
  h.yillar.forEach((d) => {
    const g = el("g", { class: "npv-yil" + (d.evirici ? " evirici" : "") });
    const ust1 = Math.min(y(d.net), y(0)), boy1 = Math.abs(y(d.net) - y(0));
    const ust2 = Math.min(y(d.bugun), y(0)), boy2 = Math.abs(y(d.bugun) - y(0));
    g.append(el("rect", { class: "npv-c-net", x: x(d.t) + kay, y: ust1, width: w, height: Math.max(boy1, 0.5), rx: 1.5 }));
    g.append(el("rect", { class: "npv-c-bugun", x: x(d.t) + kay + w * 0.2, y: ust2, width: w * 0.6, height: Math.max(boy2, 0.5), rx: 1 }));
    g.append(el("rect", { x: x(d.t), y: ust, width: genis, height: Y - ust - alt, fill: "transparent" }));
    g.addEventListener("mousemove", (e) => ipucuGoster(e,
      dl(`<b>${d.t}. yıl</b>${d.evirici ? " · evirici yenileme" : ""}<br>Net nakit ${tl(d.net)}<br>Bugünkü değeri ${tl(d.bugun)}<br>Birikimli bugünkü değer ${tl(d.birikimBugun)}`,
        `<b>Year ${d.t}</b>${d.evirici ? " · inverter replacement" : ""}<br>Net cash ${tl(d.net)}<br>Present value ${tl(d.bugun)}<br>Cumulative present value ${tl(d.birikimBugun)}`)));
    g.addEventListener("mouseleave", ipucuGizle);
    svg.append(g);
  });
  // birikimli bugunku deger cizgisi: -yatirimdan baslar, NPV'de biter
  const noktalar = [[x(0) + genis / 2, y(-h.c0)], ...h.yillar.map((d) => [x(d.t) + genis / 2, y(d.birikimBugun)])];
  svg.append(el("path", { class: "npv-birikim", d: "M" + noktalar.map((p) => p.map((v) => v.toFixed(1)).join(",")).join(" L") }));
  const [sx, sy] = noktalar[noktalar.length - 1];
  svg.append(el("circle", { class: "npv-son", cx: sx, cy: sy, r: 5 }));
  const [nS, nB] = para(h.npv);
  svg.append(el("text", { class: "npv-son-yazi", x: sx - 9, y: sy - 10, "text-anchor": "end" }, `NPV ${nS} ${nB}`));
  kap.replaceChildren(svg);
}

function npvTornadoCiz() {
  const kap = document.getElementById("npv-tornado");
  const dar = telefon();
  const G = dar ? 380 : 520, satirY = 30, ust = 22, alt = 34, sol = dar ? 128 : 170, sag = 16, Y = ust + TORNADO.length * satirY + alt;
  const enK = 1, enB = 7;
  const x = (v) => sol + ((v - enK) / (enB - enK)) * (G - sol - sag);
  const svg = el("svg", { viewBox: `0 0 ${G} ${Y}`, role: "img", "aria-label": dl("Duyarlılık (tornado) grafiği, toplam NPV milyar TL", "Sensitivity (tornado) chart, total NPV in billion TL") });
  const izgara = el("g", { class: "g-izgara" }), eksen = el("g", { class: "g-eksen" });
  for (let v = enK; v <= enB; v++) {
    izgara.append(el("line", { x1: x(v), x2: x(v), y1: ust, y2: Y - alt }));
    eksen.append(el("text", { x: x(v), y: Y - alt + 15, "text-anchor": "middle" }, tr(v)));
  }
  eksen.append(el("text", { x: (sol + G - sag) / 2, y: Y - 4, "text-anchor": "middle" }, dl("848 çatının toplam NPV'si (milyar TL)", "Total NPV of the 848 roofs (billion TL)")));
  svg.append(izgara, eksen);
  TORNADO.forEach(([ad, altEt, ustEt, nAlt, nUst], i) => {
    const yy = ust + i * satirY + satirY / 2;
    const g = el("g", { class: "tornado-satir" });
    g.append(el("rect", { x: 0, y: yy - satirY / 2, width: G, height: satirY, fill: "transparent" }));
    g.append(el("text", { x: 0, y: yy + 4, class: "g-etiket-metin", style: "font-weight:500" }, ad));
    const az = Math.min(nAlt, nUst), cok = Math.max(nAlt, nUst);
    g.append(el("rect", { class: "tornado-eksi", x: x(az), y: yy - 7, width: x(NPV_TOPLAM_TABAN) - x(az), height: 14, rx: 3 }));
    g.append(el("rect", { class: "tornado-arti", x: x(NPV_TOPLAM_TABAN), y: yy - 7, width: x(cok) - x(NPV_TOPLAM_TABAN), height: 14, rx: 3 }));
    const azEt = nAlt < nUst ? altEt : ustEt, cokEt = nAlt < nUst ? ustEt : altEt;
    // sol uc degeri kategori adina carpiyorsa (dar ekran, cubuk eksenin basinda) cubugun icine yazilir
    const azIcte = x(az) - sol < 40;
    g.append(el("text", azIcte ? { x: x(az) + 4, y: yy + 3.5, class: "tornado-uc tornado-uc-ic" } : { x: x(az) - 4, y: yy + 3.5, "text-anchor": "end", class: "tornado-uc" }, azEt));
    g.append(el("text", { x: x(cok) + 4, y: yy + 3.5, class: "tornado-uc" }, cokEt));
    g.addEventListener("mousemove", (e) => ipucuGoster(e,
      `<b>${ad}</b><br>${altEt} → ${tr(nAlt, 2)} ${BIRIM.milyar}<br>${ustEt} → ${tr(nUst, 2)} ${BIRIM.milyar}<br><span style="opacity:.7">${dl("taban", "base")} ${tr(NPV_TOPLAM_TABAN, 2)}</span>`));
    g.addEventListener("mouseleave", ipucuGizle);
    svg.append(g);
  });
  svg.append(el("line", { class: "tornado-taban", x1: x(NPV_TOPLAM_TABAN), x2: x(NPV_TOPLAM_TABAN), y1: 14, y2: Y - alt }));
  svg.append(el("text", { class: "tornado-taban-yazi", x: x(NPV_TOPLAM_TABAN), y: 10, "text-anchor": "middle" }, `${dl("taban", "base")} ${tr(NPV_TOPLAM_TABAN, 2)}`));
  kap.replaceChildren(svg);
}

function npvTabloCiz() {
  document.getElementById("npv-tablo").innerHTML =
    `<thead><tr><th>${dl("Varsayım", "Assumption")}</th><th>${dl("Taban", "Base")}</th><th>${dl("Denenen aralık", "Range tested")}</th><th>${dl("Kaynak", "Source")}</th></tr></thead><tbody>` +
    VARSAYIMLAR.map(([a, t, r, k]) => `<tr><td>${a}</td><td><b>${t}</b></td><td>${r}</td><td>${k}</td></tr>`).join("") + `</tbody>`;
}

document.getElementById("npv-sifirla").addEventListener("click", () => {
  if (!npvCati) return;
  npvAyar = tabanAyar(npvCati);
  npvKaydiricilarCiz();
  npvYenile();
});

// bolum gorununce: haritada secilen cati varsa secim dugmelerine eklenir
new IntersectionObserver((g) => { if (g.some((x) => x.isIntersecting) && npvCati) npvSecimCiz(); }, { threshold: 0.1 })
  .observe(document.getElementById("npv"));

npvTornadoCiz();
npvTabloCiz();
// genislik telefon esigini gecince grafikler yeniden cizilir
let npvDar = telefon(), npvZaman = null;
window.addEventListener("resize", () => {
  clearTimeout(npvZaman);
  npvZaman = setTimeout(() => {
    if (telefon() === npvDar) return;
    npvDar = telefon();
    npvTornadoCiz();
    if (npvCati) npvYenile();
  }, 200);
});
npvCatiSec(ORNEK_CATILAR[0].id).catch((e) => {
  console.error(e);
  document.getElementById("npv-cati-ad").textContent = dl("Örnek çatı şu an yüklenemedi. Sayfayı yenileyip tekrar deneyin.", "The example roof could not be loaded right now. Refresh the page to try again.");
});
