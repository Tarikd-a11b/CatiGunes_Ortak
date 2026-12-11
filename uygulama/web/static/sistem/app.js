// CatiGunes web sayfasi: veriyi /api uzerinden veritabanindan okur.
// Dil: i18n.js (DIL, EN, t). Sabit metinler orada; buradaki kisa metinler dl(turkce, ingilizce) ile.
const dl = (turkce, ingilizce) => (EN ? ingilizce : turkce);
sayfayiCevir();
metinleriCevir();
document.querySelectorAll("#dil-sec button").forEach((b) => {
  b.classList.toggle("secili", b.dataset.dil === DIL);
  b.setAttribute("aria-pressed", b.dataset.dil === DIL);
  b.addEventListener("click", () => dilDegistir(b.dataset.dil));
});

// ---- sabitler -------------------------------------------------------
// NPV skalasi (trafik isigi): kirmizi (en dusuk getiri) -> turuncu -> sari -> acik yesil -> koyu yesil (en yuksek).
// Tum catilarda NPV pozitif; kirmizi zarar degil, en dusuk getiri sinifi.
// Komsu siniflar renk korlugunde de ayrisiyor (validate_palette.js: CVD dE 15.0, normal dE 19.4).
const SINIFLAR = [
  // tek tonlu sirali skala (tanitim sayfasindaki lejantla ayni yon): tum uygun catilarda NPV pozitif,
  // kirmizi "zarar" gibi okunuyordu; renk koru kullanicilar icin acikliktan ayrilir
  { ust: 1e6, renk: "#7c2d12" },
  { ust: 5e6, renk: "#c2410c" },
  { ust: 10e6, renk: "#ea580c" },
  { ust: 25e6, renk: "#f59e0b" },
  { ust: Infinity, renk: "#fde047" },
];
const SINIF_ETIKET = ["0", "1", "5", "10", "25", "+"];
// NPV skalasinda olmayan renkler: mevcut GES mor, uygun bulunmayan notr gri
const GES_RENK = "#8e24aa";
const UYGUN_DEGIL_RENK = "#64748b"; // uygunluk modeli (Extra Trees) uygun bulmadi
const SECIM_RENK = "#22d3ee";
const POLIGON_ESIGI = 15; // bu yakinliktan itibaren cati sekilleri, oncesinde noktalar
const DETAY_GENISLIK = 340; // detay kartinin haritada kapladigi genislik (kart + bosluk)

const TUR_AD = EN
  ? { sanayi: "Industrial roof", sanayi_disi: "Non-industrial building", okul: "School", hastane: "Hospital", universite: "University" }
  : { sanayi: "Sanayi çatısı", sanayi_disi: "Sanayi dışı bina", okul: "Okul", hastane: "Hastane", universite: "Üniversite" };
const BOLGE_AD = { ataturk_osb: dl("Atatürk OSB", "Atatürk OIZ"), cigli_kamu: "Çiğli" };
const GRUP_AD = { sanayi: dl("Sanayide", "Industrial"), kamu: dl("Kamuda", "Public") };
const GRUP_TURLER = { sanayi: ["sanayi"], kamu: ["okul", "hastane", "universite"] };
// sira saglamligi: hangi listede kalma orani gosteriliyor
const ORAN_ACIKLAMA = EN
  ? { "": "share of scenarios in the top 100", sanayi: "share of scenarios in the industrial top 50", kamu: "share of scenarios in the public top 20" }
  : { "": "senaryolarda ilk 100'de kalma", sanayi: "senaryolarda sanayi ilk 50'sinde kalma", kamu: "senaryolarda kamu ilk 20'sinde kalma" };
const ORAN_KISA = EN
  ? { "": "in the top 100", sanayi: "in the industrial top 50", kamu: "in the public top 20" }
  : { "": "ilk 100'de", sanayi: "sanayi ilk 50'sinde", kamu: "kamu ilk 20'sinde" };
const GRUP_RENK = { sanayi: "#ea580c", kamu: "#0284c7", diger: "#94a3b8" };
const TARAMA_AD = EN
  ? { "2026-11_ara_rapor": "interim report data", "2026-11_uygunluk_et": "interim report data + suitability model" }
  : { "2026-11_ara_rapor": "ara rapor verisi", "2026-11_uygunluk_et": "ara rapor verisi + uygunluk modeli" };
// durum: uygun | uygun_degil | mevcut_ges | cati_degil (v_cati.durum). Alan yoksa (eski veri) uygun sayilir.
const uygunMu = (p) => (p.durum || (p.panel_durumu === "tam_dolu" ? "mevcut_ges" : "uygun")) === "uygun";
const gesMi = (p) => p.panel_durumu === "tam_dolu";

// ---- sayi bicimleri -------------------------------------------------
// sayi bicimi secili dile gore: 60,1 / 60.1
const tr = (x, b = 0) =>
  Number(x).toLocaleString(EN ? "en-US" : "tr-TR", { minimumFractionDigits: b, maximumFractionDigits: b });
const yuzde = (v, b = 0) => (EN ? `${tr(v, b)}%` : `%${tr(v, b)}`);
const BIRIM = EN
  ? { milyar: "billion TL", milyon: "million TL", bin: "thousand TL" }
  : { milyar: "milyar TL", milyon: "milyon TL", bin: "bin TL" };
const ON_BIN = tr(10000); // "10.000" ya da "10,000"

function para(x) {
  if (x === null || x === undefined) return ["–", ""];
  const m = Math.abs(x);
  if (m >= 1e9) return [tr(x / 1e9, 2), BIRIM.milyar];
  if (m >= 1e6) return [tr(x / 1e6, 1), BIRIM.milyon];
  if (m >= 1e3) return [tr(x / 1e3, 0), BIRIM.bin];
  return [tr(x), "TL"];
}
const tl = (x) => para(x).join(" ");
// iki para degerini ayni birimle yazar: "12,3 – 69,0 milyon TL"
function aralikYazi(a, b) {
  const m = Math.max(Math.abs(a), Math.abs(b));
  const [bol, birim, d] = m >= 1e9 ? [1e9, BIRIM.milyar, 2] : m >= 1e6 ? [1e6, BIRIM.milyon, 1] : [1e3, BIRIM.bin, 0];
  const f = (x) => { const y = Number((x / bol).toFixed(d)); return tr(y === 0 ? 0 : y, d); };
  return `${f(a)} – ${f(b)} ${birim}`;
}
const guc = (kwp) => (kwp >= 1000 ? tr(kwp / 1000, 2) + " MW" : tr(kwp, 0) + " kWp");
const enerji = (kwh) => (kwh >= 1e6 ? tr(kwh / 1e6, 2) + " GWh" : tr(kwh / 1e3, 0) + " MWh");
const kacis = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const telefon = () => window.innerWidth <= 760;

function renk(p) {
  if (gesMi(p)) return GES_RENK;
  if (!uygunMu(p)) return UYGUN_DEGIL_RENK;
  return SINIFLAR.find((s) => p.npv_tl < s.ust).renk;
}

async function getir(yol) {
  const r = await fetch(yol);
  if (!r.ok) throw new Error(yol + " → " + r.status);
  return kurumlariCevir(await r.json());
}

// ---- harita ---------------------------------------------------------
const haritaKap = document.getElementById("harita-kap");
const harita = L.map("harita", {
  zoomControl: false, zoomSnap: 0.5, scrollWheelZoom: false, maxBoundsViscosity: 1.0,
}).setView([38.49, 27.0], 13);
L.control.zoom({ position: "topright" }).addTo(harita);
harita.createPane("etiketler").style.zIndex = 350; // altligin ustu, catilarin alti

// sayfa kaydirilirken harita yakinlasmasin: tekerlek, haritaya tiklayinca acilir
const tekerlekIpucu = document.getElementById("tekerlek-ipucu");
let ipucuZamani = null;
harita.on("click focus", () => harita.scrollWheelZoom.enable());
haritaKap.addEventListener("mouseleave", () => harita.scrollWheelZoom.disable());
haritaKap.addEventListener("wheel", () => {
  if (harita.scrollWheelZoom.enabled()) return;
  tekerlekIpucu.hidden = false;
  clearTimeout(ipucuZamani);
  ipucuZamani = setTimeout(() => { tekerlekIpucu.hidden = true; }, 1100);
}, { passive: true });

// telefonda tek parmak sayfayi kaydirsin: harita surukleme ilk dokunusla acilir,
// harita buyuk olcude ekrandan cikinca yeniden kapanir (iki parmakla yakinlastirma her zaman acik)
const dokunmatik = window.matchMedia("(pointer: coarse)").matches;
function dokunmaKorumasi(m, kap) {
  if (!dokunmatik) return;
  m.dragging.disable();
  const ipucu = document.createElement("div");
  ipucu.className = "tekerlek-ipucu"; ipucu.hidden = true; ipucu.textContent = t("dokun_ipucu");
  kap.appendChild(ipucu);
  let zaman = null;
  m.on("click", () => { m.dragging.enable(); ipucu.hidden = true; });
  kap.addEventListener("touchmove", (e) => {
    if (m.dragging.enabled() || e.touches.length > 1) return;
    ipucu.hidden = false; clearTimeout(zaman);
    zaman = setTimeout(() => { ipucu.hidden = true; }, 1200);
  }, { passive: true });
  new IntersectionObserver((g) => { if (g[0].intersectionRatio < 0.4) m.dragging.disable(); }, { threshold: [0, 0.4] }).observe(kap);
}
dokunmaKorumasi(harita, haritaKap);

const ALTLIKLAR = {
  uydu: [
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 20, maxNativeZoom: 19, attribution: dl("Görüntü", "Imagery") + " © Esri, Maxar, Earthstar Geographics",
    }),
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 20, maxNativeZoom: 19, pane: "etiketler", opacity: 0.85,
    }),
  ],
  // Esri gri altliklar 16. seviyeye kadar veri verir, otesinde buyutulerek gosterilir
  acik: [
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 20, maxNativeZoom: 16, attribution: dl("Harita © Esri, HERE, Garmin, © OpenStreetMap katkıcıları", "Map © Esri, HERE, Garmin, © OpenStreetMap contributors"),
    }),
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 20, maxNativeZoom: 16, pane: "etiketler",
    }),
  ],
  koyu: [
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 20, maxNativeZoom: 16, attribution: dl("Harita © Esri, HERE, Garmin, © OpenStreetMap katkıcıları", "Map © Esri, HERE, Garmin, © OpenStreetMap contributors"),
    }),
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 20, maxNativeZoom: 16, pane: "etiketler",
    }),
  ],
};
let altlik = null;
function altlikSec(ad) {
  if (altlik) ALTLIKLAR[altlik].forEach((k) => harita.removeLayer(k));
  ALTLIKLAR[ad].forEach((k) => k.addTo(harita));
  altlik = ad;
  harita.getContainer().classList.toggle("uydu-koyu", ad === "uydu");
  document.querySelectorAll("#altlik button").forEach((b) => b.classList.toggle("secili", b.dataset.altlik === ad));
  if (bolgeKatmani) bolgeKatmani.setStyle(bolgeStili());
}
document.querySelectorAll("#altlik button").forEach((b) => b.addEventListener("click", () => altlikSec(b.dataset.altlik)));

// ---- durum ----------------------------------------------------------
const durum = { grup: "", gesGoster: true, uygunDegilGoster: true };
let tumVeri = null;
let ozetVeri = null;
let seciliId = null;
let vurgu = null; // vurgulanan cati_id'ler (Set) ya da null
let poligonKatmani = null;
let noktaKatmani = null;
let bolgeKatmani = null;
let catiSiniri = null; // tum catilarin kapsadigi alan
let acilisGorunumu = null; // kart kapaninca donulecek merkez + yakinlik
const katmanlar = new Map(); // cati_id -> { poligon, nokta, p }

// ---- cati stilleri --------------------------------------------------
function poligonStili(p) {
  const id = p.cati_id, secili = id === seciliId;
  const dolu = !uygunMu(p);
  const icinde = !vurgu || vurgu.has(id) || secili; // secili cati vurgu disinda olsa da soluklasmaz
  return {
    color: secili ? SECIM_RENK : vurgu && icinde ? SECIM_RENK : "#ffffff",
    weight: secili ? 3 : vurgu && icinde ? 2 : 0.7,
    opacity: icinde || secili ? 0.95 : 0.3,
    fillColor: renk(p),
    // tam ekranda secili catinin dolgusu acilir: altindaki gercek cati gorunsun
    fillOpacity: !icinde ? 0.1 : secili && haritaKap.classList.contains("tam-ekran") ? 0.18 : gesMi(p) ? 0.6 : dolu ? 0.4 : 0.78,
  };
}

const yaricap = (p) => (!uygunMu(p) ? 3 : 3 + Math.sqrt(p.kwp) / 5.5);

function noktaStili(p) {
  const id = p.cati_id, secili = id === seciliId;
  const icinde = !vurgu || vurgu.has(id) || secili;
  return {
    radius: yaricap(p),
    color: secili || (vurgu && icinde) ? SECIM_RENK : "#ffffff",
    weight: secili ? 2.5 : vurgu && icinde ? 1.8 : 0.8,
    opacity: icinde ? 0.95 : 0.25,
    fillColor: renk(p),
    fillOpacity: !icinde ? 0.12 : gesMi(p) ? 0.75 : !uygunMu(p) ? 0.55 : 0.9,
  };
}

function stilleriYenile() {
  katmanlar.forEach(({ poligon, nokta, p }) => {
    poligon.setStyle(poligonStili(p));
    nokta.setStyle(noktaStili(p));
    const secili = p.cati_id === seciliId;
    [poligon, nokta].forEach((k) => k.getElement()?.classList.toggle("secili-cati", secili));
    if (secili || (vurgu && vurgu.has(p.cati_id))) { poligon.bringToFront(); nokta.bringToFront(); }
  });
}

function gorunur(p) {
  if (durum.grup && p.grup !== durum.grup) return false;
  if (!durum.gesGoster && gesMi(p)) return false;
  if (!durum.uygunDegilGoster && !gesMi(p) && !uygunMu(p)) return false;
  return true;
}

function ipucu(p) {
  const ad = p.kurum_ad || `${TUR_AD[p.tur]} ${p.cati_id}`;
  const deger = gesMi(p) ? t("mevcut_ges") : !uygunMu(p) ? dl("Uygun bulunmadı", "Not suitable") : tl(p.npv_tl);
  return `${kacis(ad)} · <b>${deger}</b>`;
}

function catilariCiz() {
  if (poligonKatmani) harita.removeLayer(poligonKatmani);
  if (noktaKatmani) harita.removeLayer(noktaKatmani);
  katmanlar.clear();
  poligonKatmani = L.featureGroup();
  noktaKatmani = L.featureGroup();
  const ipucuAyar = { sticky: true, className: "ipucu", direction: "top", offset: [0, -10] };

  L.geoJSON(tumVeri, { filter: (f) => gorunur(f.properties) }).eachLayer((g) => {
    const p = g.feature.properties;
    g.setStyle(poligonStili(p));
    const nokta = L.circleMarker(g.getBounds().getCenter(), noktaStili(p));
    for (const k of [g, nokta]) {
      k.bindTooltip(ipucu(p), ipucuAyar);
      k.on("click", () => catiSec(p.cati_id, false));
      k.on("mouseover", () => {
        k.setStyle({ weight: 3, color: SECIM_RENK });
        document.querySelector(`#liste li[data-id="${p.cati_id}"]`)?.classList.add("haritada");
      });
      k.on("mouseout", () => {
        k.setStyle(k === g ? poligonStili(p) : noktaStili(p));
        document.querySelector(`#liste li[data-id="${p.cati_id}"]`)?.classList.remove("haritada");
      });
    }
    poligonKatmani.addLayer(g);
    noktaKatmani.addLayer(nokta);
    katmanlar.set(p.cati_id, { poligon: g, nokta, p });
  });
  katmanGorunumu();
}

function katmanGorunumu() {
  if (!poligonKatmani) return;
  const yakin = harita.getZoom() >= POLIGON_ESIGI;
  const [goster, gizle] = yakin ? [poligonKatmani, noktaKatmani] : [noktaKatmani, poligonKatmani];
  if (harita.hasLayer(gizle)) harita.removeLayer(gizle);
  if (!harita.hasLayer(goster)) goster.addTo(harita);
  stilleriYenile();
}
harita.on("zoomend", katmanGorunumu);

// detay kartinin kapladigi alani hesaba katarak bir alana sigdir
function sigdir(sinir, ucus, maxZoom = 18) {
  const detayAcik = haritaKap.classList.contains("detay-acik");
  const ayar = telefon()
    ? { maxZoom, paddingTopLeft: [20, 60], paddingBottomRight: [20, detayAcik ? haritaKap.clientHeight * 0.6 + 20 : 60] }
    : { maxZoom, paddingTopLeft: [30, 60], paddingBottomRight: [detayAcik ? (detay.offsetWidth || DETAY_GENISLIK) + 40 : 30, 60] };
  if (ucus) harita.flyToBounds(sinir, { ...ayar, duration: 0.9 });
  else harita.fitBounds(sinir, ayar);
}

// harita calisma alaninin cok disina cikmasin: en uzak gorunum tum catilarin sigdigi seviye
function haritayiSinirla() {
  catiSiniri = poligonKatmani.getBounds();
  harita.setMaxBounds(catiSiniri.pad(0.12));
  harita.setMinZoom(Math.floor(harita.getBoundsZoom(catiSiniri) * 2) / 2);
}

// acilis gorunumu: uctaki birkac daginik bina yerine catilarin yogunlastigi cekirdek alan
function cekirdekSinir() {
  const merkezler = [...katmanlar.values()].map((k) => k.poligon.getBounds().getCenter());
  const yuzdelik = (dizi, q) => { const s = [...dizi].sort((a, b) => a - b); return s[Math.floor(q * (s.length - 1))]; };
  const enlem = merkezler.map((m) => m.lat), boylam = merkezler.map((m) => m.lng);
  return L.latLngBounds([yuzdelik(enlem, 0.03), yuzdelik(boylam, 0.03)], [yuzdelik(enlem, 0.97), yuzdelik(boylam, 0.97)]);
}

// ---- bolge sinirlari ------------------------------------------------
function bolgeStili() {
  const koyuZemin = altlik !== "acik";
  return { color: koyuZemin ? "#ffffff" : "#334155", weight: 1.5, opacity: 0.7, dashArray: "6 6", fill: false };
}

function bolgeleriCiz(veri) {
  bolgeKatmani = L.geoJSON(veri, { style: bolgeStili(), interactive: false }).addTo(harita);
  // yalniz OSB etiketlenir; Cigli adi altligin kendi yer adlarinda zaten var
  bolgeKatmani.eachLayer((k) => {
    if (k.feature.properties.bolge_kod !== "ataturk_osb") return;
    L.tooltip({ permanent: true, direction: "center", className: "bolge-etiket", interactive: false })
      .setLatLng(k.getCenter()).setContent(BOLGE_AD.ataturk_osb).addTo(harita);
  });
}

// ---- detay karti ----------------------------------------------------
const detay = document.getElementById("detay");
const detayIcerik = document.getElementById("detay-icerik");

// oneri 5: catiya tiklayinca harita tam ekrana gecer, bilgiler yanda acilir
const lejantEl = document.querySelector(".lejant");
const lejantYeri = document.getElementById("lejant-yeri");
const tamEkranda = () => haritaKap.classList.contains("tam-ekran");
function tamEkranAc() {
  if (tamEkranda()) return;
  haritaKap.classList.add("tam-ekran");
  document.body.classList.add("tam-ekran-acik");
  haritaKap.append(lejantEl);
  harita.setMaxBounds(null); // tam ekranda sinir kisiti ucusu yarida kesiyordu
  harita.invalidateSize();
  harita.scrollWheelZoom.enable();
}
function tamEkranKapat() {
  if (!tamEkranda()) return;
  haritaKap.classList.remove("tam-ekran");
  document.body.classList.remove("tam-ekran-acik");
  lejantYeri.append(lejantEl);
  harita.invalidateSize();
  if (catiSiniri) harita.setMaxBounds(catiSiniri.pad(0.12));
  harita.scrollWheelZoom.disable();
}

async function catiSec(id, yaklas) {
  if (!katmanlar.has(id) && tumVeri) filtreUygula("", true); // cati filtre yuzunden gizliyse goster
  seciliId = id;
  tamEkranAc();
  detay.hidden = false;
  haritaKap.classList.add("detay-acik");
  detay.scrollTop = 0;
  stilleriYenile();
  const k = katmanlar.get(id);
  if (k) sigdir(k.poligon.getBounds(), true, 18); // her secimde catiya yakin cekim
  document.querySelectorAll("#liste li[data-id]").forEach((li) => li.classList.toggle("secili", Number(li.dataset.id) === id));
  listedeGoster(id);
  detayIcerik.innerHTML = `<div class="d-ust"><p class="d-alt">${t("yukleniyor")}</p></div>`;
  try {
    const c = await getir("/api/catilar/" + id);
    if (seciliId === id) {
      detay.style.setProperty("--d-renk", renk(c));
      detayIcerik.innerHTML = kartHtml(c);
    }
  } catch (e) {
    console.error(e);
    detayIcerik.innerHTML = `<div class="d-ust"><p class="d-alt">${t("bilgi_yok")}</p></div>`;
  }
}

// geriDon: kullanici kapattiysa (X, Esc) harita acilis gorunumune doner
function detayKapat(geriDon = false) {
  const aciktiMi = seciliId !== null;
  detay.hidden = true;
  haritaKap.classList.remove("detay-acik");
  seciliId = null;
  tamEkranKapat(); // once tam ekrandan cik: ucus normal harita boyutuna gore hesaplansin
  stilleriYenile();
  if (geriDon === true && aciktiMi && acilisGorunumu) {
    harita.invalidateSize();
    harita.flyTo(acilisGorunumu.merkez, acilisGorunumu.zoom, { duration: 0.9 });
  }
  document.querySelectorAll("#liste li[data-id]").forEach((li) => li.classList.remove("secili"));
}
document.getElementById("detay-kapat").addEventListener("click", () => detayKapat(true));
document.getElementById("tam-ekran-cik").addEventListener("click", () => detayKapat(true));
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  detayKapat(true);
  if (typeof aDetayKapat === "function") aDetayKapat(true);
});

// sayfayi haritaya kaydirip sonra bir islem yapar
function haritayaGit(sonra) {
  const bolum = document.getElementById("harita-bolum");
  const ust = bolum.getBoundingClientRect().top;
  const gorunuyor = ust > -80 && ust < 120;
  if (!gorunuyor) bolum.scrollIntoView({ behavior: "smooth" });
  setTimeout(sonra, gorunuyor ? 0 : 600);
}

function kartHtml(c) {
  const baslik = c.kurum_ad || `${dl("Çatı", "Roof")} ${c.cati_id}`;
  const alt = BOLGE_AD[c.bolge_kod] + (c.kurum_ad ? ` · ${dl("çatı", "roof")} ${c.cati_id}` : "");
  const tamDolu = c.panel_durumu === "tam_dolu";

  let cipler = `<span class="cip">${TUR_AD[c.tur]}</span>`;
  const uygunDegil = !tamDolu && !uygunMu(c);
  if (tamDolu) cipler += `<span class="cip ges">${t("mevcut_ges")}</span>`;
  else if (uygunDegil) cipler += `<span class="cip uygun-degil">${c.durum === "cati_degil" ? dl("Çatı değil", "Not a roof") : dl("Uygun bulunmadı", "Not suitable")}</span>`;
  else if (c.sira_grup) cipler += `<span class="cip sira">${dl(`${GRUP_AD[c.grup]} ${c.sira_grup}. / ${c.grup_cati_sayisi}`, `${GRUP_AD[c.grup]} #${c.sira_grup} of ${c.grup_cati_sayisi}`)}</span>`;
  else cipler += `<span class="cip sira">${dl(`Genel ${c.sira_npv}. sırada`, `Overall #${c.sira_npv}`)}</span>`;

  let h = `<div class="d-ust"><div class="d-cipler">${cipler}</div>
    <h3 class="d-baslik">${kacis(baslik)}</h3><div class="d-alt">${alt}</div></div>`;

  if (tamDolu) {
    h += `<dl class="d-izgara">
        <div><dt>${dl("Çatı alanı", "Roof area")}</dt><dd>${tr(c.cati_alan_m2)} m²</dd></div>
        <div><dt>${dl("Ek potansiyel", "Extra potential")}</dt><dd>${dl("Yok", "None")}<small>${dl("Çatı panelle dolu", "Roof is already covered with panels")}</small></dd></div>
      </dl>`;
    return h + notlar(c);
  }

  if (uygunDegil) {
    const neden = c.durum === "cati_degil"
      ? dl("Bu kayıt bir çatı değil.", "This record is not a roof.")
      : dl("Bu çatı panel kurulumuna uygun değil.", "This roof is not suitable for panel installation.");
    h += `<p class="d-uygun-degil">${neden}</p>
      <dl class="d-izgara">
        <div><dt>${dl("Çatı alanı", "Roof area")}</dt><dd>${tr(c.cati_alan_m2)} m²</dd></div>
        ${c.durum === "cati_degil" || c.net_alan_m2 == null ? "" : `<div><dt>${dl("Kullanılabilir alan", "Usable area")}</dt><dd>${tr(c.net_alan_m2)} m²<small>${dl(`Kenar boşluğu düşüldü · çatının %${Math.round(c.net_alan_m2 / c.cati_alan_m2 * 100)}'i`, `Edge setback deducted · ${Math.round(c.net_alan_m2 / c.cati_alan_m2 * 100)}% of the roof`)}</small></dd></div>`}
        ${c.durum === "cati_degil" || c.p_uygun == null ? "" : uygunlukSatiri(c)}
      </dl>`;
    if (c.durum === "uygun_degil") h += yorumHtml(c, [["sira_nedeni", dl("Neden uygun değil", "Why not suitable")],
      ["belirsizlik", dl("Modelin uygunluk olasılığı", "Model's suitability probability")]]);
    return h + notlar(c);
  }

  const [npvSayi, npvBirim] = para(c.npv_tl);
  h += `<div class="d-ana">
      <div class="d-ana-etiket">${t("h_npv")}</div>
      <div class="d-ana-deger"><span data-s="npv">${npvSayi}<small>${npvBirim}</small></span><span class="s-fark" data-s="fark" hidden></span></div>
      ${aralikHtml(c)}
    </div>
    <dl class="d-izgara">
      <div><dt>${dl("Yatırım", "Investment")}</dt><dd data-s="yatirim">${tl(c.yatirim_tl)}</dd></div>
      <div><dt>${dl("Geri ödeme", "Payback")}</dt><dd data-s="geri">${c.geri_odeme_yil} ${dl("yıl", "years")}</dd></div>
      <div><dt>${t("h_guc")}</dt><dd>${guc(c.kwp)}</dd></div>
      <div><dt>${t("h_uretim")}</dt><dd>${enerji(c.kwh_yil)}<small>${enerji(c.kwh_alt)} – ${enerji(c.kwh_ust)}</small></dd></div>
      <div><dt>${dl("Kullanılabilir alan", "Usable area")}</dt><dd>${tr(c.net_alan_m2 ?? c.uygun_alan_m2)} m²<small>${
        c.panel_durumu === "kismi_panel_dusuldu" ? dl("Kenar boşluğu ve mevcut paneller düşüldü", "Edge setback and existing panels deducted") : dl("Kenar boşluğu düşüldü", "Edge setback deducted")}</small></dd></div>
      <div><dt>${dl("Kârlı senaryo", "Profitable scenarios")}</dt><dd>${dl(`100'de ${Math.round(c.p_npv_poz * 100)}`, `${Math.round(c.p_npv_poz * 100)} in 100`)}<small>${dl(`${ON_BIN} senaryodan`, `of ${ON_BIN} scenarios`)}</small></dd></div>
      ${c.p_uygun != null ? uygunlukSatiri(c) : ""}
    </dl>
    ${senaryoHtml(c)}`;

  const yorum = yorumHtml(c, [["ozet", dl("Değerlendirme", "Assessment")], ["sira_nedeni", dl("Ekonomik potansiyel", "Economic potential")],
    ["belirsizlik", dl("Risk", "Risk")]],
    dl("Hesap, üretilen elektriğin tamamının binada kullanıldığını varsayar; NPV bu yüzden bir üst değer olarak okunmalıdır.",
       "The calculation assumes all generated electricity is used in the building, so the NPV should be read as an upper bound."));
  if (yorum) return h + yorum; // veri ve fiyat bilgisi yorumda yer aliyor
  return h + notlar(c);
}

// Yorum: API iki dili birlikte dondurur (aciklama.en / aciklama.tr). Secili dil yoksa oteki gosterilir.
// model "sablon" ise metin LLM'siz, sayilar dogrudan kayittan; etiket buna gore.
function yorumHtml(c, basliklar, varsayim) {
  const a = c.aciklama;
  if (!a) return "";
  const dil = a[DIL] ? DIL : DIL === "en" ? "tr" : "en";
  const y = a[dil];
  if (!y) return "";
  const kaynak = y.model === "sablon"
    ? dl("veritabanındaki değerlerden otomatik üretildi", "generated automatically from the database values")
    : dl("yapay zekâ ile veritabanından üretildi", "generated by AI from the database");
  const oteki = dil === DIL ? "" : dl(" · şimdilik yalnız İngilizce", " · Turkish only for now");
  return `<div class="d-aciklama">
      <div class="d-aciklama-bas"><span>${dl("Yorum", "Commentary")}</span><small>${kaynak}${oteki}</small></div>
      <div lang="${dil}">${basliklar.filter(([k]) => y[k]).map(([k, ad]) => `<div class="d-yorum"><b lang="${DIL}">${ad}</b><p>${kacis(y[k])}</p></div>`).join("")}</div>
      ${varsayim ? `<p class="d-varsayim">${varsayim}</p>` : ""}
    </div>`;
}

function uygunlukSatiri(c) {
  // esik %50: uygun bulunmayan catinin olasiligi yuvarlaninca %50 cikiyorsa (or. 0,499) "%50'nin altinda" yazilir
  const p = Math.round(c.p_uygun * 100);
  const deger = c.durum === "uygun_degil" && p >= 50 ? dl("%50'nin altında", "below 50%") : yuzde(p);
  return `<div><dt>${dl("Uygunluk olasılığı", "Suitability probability")}</dt><dd>${deger}<small>${dl("Extra Trees modeli", "Extra Trees model")}</small></dd></div>`;
}

// olasi aralik cubugu: p10-p90 bandi, temel NPV isareti
function aralikHtml(c) {
  const alt = Math.min(0, c.npv_p10), ust = Math.max(c.npv_p90, c.npv_tl) * 1.05;
  const yuzde = (x) => ((x - alt) / (ust - alt)) * 100;
  const m = Math.max(Math.abs(c.npv_p10), Math.abs(c.npv_p90));
  const [b, birim, d] = m >= 1e6 ? [1e6, BIRIM.milyon, 1] : [1e3, BIRIM.bin, 0];
  const fmt = (x) => { const y = Number((x / b).toFixed(d)); return tr(y === 0 ? 0 : y, d); };
  return `<div class="aralik" data-alt="${alt}" data-ust="${ust}" title="${dl(`${ON_BIN} senaryonun %80'i bu aralıkta`, `80% of the ${ON_BIN} scenarios fall in this range`)}">
      <div class="aralik-yol">
        <div class="aralik-bant" style="left:${yuzde(c.npv_p10)}%;width:${yuzde(c.npv_p90) - yuzde(c.npv_p10)}%;background:${renk(c)}"></div>
        <div class="aralik-isaret" data-s="isaret" style="left:${yuzde(c.npv_tl)}%"></div>
      </div>
      <div class="aralik-yazi">${dl("Olası aralık", "Likely range")} <b>${fmt(c.npv_p10)} – ${fmt(c.npv_p90)}</b> ${birim}</div>
      <div class="aralik-lejant">
        <span><i class="al-cizgi"></i>${t("liste_ak_deger")}</span>
        <span><i class="al-bant" style="background:${renk(c)}"></i>${dl(`${ON_BIN} senaryonun %80'i`, `80% of the ${ON_BIN} scenarios`)}</span>
      </div>
    </div>`;
}

// ---- senaryo testi: varsayimlar degisirse NPV ----------------------
// proje/scripts/npv_hesabi.py ile ayni hesap (reel TL, 25 yil, bozunma %0,5/yil, isletme gideri yatirimin %1,5'i/yil,
// 13. yil evirici yenileme %8). Taban varsayimlarla 848 catinin hepsinde sitedeki NPV ile tutuyor (en buyuk fark %0,003).
// Kaydirici sinirlari Monte Carlo araliklari (model_verisi/ekonomi/npv_varsayimlar.csv).
const NPV_SABIT = { omur: 25, bozunma: 0.005, om: 0.015, evirici_yil: 13, evirici: 0.08 };
const KUR = { taban: 50.07, alt: 46, ust: 56 };
const ISKONTO = { taban: 8, alt: 5, ust: 12 };
function capexAralik(kwp) {
  if (kwp < 100) return { taban: 550, alt: 450, ust: 850 };
  if (kwp < 1000) return { taban: 500, alt: 400, ust: 750 };
  return { taban: 450, alt: 380, ust: 650 };
}
function tarifeAralik(tarife) { // abone grubu catinin tarifesinden anlasilir
  const gruplar = [{ taban: 334.7015, alt: 285, ust: 405 }, { taban: 369.9352, alt: 315, ust: 445 }, { taban: 493.0369, alt: 420, ust: 600 }];
  const g = gruplar.reduce((a, b) => (Math.abs(b.taban - tarife) < Math.abs(a.taban - tarife) ? b : a));
  return { ...g, taban: tarife };
}
function npvHesapla(kwp, kwhYil, p) {
  const c0 = kwp * p.capex * p.kur, r = p.iskonto / 100, om = c0 * NPV_SABIT.om;
  let npv = -c0, birikim = -c0, geri = null;
  for (let yil = 1; yil <= NPV_SABIT.omur; yil++) {
    let akis = kwhYil * Math.pow(1 - NPV_SABIT.bozunma, yil - 1) * (p.tarife / 100) - om;
    if (yil === NPV_SABIT.evirici_yil) akis -= c0 * NPV_SABIT.evirici;
    npv += akis / Math.pow(1 + r, yil);
    birikim += akis;
    if (geri === null && birikim >= 0) geri = yil;
  }
  return { npv, yatirim: c0, geri };
}
const SENARYO_ALAN = [
  { k: "capex", ad: () => dl("Yatırım maliyeti", "Investment cost"), birim: "USD/kWp", adim: 5, d: 0, aralik: (c) => capexAralik(c.kwp) },
  { k: "kur", ad: () => dl("Döviz kuru", "Exchange rate"), birim: "TL/USD", adim: 0.1, d: 2, aralik: () => KUR },
  { k: "tarife", ad: () => dl("Elektrik tarifesi", "Electricity tariff"), birim: () => dl("kr/kWh", "kuruş/kWh"), adim: 0.5, d: 1, aralik: (c) => tarifeAralik(c.tarife_kr_kwh) },
  { k: "iskonto", ad: () => dl("Reel iskonto", "Real discount rate"), birim: "%", adim: 0.5, d: 1, aralik: () => ISKONTO },
];
const senaryoYaz = (v, d, birim) => (birim === "%" ? yuzde(v, d) : `${tr(v, d)} ${birim}`);
function senaryoHtml(c) {
  if (c.kwh_yil == null || c.tarife_kr_kwh == null) return "";
  const satirlar = SENARYO_ALAN.map((a) => {
    const r = a.aralik(c), birim = typeof a.birim === "function" ? a.birim() : a.birim;
    return `<label class="s-satir">
        <span class="s-ad">${a.ad()}</span><output data-k="${a.k}">${senaryoYaz(r.taban, a.d, birim)}</output>
        <input type="range" data-k="${a.k}" data-taban="${r.taban}" data-d="${a.d}" data-birim="${birim}"
          min="${r.alt}" max="${r.ust}" step="${a.adim}" value="${r.taban}">
        <span class="s-uc">${tr(r.alt, a.d)}</span><span class="s-uc">${tr(r.ust, a.d)}</span>
      </label>`;
  }).join("");
  return `<details class="d-senaryo" data-kwp="${c.kwp}" data-kwh="${c.kwh_yil}" data-npv="${c.npv_tl}" data-geri="${c.geri_odeme_yil}" data-yatirim="${c.yatirim_tl}">
      <summary><span>${dl("Varsayımlar değişirse?", "What if the assumptions change?")}</span><small>${dl("Senaryo testi", "Scenario test")}</small></summary>
      <p class="s-acikla">${dl("Kaydırıcıyı oynatın: NPV, yatırım ve geri ödeme bu çatı için yeniden hesaplanır. Sınırlar Monte Carlo aralıklarıdır.",
        "Move a slider: NPV, investment and payback are recalculated for this roof. The limits are the Monte Carlo ranges.")}</p>
      ${satirlar}
      <p class="s-acikla s-not">${dl(`Olası aralık, bütün girdilerin birlikte değiştiği ${ON_BIN} senaryodan gelir; burada yalnız seçtiğiniz değerler değişir, diğer varsayımlar tabanda kalır.`,
        `The likely range comes from ${ON_BIN} scenarios in which all inputs vary together; here only the values you choose change and the other assumptions stay at base.`)}</p>
      <button type="button" class="s-sifirla" hidden>${dl("Taban varsayımlara dön", "Back to base assumptions")}</button>
    </details>`;
}
function senaryoGuncelle(kutu) {
  const kart = kutu.parentElement;
  const p = {};
  let degisti = false;
  kutu.querySelectorAll("input[type=range]").forEach((g) => {
    const taban = Number(g.dataset.taban), adim = Number(g.step), v = Number(g.value);
    // kaydirici adima yuvarlar; tabana en yakin konumdaysa tam taban degeri kullanilir (sitedeki NPV ile ayni cikar)
    const tabanda = Math.abs(v - taban) < adim / 2 + 1e-9;
    p[g.dataset.k] = tabanda ? taban : v;
    if (!tabanda) degisti = true;
    kutu.querySelector(`output[data-k="${g.dataset.k}"]`).textContent = senaryoYaz(p[g.dataset.k], Number(g.dataset.d), g.dataset.birim);
    g.classList.toggle("degisti", !tabanda);
  });
  const taban = { npv: Number(kutu.dataset.npv), yatirim: Number(kutu.dataset.yatirim), geri: Number(kutu.dataset.geri) };
  const h = degisti ? npvHesapla(Number(kutu.dataset.kwp), Number(kutu.dataset.kwh), p) : taban;
  const [sayi, birim] = para(h.npv);
  kart.querySelector('[data-s="npv"]').innerHTML = `${sayi}<small>${birim}</small>`;
  const fark = kart.querySelector('[data-s="fark"]');
  fark.hidden = !degisti;
  if (degisti) {
    const f = h.npv - taban.npv, [fs, fb] = para(Math.abs(f));
    fark.textContent = `${f < 0 ? "−" : "+"}${fs} ${fb}`;
    fark.classList.toggle("eksi", f < 0);
  }
  kart.querySelector('[data-s="yatirim"]').textContent = tl(h.yatirim);
  kart.querySelector('[data-s="geri"]').textContent = h.geri == null
    ? dl(`${NPV_SABIT.omur} yılda ödemiyor`, `not within ${NPV_SABIT.omur} years`) : `${h.geri} ${dl("yıl", "years")}`;
  const ar = kart.querySelector(".aralik"), isaret = kart.querySelector('[data-s="isaret"]');
  if (ar && isaret) {
    const alt = Number(ar.dataset.alt), ust = Number(ar.dataset.ust);
    isaret.style.left = Math.max(0, Math.min(100, ((h.npv - alt) / (ust - alt)) * 100)) + "%";
    isaret.classList.toggle("senaryo", degisti);
  }
  kutu.querySelector(".s-sifirla").hidden = !degisti;
}
document.addEventListener("input", (e) => {
  const kutu = e.target.closest?.(".d-senaryo");
  if (kutu && e.target.type === "range") senaryoGuncelle(kutu);
});
document.addEventListener("click", (e) => {
  const b = e.target.closest?.(".s-sifirla");
  if (!b) return;
  const kutu = b.closest(".d-senaryo");
  kutu.querySelectorAll("input[type=range]").forEach((g) => (g.value = g.dataset.taban));
  senaryoGuncelle(kutu);
});

function notlar(c) {
  // cati siniri kaynagi (elle / SAM) kullaniciya gosterilmez (2026-12-01)
  if (!uygunMu(c)) return "";
  return `<div class="d-not">${dl("Elektrik fiyatı", "Electricity price")} ${tr(c.tarife_kr_kwh, 1)} ${dl("kr/kWh", "kuruş/kWh")}.</div>`;
}

// ---- gostergeler ----------------------------------------------------
function ozetToplam(grup) {
  const turler = grup ? GRUP_TURLER[grup] || [] : null;
  const satirlar = ozetVeri.satirlar.filter((s) => !turler || turler.includes(s.tur));
  const top = (a) => satirlar.reduce((t, s) => t + Number(s[a] || 0), 0);
  return { cati: top("cati"), uygun: top("uygun_cati"), mwp: top("mwp"), gwh: top("gwh_yil"), npv: top("npv_milyon_tl") * 1e6 };
}

function girisGostergeleri() {
  const t = ozetToplam("");
  const [npvS, npvB] = para(t.npv);
  document.getElementById("h-cati").innerHTML = `${tr(t.uygun)}<small>/ ${tr(t.cati)}</small>`;
  document.getElementById("h-mwp").innerHTML = `${tr(t.mwp, 1)}<small>MWp</small>`;
  document.getElementById("h-gwh").innerHTML = `${tr(t.gwh, 1)}<small>${dl("GWh/yıl", "GWh/yr")}</small>`;
  document.getElementById("h-npv").innerHTML = `${npvS}<small>${npvB}</small>`;
  payCubuklari();
}

// oneri 2: her rakamin altinda neyin payindan olustugu (veriden hesaplanir)
function payCiz(hedef, parcalar) {
  const top = parcalar.reduce((t, x) => t + x.d, 0) || 1;
  const p = parcalar.filter((x) => x.d > 0);
  document.getElementById(hedef).innerHTML =
    `<div class="g-pay-cubuk">${p.map((x) => `<i style="width:${(x.d / top) * 100}%;background:${x.renk}"></i>`).join("")}</div>
     <div class="g-pay-yazi">${p.map((x) => `<span><i style="background:${x.renk}"></i>${x.ad} <b>${x.yazi ?? yuzde((x.d / top) * 100)}</b></span>`).join("")}</div>`;
}
function payCubuklari() {
  const say = { panel_yok: 0, kismi_panel_dusuldu: 0, tam_dolu: 0 };
  tumVeri.features.forEach((f) => { say[f.properties.panel_durumu]++; });
  payCiz("p-cati", [
    { ad: dl("Panelsiz", "No panels"), d: say.panel_yok, yazi: tr(say.panel_yok), renk: "#fbbf24" },
    { ad: dl("Kısmi panel", "Partly panelled"), d: say.kismi_panel_dusuldu, yazi: tr(say.kismi_panel_dusuldu), renk: "#7cb342" },
    { ad: dl("Dolu", "Fully panelled"), d: say.tam_dolu, yazi: tr(say.tam_dolu), renk: GES_RENK },
  ]);
  const grupTop = (alan) => {
    const g = { sanayi: 0, kamu: 0, diger: 0 };
    ozetVeri.satirlar.forEach((s) => {
      const k = s.tur === "sanayi" ? "sanayi" : GRUP_TURLER.kamu.includes(s.tur) ? "kamu" : "diger";
      g[k] += Number(s[alan] || 0);
    });
    return [
      { ad: dl("Sanayi", "Industrial"), d: g.sanayi, renk: GRUP_RENK.sanayi },
      { ad: dl("Kamu", "Public"), d: g.kamu, renk: "#38bdf8" },
      { ad: dl("Diğer", "Other"), d: g.diger, renk: GRUP_RENK.diger },
    ];
  };
  payCiz("p-mwp", grupTop("mwp"));
  payCiz("p-gwh", grupTop("gwh_yil"));
  payCiz("p-npv", grupTop("npv_milyon_tl"));
}

// oneri 1: karsilama gorseli. Catilarin kendi sekilleri NPV rengiyle cizilir
// (ayni veri, ayni renk skalasi; disaridan gorsel yok).
function girisGorseli(animasyon = true) {
  const kap = document.getElementById("giris-gorsel");
  const cv = kap.querySelector("canvas");
  if (!cv) return; // giris artik hazir uydu gorseli kullaniyor
  const G = kap.clientWidth, Y = kap.clientHeight;
  if (!G || !Y) return;
  const oran = window.devicePixelRatio || 1;
  cv.width = G * oran; cv.height = Y * oran;
  const ctx = cv.getContext("2d");
  ctx.setTransform(oran, 0, 0, oran, 0, 0);

  const halkalar = (geo) => (geo.type === "Polygon" ? [geo.coordinates] : geo.coordinates);
  // cekirdek alan: OSB'nin yogun kismi (daginik kamu binalari kirpilir)
  const merkez = [], hepsi = [];
  tumVeri.features.forEach((f) => {
    const dis = halkalar(f.geometry)[0][0];
    const x = dis.reduce((t, c) => t + c[0], 0) / dis.length, y = dis.reduce((t, c) => t + c[1], 0) / dis.length;
    merkez.push([x, y]); hepsi.push(f);
  });
  const yuzde = (d, q) => { const s = [...d].sort((a, b) => a - b); return s[Math.floor(q * (s.length - 1))]; };
  const xs = merkez.map((m) => m[0]), ys = merkez.map((m) => m[1]);
  const x0 = yuzde(xs, 0.04), x1 = yuzde(xs, 0.96), y0 = yuzde(ys, 0.04), y1 = yuzde(ys, 0.96);
  const kx = Math.cos(((y0 + y1) / 2) * Math.PI / 180);
  const genis = (x1 - x0) * kx, yuksek = y1 - y0;
  const olcek = Math.min((G * 0.92) / genis, (Y * 1.05) / yuksek);
  const ox = G - genis * olcek - G * 0.02, oy = (Y - yuksek * olcek) / 2;
  const px = (c) => [ox + (c[0] - x0) * kx * olcek, oy + (y1 - c[1]) * olcek];

  // dusuk NPV once, yuksek NPV en ustte cizilir
  const sirali = hepsi.sort((a, b) => (a.properties.npv_tl ?? -1) - (b.properties.npv_tl ?? -1));
  const ciz = (f) => {
    ctx.beginPath();
    halkalar(f.geometry).forEach((poli) => poli.forEach((halka) => {
      halka.forEach((c, i) => { const [x, y] = px(c); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.closePath();
    }));
    const r = renk(f.properties);
    ctx.fillStyle = r; ctx.shadowColor = r; ctx.shadowBlur = f.properties.panel_durumu === "tam_dolu" ? 0 : 8;
    ctx.globalAlpha = f.properties.panel_durumu === "tam_dolu" ? 0.45 : 0.95;
    ctx.fill();
  };
  ctx.clearRect(0, 0, G, Y);
  const azHareket = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!animasyon || azHareket) { sirali.forEach(ciz); return; }
  let i = 0;
  const parca = Math.ceil(sirali.length / 60); // ~1 saniyede tum catilar belirir
  (function adim() {
    for (const son = Math.min(i + parca, sirali.length); i < son; i++) ciz(sirali[i]);
    if (i < sirali.length) requestAnimationFrame(adim);
  })();
}
let gorselZamani = null;
window.addEventListener("resize", () => {
  clearTimeout(gorselZamani);
  gorselZamani = setTimeout(() => tumVeri && girisGorseli(false), 200);
});

function aracOzeti() {
  const t = ozetToplam(durum.grup);
  document.getElementById("arac-ozet").innerHTML =
    `<span class="arac-ozet-etiket">${dl("Gösterilen", "Shown")}</span><span><b>${tr(t.uygun)}</b>${dl("uygun çatı", "suitable roofs")}</span><span><b>${tr(t.mwp, 1)}</b>MWp</span><span><b>${para(t.npv)[0]}</b>${para(t.npv)[1]}</span>`;
}

function lejantCiz() {
  document.getElementById("lejant-serit").innerHTML = SINIFLAR.map((s) => `<i style="background:${s.renk}"></i>`).join("");
  document.getElementById("lejant-etiket").innerHTML = SINIF_ETIKET.map((e) => `<span>${e}</span>`).join("");
}

// ---- oncelik listesi ------------------------------------------------
// Tek tablo: her satirda olasi aralik (P10-P90, senaryolarin %80'i) bandi ve hesaplanan deger noktasi.
// Butun satirlar ayni eksende: catilar gozle karsilastirilabilir.
const OLCUTLER = {
  npv: {
    birim: BIRIM.milyon, bol: 1e6, d: 1, deger: (c) => c.npv_tl, alt: (c) => c.npv_p10, ust: (c) => c.npv_p90,
    aciklama: dl("25 yılda bugünkü parayla net kazanç", "Net gain over 25 years in today's money"),
  },
  npv_kwp: {
    birim: dl("bin TL / kWp", "thousand TL / kWp"), bol: 1e3, d: 1, deger: (c) => c.npv_tl / c.kwp, alt: (c) => c.npv_p10 / c.kwp, ust: (c) => c.npv_p90 / c.kwp,
    aciklama: dl("Kurulan her kWp panelin getirisi", "Return on each installed kWp of panels"),
  },
  uretim: {
    birim: dl("GWh / yıl", "GWh / yr"), bol: 1e6, d: 2, deger: (c) => c.kwh_yil, alt: null, ust: null,
    aciklama: dl("Bir yılda üretilecek elektrik", "Electricity generated in a year"),
  },
};
const LISTE_ADIM = 25, LISTE_EN_COK = 100;
let listeVeri = [];
let listeOlcut = "npv";
let listeLimit = LISTE_ADIM;
let listeIstek = 0;

// sira saglamligi: 10.000 senaryoda listede kalma orani -> 0-3 nokta
const saglamNokta = (oran) => (oran >= 0.9 ? 3 : oran >= 0.6 ? 2 : oran >= 0.3 ? 1 : 0);

function potansiyelliSayisi() {
  if (!tumVeri) return 0;
  return tumVeri.features.filter((f) => f.properties.sira_npv != null && (!durum.grup || f.properties.grup === durum.grup)).length;
}

// ayni kurumun birden fazla catisi listede varsa "(çatı 2)" gibi ayrilir
function listeAdlari(liste) {
  const toplam = new Map(), sayac = new Map();
  liste.forEach((c) => c.kurum_ad && toplam.set(c.kurum_ad, (toplam.get(c.kurum_ad) || 0) + 1));
  return liste.map((c) => {
    if (!c.kurum_ad) return `${TUR_AD[c.tur]} ${c.cati_id}`;
    if (toplam.get(c.kurum_ad) < 2) return c.kurum_ad;
    const n = (sayac.get(c.kurum_ad) || 0) + 1;
    sayac.set(c.kurum_ad, n);
    return `${c.kurum_ad} (${dl("çatı", "roof")} ${n})`;
  });
}

async function listeCiz() {
  const g = durum.grup, o = OLCUTLER[listeOlcut];
  const istek = ++listeIstek;
  const baslik = EN
    ? { "": "Priority ranking", sanayi: "Industrial priority ranking", kamu: "Public priority ranking" }
    : { "": "Öncelik sıralaması", sanayi: "Sanayi öncelik sırası", kamu: "Kamu öncelik sırası" };
  document.getElementById("liste-baslik").textContent = baslik[g] || baslik[""];
  document.getElementById("liste-olcut-aciklama").textContent = o.aciklama;
  document.querySelectorAll("#liste-olcut button").forEach((b) => b.classList.toggle("secili", b.dataset.olcut === listeOlcut));
  const npvMi = listeOlcut === "npv";
  document.getElementById("liste-aciklama").innerHTML = o.alt
    ? `<span><i class="ak-cubuk"></i>${dl("olası aralık", "likely range")}</span><span><i class="ak-nokta"></i>${dl("hesaplanan", "calculated")}</span>` +
      (npvMi ? `<span><b class="ak-saglam">%</b>${dl(`${ORAN_KISA[g] || ORAN_KISA[""]} kalma`, `share ${ORAN_KISA[g] || ORAN_KISA[""]}`)}</span>` : "")
    : `<span><i class="ak-cubuk dolu"></i>${dl("yıllık üretim", "annual generation")}</span>`;

  const yol = `/api/siralama?olcut=${listeOlcut}&limit=${listeLimit}` + (g === "sanayi" || g === "kamu" ? "&grup=" + g : "");
  const liste = await getir(yol);
  if (istek !== listeIstek) return; // bu arada filtre/olcut degisti
  listeVeri = liste;
  const adlar = listeAdlari(liste);

  const v = (c) => o.deger(c) / o.bol;
  const enAz = Math.min(0, ...liste.map((c) => (o.alt ? o.alt(c) / o.bol : 0)));
  const enCok = Math.max(1e-9, ...liste.map((c) => Math.max(v(c), o.ust ? o.ust(c) / o.bol : 0)));
  const adim = adimSec(enCok - enAz, 4);
  const olcekAlt = Math.floor(enAz / adim) * adim, olcekUst = enCok * 1.02; // eksen en buyuk degerde biter, bos alan kalmaz
  const konum = (x) => ((x - olcekAlt) / (olcekUst - olcekAlt)) * 100;
  const tikler = [];
  for (let t = olcekAlt; t <= olcekUst + adim * 1e-6; t += adim) tikler.push(t);
  const ondalik = adim < 1 ? (adim < 0.1 ? 2 : 1) : 0;

  const eksen = `<li class="ls-eksen" aria-hidden="true"><span></span><span class="ls-eksen-iz">
      ${tikler.map((t) => `<span style="left:${konum(t)}%">${tr(t, ondalik)}</span>`).join("")}
      <em>${o.birim}</em></span><span></span></li>`;

  const ol = document.getElementById("liste");
  ol.innerHTML = eksen + liste.map((c, i) => {
    const oran = g ? c.grup_ilk_orani : c.ilk100_orani;
    const n = saglamNokta(oran);
    const grup = c.grup === "kamu" ? "kamu" : c.grup === "sanayi" ? "sanayi" : "diger";
    const iz = o.alt
      ? `<i class="ls-bant" style="left:${konum(o.alt(c) / o.bol)}%;width:${konum(o.ust(c) / o.bol) - konum(o.alt(c) / o.bol)}%"></i>
         <i class="ls-nokta" style="left:${konum(v(c))}%"></i>`
      : `<i class="ls-cubuk" style="width:${konum(v(c))}%"></i>`;
    const kisa = [c.kurum_ad ? TUR_AD[c.tur] : null, guc(c.kwp), dl(`${c.geri_odeme_yil} yılda geri öder`, `pays back in ${c.geri_odeme_yil} years`)].filter(Boolean).join(" · ");
    const meta = `${dl("olası NPV", "likely NPV")} ${aralikYazi(c.npv_p10, c.npv_p90)}`;
    return `<li data-id="${c.cati_id}" class="g-${grup}${c.cati_id === seciliId ? " secili" : ""}" tabindex="0">
      <span class="sira-no">${i + 1}</span>
      <span class="ls-ad"><i class="ls-grup" title="${grup === "kamu" ? dl("Kamu", "Public") : grup === "sanayi" ? dl("Sanayi", "Industrial") : dl("Diğer", "Other")}"></i>${kacis(adlar[i])}</span>
      <b class="ls-deger">${tr(v(c), o.d)}</b>
      <span class="ls-kisa">${kisa}</span>
      <span class="ls-iz">${iz}</span>
      <span class="ls-saglam s${n}" title="${npvMi ? `${dl(`${ORAN_KISA[g] || ORAN_KISA[""]} kalma oranı`, `Share of scenarios ${ORAN_KISA[g] || ORAN_KISA[""]}`)}: ${yuzde(oran * 100)} (${ON_BIN} ${dl("senaryo", "scenarios")})` : ""}">${npvMi ? yuzde(oran * 100) : ""}</span>
      <span></span>
      <span class="ls-meta">${meta}</span>
    </li>`;
  }).join("");

  ol.querySelectorAll("li[data-id]").forEach((li) => {
    const id = Number(li.dataset.id);
    li.addEventListener("click", () => catiSec(id, true));
    li.addEventListener("keydown", (e) => { if (e.key === "Enter") catiSec(id, true); });
    li.addEventListener("mouseenter", () => haritadaParlat(id, true));
    li.addEventListener("mouseleave", () => haritadaParlat(id, false));
  });

  const toplamSayi = potansiyelliSayisi();
  const dahaVar = liste.length === listeLimit && listeLimit < LISTE_EN_COK && liste.length < toplamSayi;
  document.getElementById("liste-alt-bilgi").innerHTML =
    `<span><b>${tr(liste.length)}</b> / ${tr(toplamSayi)} ${dl("çatı", "roofs")}</span>` +
    (dahaVar ? `<button type="button" id="liste-daha">${dl(`${LISTE_ADIM} çatı daha göster`, `Show ${LISTE_ADIM} more roofs`)}</button>` : "");
  document.getElementById("liste-daha")?.addEventListener("click", () => { listeLimit += LISTE_ADIM; listeCiz(); });
}

// listedeki satirin uzerine gelince haritadaki cati parlar
function haritadaParlat(id, acik) {
  const k = katmanlar.get(id);
  if (!k || id === seciliId) return;
  for (const kat of [k.poligon, k.nokta]) {
    if (acik) { kat.setStyle({ weight: 3, color: SECIM_RENK, opacity: 1 }); kat.bringToFront(); }
    else kat.setStyle(kat === k.poligon ? poligonStili(k.p) : noktaStili(k.p));
  }
}

// haritadaki cati secilince listede kendi satirina kaydir (sayfa kaymaz, yalniz liste)
function listedeGoster(id) {
  const ol = document.getElementById("liste");
  const li = ol.querySelector(`li[data-id="${id}"]`);
  if (!li) return;
  const hedef = li.offsetTop - ol.clientHeight / 2 + li.offsetHeight / 2;
  ol.scrollTo({ top: Math.max(0, hedef), behavior: "smooth" });
}

document.querySelectorAll("#liste-olcut button").forEach((b) =>
  b.addEventListener("click", () => { listeOlcut = b.dataset.olcut; listeLimit = LISTE_ADIM; listeCiz(); })
);

function filtreUygula(grup, gesGoster = durum.gesGoster, uygunDegilGoster = durum.uygunDegilGoster) {
  durum.grup = grup;
  durum.gesGoster = gesGoster;
  durum.uygunDegilGoster = uygunDegilGoster;
  document.getElementById("uygun-degil-goster").checked = uygunDegilGoster;
  document.querySelectorAll("#grup-secim button").forEach((x) => x.classList.toggle("secili", x.dataset.grup === grup));
  document.getElementById("ges-goster").checked = gesGoster;
  catilariCiz();
  aracOzeti();
  listeLimit = LISTE_ADIM;
  listeCiz();
}

document.querySelectorAll("#grup-secim button").forEach((b) =>
  b.addEventListener("click", () => {
    detayKapat();
    vurgu = null;
    document.getElementById("vurgu-cip").hidden = true;
    filtreUygula(b.dataset.grup);
    if (poligonKatmani.getLayers().length) sigdir(poligonKatmani.getBounds(), true, 16);
  })
);
document.getElementById("ges-goster").addEventListener("change", (e) => filtreUygula(durum.grup, e.target.checked));
document.getElementById("uygun-degil-goster").addEventListener("change", (e) => filtreUygula(durum.grup, durum.gesGoster, e.target.checked));

// ---- vurgu ----------------------------------------------------------
// haritada bir grup catiyi vurgular; etiket ustteki bilgi cipinde gosterilir
function vurguAyarla(idler, etiket = "") {
  vurgu = idler && idler.length ? new Set(idler) : null;
  if (vurgu && (durum.grup || !durum.gesGoster || !durum.uygunDegilGoster)) filtreUygula("", true, true); // vurgulananlarin hepsi gorunsun
  stilleriYenile();
  const cip = document.getElementById("vurgu-cip");
  cip.hidden = !vurgu;
  if (vurgu) document.getElementById("vurgu-yazi").innerHTML = etiket || dl(`<b>${tr(vurgu.size)}</b> çatı vurgulandı`, `<b>${tr(vurgu.size)}</b> roofs highlighted`);
  if (!vurgu) return;
  const sinir = L.latLngBounds([]);
  vurgu.forEach((id) => { const k = katmanlar.get(id); if (k) sinir.extend(k.poligon.getBounds()); });
  if (sinir.isValid()) setTimeout(() => sigdir(sinir, true, 17), 80);
}
document.getElementById("vurgu-kaldir").addEventListener("click", () => vurguAyarla(null));

// ---- analiz ---------------------------------------------------------
const aIpucu = document.getElementById("a-ipucu");
const SVG = "http://www.w3.org/2000/svg";
let analizVeri = null;
let analizGrup = "";
let butceOlcut = "npv";

const adi = (c) => c.kurum_ad || `${TUR_AD[c.tur]} ${c.cati_id}`;
// dar yerlerde uzun kurum adlarini kisaltir (tam ad ipucunda kalir)
const KISALTMA = [["İzmir Kâtip Çelebi Üniversitesi", "İKÇÜ"], ["Eğitim ve Araştırma Hastanesi", "EAH"], ["Devlet Hastanesi", "DH"],
  ["İzmir Kâtip Çelebi University", "IKCU"], ["Training and Research Hospital", "TRH"]];
const kisaAd = (ad) => KISALTMA.reduce((a, [uzun, kisa]) => a.replace(uzun, kisa), ad);
const ort = (dizi, f) => dizi.reduce((t, x) => t + f(x), 0) / Math.max(dizi.length, 1);
const toplam = (dizi, f) => dizi.reduce((t, x) => t + f(x), 0);
const analizSatirlari = () => analizVeri.filter((c) => !analizGrup || c.grup === analizGrup);
const oranAl = (c) => (analizGrup ? c.grup_ilk_orani : c.ilk100_orani);

function ipucuGoster(e, html) {
  aIpucu.innerHTML = html;
  aIpucu.hidden = false;
  const g = aIpucu.offsetWidth, y = aIpucu.offsetHeight;
  const x = e.clientX + 14 + g > window.innerWidth ? e.clientX - g - 14 : e.clientX + 14;
  const yy = e.clientY + 14 + y > window.innerHeight ? e.clientY - y - 14 : e.clientY + 14;
  aIpucu.style.left = x + "px";
  aIpucu.style.top = yy + "px";
}
const ipucuGizle = () => { aIpucu.hidden = true; };
window.addEventListener("scroll", ipucuGizle, { passive: true });

// SVG oge olusturma yardimcisi
function el(ad, nitelik = {}, metin) {
  const e = document.createElementNS(SVG, ad);
  for (const [k, v] of Object.entries(nitelik)) e.setAttribute(k, v);
  if (metin !== undefined) e.textContent = metin;
  return e;
}

// eksen icin yuvarlak adim
function adimSec(enBuyuk, hedef = 5) {
  const ham = enBuyuk / hedef;
  const us = Math.pow(10, Math.floor(Math.log10(ham)));
  return [1, 2, 2.5, 5, 10].map((k) => k * us).find((a) => a >= ham);
}

document.querySelectorAll("#analiz-grup button").forEach((b) =>
  b.addEventListener("click", () => { analizGrup = b.dataset.grup; analiziCiz(); })
);

function analiziCiz() {
  document.querySelectorAll("#analiz-grup button").forEach((b) => b.classList.toggle("secili", b.dataset.grup === analizGrup));
  bulgulariCiz();
  butceAyarla();
  paretoCiz();
  tornadoCiz();
  geriOdemeCiz();
}

// -- bulgu kartlari: hepsi veriden hesaplanir
function bulgulariCiz() {
  const s = analizSatirlari();
  const npvToplam = toplam(s, (c) => c.npv_tl);
  const sirali = [...s].sort((a, b) => b.npv_tl - a.npv_tl);
  let birikim = 0, yari = 0;
  for (const c of sirali) { birikim += c.npv_tl; yari++; if (birikim >= npvToplam / 2) break; }
  const karli = s.filter((c) => c.p_npv_poz >= 0.9).length;
  const saglam = s.filter((c) => oranAl(c) >= 0.9).length;
  const liste = ORAN_KISA[analizGrup] || ORAN_KISA[""];
  const catiK = dl("çatı", "roofs");

  // mini gorsel 1: birikimli NPV egrisi, yari noktasi isaretli
  const W = 96, H = 44;
  let b2 = 0;
  const pay = [0, ...sirali.map((c) => (b2 += c.npv_tl) / npvToplam)];
  const adimN = Math.max(1, Math.floor(pay.length / 60));
  const nk = pay.filter((_, i) => i % adimN === 0 || i === pay.length - 1)
    .map((p, j, a) => `${((j / (a.length - 1)) * W).toFixed(1)},${(H - 2 - p * (H - 6)).toFixed(1)}`);
  const yx = (yari / s.length) * W, yy = H - 2 - 0.5 * (H - 6);
  const mini1 = `<svg class="bulgu-mini" viewBox="0 0 ${W} ${H}" aria-hidden="true">
    <path d="M0,${H - 2} L${nk.join(" L")} L${W},${H - 2} Z" fill="url(#mini-dolgu)"/>
    <path class="mini-cizgi" pathLength="1" d="M${nk.join(" L")}" fill="none" stroke="#ea580c" stroke-width="2" stroke-linejoin="round"/>
    <line x1="${yx}" x2="${yx}" y1="${yy}" y2="${H - 2}" stroke="#fdba74" stroke-dasharray="2 2"/>
    <circle cx="${yx}" cy="${yy}" r="3.5" fill="#ea580c" stroke="#fff" stroke-width="1.5"/></svg>`;

  // mini gorsel 2: karli kalan catilarin payi (halka)
  const oranK = s.length ? karli / s.length : 0, r = 17, cevre = 2 * Math.PI * r;
  const mini2 = `<svg class="bulgu-mini halka" viewBox="0 0 44 44" aria-hidden="true">
    <circle cx="22" cy="22" r="${r}" fill="none" stroke="#fde7d4" stroke-width="6"/>
    <circle class="mini-halka" cx="22" cy="22" r="${r}" fill="none" stroke="url(#mini-gunes)" stroke-width="6" stroke-linecap="round"
      stroke-dasharray="${(oranK * cevre).toFixed(1)} ${cevre.toFixed(1)}" style="--cevre:${cevre.toFixed(1)}" transform="rotate(-90 22 22)"/>
    <text x="22" y="25.5" text-anchor="middle">${yuzde(oranK * 100)}</text></svg>`;

  // mini gorsel 3: esik rozeti (listelerdeki yesil yuzdeyle ayni dil)
  const mini3 = `<div class="bulgu-mini seviye" aria-hidden="true"><b>${dl("%90+", "90%+")}</b><small>${dl("senaryoda", "of scenarios")}</small></div>`;

  document.getElementById("a-bulgular").innerHTML = `
    <svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
      <linearGradient id="mini-dolgu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f97316" stop-opacity=".28"/><stop offset="1" stop-color="#f97316" stop-opacity="0"/></linearGradient>
      <linearGradient id="mini-gunes" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fcd34d"/><stop offset="1" stop-color="#f97316"/></linearGradient>
    </defs></svg>
    <div class="bulgu">
      <div class="bulgu-ust"><div><div class="bulgu-etiket">${dl("Yoğunlaşma", "Concentration")}</div>
      <div class="bulgu-deger"><span data-sayac="${yari}">${tr(yari)}</span><small>${catiK}</small></div></div>${mini1}</div>
      <div class="bulgu-metin">${dl(`Toplam NPV'nin yarısını tek başına oluşturuyor. Bu, ${tr(s.length)} çatının yalnızca %${tr((yari / s.length) * 100, 0)} kadarı.`,
        `These roofs alone make up half of the total NPV. That is only ${tr((yari / s.length) * 100, 0)}% of the ${tr(s.length)} roofs.`)}</div>
    </div>
    <div class="bulgu">
      <div class="bulgu-ust"><div><div class="bulgu-etiket">${dl(`${ON_BIN} senaryo testi`, `${ON_BIN}-scenario test`)}</div>
      <div class="bulgu-deger"><span data-sayac="${karli}">${tr(karli)}</span><small>/ ${tr(s.length)} ${catiK}</small></div></div>${mini2}</div>
      <div class="bulgu-metin">${dl(`Çatıların %${tr(oranK * 100, 0)} kadarı; maliyet, kur, fiyat ve faiz değiştirilen senaryoların en az %90'ında kârlı kalıyor.`,
        `${tr(oranK * 100, 0)}% of the roofs stay profitable in at least 90% of the scenarios that vary cost, exchange rate, price and interest rate.`)}</div>
    </div>
    <div class="bulgu">
      <div class="bulgu-ust"><div><div class="bulgu-etiket">${dl("Her koşulda öncelikli", "Priority in every scenario")}</div>
      <div class="bulgu-deger"><span data-sayac="${saglam}">${tr(saglam)}</span><small>${catiK}</small></div></div>${mini3}</div>
      <div class="bulgu-metin">${dl(`Senaryoların en az %90'ında ${liste} kalıyor. Varsayımlar değişse de öncelikleri bozulmuyor.`,
        `Stay ${liste} in at least 90% of the scenarios. Their priority holds even when the assumptions change.`)}</div>
    </div>`;
  sayaclariBaslat(document.getElementById("a-bulgular"));
}

// -- kaydirinca canlanma: kartlar belirir, sayilar artar, cubuklar dolar
const hareketAz = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let analizGoruldu = false;
function sayaclariBaslat(kap) {
  if (hareketAz || !analizGoruldu) { if (!analizGoruldu && !hareketAz) kap.querySelectorAll("[data-sayac]").forEach((e) => (e.textContent = "0")); return; }
  kap.querySelectorAll("[data-sayac]").forEach((e) => {
    const hedef = Number(e.dataset.sayac), bas = performance.now(), sure = 900;
    (function ad(t) {
      const k = Math.min(1, (t - bas) / sure), e3 = 1 - Math.pow(1 - k, 3);
      e.textContent = tr(Math.round(hedef * e3));
      if (k < 1) requestAnimationFrame(ad);
    })(bas);
  });
}
const analizBolum = document.getElementById("analiz");
if (!hareketAz) {
  analizBolum.classList.add("anim-hazir");
  const analizGozcu = new IntersectionObserver((girdiler) => {
    girdiler.forEach((g) => {
      if (!g.isIntersecting) return;
      g.target.classList.add("gorunur");
      analizGozcu.unobserve(g.target);
      if (g.target.id === "a-bulgular") { analizGoruldu = true; sayaclariBaslat(g.target); }
    });
  }, { threshold: 0.18 });
  analizBolum.querySelectorAll(".a-bulgular, .a-kart").forEach((k) => analizGozcu.observe(k));
} else analizGoruldu = true;
// yontem hatti: gorununce cizgi soldan dolar, duraklar sirayla yanar
{
  const hat = document.getElementById("hat");
  if (hareketAz) hat.classList.add("yandi");
  else {
    hat.classList.add("anim-hazir");
    const g = new IntersectionObserver((x) => { if (x.some((y) => y.isIntersecting)) { hat.classList.add("yandi"); g.disconnect(); } }, { threshold: 0.25 });
    g.observe(hat);
  }
}

// -- butce senaryosu
const butceGirdi = document.getElementById("butce");
function butceAyarla() {
  const s = analizSatirlari();
  const enFazla = Math.ceil(toplam(s, (c) => c.yatirim_tl) / 25e6) * 25;
  butceGirdi.max = enFazla;
  if (Number(butceGirdi.value) > enFazla) butceGirdi.value = Math.min(500, enFazla);
  document.getElementById("butce-max").textContent = tl(enFazla * 1e6);
  butceHesapla();
}

function butceSecimi() {
  const butce = Number(butceGirdi.value) * 1e6;
  const sirali = [...analizSatirlari()].sort(butceOlcut === "npv"
    ? (a, b) => b.npv_tl - a.npv_tl
    : (a, b) => b.npv_tl / b.yatirim_tl - a.npv_tl / a.yatirim_tl);
  const secilen = [];
  let harcanan = 0;
  for (const c of sirali) { // sirayla ekle, sigmayani atla
    if (harcanan + c.yatirim_tl <= butce) { secilen.push(c); harcanan += c.yatirim_tl; }
  }
  return { butce, secilen, harcanan };
}

function butceHesapla() {
  const { secilen, harcanan } = butceSecimi();
  document.getElementById("butce-yazi").textContent = tr(Number(butceGirdi.value));
  const dolu = ((butceGirdi.value - butceGirdi.min) / (butceGirdi.max - butceGirdi.min)) * 100;
  butceGirdi.style.setProperty("--dolu", dolu.toFixed(1) + "%");
  const dg = document.querySelector(".butce-deger");
  dg.classList.remove("parla"); void dg.offsetWidth; dg.classList.add("parla");
  const [npvS, npvB] = para(toplam(secilen, (c) => c.npv_tl));
  document.getElementById("butce-sonuc").innerHTML = `
    <div><dt>${dl("Çatı", "Roofs")}</dt><dd>${tr(secilen.length)}</dd></div>
    <div><dt>${dl("Kurulu güç", "Capacity")}</dt><dd>${tr(toplam(secilen, (c) => c.kwp) / 1000, 1)}<small>MW</small></dd></div>
    <div><dt>${t("h_uretim")}</dt><dd>${tr(toplam(secilen, (c) => c.kwh_yil) / 1e6, 1)}<small>GWh</small></dd></div>
    <div><dt>${dl("Toplam NPV", "Total NPV")}</dt><dd>${npvS}<small>${npvB.replace(" TL", "")}</small></dd></div>`;
  // harcanan butcenin gruplara dagilimi (ince parcali cubuk)
  const gruplar = ["sanayi", "kamu", "diger"].map((g) => ({
    g, t: toplam(secilen.filter((c) => c.grup === g), (c) => c.yatirim_tl), n: secilen.filter((c) => c.grup === g).length,
  })).filter((x) => x.n);
  const ad = { sanayi: t("sanayi"), kamu: t("kamu"), diger: t("diger") };
  document.getElementById("butce-grup").innerHTML = secilen.length ? `
    <div class="butce-grup-bar">${gruplar.map((x) => `<i style="flex:${x.t};background:${GRUP_RENK[x.g]}"></i>`).join("")}</div>
    <div class="butce-grup-yazi">${gruplar.map((x) => `<span><i style="background:${GRUP_RENK[x.g]}"></i>${ad[x.g]} ${tr(x.n)} ${dl("çatı", "roofs")} · ${tl(x.t)}</span>`).join("")}
      <span style="margin-left:auto">${dl("harcanan", "spent")} ${tl(harcanan)}</span></div>` : `<div class="butce-grup-yazi">${dl("Bu bütçe en küçük yatırıma bile yetmiyor.", "This budget does not cover even the smallest investment.")}</div>`;
}
butceGirdi.addEventListener("input", butceHesapla);
document.querySelectorAll("#butce-olcut button").forEach((b) =>
  b.addEventListener("click", () => {
    butceOlcut = b.dataset.olcut;
    document.querySelectorAll("#butce-olcut button").forEach((x) => x.classList.toggle("secili", x === b));
    butceHesapla();
  })
);
document.getElementById("butce-goster").addEventListener("click", () => {
  const { secilen } = butceSecimi();
  detayKapat();
  haritayaGit(() => vurguAyarla(secilen.map((c) => c.cati_id),
    `${t("bt_baslik")} · <b>${tr(Number(butceGirdi.value))} ${BIRIM.milyon}</b> · ${tr(secilen.length)} ${dl("çatı", "roofs")}`));
});

// -- yogunlasma egrisi (birikimli NPV payi)
function paretoCiz() {
  const kap = document.getElementById("pareto");
  const s = [...analizSatirlari()].sort((a, b) => b.npv_tl - a.npv_tl);
  const n = s.length, npvToplam = toplam(s, (c) => c.npv_tl);
  let birikim = 0;
  const pay = [0, ...s.map((c) => (birikim += c.npv_tl) / npvToplam * 100)];

  const G = 520, Y = 250, sol = 40, sag = 14, ust = 12, alt = 34;
  const x = (i) => sol + (i / n) * (G - sol - sag);
  const y = (p) => ust + (1 - p / 100) * (Y - ust - alt);
  const svg = el("svg", { viewBox: `0 0 ${G} ${Y}`, role: "img", "aria-label": dl("Birikimli NPV payı eğrisi", "Cumulative NPV share curve") });

  const izgara = el("g", { class: "g-izgara" }), eksen = el("g", { class: "g-eksen" });
  for (const p of [0, 25, 50, 75, 100]) {
    izgara.append(el("line", { x1: sol, x2: G - sag, y1: y(p), y2: y(p) }));
    eksen.append(el("text", { x: sol - 8, y: y(p) + 3.5, "text-anchor": "end" }, yuzde(p)));
  }
  const adim = adimSec(n, 4);
  for (let i = 0; i <= n; i += adim) eksen.append(el("text", { x: x(i), y: Y - alt + 16, "text-anchor": "middle" }, tr(i)));
  eksen.append(el("text", { x: (sol + G - sag) / 2, y: Y - 4, "text-anchor": "middle" }, dl("Çatı sayısı (NPV'ye göre sıralı)", "Number of roofs (ranked by NPV)")));
  svg.append(izgara, eksen);

  const nokta = pay.map((p, i) => `${x(i).toFixed(1)},${y(p).toFixed(1)}`);
  const tanim = el("defs"), dg = el("linearGradient", { id: "pareto-dolgu", x1: 0, y1: 0, x2: 0, y2: 1 });
  dg.append(el("stop", { offset: 0, "stop-color": "#f97316", "stop-opacity": 0.24 }), el("stop", { offset: 1, "stop-color": "#fcd34d", "stop-opacity": 0.04 }));
  tanim.append(dg); svg.append(tanim);
  svg.append(el("path", { class: "pareto-alan", d: `M${x(0)},${y(0)} L${nokta.join(" L")} L${x(n)},${y(0)} Z`, fill: "url(#pareto-dolgu)" }));
  svg.append(el("path", { class: "pareto-cizgi", pathLength: 1, d: `M${nokta.join(" L")}`, fill: "none", stroke: "#ea580c", "stroke-width": 2.25, "stroke-linejoin": "round" }));

  // %50 ve %80 esikleri: secici etiket
  for (const esik of [50, 80]) {
    const i = pay.findIndex((p) => p >= esik);
    svg.append(el("line", { x1: x(i), x2: x(i), y1: y(esik), y2: y(0), stroke: "#cbd5e1", "stroke-width": 1 }));
    svg.append(el("circle", { class: "pareto-hale", cx: x(i), cy: y(esik), r: 9, fill: "#f97316", opacity: 0.18 }));
    svg.append(el("circle", { cx: x(i), cy: y(esik), r: 4.5, fill: "#ea580c", stroke: "#fff", "stroke-width": 2 }));
    const sagda = x(i) < G * 0.62;
    svg.append(el("text", { x: x(i) + (sagda ? 9 : -9), y: y(esik) + 4, "text-anchor": sagda ? "start" : "end", class: "g-etiket-metin" },
      dl(`İlk ${tr(i)} çatı → %${esik}`, `Top ${tr(i)} roofs → ${esik}%`)));
  }

  // fareyle gezinme: dikey cizgi + nokta + ipucu
  const cizgi = el("line", { y1: ust, y2: y(0), stroke: "#0f172a", "stroke-width": 1, opacity: 0 });
  const imlec = el("circle", { r: 4.5, fill: "#ea580c", stroke: "#fff", "stroke-width": 2, opacity: 0 });
  const alan = el("rect", { x: sol, y: ust, width: G - sol - sag, height: Y - ust - alt, fill: "transparent" });
  svg.append(cizgi, imlec, alan);
  alan.addEventListener("mousemove", (e) => {
    const r = svg.getBoundingClientRect();
    const vx = ((e.clientX - r.left) / r.width) * G;
    const i = Math.max(1, Math.min(n, Math.round(((vx - sol) / (G - sol - sag)) * n)));
    cizgi.setAttribute("x1", x(i)); cizgi.setAttribute("x2", x(i)); cizgi.setAttribute("opacity", 0.25);
    imlec.setAttribute("cx", x(i)); imlec.setAttribute("cy", y(pay[i])); imlec.setAttribute("opacity", 1);
    ipucuGoster(e, dl(`İlk <b>${tr(i)}</b> çatı<br>Toplam NPV payı <b>%${tr(pay[i], 1)}</b>`, `Top <b>${tr(i)}</b> roofs<br>Share of total NPV <b>${tr(pay[i], 1)}%</b>`) +
      `<br>${tl((pay[i] / 100) * npvToplam)}`);
  });
  alan.addEventListener("mouseleave", () => { cizgi.setAttribute("opacity", 0); imlec.setAttribute("opacity", 0); ipucuGizle(); });
  kap.replaceChildren(svg);
}

// -- duyarlilik (tornado): tek varsayim uclara cekilince 848 uygun catinin toplam NPV'si (milyar TL)
// kaynak: model_verisi/ekonomi/mc_tornado.csv ve mc_ozet.csv (proje/scripts/monte_carlo.py, 848 cati, 2026-11-30)
// [TR ad, EN ad, alt deger, ust deger, NPV (alt), NPV (ust)]
const TORNADO_TABAN = 4.097, MC_OZET = { p10: 0.689, p50: 2.423, p90: 4.407, poz: 96.6 };
const TORNADO = [
  ["Reel iskonto oranı", "Real discount rate", dl("%5", "5%"), dl("%12", "12%"), 6.697, 1.929],
  ["Yatırım maliyeti", "Investment cost", dl("düşük", "low"), dl("yüksek", "high"), 5.065, 1.563],
  ["Elektrik tarifesi", "Electricity tariff", "285 kr", "405 kr", 2.727, 6.043],
  ["Reel fiyat artışı", "Real price growth", dl("−%2/yıl", "−2%/yr"), dl("+%2/yıl", "+2%/yr"), 2.784, 5.776],
  ["Öz tüketim oranı", "Self-consumption", dl("%71", "71%"), dl("%100", "100%"), 1.457, 4.097],
  ["Sistem ömrü", "System lifetime", dl("20 yıl", "20 yrs"), dl("30 yıl", "30 yrs"), 3.461, 4.518],
  ["Döviz kuru", "Exchange rate", "46 TL/$", "56 TL/$", 4.514, 3.489],
];
function tornadoCiz() {
  const kap = document.getElementById("tornado");
  const G = 520, satirY = 34, ust = 8, alt = 30, sol = 150, sag = 16, Y = ust + TORNADO.length * satirY + alt;
  const enK = 0, enB = 7;
  const x = (v) => sol + ((v - enK) / (enB - enK)) * (G - sol - sag);
  const svg = el("svg", { viewBox: `0 0 ${G} ${Y}`, role: "img", "aria-label": dl("Toplam NPV duyarlılığı", "Total NPV sensitivity") });
  const izgara = el("g", { class: "g-izgara" }), eksen = el("g", { class: "g-eksen" });
  for (let v = enK; v <= enB; v++) {
    izgara.append(el("line", { x1: x(v), x2: x(v), y1: ust, y2: Y - alt }));
    eksen.append(el("text", { x: x(v), y: Y - alt + 15, "text-anchor": "middle" }, tr(v)));
  }
  eksen.append(el("text", { x: (sol + G - sag) / 2, y: Y - 2, "text-anchor": "middle" }, dl("Toplam NPV (milyar TL)", "Total NPV (billion TL)")));
  svg.append(izgara, eksen);
  // kotu taraf (tabanin altinda) soluk gri, iyi taraf gunes turuncusu
  TORNADO.forEach(([adTr, adEn, altD, ustD, nAlt, nUst], i) => {
    const yy = ust + i * satirY + satirY / 2, h = 14;
    const kotu = Math.min(nAlt, nUst), iyi = Math.max(nAlt, nUst);
    const kotuD = nAlt < nUst ? altD : ustD, iyiD = nAlt < nUst ? ustD : altD;
    const g = el("g", { class: "tornado-satir" });
    g.append(el("rect", { x: 0, y: yy - satirY / 2, width: G, height: satirY, fill: "transparent" }));
    g.append(el("text", { x: 0, y: yy + 4, class: "g-etiket-metin", style: "font-weight:500" }, EN ? adEn : adTr));
    if (kotu < TORNADO_TABAN) g.append(el("rect", { x: x(kotu), y: yy - h / 2, width: x(TORNADO_TABAN) - x(kotu), height: h, rx: 3, fill: "#cbd5e1" }));
    if (iyi > TORNADO_TABAN) g.append(el("rect", { x: x(TORNADO_TABAN), y: yy - h / 2, width: x(iyi) - x(TORNADO_TABAN), height: h, rx: 3, fill: "#fb923c" }));
    if (kotu < TORNADO_TABAN - 0.05) g.append(el("text", { x: x(kotu) - 5, y: yy + 4, "text-anchor": "end", class: "g-etiket-soluk" }, kotuD));
    if (iyi > TORNADO_TABAN + 0.05) g.append(el("text", { x: x(iyi) + 5, y: yy + 4, class: "g-etiket-soluk" }, iyiD));
    g.addEventListener("mousemove", (e) => ipucuGoster(e, `<b>${EN ? adEn : adTr}</b><br>${kotuD}: ${tr(kotu, 2)} ${dl("milyar TL", "billion TL")}<br>${iyiD}: ${tr(iyi, 2)} ${dl("milyar TL", "billion TL")}`));
    g.addEventListener("mouseleave", ipucuGizle);
    svg.append(g);
  });
  svg.append(el("line", { x1: x(TORNADO_TABAN), x2: x(TORNADO_TABAN), y1: ust - 4, y2: Y - alt, stroke: "#0f172a", "stroke-width": 1.5 }));
  svg.append(el("text", { x: x(TORNADO_TABAN), y: ust - 1, "text-anchor": "middle", class: "g-etiket-metin egri-etiket", style: "font-size:10.5px" },
    dl(`taban ${tr(TORNADO_TABAN, 2)}`, `base ${tr(TORNADO_TABAN, 2)}`)));
  kap.replaceChildren(svg);
  const not = document.createElement("div");
  not.className = "karsi-not";
  not.innerHTML = dl(`Hiçbir varsayım tek başına toplam NPV'yi eksiye düşürmüyor. Hepsi birlikte değiştiğinde (${ON_BIN} senaryo) toplam NPV %80 olasılıkla <b>${tr(MC_OZET.p10, 2)}–${tr(MC_OZET.p90, 2)} milyar TL</b> arasında (ortanca ${tr(MC_OZET.p50, 2)}), senaryoların <b>%${tr(MC_OZET.poz, 1)}</b> kadarında pozitif. Grafikte yer almayan 6 varsayım (engel payı, çatı yönü, bakım, verim kaybı, evirici yenileme oranı ve yılı) toplam NPV'yi 1 milyar TL'den az oynatıyor.${analizGrup ? " Tüm uygun çatılar için." : ""}`,
    `No single assumption turns the total NPV negative. When all change together (${ON_BIN} scenarios), the total NPV lies between <b>${tr(MC_OZET.p10, 2)} and ${tr(MC_OZET.p90, 2)} billion TL</b> with 80% probability (median ${tr(MC_OZET.p50, 2)}) and is positive in <b>${tr(MC_OZET.poz, 1)}%</b> of the scenarios. The 6 assumptions not shown (obstruction allowance, roof orientation, maintenance, degradation, inverter replacement cost and year) each move the total NPV by less than 1 billion TL.${analizGrup ? " For all suitable roofs." : ""}`);
  kap.append(not);
}

// -- geri odeme suresi dagilimi: yil basina cati sayisi, gruplara gore yigilmis
function geriOdemeCiz() {
  const kap = document.getElementById("geri-odeme");
  const s = analizSatirlari().filter((c) => c.geri_odeme_yil != null);
  if (!s.length) { kap.replaceChildren(); return; }
  const gruplar = ["sanayi", "kamu", "diger"].filter((g) => s.some((c) => c.grup === g));
  const ad = { sanayi: t("sanayi"), kamu: t("kamu"), diger: t("diger") };
  const yMin = Math.min(...s.map((c) => c.geri_odeme_yil)), yMax = Math.max(...s.map((c) => c.geri_odeme_yil));
  const yillar = []; for (let v = yMin; v <= yMax; v++) yillar.push(v);
  const say = yillar.map((v) => Object.fromEntries(gruplar.map((g) => [g, s.filter((c) => c.geri_odeme_yil === v && c.grup === g).length])));
  const enCok = Math.max(...say.map((o) => gruplar.reduce((t, g) => t + o[g], 0)));

  const G = 520, Y = 250, sol = 40, sag = 8, ust = 22, alt = 38;
  const bant = (G - sol - sag) / yillar.length, gen = Math.min(64, bant * 0.62);
  const y = (n) => ust + (1 - n / (enCok * 1.04)) * (Y - ust - alt);
  const svg = el("svg", { viewBox: `0 0 ${G} ${Y}`, role: "img", "aria-label": dl("Geri ödeme süresi dağılımı", "Payback period distribution") });
  const izgara = el("g", { class: "g-izgara" }), eksen = el("g", { class: "g-eksen" });
  const adim = adimSec(enCok, 4);
  for (let n = 0; n <= enCok; n += adim) {
    izgara.append(el("line", { x1: sol, x2: G - sag, y1: y(n), y2: y(n) }));
    eksen.append(el("text", { x: sol - 8, y: y(n) + 3.5, "text-anchor": "end" }, tr(n)));
  }
  eksen.append(el("text", { x: (sol + G - sag) / 2, y: Y - 4, "text-anchor": "middle" }, dl("Geri ödeme süresi", "Payback period")));
  svg.append(izgara, eksen);
  yillar.forEach((v, i) => {
    const cx = sol + bant * (i + 0.5);
    let birikim = 0;
    const tum = gruplar.reduce((t, g) => t + say[i][g], 0);
    for (const g of gruplar) {
      const n = say[i][g]; if (!n) continue;
      const r = el("rect", { class: "go-cubuk", x: cx - gen / 2, y: y(birikim + n), width: gen, height: y(birikim) - y(birikim + n), fill: GRUP_RENK[g], rx: 3 });
      r.addEventListener("mousemove", (e) => ipucuGoster(e, `<b>${tr(v)} ${dl("yıl", "years")}</b><br>${ad[g]}: ${tr(n)} ${dl("çatı", "roofs")}<br>${dl("Toplam", "Total")}: ${tr(tum)} ${dl("çatı", "roofs")}`));
      r.addEventListener("mouseleave", ipucuGizle);
      svg.append(r); birikim += n;
    }
    if (tum) svg.append(el("text", { x: cx, y: y(tum) - 6, "text-anchor": "middle", class: "g-etiket-metin", style: "font-weight:600" }, tr(tum)));
    eksen.append(el("text", { x: cx, y: Y - alt + 15, "text-anchor": "middle" }, `${tr(v)} ${dl("yıl", "yrs")}`));
  });
  kap.replaceChildren(svg);
  document.getElementById("go-lejant").innerHTML = gruplar.map((g) => `<span><i style="background:${GRUP_RENK[g]}"></i>${ad[g]}</span>`).join("");

  // kisa yorum: en yaygin sure + (iki grup da varsa) kamu/sanayi farki
  const modI = say.map((o) => gruplar.reduce((t, g) => t + o[g], 0)).reduce((m, n, i, a) => (n > a[m] ? i : m), 0);
  const modPay = say[modI] ? gruplar.reduce((t, g) => t + say[modI][g], 0) / s.length * 100 : 0;
  const ic = (g) => s.filter((c) => c.grup === g);
  const hepsi = modPay >= 99.5;
  let metin = hepsi
    ? dl(`Tüm çatılar <b>${tr(yillar[modI])} yılda</b> kendini ödüyor; panel ömrü 25 yıl.`, `All roofs pay back in <b>${tr(yillar[modI])} years</b>; panels last 25 years.`)
    : dl(`Çatıların %${tr(modPay, 0)} kadarı <b>${tr(yillar[modI])} yılda</b> kendini ödüyor; panel ömrü 25 yıl.`,
      `<b>${tr(modPay, 0)}%</b> of the roofs pay back in <b>${tr(yillar[modI])} years</b>; panels last 25 years.`);
  if (ic("sanayi").length && ic("kamu").length) {
    const kat = ort(ic("kamu"), (c) => c.npv_tl / c.kwp) / ort(ic("sanayi"), (c) => c.npv_tl / c.kwp);
    metin += " " + dl(`Kamu binaları ortalama <b>${tr(ort(ic("kamu"), (c) => c.geri_odeme_yil), 1)} yılda</b> (sanayi ${tr(ort(ic("sanayi"), (c) => c.geri_odeme_yil), 1)}) geri ödüyor ve kurulan her kWp başına sanayinin <b>${tr(kat, 1)} katı</b> getiri sağlıyor: kamu elektrik tarifesi daha yüksek.`,
      `Public buildings pay back in <b>${tr(ort(ic("kamu"), (c) => c.geri_odeme_yil), 1)} years</b> on average (industrial ${tr(ort(ic("sanayi"), (c) => c.geri_odeme_yil), 1)}) and return <b>${tr(kat, 1)} times</b> as much per installed kWp: the public electricity tariff is higher.`);
  }
  const not = document.createElement("div");
  not.className = "karsi-not"; not.innerHTML = metin;
  kap.append(not);
}

// ---- asistan (chatbot) ---------------------------------------------
// Soru /api/sohbet'e gider; Claude gerekirse veritabanini salt okunur kullaniciyla sorgular.
// Cevapta adi gecen catilar yandaki haritada vurgulanir.
// Sunum sorulari: her biri sunucuda sabit bir gorsel turune bagli (api/main.py GORSEL_TERCIHI)
const SUNUM_SORULARI = EN ? [
  "What is the overall status of the system?",
  "How are the roofs distributed by status?",
  "How is total NPV distributed by roof type?",
  "Show the 8 industrial roofs with the highest NPV in a chart.",
  "Give me a summary of roof 1415.",
  "Compare roof 47 and roof 1493.",
  "With a budget of 100 million TL, which roofs should be prioritized?",
  "Which industrial roofs stay on top in every scenario?",
] : [
  "Sistemin genel durumu nedir?",
  "Çatıların durumlara göre dağılımı nedir?",
  "Çatı türlerine göre toplam NPV nasıl dağılıyor?",
  "NPV'si en yüksek 8 sanayi çatısını grafikle göster.",
  "Çatı 1415'in özetini ver.",
  "Çatı 47 ile çatı 1493'ü karşılaştır.",
  "100 milyon TL bütçeyle hangi çatılara öncelik verilmeli?",
  "Her koşulda öncelikli sanayi çatıları hangileri?",
];
const HAZIR_SORULAR = EN ? [
  "Which are the 10 top-priority industrial roofs?",
  "Which are the 10 top-priority public buildings?",
  "Which roofs can a 500 million TL budget cover?",
  "Which industrial roofs stay on top in every scenario?",
  "Which roofs return the most per installed kWp?",
  "What is the total potential of Atatürk OIZ?",
  "Can you compare industrial and public buildings?",
  "Which are the largest roofs with existing PV?",
  "How many roofs are suitable for panels, and how many are not?",
] : [
  "Sanayide en öncelikli 10 çatı hangileri?",
  "Kamu binalarında en öncelikli 10 çatı hangileri?",
  "500 milyon TL bütçeyle hangi çatılar yapılabilir?",
  "Her koşulda öncelikli sanayi çatıları hangileri?",
  "Kurulan kWp başına en çok getiri sağlayan çatılar hangileri?",
  "Atatürk OSB'nin toplam potansiyeli ne kadar?",
  "Sanayi ve kamu binalarını karşılaştırır mısın?",
  "Mevcut GES'i olan en büyük çatılar hangileri?",
  "Yapay zekâ yorumu olan çatılar hangileri?",
];

// -- asistanin haritasi: cevaptaki catilari gormek icin yukari cikmak gerekmez
const sHarita = L.map("sorgu-harita", { zoomControl: false, zoomSnap: 1, scrollWheelZoom: false });
L.control.zoom({ position: "topright" }).addTo(sHarita);
// Esri kullanim kosulu: goruntu kaynagi her haritada gorunmeli
L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
  maxZoom: 20, maxNativeZoom: 19, attribution: dl("Görüntü", "Imagery") + " © Esri, Maxar, Earthstar Geographics",
}).addTo(sHarita);
sHarita.getContainer().classList.add("uydu-koyu");
sHarita.on("click focus", () => sHarita.scrollWheelZoom.enable());
document.getElementById("sorgu-harita").addEventListener("mouseleave", () => sHarita.scrollWheelZoom.disable());
dokunmaKorumasi(sHarita, sHarita.getContainer());
let sSonuc = new Set();
let sSecili = null;
const sKatman = new Map(); // cati_id -> { poligon, nokta, p }
let sPoligon = null, sNokta = null;

function sStil(p, nokta) {
  const icinde = sSonuc.has(p.cati_id), secili = p.cati_id === sSecili;
  const s = {
    color: secili ? "#ffffff" : icinde ? SECIM_RENK : "#ffffff",
    weight: secili ? 3 : icinde ? 1.8 : 0.4,
    opacity: icinde || secili ? 1 : sSonuc.size ? 0.3 : 0.55,
    fillColor: renk(p),
    fillOpacity: icinde || secili ? 0.9 : sSonuc.size ? 0.12 : 0.5,
  };
  if (nokta) s.radius = icinde || secili ? Math.max(4, yaricap(p)) : 2.5;
  return s;
}

function sorguHaritasiKur() {
  sPoligon = L.featureGroup();
  sNokta = L.featureGroup();
  L.geoJSON(tumVeri).eachLayer((g) => {
    const p = g.feature.properties;
    g.setStyle(sStil(p, false));
    const n = L.circleMarker(g.getBounds().getCenter(), sStil(p, true));
    for (const k of [g, n]) {
      k.bindTooltip(ipucu(p), { sticky: true, className: "ipucu", direction: "top", offset: [0, -10] });
      k.on("click", () => asistanCatiSec(p.cati_id));
    }
    sPoligon.addLayer(g);
    sNokta.addLayer(n);
    sKatman.set(p.cati_id, { poligon: g, nokta: n, p });
  });
  sHarita.fitBounds(catiSiniri, { padding: [20, 20] });
  sHarita.setMaxBounds(catiSiniri.pad(0.12));
  sHarita.setMinZoom(sHarita.getZoom());
  sHarita.fitBounds(cekirdekSinir(), { padding: [10, 10] }); // acilis: catilarin yogunlastigi alan
  sHarita.on("zoomend", sGorunum);
  sGorunum();
}

function sGorunum() {
  const yakin = sHarita.getZoom() >= POLIGON_ESIGI;
  const [goster, gizle] = yakin ? [sPoligon, sNokta] : [sNokta, sPoligon];
  if (sHarita.hasLayer(gizle)) sHarita.removeLayer(gizle);
  if (!sHarita.hasLayer(goster)) goster.addTo(sHarita);
  sKatman.forEach(({ poligon, nokta, p }) => {
    poligon.setStyle(sStil(p, false));
    nokta.setStyle(sStil(p, true));
    if (sSonuc.has(p.cati_id) || p.cati_id === sSecili) { poligon.bringToFront(); nokta.bringToFront(); }
  });
}

function sorguHaritasiGoster(idler) {
  sSonuc = new Set(idler);
  sSecili = null;
  document.getElementById("sorgu-harita-bos").hidden = sSonuc.size > 0;
  aDetayKapat();
  sGorunum();
  const sinir = L.latLngBounds([]);
  sSonuc.forEach((id) => { const k = sKatman.get(id); if (k) sinir.extend(k.poligon.getBounds()); });
  if (sinir.isValid()) sHarita.flyToBounds(sinir, { padding: [40, 40], maxZoom: 17, duration: 0.7 });
  else sHarita.flyToBounds(cekirdekSinir(), { padding: [10, 10], duration: 0.7 });
}

// cevaptaki bir cati etiketine ya da haritadaki catiya tiklaninca: kart asistan haritasinin icinde acilir
const sHaritaKap = document.getElementById("sorgu-harita").parentElement;
const aDetay = document.getElementById("a-detay");
const aDetayIcerik = document.getElementById("a-detay-icerik");

async function asistanCatiSec(id) {
  sSecili = id;
  sGorunum();
  aDetay.hidden = false;
  sHaritaKap.classList.add("detay-acik");
  aDetay.scrollTop = 0;
  const k = sKatman.get(id);
  if (k) {
    const ayar = telefon()
      ? { paddingTopLeft: [20, 40], paddingBottomRight: [20, sHaritaKap.clientHeight * 0.6 + 20] }
      : { paddingTopLeft: [30, 40], paddingBottomRight: [DETAY_GENISLIK + 30, 40] };
    sHarita.flyToBounds(k.poligon.getBounds(), { ...ayar, maxZoom: 18, duration: 0.7 });
  }
  document.querySelectorAll(".cevap-cati").forEach((b) => b.classList.toggle("secili", Number(b.dataset.id) === id));
  aDetayIcerik.innerHTML = `<div class="d-ust"><p class="d-alt">${t("yukleniyor")}</p></div>`;
  try {
    const c = await getir("/api/catilar/" + id);
    if (sSecili === id) {
      aDetay.style.setProperty("--d-renk", renk(c));
      aDetayIcerik.innerHTML = kartHtml(c);
    }
  } catch (e) {
    console.error(e);
    aDetayIcerik.innerHTML = `<div class="d-ust"><p class="d-alt">${t("bilgi_yok")}</p></div>`;
  }
}

function aDetayKapat(geriDon = false) {
  const aciktiMi = sSecili !== null;
  aDetay.hidden = true;
  sHaritaKap.classList.remove("detay-acik");
  if (sSecili !== null) { sSecili = null; sGorunum(); }
  // asistan haritasi acilista gizli sekmede kuruluyor; donus gorunumu o anki boyuta gore hesaplanir
  if (geriDon === true && aciktiMi) sHarita.flyToBounds(cekirdekSinir(), { padding: [10, 10], duration: 0.7 });
  document.querySelectorAll(".cevap-cati").forEach((b) => b.classList.remove("secili"));
}
document.getElementById("a-detay-kapat").addEventListener("click", () => aDetayKapat(true));

// -- sohbet
const sohbetKutu = document.getElementById("sohbet-mesajlar");
const sohbetForm = document.getElementById("sohbet-form");
const sohbetGirdi = document.getElementById("sohbet-girdi");
if (telefon()) sohbetGirdi.placeholder = dl("Sorunuzu yazın…", "Type your question…"); // uzun ornek dar ekranda kesiliyordu
const sohbetGonder = document.getElementById("sohbet-gonder");
const sohbetGecmis = []; // {rol, metin}

const IK = (d) => `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const KUTUCUK = `<span class="bk-on bk-kutucuk"><i></i><i></i><i></i></span>`;
const BASLANGIC = [
  { tur: "genel", sus: KUTUCUK, konu: dl("Genel durum", "Overview"), soru: SUNUM_SORULARI[0], ikon: IK('<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>') },
  { tur: "dagilim", sus: `<span class="bk-on bk-halka"></span>`, konu: dl("Dağılım", "Distribution"), soru: SUNUM_SORULARI[1], ikon: IK('<path d="M21 12a9 9 0 1 1-9-9v9z"/><path d="M15 3.5A9 9 0 0 1 20.5 9H15z"/>') },
  { tur: "npvtur", sus: `<span class="bk-on bk-halka"></span>`, konu: dl("NPV dağılımı", "NPV by type"), soru: SUNUM_SORULARI[2], ikon: IK('<circle cx="12" cy="12" r="9"/><path d="M12 7v10M15 9.5c0-1.4-1.3-2-3-2s-3 .7-3 2 1.3 1.8 3 2.2 3 .9 3 2.3-1.3 2-3 2-3-.6-3-2"/>') },
  { tur: "oncelik", sus: `<span class="bk-on bk-cubuklar"><i style="height:45%"></i><i style="height:70%"></i><i style="height:100%"></i></span>`, konu: dl("En iyi 8", "Top 8"), soru: SUNUM_SORULARI[3], ikon: IK('<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>') },
  { tur: "ozet", sus: KUTUCUK, konu: dl("Çatı özeti", "Summary"), soru: SUNUM_SORULARI[4], ikon: IK('<path d="M3 11l9-7 9 7M5 10v10h14V10"/><path d="M9 20v-5h6v5"/>') },
  { tur: "karsi", sus: `<span class="bk-on bk-ikili"><i></i><i></i></span>`, konu: dl("Karşılaştırma", "Comparison"), soru: SUNUM_SORULARI[5], ikon: IK('<path d="M12 3v18M5 7h14M5 7l-3 7a3 3 0 0 0 6 0zM19 7l-3 7a3 3 0 0 0 6 0z"/>') },
  { tur: "butce", sus: `<span class="bk-on bk-kaydirici"><i></i></span>`, konu: dl("Bütçe", "Budget"), soru: SUNUM_SORULARI[6], ikon: IK('<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18M16 15h2"/>') },
  { tur: "saglam", sus: `<span class="bk-on bk-nokta">${dl("%90+", "90%+")}</span>`, konu: dl("Her koşulda", "Robustness"), soru: SUNUM_SORULARI[7], ikon: IK('<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>') },
];
const hazirSatir = document.getElementById("hazir-sorular");
function baslangicKartlari() {
  const k = document.createElement("div");
  k.className = "baslangic";
  k.innerHTML = `<div class="baslangic-baslik">${dl("Buradan başlayabilirsiniz", "Start here")}</div><div class="baslangic-izgara">${BASLANGIC.map((b, i) =>
    `<button type="button" class="baslangic-kart bk-${b.tur}" style="--i:${i}">${b.sus}<span class="bk-ikon">${b.ikon}</span><span class="bk-konu">${b.konu}</span><span class="bk-soru">${kacis(b.soru)}</span></button>`).join("")}</div>`;
  k.querySelectorAll(".baslangic-kart").forEach((b, i) => b.addEventListener("click", () => soruGonder(BASLANGIC[i].soru)));
  sohbetKutu.append(k);
  hazirSatir.classList.add("gizli");
}
function baslangicKaldir() {
  sohbetKutu.querySelector(".baslangic")?.remove();
  hazirSatir.classList.remove("gizli");
}

document.getElementById("hazir-sorular").innerHTML = [...new Set([...SUNUM_SORULARI, ...HAZIR_SORULAR])]
  .map((s) => `<button type="button" class="hazir-soru">${kacis(s)}</button>`).join("");
document.querySelectorAll(".hazir-soru").forEach((b) => b.addEventListener("click", () => soruGonder(b.textContent)));

// cevap metnini guvenli bicimde HTML'e cevirir: **kalin**, "- " maddeler, markdown tablo (| a | b |), satir sonlari.
// Metin once kacis() ile kacirilir; yalniz bu fonksiyonun urettigi etiketler HTML olur.
function cevapHtml(metin) {
  const satirlar = kacis(metin).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").split(/\n+/);
  const hucreler = (s) => s.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((x) => x.trim());
  const ayirac = (s) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(s);
  const sayiMi = (x) => /^[-−]?[%]?[\d.,]+/.test(x);
  let h = "", liste = false;
  for (let i = 0; i < satirlar.length; i++) {
    const s = satirlar[i];
    // tablo: baslik satiri + ayirac satiri (|---|---|) + veri satirlari
    if (s.includes("|") && i + 1 < satirlar.length && ayirac(satirlar[i + 1])) {
      if (liste) { h += "</ul>"; liste = false; }
      const bas = hucreler(s);
      let govde = "";
      i += 2;
      while (i < satirlar.length && satirlar[i].includes("|") && !ayirac(satirlar[i])) {
        const h2 = hucreler(satirlar[i]);
        govde += `<tr>${bas.map((_, j) => `<td${sayiMi(h2[j] || "") ? ' class="sayi"' : ""}>${h2[j] ?? ""}</td>`).join("")}</tr>`;
        i++;
      }
      i--;
      h += `<div class="cevap-tablo"><table><thead><tr>${bas.map((x) => `<th>${x}</th>`).join("")}</tr></thead><tbody>${govde}</tbody></table></div>`;
      continue;
    }
    const madde = s.match(/^\s*[-*•]\s+(.*)$/);
    if (madde) { if (!liste) { h += "<ul>"; liste = true; } h += `<li>${madde[1]}</li>`; }
    else { if (liste) { h += "</ul>"; liste = false; } if (s.trim()) h += `<p>${s}</p>`; }
  }
  return h + (liste ? "</ul>" : "");
}

// ---- asistan gorselleri: sunucu sorgu satirlarindan kurar, burada yalniz cizilir --------
// Degerler ham gelir (TL, kWp, kWh, m², 0-1 oran); hicbir sayi LLM tarafindan yazilmaz.
const SAYI_BICIMI = new Set(["tamsayi", "ondalik", "para", "guc", "enerji", "alan", "oran", "yil", "sira"]);
// veritabani kodlari okunur adlarla gosterilir
const KOD_AD = {
  ...TUR_AD, ...BOLGE_AD, kamu: dl("Kamu", "Public"), diger: dl("Diğer", "Other"),
  uygun: dl("Uygun", "Suitable"), uygun_degil: dl("Uygun değil", "Not suitable"), mevcut_ges: dl("Mevcut GES", "Existing PV"),
  cati_degil: dl("Çatı değil", "Not a roof"), panel_yok: dl("Panel yok", "No panels"),
  kismi_panel_dusuldu: dl("Kısmi panel", "Partly covered"), tam_dolu: dl("Tamamen panelli", "Fully covered"),
};
// halka grafikte bilinen kodlarin sitedeki renkleri; digerleri sirayla
const KOD_RENK = { uygun: "#f59e0b", uygun_degil: "#64748b", mevcut_ges: "#8e24aa", cati_degil: "#cbd5e1",
  ataturk_osb: "#0f766e", cigli_kamu: "#6366f1", sanayi: "#0f766e", kamu: "#6366f1" };
const GORSEL_RENK = ["#f59e0b", "#0f766e", "#6366f1", "#e11d48", "#84cc16", "#64748b"];

function hucreBicimle(v, b) {
  if (v === null || v === undefined || v === "") return "–";
  if (b === "metin" && typeof v === "string" && Object.prototype.hasOwnProperty.call(KOD_AD, v)) return kacis(KOD_AD[v]);
  if (b === "cati") return `<button type="button" class="cevap-cati" data-id="${Number(v)}">${kacis(v)}</button>`;
  if (!SAYI_BICIMI.has(b) || typeof v !== "number") return kacis(v);
  switch (b) {
    case "tamsayi": return tr(v, 0);
    case "ondalik": return tr(v, Number.isInteger(v) ? 0 : Math.abs(v) < 10 ? 2 : 1);
    case "para": return tl(v);
    case "guc": return guc(v);
    case "enerji": return enerji(v);
    case "alan": return `${tr(v, 0)} m²`;
    case "oran": { const y = Math.round(v * 1000) / 10; return yuzde(y, Number.isInteger(y) ? 0 : 1); }
    case "yil": return `${tr(v, Number.isInteger(v) ? 0 : 1)} ${dl("yıl", v === 1 ? "year" : "years")}`;
    case "sira": return EN ? `#${tr(v, 0)}` : `${tr(v, 0)}.`;
  }
  return kacis(v);
}
const sayiMi = (b) => SAYI_BICIMI.has(b);
const etiketDuz = (v, b) => (b === "cati" ? `${dl("Çatı", "Roof")} ${v}` : (typeof v === "string" && KOD_AD[v]) || String(v ?? "–"));

// gosterge kartlari: tek satirin her sutunu bir kutu
function kartlarHtml(g) {
  const r = g.satirlar[0];
  return `<div class="sg-kartlar">${g.basliklar.map((b, j) =>
    `<div class="sg-kart"><span>${kacis(b)}</span><b>${hucreBicimle(r[j], g.bicimler[j])}</b></div>`).join("")}</div>`;
}

// yatay cubuk grafik: etiket, cubuk, deger
function cubukGrafikHtml(g) {
  // yuzde (oran) degerleri %100'e gore, digerleri en buyuk degere gore cizilir
  const enBuyuk = g.bicimler[1] === "oran" ? 1 : Math.max(...g.satirlar.map((r) => Math.abs(r[1]))) || 1;
  return `<div class="sg-cubuklar"><div class="sg-baslik">${kacis(g.basliklar[1])}</div>${g.satirlar.map((r) => {
    const w = Math.max(1.5, (Math.abs(r[1]) / enBuyuk) * 100);
    const ek = g.bicimler.length > 2 ? `<small>${kacis(g.basliklar[2])}: ${hucreBicimle(r[2], g.bicimler[2])}</small>` : "";
    return `<div class="sg-satir"><div class="sg-etiket">${hucreBicimle(r[0], g.bicimler[0])}${ek}</div>
      <div class="sg-iz"><i style="width:${w.toFixed(1)}%"></i></div><div class="sg-deger">${hucreBicimle(r[1], g.bicimler[1])}</div></div>`;
  }).join("")}</div>`;
}

// halkanin ortasi: sayi ustte, birim ve "toplam" altta (dar alana sigsin)
function ortaYazi(v, b) {
  let sayi, birim;
  if (b === "para") [sayi, birim] = para(v);
  else if (b === "guc") [sayi, birim] = v >= 1000 ? [tr(v / 1000, 1), "MW"] : [tr(v, 0), "kWp"];
  else if (b === "enerji") [sayi, birim] = v >= 1e6 ? [tr(v / 1e6, 1), "GWh"] : [tr(v / 1e3, 0), "MWh"];
  else [sayi, birim] = [hucreBicimle(v, b), ""];
  const alt = [birim, dl("toplam", "total")].filter(Boolean).join(" · ");
  return `<text x="70" y="68" text-anchor="middle" class="sg-orta-deger">${sayi}</text>
      <text x="70" y="84" text-anchor="middle" class="sg-orta-etiket">${kacis(alt)}</text>`;
}

// halka grafik: dilimler sorgu satirlarindan, yuzdeler sunucudan
function pastaHtml(g) {
  const R = 52, C = 2 * Math.PI * R;
  let bas = 0;
  const kullanilan = new Set();
  const renkler = g.satirlar.map((r) => {
    let c = KOD_RENK[r[0]];
    if (!c || kullanilan.has(c)) c = GORSEL_RENK.find((x) => !kullanilan.has(x)) || "#94a3b8";
    kullanilan.add(c);
    return c;
  });
  const dilimler = g.satirlar.map((r, i) => {
    const uz = g.paylar[i] * C;
    const d = `<circle r="${R}" cx="70" cy="70" fill="none" stroke="${renkler[i]}" stroke-width="22"
      stroke-dasharray="${uz.toFixed(2)} ${(C - uz).toFixed(2)}" stroke-dashoffset="${(-bas).toFixed(2)}"><title>${kacis(etiketDuz(r[0], g.bicimler[0]))}</title></circle>`;
    bas += uz;
    return d;
  }).join("");
  const pay = (x) => { const y = Math.round(x * 1000) / 10; return yuzde(y, Number.isInteger(y) ? 0 : 1); };
  return `<div class="sg-baslik">${kacis(g.basliklar[1])}</div><div class="sg-pasta"><svg viewBox="0 0 140 140" role="img" aria-label="${kacis(g.basliklar[1])}">
      <g transform="rotate(-90 70 70)">${dilimler}</g>
      ${ortaYazi(g.toplam_deger, g.bicimler[1])}</svg>
    <ul>${g.satirlar.map((r, i) => `<li><i style="background:${renkler[i]}"></i><span>${hucreBicimle(r[0], g.bicimler[0])}</span>
      <b>${pay(g.paylar[i])}</b><small>${hucreBicimle(r[1], g.bicimler[1])}</small></li>`).join("")}</ul></div>`;
}

// tablo: satir ya da karsilastirma duzeni; secilen sutunda deger altinda ince cubuk
function tabloHtml(t) {
  let govde = "";
  if (t.duzen === "karsilastirma") {
    const bas = `<tr><th></th>${t.satirlar.map((r) => `<th class="sayi">${hucreBicimle(r[0], t.bicimler[0])}</th>`).join("")}</tr>`;
    const satirlar = t.basliklar.slice(1).map((ad, j) =>
      `<tr><th scope="row">${kacis(ad)}</th>${t.satirlar.map((r) =>
        `<td class="${sayiMi(t.bicimler[j + 1]) ? "sayi" : ""}">${hucreBicimle(r[j + 1], t.bicimler[j + 1])}</td>`).join("")}</tr>`).join("");
    govde = `<thead>${bas}</thead><tbody>${satirlar}</tbody>`;
  } else {
    const enBuyuk = t.cubuk >= 0 ? Math.max(...t.satirlar.map((r) => Math.abs(Number(r[t.cubuk]) || 0))) || 1 : 1;
    const bas = `<tr>${t.basliklar.map((b, j) => `<th class="${sayiMi(t.bicimler[j]) ? "sayi" : ""}">${kacis(b)}</th>`).join("")}</tr>`;
    const satirlar = t.satirlar.map((r) => `<tr>${r.map((v, j) => {
      const sinif = sayiMi(t.bicimler[j]) ? "sayi" : "";
      const cubuk = j === t.cubuk && typeof v === "number"
        ? `<span class="sg-mini"><i style="width:${Math.max(2, (Math.abs(v) / enBuyuk) * 100).toFixed(1)}%"></i></span>` : "";
      return `<td class="${sinif}">${hucreBicimle(v, t.bicimler[j])}${cubuk}</td>`;
    }).join("")}</tr>`).join("");
    const toplam = t.toplam && t.toplam.some((x) => x !== null)
      ? `<tfoot><tr>${t.toplam.map((v, j) => `<td class="${sayiMi(t.bicimler[j]) ? "sayi" : ""}">${
          j === 0 ? dl("Toplam", "Total") : v === null ? "" : hucreBicimle(v, t.bicimler[j])}</td>`).join("")}</tr></tfoot>` : "";
    govde = `<thead>${bas}</thead><tbody>${satirlar}</tbody>${toplam}`;
  }
  const toplamNotu = t.toplam && t.toplam.some((x) => x !== null)
    ? dl(` Toplam, ${tr(t.kayit_sayisi)} satırın tamamını kapsıyor.`, ` The total covers all ${tr(t.kayit_sayisi)} rows.`) : "";
  const kalan = t.kayit_sayisi > t.satirlar.length
    ? `<div class="sg-not">${dl(`İlk ${tr(t.satirlar.length)} satır gösteriliyor.`, `First ${tr(t.satirlar.length)} rows shown.`)}${toplamNotu}</div>` : "";
  return `<div class="cevap-tablo sohbet-tablo ${t.duzen}"><table>${govde}</table></div>${kalan}`;
}

function gorselHtml(g) {
  if (g.gorunum === "kartlar") return kartlarHtml(g);
  if (g.gorunum === "cubuk_grafik") return cubukGrafikHtml(g);
  if (g.gorunum === "pasta") return pastaHtml(g);
  return tabloHtml(g);
}

function mesajEkle(rol, html) {
  const el = document.createElement("div");
  el.className = "mesaj " + rol;
  el.innerHTML = html;
  sohbetKutu.append(el);
  sohbetKutu.scrollTop = sohbetKutu.scrollHeight;
  return el;
}

async function soruGonder(soru) {
  soru = soru.trim();
  if (!soru || sohbetGonder.disabled) return;
  sohbetGirdi.value = "";
  baslangicKaldir();
  mesajEkle("kullanici", `<p>${kacis(soru)}</p>`);
  sohbetGecmis.push({ rol: "kullanici", metin: soru });
  const bekleyen = mesajEkle("asistan bekliyor", `<span class="nokta"></span><span class="nokta"></span><span class="nokta"></span>`);
  sohbetGonder.disabled = true;
  try {
    const r = await fetch("/api/sohbet", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mesajlar: sohbetGecmis, dil: DIL }),
    });
    const d = kurumlariCevir(await r.json());
    if (!r.ok) throw new Error(d.detail || r.status);
    sohbetGecmis.push({ rol: "asistan", metin: d.gecmis || d.cevap });
    let html = cevapHtml(d.cevap);
    const gorseller = d.gorseller || [];
    if (gorseller.length) html += `<div class="sohbet-gorseller">${gorseller.map(gorselHtml).join("")}</div>`;
    // gorselde cati numaralari zaten tiklanabilir; yoksa harita dugmeleri ayrica gosterilir
    if (d.cati_idler.length && !gorseller.some((g) => g.bicimler.includes("cati"))) {
      const gosterilen = d.cati_idler.slice(0, 30);
      html += `<div class="cevap-catilar"><span>${dl(`Haritada ${tr(d.cati_idler.length)} çatı:`, `${tr(d.cati_idler.length)} roofs on the map:`)}</span>${gosterilen
        .map((id) => `<button type="button" class="cevap-cati" data-id="${id}">${id}</button>`).join("")}${
        d.cati_idler.length > 30 ? `<span>+${d.cati_idler.length - 30}</span>` : ""}</div>`;
    }
    bekleyen.className = "mesaj asistan";
    bekleyen.innerHTML = html;
    bekleyen.querySelectorAll(".cevap-cati").forEach((b) => b.addEventListener("click", () => asistanCatiSec(Number(b.dataset.id))));
    sorguHaritasiGoster(d.cati_idler);
    // ana haritada da sessizce vurgulanir
    if (d.cati_idler.length) {
      vurgu = new Set(d.cati_idler);
      if (durum.grup || !durum.gesGoster || !durum.uygunDegilGoster) filtreUygula("", true, true);
      stilleriYenile();
      document.getElementById("vurgu-cip").hidden = false;
      document.getElementById("vurgu-yazi").innerHTML = `${t("m_asistan")} · <b>${tr(d.cati_idler.length)}</b> ${dl("çatı", "roofs")}`;
    }
  } catch (e) {
    sohbetGecmis.pop(); // cevapsiz soru gecmise girmesin
    bekleyen.className = "mesaj asistan hata";
    bekleyen.innerHTML = `<p>${kacis(e.message)}</p>`;
  } finally {
    sohbetGonder.disabled = false;
    sohbetKutu.scrollTop = sohbetKutu.scrollHeight;
  }
}

sohbetForm.addEventListener("submit", (e) => { e.preventDefault(); soruGonder(sohbetGirdi.value); });
sohbetGirdi.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); soruGonder(sohbetGirdi.value); }
});
document.getElementById("sohbet-temizle").addEventListener("click", () => {
  sohbetGecmis.length = 0;
  sohbetKutu.innerHTML = "";
  karsilamaEkle();
  sorguHaritasiGoster([]);
  if (vurgu) vurguAyarla(null);
});
// karsilama, sohbetin basinda normal bir asistan mesaji olarak durur (soru sorulunca kaybolmaz)
function karsilamaEkle() {
  mesajEkle("asistan", dl(`<p>Merhaba! Çatıların güneş enerjisi potansiyeli, yatırım önceliği ve ${ON_BIN} senaryo testi
    hakkında soru sorabilirsiniz. Cevaplarım yalnızca projenin veritabanına dayanır; adı geçen çatıları
    haritada gösteririm.</p><p>Aşağıdaki konulardan birini seçin ya da kendi sorunuzu yazın.</p>`,
    `<p>Hello! You can ask about the roofs' solar potential, investment priority and the ${ON_BIN}-scenario test.
    My answers come only from the project database, and I show the roofs I mention on the map.</p>
    <p>Pick one of the topics below or type your own question.</p>`));
  baslangicKartlari();
}
karsilamaEkle();

// ---- menude bulunulan bolumu isaretle ------------------------------
const menuBaglanti = [...document.querySelectorAll("#menu-baglanti a")];
const bolumGozcu = new IntersectionObserver((girdiler) => {
  girdiler.forEach((g) => {
    if (!g.isIntersecting) return;
    menuBaglanti.forEach((a) => a.classList.toggle("aktif", a.getAttribute("href") === "#" + g.target.id));
  });
}, { rootMargin: "-45% 0px -50% 0px" });
document.querySelectorAll("main > section").forEach((s) => bolumGozcu.observe(s));

// ---- telefonda acilir bolum menusu ----------------------------------
const menuEl = document.getElementById("menu"), menuAc = document.getElementById("menu-ac");
function menuKapat() { menuEl.classList.remove("acik"); menuAc.setAttribute("aria-expanded", "false"); }
menuAc.addEventListener("click", () => menuAc.setAttribute("aria-expanded", menuEl.classList.toggle("acik") ? "true" : "false"));
menuBaglanti.forEach((a) => a.addEventListener("click", menuKapat));
document.addEventListener("keydown", (e) => { if (e.key === "Escape") menuKapat(); });
document.addEventListener("click", (e) => { if (!menuEl.contains(e.target)) menuKapat(); });

// ---- baslangic ------------------------------------------------------
function acilisiKapat() {
  const a = document.getElementById("acilis");
  a.classList.add("bitti");
  setTimeout(() => a.remove(), 700);
}

async function baslat() {
  const enAz = new Promise((r) => setTimeout(r, 900)); // acilis ekrani bir an gorunsun
  lejantCiz();
  altlikSec("uydu");
  const [bolgeler, catilar, ozet, analiz] = await Promise.all([
    getir("/api/bolgeler"), getir("/api/catilar"), getir("/api/ozet"), getir("/api/analiz"),
  ]);
  ozetVeri = ozet;
  tumVeri = catilar;
  analizVeri = analiz;
  bolgeleriCiz(bolgeler);
  catilariCiz();
  haritayiSinirla();
  sigdir(cekirdekSinir(), false, 16);
  const gorunumuKaydet = () => { acilisGorunumu = { merkez: harita.getCenter(), zoom: harita.getZoom() }; };
  gorunumuKaydet();
  harita.once("moveend", gorunumuKaydet); // acilis yakinlasmasi animasyonlu: bitince kaydet
  girisGostergeleri();
  requestAnimationFrame(() => girisGorseli(true));
  aracOzeti();
  listeCiz();
  analiziCiz();
  sorguHaritasiKur();
  const top = ozet.toplam;
  // yontem hattindaki sayilar: ozetten (IoU raporda olculen sabit deger)
  const [npvS, npvB] = para(top.npv_tl);
  const alanKm2 = ozet.satirlar.reduce((a, r) => a + r.cati_alan_m2, 0) / 1e6;
  const yS = { cati: tr(top.cati), alan: `${tr(alanKm2, 2)}<em>km²</em>`, iou: tr(0.878, 3), ges: tr(top.mevcut_ges_cati), uygun: tr(top.uygun_cati ?? top.potansiyelli_cati),
    uretim: `${tr(top.gwh_yil, 1)}<em>GWh</em>`, npv: `${npvS}<em>${npvB}</em>` };
  document.querySelectorAll("#hat [data-y]").forEach((e) => (e.innerHTML = yS[e.dataset.y] || ""));
  document.getElementById("veri-etiket").innerHTML =
    [dl(`Veri: ${tr(top.cati)} çatı`, `Data: ${tr(top.cati)} roofs`), dl(`${tr(top.uygun_cati ?? top.potansiyelli_cati)} çatı panel kurulumuna uygun`, `${tr(top.uygun_cati ?? top.potansiyelli_cati)} suitable for panels`),
     dl(`${tr(top.mevcut_ges_cati)} çatıda mevcut GES`, `${tr(top.mevcut_ges_cati)} with existing PV`), TARAMA_AD[top.tarama] || top.tarama]
      .map((x) => `<span>${x}</span>`).join("<i></i>");
  await enAz;
  acilisiKapat();
}

baslat().catch((e) => {
  console.error(e);
  const a = document.getElementById("acilis");
  a.querySelector(".acilis-alt").textContent = t("veri_hata") + e.message;
  a.querySelector(".acilis-cubuk")?.remove();
});

// ---- analiz grafikleri: tiklayinca buyuk gorunum ---------------------
{
  const kartlar = [...document.querySelectorAll("#analiz .a-kart")].filter((k) => k.querySelector(".grafik"));
  const kap = document.querySelector("#analiz > .kap");
  const perde = document.createElement("div");
  perde.className = "grafik-perde"; perde.hidden = true;
  kap.appendChild(perde);
  let acik = null, yer = null, onceki = null;
  const IK_BUYUT = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>';
  const IK_KAPAT = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  function grafikKapat() {
    if (!acik) return;
    const k = acik; acik = null;
    k.classList.remove("buyuk");
    k.removeAttribute("role"); k.removeAttribute("aria-modal");
    yer?.remove(); yer = null;
    perde.hidden = true;
    document.body.classList.remove("grafik-buyuk-acik");
    ipucuGizle();
    k.querySelector(".a-buyut").innerHTML = IK_BUYUT;
    k.querySelector(".a-buyut").setAttribute("aria-label", dl("Grafiği büyüt", "Enlarge chart"));
    onceki?.focus?.({ preventScroll: true });
  }
  function grafikAc(k) {
    if (acik === k) return;
    grafikKapat();
    onceki = document.activeElement;
    yer = document.createElement("div");
    yer.className = "a-kart-yer";
    yer.style.height = k.offsetHeight + "px";
    k.before(yer);
    acik = k;
    k.classList.add("buyuk");
    k.setAttribute("role", "dialog"); k.setAttribute("aria-modal", "true");
    perde.hidden = false;
    document.body.classList.add("grafik-buyuk-acik");
    ipucuGizle();
    const d = k.querySelector(".a-buyut");
    d.innerHTML = IK_KAPAT;
    d.setAttribute("aria-label", dl("Kapat", "Close"));
    d.focus({ preventScroll: true });
  }

  kartlar.forEach((k) => {
    const d = document.createElement("button");
    d.type = "button"; d.className = "a-buyut";
    d.innerHTML = IK_BUYUT;
    d.setAttribute("aria-label", dl("Grafiği büyüt", "Enlarge chart"));
    d.title = dl("Büyüt", "Enlarge");
    k.appendChild(d);
    d.addEventListener("click", (e) => { e.stopPropagation(); acik === k ? grafikKapat() : grafikAc(k); });
    k.querySelector(".grafik").addEventListener("click", () => { if (acik !== k) grafikAc(k); });
  });
  perde.addEventListener("click", grafikKapat);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && acik) grafikKapat(); });
}
